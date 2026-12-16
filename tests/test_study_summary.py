from __future__ import annotations

import threading
import unittest
from unittest import mock

from linguoai.config import AppConfig
from linguoai.domain import Segment
from linguoai.errors import CancelledError, ConfigurationError
from linguoai.study_summary import (
    FACT_SUMMARY_SYSTEM_PROMPT,
    GeminiStudySummarizer,
    LocalStudySummarizer,
    StudySummary,
    build_fact_summary_prompt,
    create_study_summarizer,
    render_study_summary_html,
    render_study_summary_pdf,
)


def _sample_segments() -> list[Segment]:
    return [
        Segment(
            0.0,
            6.0,
            "Photovoltaik wandelt Sonnenlicht über den photoelektrischen Effekt "
            "direkt in Gleichstrom um.",
        ),
        Segment(
            6.5,
            14.0,
            "Moderne Siliziumzellen erreichen im Labor 26 % Wirkungsgrad und im Alltag rund 21 %.",
        ),
        Segment(
            14.5,
            22.0,
            "Ein Wechselrichter wandelt Gleichstrom in 230 V Wechselstrom für das Stromnetz um.",
        ),
        Segment(
            22.5,
            30.0,
            "Regelmäßige Reinigung und optimale Südausrichtung mit 30 Grad Neigung "
            "sichern maximale Erträge.",
        ),
    ]


class _FakeGeminiClient:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload
        self.calls: list[dict[str, object]] = []
        self.preflight_called = False
        self.closed = False

    def preflight(self) -> None:
        self.preflight_called = True

    def close(self) -> None:
        self.closed = True

    def generate_json(self, prompt: str, **kwargs: object) -> dict[str, object]:
        self.calls.append({"prompt": prompt, **kwargs})
        return self.payload


class StudySummaryTests(unittest.TestCase):
    def test_config_validates_study_summary_mode(self) -> None:
        self.assertEqual(AppConfig().study_summary, False)
        self.assertEqual(AppConfig().study_summary_mode, "graphics")
        cfg = AppConfig(study_summary=True, study_summary_mode="TEXT").validated(check_asr=False)
        self.assertTrue(cfg.study_summary)
        self.assertEqual(cfg.study_summary_mode, "text")
        with self.assertRaises(ConfigurationError):
            AppConfig(study_summary=True, study_summary_mode="slides").validated(check_asr=False)

    def test_fact_only_prompt_enforces_rules_and_respects_mode(self) -> None:
        self.assertIn("FACTS ONLY", FACT_SUMMARY_SYSTEM_PROMPT)
        self.assertIn("ZERO FLUFF", FACT_SUMMARY_SYSTEM_PROMPT)
        self.assertIn("STRICT GROUNDING", FACT_SUMMARY_SYSTEM_PROMPT)

        graphics_prompt = build_fact_summary_prompt(
            _sample_segments(),
            target_language="de",
            source_name="solar.mp4",
            media_duration=30.0,
            include_graphics=True,
        )
        text_prompt = build_fact_summary_prompt(
            _sample_segments(),
            target_language="de",
            source_name="solar.mp4",
            media_duration=30.0,
            include_graphics=False,
        )
        self.assertIn("[00:00]", graphics_prompt)
        self.assertIn("visual_explainer", graphics_prompt)
        self.assertIn("key_facts", text_prompt)
        self.assertNotIn("visual_explainer", text_prompt)

    def test_local_summarizer_supports_graphics_and_text_modes(self) -> None:
        segments = _sample_segments()
        cfg_graphics = AppConfig(
            target_language="de", study_summary=True, study_summary_mode="graphics"
        )
        summary_graphics = LocalStudySummarizer(cfg_graphics).summarize(
            segments,
            source_name="solar_modul.mp4",
            media_duration=30.0,
            cancel_event=threading.Event(),
        )
        self.assertIsInstance(summary_graphics, StudySummary)
        self.assertTrue(summary_graphics.key_facts)
        self.assertIsNotNone(summary_graphics.visual_explainer)
        assert summary_graphics.visual_explainer is not None
        self.assertTrue(summary_graphics.visual_explainer.nodes)
        self.assertTrue(summary_graphics.visual_explainer.steps)

        cfg_text = AppConfig(target_language="de", study_summary=True, study_summary_mode="text")
        summary_text = LocalStudySummarizer(cfg_text).summarize(
            segments,
            source_name="solar_modul.mp4",
            media_duration=30.0,
            cancel_event=threading.Event(),
        )
        self.assertIsNone(summary_text.visual_explainer)
        self.assertTrue(summary_text.key_facts)

    def test_create_study_summarizer_switches_between_local_and_gemini(self) -> None:
        local = create_study_summarizer(AppConfig(gemini_api_key=""))
        gemini = create_study_summarizer(AppConfig(gemini_api_key="secret-key"))
        self.assertIsInstance(local, LocalStudySummarizer)
        self.assertIsInstance(gemini, GeminiStudySummarizer)

    def test_gemini_summarizer_parses_structured_json_and_graphics(self) -> None:
        payload = {
            "title": "Photovoltaik Grundlagen",
            "tldr": "Solarzellen wandeln Licht direkt in nutzbaren Strom um.",
            "key_facts": [
                {
                    "fact": "Siliziumzellen erzielen rund 21 % Praxis-Wirkungsgrad.",
                    "detail": "Laborwerte erreichen bis zu 26 %.",
                    "timestamp": "00:06",
                }
            ],
            "sections": [
                {
                    "heading": "Energieumwandlung",
                    "bullets": ["Photoelektrischer Effekt liefert Gleichstrom."],
                }
            ],
            "key_terms": [
                {"term": "Wechselrichter", "definition": "Wandelt Gleich- in 230V-Wechselstrom."}
            ],
            "review_questions": [
                {"question": "Welche Spannung liefert das Netz?", "answer": "230 V."}
            ],
            "visual_explainer": {
                "diagram_type": "process_flow",
                "diagram_title": "Vom Licht zum Netzstrom",
                "central_topic": "Photovoltaik",
                "nodes": [
                    {"id": "n1", "label": "Sonnenlicht", "sublabel": "Photonen"},
                    {"id": "n2", "label": "Solarzelle", "sublabel": "Gleichstrom"},
                    {"id": "n3", "label": "Wechselrichter", "sublabel": "230 V AC"},
                ],
                "edges": [
                    {"source": "n1", "target": "n2", "label": "regt an"},
                    {"source": "n2", "target": "n3", "label": "wandelt"},
                ],
                "steps": [
                    {
                        "step_number": 1,
                        "title": "Absorption",
                        "explanation": "Licht löst Elektronen im Silizium.",
                    },
                    {
                        "step_number": 2,
                        "title": "Umwandlung",
                        "explanation": "Wechselrichter speist 230 V ein.",
                    },
                ],
            },
        }
        client = _FakeGeminiClient(payload)
        cfg = AppConfig(
            target_language="de",
            gemini_api_key="test-key",
            study_summary=True,
            study_summary_mode="graphics",
        )
        summarizer = GeminiStudySummarizer(cfg, client=client)  # type: ignore[arg-type]
        summarizer.preflight()
        result = summarizer.summarize(
            _sample_segments(),
            source_name="solar.mp4",
            media_duration=30.0,
            cancel_event=threading.Event(),
        )
        summarizer.close()
        self.assertTrue(client.preflight_called)
        self.assertTrue(client.closed)
        self.assertEqual(result.title, "Photovoltaik Grundlagen")
        self.assertEqual(result.key_facts[0].timestamp, "00:06")
        assert result.visual_explainer is not None
        self.assertEqual(result.visual_explainer.diagram_type, "process_flow")
        self.assertEqual(len(result.visual_explainer.nodes), 3)

    def test_cancelled_summarization_raises_cancelled_error(self) -> None:
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(CancelledError):
            LocalStudySummarizer(AppConfig()).summarize(
                _sample_segments(),
                source_name="video.mp4",
                media_duration=30.0,
                cancel_event=cancel,
            )

    def test_pdf_and_html_rendering_in_both_modes_and_fallback(self) -> None:
        cfg_graphics = AppConfig(target_language="de", study_summary_mode="graphics")
        summary_graphics = LocalStudySummarizer(cfg_graphics).summarize(
            _sample_segments(),
            source_name="Erklärung <script>alert(1)</script>.mp4",
            media_duration=30.0,
            cancel_event=threading.Event(),
        )
        pdf_graphics = render_study_summary_pdf(summary_graphics)
        self.assertTrue(pdf_graphics.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", pdf_graphics[-64:])
        self.assertGreater(len(pdf_graphics), 5000)

        html_doc = render_study_summary_html(summary_graphics)
        self.assertIn("<!doctype html>", html_doc)
        self.assertIn("<svg", html_doc)
        self.assertNotIn("<script>alert(1)</script>", html_doc)
        self.assertNotIn("https://", html_doc)

        cfg_text = AppConfig(target_language="de", study_summary_mode="text")
        summary_text = LocalStudySummarizer(cfg_text).summarize(
            _sample_segments(),
            source_name="nur_text.mp4",
            media_duration=30.0,
            cancel_event=threading.Event(),
        )
        pdf_text = render_study_summary_pdf(summary_text)
        self.assertTrue(pdf_text.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", pdf_text[-64:])

        with mock.patch.dict("sys.modules", {"PIL": None}):
            minimal_pdf = render_study_summary_pdf(summary_text)
        self.assertTrue(minimal_pdf.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", minimal_pdf)


if __name__ == "__main__":
    unittest.main()
