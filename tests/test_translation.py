import importlib.util
import re
import threading
import unittest
from types import SimpleNamespace
from unittest import mock
from urllib.parse import quote

from linguoai import translation as translation_module
from linguoai.cache import LRUCache
from linguoai.config import AppConfig
from linguoai.domain import Segment
from linguoai.errors import CancelledError, TranslationError
from linguoai.translation import (
    GOOGLE_TARGET_LANGUAGE_ALIASES,
    DeepTranslatorAdapter,
    GeminiRateLimitError,
    GeminiStructuredClient,
    GoogleBatchFormatError,
    GoogleRateLimitError,
    TranslationManager,
    _gemini_rate_limit,
)


class FakeAdapter:
    def __init__(self, name: str, *, error: Exception | None = None, prefix: str = "") -> None:
        self.name = name
        self.error = error
        self.prefix = prefix
        self.calls = 0

    def translate_batch(self, texts, *, source_language, target_language, cancel_event=None):
        self.calls += 1
        if self.error:
            raise self.error
        return [self.prefix + text for text in texts]

    def close(self) -> None:
        return


class ContextAwareFakeAdapter(FakeAdapter):
    supports_context = True

    def __init__(self, name: str, *, prefix: str = "") -> None:
        super().__init__(name, prefix=prefix)
        self.context = None

    def translate_batch(
        self, texts, *, source_language, target_language, cancel_event=None, context=None
    ):
        self.context = context
        return super().translate_batch(
            texts,
            source_language=source_language,
            target_language=target_language,
            cancel_event=cancel_event,
        )


class FakeGeminiClientError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


class GeminiRateLimitTests(unittest.TestCase):
    def setUp(self) -> None:
        translation_module._gemini_shared_interval = 0.0
        translation_module._gemini_next_request_at = 0.0

    def test_minute_limit_uses_provider_retry_delay(self) -> None:
        error = FakeGeminiClientError(
            429,
            '{"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", '
            '"details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", '
            '"retryDelay": "37s"}]}}',
        )
        converted = _gemini_rate_limit(error)
        self.assertIsNotNone(converted)
        assert converted is not None
        self.assertFalse(converted.daily)
        self.assertEqual(converted.retry_after_seconds, 37.0)
        self.assertTrue(GeminiStructuredClient.is_retryable(converted))

    def test_rate_limit_redacts_credentials_before_truncating_provider_details(self) -> None:
        key = "synthetic-private-key"
        error = FakeGeminiClientError(429, f"RESOURCE_EXHAUSTED {key} 'retryDelay': '16s'")
        converted = _gemini_rate_limit(error, api_key=key)
        assert converted is not None
        self.assertNotIn(key, str(converted))
        self.assertNotIn(key, converted.detail)
        self.assertEqual(converted.retry_after_seconds, 16.0)

    def test_daily_quota_is_not_retried_and_explains_the_reset(self) -> None:
        error = FakeGeminiClientError(
            429,
            '{"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": '
            '"quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier"}}',
        )
        converted = _gemini_rate_limit(error)
        assert converted is not None
        self.assertTrue(converted.daily)
        self.assertFalse(GeminiStructuredClient.is_retryable(converted))
        self.assertIn("Tageskontingent", str(converted))

    def test_real_free_tier_day_limit_is_detected(self) -> None:
        error = FakeGeminiClientError(
            429,
            "429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your "
            "current quota. Quota exceeded for metric: generativelanguage.googleapis.com/"
            "generate_content_free_tier_requests, limit: 20, model: gemini-3.6-flash, "
            "description: Generate content requests per day limit exceeded on Free Tier. "
            "Please retry in 15h27m30.877067149s.'}}",
        )
        converted = _gemini_rate_limit(error)
        assert converted is not None
        self.assertTrue(converted.daily)
        self.assertFalse(GeminiStructuredClient.is_retryable(converted))
        self.assertIn("Tageskontingent", str(converted))
        self.assertIn("15 h 27 min", str(converted))
        self.assertGreater(converted.retry_after_seconds, 3_600)

    def test_minute_limit_reads_human_retry_text(self) -> None:
        converted = _gemini_rate_limit(
            FakeGeminiClientError(429, "requests per minute limit exceeded. Please retry in 30.5s.")
        )
        assert converted is not None
        self.assertFalse(converted.daily)
        self.assertEqual(converted.retry_after_seconds, 30.5)

    def test_unrelated_errors_are_not_converted(self) -> None:
        self.assertIsNone(_gemini_rate_limit(FakeGeminiClientError(500, "boom")))

    def test_rate_limit_slows_the_shared_pace(self) -> None:
        class FakeModels:
            def generate_content(self, **kwargs):
                raise FakeGeminiClientError(429, 'retryDelay": "12s"')

        client = GeminiStructuredClient(api_key="key", model="model", minimum_interval_seconds=6.0)
        client._types = SimpleNamespace(GenerateContentConfig=lambda **kwargs: None)
        client._client = SimpleNamespace(models=FakeModels())
        with self.assertRaises(GeminiRateLimitError):
            client.rewrite(["Hallo"], system_instruction="system", task="task")
        self.assertEqual(client.minimum_interval_seconds, 9.0)
        self.assertEqual(translation_module._gemini_shared_interval, 9.0)

    def test_second_client_shares_the_slowdown(self) -> None:
        translation_module._gemini_shared_interval = 12.0
        client = GeminiStructuredClient(api_key="key", model="model", minimum_interval_seconds=6.0)
        client._wait_for_request_slot(None)
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(CancelledError):
            client._wait_for_request_slot(cancel)


class GeminiModelFallbackTests(unittest.TestCase):
    def setUp(self) -> None:
        translation_module._gemini_shared_interval = 0.0
        translation_module._gemini_next_request_at = 0.0

    @staticmethod
    def _client(models, **kwargs) -> GeminiStructuredClient:
        client = GeminiStructuredClient(
            api_key="key",
            model="gemini-3.5-flash",
            fallback_models=("gemini-3.5-flash-lite",),
            **kwargs,
        )
        client._types = SimpleNamespace(GenerateContentConfig=lambda **config: None)
        client._client = SimpleNamespace(models=models)
        return client

    def test_daily_quota_switches_to_fallback_model(self) -> None:
        calls: list[str] = []

        class FakeModels:
            def generate_content(self, **kwargs):
                calls.append(kwargs["model"])
                if kwargs["model"] == "gemini-3.5-flash":
                    raise FakeGeminiClientError(429, "requests per day limit exceeded on Free Tier")
                return SimpleNamespace(
                    text='{"segments": [{"id": "segment-00000", "text": "Hallo"}]}'
                )

        messages: list[str] = []
        client = self._client(FakeModels(), logger=messages.append)
        result = client.rewrite(["Hallo"], system_instruction="system", task="task")
        self.assertEqual(result, ["Hallo"])
        self.assertEqual(calls, ["gemini-3.5-flash", "gemini-3.5-flash-lite"])
        self.assertEqual(client.model, "gemini-3.5-flash-lite")
        self.assertTrue(any("wechsle auf" in message for message in messages))

    def test_all_models_exhausted_reports_daily_quota(self) -> None:
        class FakeModels:
            def generate_content(self, **kwargs):
                raise FakeGeminiClientError(429, "requests per day limit exceeded")

        client = self._client(FakeModels())
        with self.assertRaises(GeminiRateLimitError) as raised:
            client.rewrite(["Hallo"], system_instruction="system", task="task")
        self.assertTrue(raised.exception.daily)
        self.assertEqual(client.model, "gemini-3.5-flash-lite")

    def test_tiered_free_chain_switches_through_all_four_models(self) -> None:
        calls: list[str] = []

        class FakeModels:
            def generate_content(self, **kwargs):
                model = kwargs["model"]
                calls.append(model)
                if model != "gemini-3.5-flash-lite":
                    raise FakeGeminiClientError(
                        429,
                        f"requests per day limit exceeded on Free Tier for {model}",
                    )
                return SimpleNamespace(
                    text='{"segments": [{"id": "segment-00000", "text": "Hallo"}]}'
                )

        shared_exhausted: set[str] = set()
        first_client = GeminiStructuredClient(
            api_key="key",
            model="gemini-4-hydrogen",
            fallback_models=("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"),
            exhausted_models=shared_exhausted,
        )
        first_client._types = SimpleNamespace(GenerateContentConfig=lambda **config: None)
        first_client._client = SimpleNamespace(models=FakeModels())
        result = first_client.rewrite(["Hallo"], system_instruction="system", task="task")
        self.assertEqual(result, ["Hallo"])
        self.assertEqual(
            calls,
            ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"],
        )

        # Ein nachfolgender Schritt im selben Lauf überspringt erschöpfte Modelle direkt.
        calls.clear()
        second_client = GeminiStructuredClient(
            api_key="key",
            model="gemini-4-hydrogen",
            fallback_models=("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"),
            exhausted_models=shared_exhausted,
        )
        second_client._types = SimpleNamespace(GenerateContentConfig=lambda **config: None)
        second_client._client = SimpleNamespace(models=FakeModels())
        second_result = second_client.rewrite(["Hallo"], system_instruction="system", task="task")
        self.assertEqual(second_result, ["Hallo"])
        self.assertEqual(calls, ["gemini-3.5-flash-lite"])

    def test_unavailable_model_falls_back_but_invalid_api_key_stops(self) -> None:
        calls: list[str] = []

        class UnavailableThenOkModels:
            def generate_content(self, **kwargs):
                calls.append(kwargs["model"])
                if kwargs["model"] == "gemini-4-hydrogen":
                    raise FakeGeminiClientError(404, "models/gemini-4-hydrogen is not found")
                return SimpleNamespace(text='{"segments": [{"id": "segment-00000", "text": "OK"}]}')

        client = GeminiStructuredClient(
            api_key="key",
            model="gemini-4-hydrogen",
            fallback_models=("gemini-3.8-flash",),
        )
        client._types = SimpleNamespace(GenerateContentConfig=lambda **config: None)
        client._client = SimpleNamespace(models=UnavailableThenOkModels())
        self.assertEqual(
            client.rewrite(["OK"], system_instruction="system", task="task"),
            ["OK"],
        )
        self.assertEqual(calls, ["gemini-4-hydrogen", "gemini-3.8-flash"])

        invalid_calls: list[str] = []

        class InvalidKeyModels:
            def generate_content(self, **kwargs):
                invalid_calls.append(kwargs["model"])
                raise FakeGeminiClientError(403, "API key not valid. Please pass a valid API key.")

        bad_client = GeminiStructuredClient(
            api_key="bad-key",
            model="gemini-4-hydrogen",
            fallback_models=("gemini-3.8-flash",),
        )
        bad_client._types = SimpleNamespace(GenerateContentConfig=lambda **config: None)
        bad_client._client = SimpleNamespace(models=InvalidKeyModels())
        with self.assertRaises(FakeGeminiClientError):
            bad_client.rewrite(["OK"], system_instruction="system", task="task")
        self.assertEqual(invalid_calls, ["gemini-4-hydrogen"])

    def test_overload_timeout_empty_and_rpm_switch_without_hanging(self) -> None:
        rpm_msg = "requests per minute limit. retryDelay: 5s"
        for scenario, exc_factory in (
            ("503", lambda: FakeGeminiClientError(503, "UNAVAILABLE: high demand")),
            ("504", lambda: FakeGeminiClientError(504, "DEADLINE_EXCEEDED")),
            ("timeout", lambda: TimeoutError("request timed out")),
            ("empty", None),
            ("rpm", lambda msg=rpm_msg: FakeGeminiClientError(429, msg)),
        ):
            with self.subTest(scenario=scenario):
                calls: list[str] = []

                class ResilientModels:
                    def generate_content(self, _calls=calls, _exc=exc_factory, **kwargs):
                        _calls.append(kwargs["model"])
                        if kwargs["model"] == "gemini-3.5-flash-lite":
                            if _exc is None:
                                return SimpleNamespace(text=None)
                            raise _exc()
                        return SimpleNamespace(
                            text='{"segments": [{"id": "segment-00000", "text": "OK"}]}'
                        )

                client = GeminiStructuredClient(
                    api_key="key",
                    model="gemini-3.5-flash-lite",
                    fallback_models=("gemini-3.1-flash-lite",),
                )
                client._types = SimpleNamespace(GenerateContentConfig=lambda **config: None)
                client._client = SimpleNamespace(models=ResilientModels())
                result = client.rewrite(["OK"], system_instruction="system", task="task")
                self.assertEqual(result, ["OK"])
                self.assertEqual(calls, ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"])

    def test_ensure_client_disables_hidden_sdk_retries(self) -> None:
        captured: dict[str, object] = {}

        class FakeGenAI:
            @staticmethod
            def Client(**kwargs):
                captured.update(kwargs)
                return object()

        fake_types = SimpleNamespace(
            HttpRetryOptions=lambda **kwargs: SimpleNamespace(**kwargs),
            HttpOptions=lambda **kwargs: SimpleNamespace(**kwargs),
        )
        FakeGenAI.types = fake_types
        client = GeminiStructuredClient(api_key="key", model="gemini-3.5-flash-lite")
        fake_modules = {
            "google": SimpleNamespace(genai=FakeGenAI),
            "google.genai": FakeGenAI,
            "google.genai.types": fake_types,
        }
        with mock.patch.dict("sys.modules", fake_modules):
            client._ensure_client()
        self.assertEqual(captured["http_options"].retry_options.attempts, 1)

    def test_fallback_uses_fast_timeout_v1beta_routing_and_no_shared_slowdown(self) -> None:
        calls: list[tuple[str, str | None, int | None]] = []

        class RoutingModels:
            def generate_content(self, **kwargs):
                opts = getattr(kwargs["config"], "http_options", None)
                calls.append(
                    (
                        kwargs["model"],
                        getattr(opts, "api_version", None),
                        getattr(opts, "timeout", None),
                    )
                )
                if kwargs["model"] == "gemini-3.5-flash-lite":
                    raise FakeGeminiClientError(429, "requests per minute limit exceeded")
                if kwargs["model"] == "gemini-3.1-flash-lite":
                    raise FakeGeminiClientError(503, "UNAVAILABLE: high demand")
                return SimpleNamespace(
                    text='{"segments": [{"id": "segment-00000", "text": "OK"}]}'
                )

        client = GeminiStructuredClient(
            api_key="key",
            model="gemini-3.5-flash-lite",
            fallback_models=("gemini-3.1-flash-lite", "gemini-3-flash-preview"),
            request_timeout=60.0,
            minimum_interval_seconds=1.0,
        )
        client._types = SimpleNamespace(
            GenerateContentConfig=lambda **kwargs: SimpleNamespace(**kwargs),
            HttpOptions=lambda **kwargs: SimpleNamespace(**kwargs),
            HttpRetryOptions=lambda **kwargs: SimpleNamespace(**kwargs),
        )
        client._client = SimpleNamespace(models=RoutingModels())

        result = client.rewrite(["OK"], system_instruction="system", task="task")
        self.assertEqual(result, ["OK"])
        self.assertEqual(
            calls,
            [
                ("gemini-3.5-flash-lite", "v1", 22_000),
                ("gemini-3.1-flash-lite", "v1", 22_000),
                ("gemini-3-flash-preview", "v1beta", 60_000),
            ],
        )
        # Wechsel zu frischen Fallback-Modellen darf den globalen Takt nicht verlangsamen.
        self.assertEqual(translation_module._gemini_shared_interval, 0.0)

    def test_gemini_uses_large_batches_and_caps_multibatch_context(self) -> None:
        self.assertEqual(translation_module._gemini_api_version("gemma-4-26b-a4b-it"), "v1beta")
        self.assertEqual(translation_module._gemini_api_version("gemini-2.5-flash-lite"), "v1")
        adapter = ContextAwareFakeAdapter("gemini", prefix="UK: ")
        manager = TranslationManager(
            AppConfig(
                translation_service="gemini",
                gemini_api_key="test-key",
                request_retries=1,
            ),
            adapters={"gemini": adapter},
        )
        segments = [
            Segment(float(i), float(i + 1), f"Line {i:03d} " + ("w" * 260)) for i in range(95)
        ]
        manager.translate_segments(
            segments,
            source_language="de",
            cancel_event=threading.Event(),
        )
        # 95 Zeilen passen in 2 Gemini-Batches (statt 5) mit gekürztem Mehrfachkontext.
        self.assertEqual(adapter.calls, 2)
        assert adapter.context is not None
        self.assertLessEqual(len(adapter.context), 24_000)


class TranslationTests(unittest.TestCase):
    def test_only_selected_provider_is_called(self) -> None:
        google = FakeAdapter("google", prefix="DE: ")
        hidden = FakeAdapter("gemini", prefix="G: ")
        manager = TranslationManager(
            AppConfig(request_retries=1),
            adapters={"google": google, "gemini": hidden},
        )
        result = manager.translate_segments(
            [Segment(0.0, 1.0, "Hello")],
            source_language="en",
            cancel_event=threading.Event(),
        )
        self.assertEqual(result[0].text, "DE: Hello")
        self.assertEqual(google.calls, 1)
        self.assertEqual(hidden.calls, 0)

    def test_explicit_fallback_is_used_after_failure(self) -> None:
        primary = FakeAdapter("google", error=RuntimeError("offline"))
        fallback = FakeAdapter("gemini", prefix="DE: ")
        config = AppConfig(
            fallback_services=("gemini",),
            gemini_api_key="test-key",
            request_retries=1,
        )
        manager = TranslationManager(
            config,
            adapters={"google": primary, "gemini": fallback},
        )
        result = manager.translate_segments(
            [Segment(0.0, 1.0, "Hello")],
            source_language="en",
            cancel_event=threading.Event(),
        )
        self.assertEqual(result[0].text, "DE: Hello")
        self.assertEqual(primary.calls, 1)
        self.assertEqual(fallback.calls, 1)

    def test_google_rate_limit_preserves_progress_for_next_manager(self) -> None:
        segments = [
            Segment(0.25, 1.5, "Hello"),
            Segment(2.0, 3.25, "Good morning"),
            Segment(4.5, 6.0, "See you"),
        ]
        cache = LRUCache(max_size=10)
        config = AppConfig(request_retries=4, request_retry_base_seconds=0)
        google = DeepTranslatorAdapter("google")
        first_manager = TranslationManager(config, adapters={"google": google}, cache=cache)
        rate_limit = GoogleRateLimitError(retry_after_seconds=600)
        with (
            mock.patch("linguoai.translation._GOOGLE_BATCH_MAX_ITEMS", 2),
            mock.patch.object(
                google, "translate_batch", side_effect=[["Hallo", "Guten Morgen"], rate_limit]
            ) as first_request,
            self.assertRaises(TranslationError) as caught,
        ):
            first_manager.translate_segments(
                segments, source_language="en", cancel_event=threading.Event()
            )
        self.assertEqual(
            [call.args[0] for call in first_request.call_args_list],
            [["Hello", "Good morning"], ["See you"]],
        )
        self.assertEqual(len(cache), 2)
        self.assertIn("429", str(caught.exception))
        self.assertIn("NLLB", str(caught.exception))
        self.assertFalse(google.is_retryable(rate_limit))

        resumed_google = DeepTranslatorAdapter("google")
        resumed_manager = TranslationManager(
            config, adapters={"google": resumed_google}, cache=cache
        )
        with mock.patch.object(
            resumed_google, "translate_batch", return_value=["Bis bald"]
        ) as resumed_request:
            result = resumed_manager.translate_segments(
                segments, source_language="en", cancel_event=threading.Event()
            )
        self.assertEqual(
            [call.args[0] for call in resumed_request.call_args_list],
            [["See you"]],
        )
        self.assertEqual(
            result,
            [
                Segment(0.25, 1.5, "Hallo", original_text="Hello"),
                Segment(2.0, 3.25, "Guten Morgen", original_text="Good morning"),
                Segment(4.5, 6.0, "Bis bald", original_text="See you"),
            ],
        )

    def test_google_rate_limit_fallback_only_translates_unfinished_segments(self) -> None:
        segments = [
            Segment(0.0, 1.0, "Hello"),
            Segment(1.5, 2.5, "Good morning"),
            Segment(3.0, 4.0, "See you"),
        ]
        google = DeepTranslatorAdapter("google")
        fallback = FakeAdapter("gemini", prefix="Fallback: ")
        manager = TranslationManager(
            AppConfig(
                fallback_services=("gemini",),
                gemini_api_key="test-key",
                request_retries=4,
                request_retry_base_seconds=0,
            ),
            adapters={"google": google, "gemini": fallback},
        )
        with (
            mock.patch("linguoai.translation._GOOGLE_BATCH_MAX_ITEMS", 2),
            mock.patch.object(
                google,
                "translate_batch",
                side_effect=[
                    ["Hallo", "Guten Morgen"],
                    GoogleRateLimitError(retry_after_seconds=600),
                ],
            ) as google_request,
            mock.patch.object(
                fallback, "translate_batch", wraps=fallback.translate_batch
            ) as fallback_request,
        ):
            result = manager.translate_segments(
                segments, source_language="en", cancel_event=threading.Event()
            )
        self.assertEqual(
            [call.args[0] for call in google_request.call_args_list],
            [["Hello", "Good morning"], ["See you"]],
        )
        self.assertEqual(fallback_request.call_count, 1)
        self.assertEqual(fallback_request.call_args.args[0], ["See you"])
        self.assertEqual(
            result,
            [
                Segment(0.0, 1.0, "Hallo", original_text="Hello"),
                Segment(1.5, 2.5, "Guten Morgen", original_text="Good morning"),
                Segment(3.0, 4.0, "Fallback: See you", original_text="See you"),
            ],
        )

    def test_malformed_google_batch_fallback_preserves_progress_before_rate_limit(self) -> None:
        segments = [
            Segment(i * 2, i * 2 + 1, text)
            for i, text in enumerate(["Hello", "Good morning", "See you"])
        ]
        google = DeepTranslatorAdapter("google")
        cache = LRUCache(max_size=10)
        config = AppConfig(request_retries=4, request_retry_base_seconds=0)
        manager = TranslationManager(config, adapters={"google": google}, cache=cache)
        with (
            mock.patch.object(
                google,
                "translate_batch",
                side_effect=[
                    GoogleBatchFormatError("missing marker"),
                    ["Hallo"],
                    GoogleRateLimitError(retry_after_seconds=600),
                ],
            ) as request,
            self.assertRaises(TranslationError),
        ):
            manager.translate_segments(
                segments, source_language="en", cancel_event=threading.Event()
            )
        self.assertEqual(
            [call.args[0] for call in request.call_args_list],
            [["Hello", "Good morning", "See you"], ["Hello"], ["Good morning"]],
        )
        self.assertEqual(len(cache), 1)
        resumed = TranslationManager(config, adapters={"google": google}, cache=cache)
        with mock.patch.object(
            google, "translate_batch", return_value=["Guten Morgen", "Bis bald"]
        ):
            result = resumed.translate_segments(
                segments, source_language="en", cancel_event=threading.Event()
            )
        self.assertEqual([item.text for item in result], ["Hallo", "Guten Morgen", "Bis bald"])
        self.assertEqual([(item.start, item.end) for item in result], [(0, 1), (2, 3), (4, 5)])

    def test_google_batch_rate_limit_never_retries_as_individual_cues(self) -> None:
        google = DeepTranslatorAdapter("google")
        manager = TranslationManager(
            AppConfig(request_retries=4, request_retry_base_seconds=0),
            adapters={"google": google},
        )
        cancel = mock.Mock(spec=threading.Event)
        cancel.is_set.return_value = False
        cancel.wait.return_value = False
        with (
            mock.patch.object(
                google, "translate_batch", side_effect=GoogleRateLimitError(30)
            ) as call,
            self.assertRaisesRegex(TranslationError, "Segmente 1, 2.*429"),
        ):
            manager.translate_segments(
                [Segment(0, 1, "Hello"), Segment(1, 2, "Bye")],
                source_language="en",
                cancel_event=cancel,
            )
        self.assertEqual([entry.args[0] for entry in call.call_args_list], [["Hello", "Bye"]] * 4)
        self.assertEqual(cancel.wait.call_args_list, [mock.call(30)] * 3)

    def test_google_wait_can_be_cancelled(self) -> None:
        google = DeepTranslatorAdapter("google")
        manager = TranslationManager(AppConfig(), adapters={"google": google})
        cancel = mock.Mock(spec=threading.Event)
        cancel.is_set.return_value = False
        cancel.wait.return_value = True
        with (
            mock.patch.object(
                google, "translate_batch", side_effect=GoogleRateLimitError(45)
            ) as request,
            self.assertRaises(CancelledError),
        ):
            manager.translate_segments(
                [Segment(0, 1, "Hello")], source_language="en", cancel_event=cancel
            )
        request.assert_called_once()
        cancel.wait.assert_called_once_with(45)

    def test_provider_errors_redact_api_keys(self) -> None:
        secret = "very-secret-key"
        adapter = FakeAdapter(
            "deepl",
            error=RuntimeError(f"request failed: auth_key={secret}"),
        )
        logs: list[str] = []
        manager = TranslationManager(
            AppConfig(
                translation_service="deepl",
                deepl_api_key=secret,
                request_retries=1,
            ),
            adapters={"deepl": adapter},
            logger=logs.append,
        )
        with self.assertRaises(TranslationError) as caught:
            manager.translate_segments(
                [Segment(0.0, 1.0, "private cue")],
                source_language="en",
                cancel_event=threading.Event(),
            )
        combined = f"{caught.exception} {' '.join(logs)}"
        self.assertNotIn(secret, combined)
        self.assertIn("[REDACTED]", combined)

    def test_deepl_retries_server_errors(self) -> None:
        error = RuntimeError("server")
        error.http_status_code = 502
        self.assertTrue(DeepTranslatorAdapter("deepl").is_retryable(error))

    def test_gemini_retries_connect_errors(self) -> None:
        ConnectError = type("ConnectError", (RuntimeError,), {})
        self.assertTrue(GeminiStructuredClient.is_retryable(ConnectError()))

    def test_google_uses_legacy_hebrew_target_code(self) -> None:
        self.assertEqual(GOOGLE_TARGET_LANGUAGE_ALIASES["he"], "iw")

    def test_full_transcript_is_passed_as_context_when_supported(self) -> None:
        adapter = ContextAwareFakeAdapter("gemini", prefix="DE: ")
        manager = TranslationManager(
            AppConfig(
                translation_service="gemini",
                gemini_api_key="test-key",
                request_retries=1,
            ),
            adapters={"gemini": adapter},
        )
        manager.translate_segments(
            [Segment(0.0, 1.0, "First"), Segment(1.0, 2.0, "Second")],
            source_language="en",
            cancel_event=threading.Event(),
        )
        self.assertIn("First", adapter.context)
        self.assertIn("Second", adapter.context)

    def test_context_including_truncation_marker_respects_configured_limit(self) -> None:
        manager = TranslationManager(
            AppConfig(translation_context_characters=1001),
            adapters={"google": FakeAdapter("google")},
        )
        context = manager._translation_context(["start " + "word " * 500 + "end"])
        self.assertEqual(len(context), 1001)
        self.assertTrue(context.startswith("[00001] start"))
        self.assertTrue(context.endswith("end"))
        self.assertIn("Kontext gekürzt", context)

    def test_context_changes_invalidate_cache_but_identical_context_reuses_it(self) -> None:
        adapter = ContextAwareFakeAdapter("gemini", prefix="DE: ")
        manager = TranslationManager(
            AppConfig(
                translation_service="gemini",
                gemini_api_key="test-key",
                request_retries=1,
            ),
            adapters={"gemini": adapter},
        )
        for second_text in ("Context one", "Context two", "Context two"):
            manager.translate_segments(
                [Segment(0.0, 1.0, "Same cue"), Segment(1.0, 2.0, second_text)],
                source_language="en",
                cancel_event=threading.Event(),
            )
        self.assertEqual(adapter.calls, 2)

    def test_provider_retries_then_recovers_without_using_fallback(self) -> None:
        primary = FakeAdapter("google")
        fallback = FakeAdapter("gemini")
        manager = TranslationManager(
            AppConfig(
                fallback_services=("gemini",),
                gemini_api_key="test-key",
                request_retries=2,
                request_retry_base_seconds=0,
            ),
            adapters={"google": primary, "gemini": fallback},
        )
        with mock.patch.object(
            primary, "translate_batch", side_effect=[RuntimeError("temporary"), ["Hallo"]]
        ) as request:
            result = manager.translate_segments(
                [Segment(0.0, 1.0, "Hello")],
                source_language="en",
                cancel_event=threading.Event(),
            )
        self.assertEqual(result[0].text, "Hallo")
        self.assertEqual(request.call_count, 2)
        self.assertEqual(fallback.calls, 0)

    def test_cancelled_provider_is_never_retried_or_sent_to_fallback(self) -> None:
        primary = FakeAdapter("google", error=CancelledError("cancelled"))
        fallback = FakeAdapter("gemini")
        manager = TranslationManager(
            AppConfig(fallback_services=("gemini",), gemini_api_key="test-key"),
            adapters={"google": primary, "gemini": fallback},
        )
        with self.assertRaises(CancelledError):
            manager.translate_segments(
                [Segment(0.0, 1.0, "Hello")],
                source_language="en",
                cancel_event=threading.Event(),
            )
        self.assertEqual(primary.calls, 1)
        self.assertEqual(fallback.calls, 0)


@unittest.skipUnless(importlib.util.find_spec("deep_translator"), "deep-translator unavailable")
class GoogleTransportTests(unittest.TestCase):
    @staticmethod
    def _response(text):
        return mock.Mock(status_code=200, text=f'<div class="t0">{text}</div>')

    def test_many_cues_use_one_http_request_and_preserve_entities_and_timestamps(self) -> None:
        from deep_translator import google

        requests = mock.Mock()
        payloads = []

        def translate(*_args, **kwargs):
            payload = kwargs["params"]["q"]
            payloads.append(payload)
            return self._response(payload.replace("Hello", "Hallo").replace("Visit", "Besuche"))

        requests.get.side_effect = translate
        segments = [Segment(0.25, 1.5, "Hello"), Segment(2, 4, "Visit https://example.com")]
        manager = TranslationManager(AppConfig(target_language="de", request_retries=1))
        with (
            mock.patch.object(google, "requests", requests),
            mock.patch("linguoai.translation._google_next_request", 0.0),
            mock.patch("linguoai.translation._google_pause_until", 0.0),
        ):
            result = manager.translate_segments(
                segments, source_language="en", cancel_event=threading.Event()
            )
        self.assertEqual(requests.get.call_count, 1)
        self.assertEqual(len(re.findall(r"\[\[LNG[0-9A-F]{8}_[0-9]{4}\]\]", payloads[0])), 3)
        self.assertEqual(
            result,
            [
                Segment(0.25, 1.5, "Hallo", original_text="Hello"),
                Segment(
                    2, 4, "Besuche https://example.com", original_text="Visit https://example.com"
                ),
            ],
        )

    def test_non_latin_batches_obey_url_encoded_budget(self) -> None:
        from deep_translator import google

        payloads = []
        requests = mock.Mock()

        def translate(*_args, **kwargs):
            payload = kwargs["params"]["q"]
            payloads.append(payload)
            return self._response(payload.replace("文", "字"))

        requests.get.side_effect = translate
        segments = [Segment(i, i + 1, "文" * 100 + str(i)) for i in range(20)]
        manager = TranslationManager(AppConfig(target_language="de", request_retries=1))
        with (
            mock.patch.object(google, "requests", requests),
            mock.patch("linguoai.translation._google_next_request", 0.0),
            mock.patch("linguoai.translation._google_pause_until", 0.0),
            mock.patch("linguoai.translation._GOOGLE_REQUEST_PAUSE", 0.0),
        ):
            result = manager.translate_segments(
                segments, source_language="zh", cancel_event=threading.Event()
            )
        self.assertGreater(len(payloads), 1)
        self.assertLess(len(payloads), len(segments))
        self.assertTrue(all(len(quote(payload, safe="")) <= 6000 for payload in payloads))
        self.assertTrue(all(len(payload) <= 4500 for payload in payloads))
        self.assertEqual([item.text for item in result], ["字" * 100 + str(i) for i in range(20)])

    def test_malformed_markers_use_individual_requests_without_misassigning_cues(self) -> None:
        from deep_translator import google

        def malformed(payload, case):
            markers = re.findall(r"\[\[LNG[0-9A-F]{8}_[0-9]{4}\]\]", payload)
            if case == "missing":
                return payload.replace(markers[1], "")
            if case == "duplicate":
                return payload.replace(markers[1], markers[0])
            if case == "reordered":
                return (
                    payload.replace(markers[0], "TEMP")
                    .replace(markers[1], markers[0])
                    .replace("TEMP", markers[1])
                )
            if case == "extra":
                return payload + " trailing text"
            return payload.replace("_0001]]", "_9999]]")

        for case in ("missing", "duplicate", "reordered", "extra", "unknown"):
            with self.subTest(case=case):
                pairs = {"Hello": "Hallo", "Bye": "Tschüss", "Yes": "Ja", "No": "Nein"}
                payloads = []
                requests = mock.Mock()

                def translate(*_args, payloads=payloads, case=case, pairs=pairs, **kwargs):
                    payload = kwargs["params"]["q"]
                    payloads.append(payload)
                    if len(payloads) == 1:
                        return self._response(malformed(payload, case))
                    return self._response(pairs[payload])

                requests.get.side_effect = translate
                manager = TranslationManager(AppConfig(target_language="de", request_retries=1))
                with (
                    mock.patch.object(google, "requests", requests),
                    mock.patch("linguoai.translation._google_next_request", 0.0),
                    mock.patch("linguoai.translation._google_pause_until", 0.0),
                    mock.patch("linguoai.translation._GOOGLE_REQUEST_PAUSE", 0.0),
                    mock.patch("linguoai.translation._GOOGLE_BATCH_MAX_ITEMS", 2),
                ):
                    result = manager.translate_segments(
                        [Segment(index, index + 1, text) for index, text in enumerate(pairs)],
                        source_language="en",
                        cancel_event=threading.Event(),
                    )
                self.assertEqual(payloads[1:], list(pairs))
                self.assertEqual([item.text for item in result], list(pairs.values()))

    def test_google_recovers_only_empty_cue_after_retry_after(self) -> None:
        from deep_translator import google

        now = 100.0
        payloads = []
        limited = mock.Mock(status_code=429, headers={"Retry-After": "45"})

        def translate(*_args, **kwargs):
            payload = kwargs["params"]["q"]
            payloads.append((payload, now))
            if len(payloads) == 1:
                return self._response(payload.replace("Hello", "Hallo").replace("Bye", ""))
            if len(payloads) == 2:
                return limited
            return self._response("Tschüss")

        def wait(seconds):
            nonlocal now
            now += seconds
            return False

        requests = mock.Mock()
        requests.get.side_effect = translate
        cancel = mock.Mock(spec=threading.Event)
        cancel.is_set.return_value = False
        cancel.wait.side_effect = wait
        logs = []
        manager = TranslationManager(
            AppConfig(target_language="de", request_retries=2), logger=logs.append
        )
        with (
            mock.patch.object(google, "requests", requests),
            mock.patch("linguoai.translation.time.monotonic", side_effect=lambda: now),
            mock.patch("linguoai.translation._google_next_request", 0.0),
            mock.patch("linguoai.translation._google_pause_until", 0.0),
        ):
            result = manager.translate_segments(
                [Segment(0, 1, "Hello"), Segment(1, 2, "Bye")],
                source_language="en",
                cancel_event=cancel,
            )
        self.assertEqual(payloads[1:], [("Bye", 101.0), ("Bye", 146.0)])
        self.assertEqual([item.text for item in result], ["Hallo", "Tschüss"])
        self.assertTrue(any("45 Sekunden" in message for message in logs))
        limited.close.assert_called_once()

    def test_paces_requests_and_honors_rate_limit_cooldown(self) -> None:
        from deep_translator import google

        ok = mock.Mock(status_code=200, text='<div class="t0">Hallo</div>')
        limited = mock.Mock(status_code=429, headers={"Retry-After": "120"})
        requests = mock.Mock()
        requests.get.side_effect = [ok, limited]
        cancel = mock.Mock(spec=threading.Event)
        cancel.is_set.return_value = False
        cancel.wait.return_value = False
        adapter = DeepTranslatorAdapter("google")

        with (
            mock.patch.object(google, "requests", requests),
            mock.patch("linguoai.translation.time.monotonic", return_value=100.0),
            mock.patch("linguoai.translation._google_next_request", 0.0),
            mock.patch("linguoai.translation._google_pause_until", 0.0),
        ):
            kwargs = {"source_language": "en", "target_language": "de", "cancel_event": cancel}
            self.assertEqual(adapter.translate_batch(["Hello"], **kwargs), ["Hallo"])
            with self.assertRaises(GoogleRateLimitError) as first:
                adapter.translate_batch(["Second"], **kwargs)
            with (
                mock.patch("linguoai.translation.time.monotonic", return_value=160.0),
                self.assertRaises(GoogleRateLimitError) as still_waiting,
            ):
                adapter.translate_batch(["Second"], **kwargs)

            self.assertEqual(requests.get.call_count, 2)
            self.assertIs(google.requests, requests)
            self.assertEqual(first.exception.retry_after_seconds, 120)
            self.assertEqual(still_waiting.exception.retry_after_seconds, 60)

        self.assertEqual(cancel.wait.call_args_list, [mock.call(0.0), mock.call(1.0)])
        limited.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
