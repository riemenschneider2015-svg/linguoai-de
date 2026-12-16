import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from linguoai.config import AppConfig
from linguoai.domain import AudioChunk, Segment, TranscriptionResult
from linguoai.errors import ConfigurationError, FileOperationError
from linguoai.media import NormalizationResult
from linguoai.pipeline import VideoDubbingPipeline


class FakeMedia:
    def extract_audio_chunks(self, source, work, **kwargs):
        chunk = work / "chunk.wav"
        chunk.write_bytes(b"wave")
        callback = kwargs.get("on_chunk")
        if callback:
            callback(1, 1)
        return [AudioChunk(0, chunk, 0.0, 2.0, 0.0, 2.0)], 2.0

    def normalize_voice_clip(self, source, destination, **kwargs):
        destination.write_bytes(b"normalized")
        duration = kwargs["slot_duration"]
        return NormalizationResult(duration, duration, 1.0, 1.0)

    def build_timeline(self, segments, clips, destination, **kwargs):
        destination.write_bytes(b"timeline")

    def mux_video(self, source, audio, output, **kwargs):
        output.write_bytes(b"valid-video")

    def cancel_all(self):
        return


class FakeTranscriber:
    def transcribe(self, chunks, **kwargs):
        callback = kwargs.get("on_progress")
        if callback:
            callback(1, 1)
        return TranscriptionResult((Segment(0.25, 1.75, "Hello world"),), "en", 0.99)


class ForbiddenTranscriber:
    def transcribe(self, chunks, **kwargs):
        raise AssertionError("Bei vorhandenen Untertiteln darf keine Spracherkennung laufen")


class FakeTranslator:
    def translate_segments(self, segments, **kwargs):
        callback = kwargs.get("on_progress")
        if callback:
            callback(1, 1)
        return [segment.with_text("Hallo Welt", remember_original=True) for segment in segments]

    def close(self):
        return


class FakeSynthesizer:
    def synthesize(self, segments, output_directory, **kwargs):
        output_directory.mkdir(parents=True)
        clip = output_directory / "voice.mp3"
        clip.write_bytes(b"voice")
        callback = kwargs.get("on_progress")
        if callback:
            callback(1, 1)
        return [clip]


class PipelineTests(unittest.TestCase):
    def test_imported_srt_skips_all_audio_recognition(self) -> None:
        data = "1\n00:00:00,250 --> 00:00:01,750\nErste Zeile\nZweite Zeile\n"
        for explicit in (False, True):
            with self.subTest(explicit=explicit), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "input.mp4"
                source.write_bytes(b"silent video")
                subtitle = root / ("captions.srt" if explicit else "input.srt")
                subtitle.write_text(data, encoding="utf-16")
                config = AppConfig(
                    source_language="de",
                    asr_engine="parakeet",
                    adaptive_timing=False,
                    subtitle_path=subtitle if explicit else None,
                    use_existing_subtitles=not explicit,
                )
                media = FakeMedia()
                media.probe_duration = mock.Mock(return_value=2.0)
                media.extract_audio_chunks = mock.Mock(side_effect=AssertionError)
                with mock.patch("linguoai.pipeline.create_transcriber", side_effect=AssertionError):
                    pipeline = VideoDubbingPipeline(
                        config,
                        media=media,
                        translator=FakeTranslator(),
                        synthesizer=FakeSynthesizer(),
                    )
                    result = pipeline.run_path(source, root / "out.mp4").completed[0]
                self.assertEqual(result.original_subtitles.read_text(encoding="utf-8"), data)
                self.assertEqual(result.source_language, "de")
                media.extract_audio_chunks.assert_not_called()

    def test_input_srt_cannot_be_overwritten_by_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input.mp4"
            source.write_bytes(b"video")
            subtitle = root / "out.original.srt"
            subtitle.write_bytes(b"preserve")
            pipeline = VideoDubbingPipeline(
                AppConfig(subtitle_path=subtitle, overwrite=True),
                media=FakeMedia(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            with self.assertRaisesRegex(ConfigurationError, "SRT-Datei ersetzen"):
                pipeline.run_path(source, root / "out.mp4")
            self.assertEqual(subtitle.read_bytes(), b"preserve")

    def test_chatterbox_releases_whisper_and_nllb_before_model_load(self) -> None:
        class Closable:
            def __init__(self) -> None:
                self.closed = 0

            def close(self) -> None:
                self.closed += 1

        with tempfile.TemporaryDirectory() as temporary:
            reference = Path(temporary) / "reference.wav"
            reference.write_bytes(b"reference")
            transcriber = Closable()
            translator = Closable()
            pipeline = VideoDubbingPipeline(
                AppConfig(
                    target_language="de",
                    translation_service="nllb",
                    tts_engine="chatterbox",
                    tts_reference_audio=reference,
                    confirm_voice_rights=True,
                ),
                media=FakeMedia(),
                transcriber=transcriber,
                translator=translator,
                synthesizer=FakeSynthesizer(),
            )

            pipeline._release_upstream_models_for_tts()

            self.assertEqual(transcriber.closed, 1)
            self.assertEqual(translator.closed, 1)

    def test_end_to_end_contract_without_external_dependencies(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input.mp4"
            output = root / "output.mp4"
            source.write_bytes(b"source")
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            result = pipeline.run_path(source, output)
            self.assertEqual(len(result.completed), 1)
            self.assertEqual(output.read_bytes(), b"valid-video")
            self.assertIn("Hello world", result.completed[0].original_subtitles.read_text("utf-8"))
            self.assertIn("Hallo Welt", result.completed[0].translated_subtitles.read_text("utf-8"))

    def test_overwrite_publish_rolls_back_the_whole_result_set(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first_target = root / "first.srt"
            second_target = root / "second.mp4"
            first_target.write_bytes(b"old-first")
            second_target.write_bytes(b"old-second")
            first_partial = root / "first.partial"
            missing_partial = root / "missing.partial"
            first_partial.write_bytes(b"new-first")
            pipeline = VideoDubbingPipeline(
                AppConfig(overwrite=True),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            with self.assertRaises(FileOperationError):
                pipeline._publish_artifacts(
                    (
                        (first_partial, first_target),
                        (missing_partial, second_target),
                    )
                )
            self.assertEqual(first_target.read_bytes(), b"old-first")
            self.assertEqual(second_target.read_bytes(), b"old-second")

    def test_output_reservation_blocks_concurrent_job(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "output.mp4"
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            lock, token = pipeline._reserve_output(output)
            try:
                with self.assertRaises(ConfigurationError):
                    pipeline._reserve_output(output)
            finally:
                pipeline._release_output(lock, token)
            self.assertFalse(lock.exists())

    def test_output_reservation_covers_shared_subtitles_across_video_suffixes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = root / "output.mp4"
            second = root / "output.mkv"
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            lock, token = pipeline._reserve_output(first)
            try:
                with self.assertRaises(ConfigurationError):
                    pipeline._reserve_output(second)
            finally:
                pipeline._release_output(lock, token)

    def test_overwrite_rejects_directory_artifact_target(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input.mp4"
            output = root / "movie.mp4"
            source.write_bytes(b"source")
            subtitle_directory = root / "movie.original.srt"
            subtitle_directory.mkdir()
            pipeline = VideoDubbingPipeline(
                AppConfig(overwrite=True),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            with self.assertRaisesRegex(ConfigurationError, "Verzeichnisse"):
                pipeline.run_path(source, output)
            self.assertTrue(subtitle_directory.is_dir())

    def test_publish_rechecks_directory_created_during_job(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            partial = root / "result.partial"
            target = root / "result.mp4"
            partial.write_bytes(b"new")
            target.mkdir()
            pipeline = VideoDubbingPipeline(
                AppConfig(overwrite=True),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            with self.assertRaises(ConfigurationError):
                pipeline._publish_artifacts(((partial, target),))
            self.assertTrue(target.is_dir())

    def test_keyboard_interrupt_after_link_rolls_back_owned_target(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            partial = root / "result.partial"
            target = root / "result.mp4"
            partial.write_bytes(b"new")
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            real_link = __import__("os").link

            def link_then_interrupt(source, destination):
                real_link(source, destination)
                raise KeyboardInterrupt

            with (
                mock.patch("linguoai.pipeline.os.link", side_effect=link_then_interrupt),
                self.assertRaises(KeyboardInterrupt),
            ):
                pipeline._publish_artifacts(((partial, target),))
            self.assertFalse(target.exists())

    def test_interrupt_while_closing_fallback_placeholder_removes_target(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            partial = root / "result.partial"
            target = root / "result.mp4"
            partial.write_bytes(b"new")
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            real_close = __import__("os").close
            calls = 0

            def close_then_interrupt(descriptor):
                nonlocal calls
                calls += 1
                real_close(descriptor)
                if calls == 1:
                    raise KeyboardInterrupt

            with (
                mock.patch("linguoai.pipeline.os.link", side_effect=OSError("no hardlink")),
                mock.patch("linguoai.pipeline.os.close", side_effect=close_then_interrupt),
                self.assertRaises(KeyboardInterrupt),
            ):
                pipeline._publish_artifacts(((partial, target),))
            self.assertFalse(target.exists())

    def test_keyboard_interrupt_after_backup_restores_original_target(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            partial = root / "result.partial"
            target = root / "result.mp4"
            partial.write_bytes(b"new")
            target.write_bytes(b"old")
            pipeline = VideoDubbingPipeline(
                AppConfig(overwrite=True),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            real_replace = __import__("os").replace
            calls = 0

            def replace_then_interrupt(source, destination):
                nonlocal calls
                calls += 1
                real_replace(source, destination)
                if calls == 1:
                    raise KeyboardInterrupt

            with (
                mock.patch(
                    "linguoai.pipeline.os.replace",
                    side_effect=replace_then_interrupt,
                ),
                self.assertRaises(KeyboardInterrupt),
            ):
                pipeline._publish_artifacts(((partial, target),))
            self.assertEqual(target.read_bytes(), b"old")

    def test_same_source_and_target_folder_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "input.mp4").write_bytes(b"source")
            pipeline = VideoDubbingPipeline(
                AppConfig(overwrite=True),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            with self.assertRaisesRegex(ConfigurationError, "Quell- und Zielordner"):
                pipeline.run_path(root, root)

    def test_folder_output_names_are_unique_after_extension_disambiguation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            target = root / "target"
            source.mkdir()
            for name in ("demo.mp4", "demo.mkv", "demo-mp4.mp4"):
                (source / name).write_bytes(name.encode())
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            result = pipeline.run_path(source, target)
            names = [item.output_path.name.casefold() for item in result.completed]
            self.assertEqual(len(names), 3)
            self.assertEqual(len(set(names)), 3)

    def test_direct_output_symlink_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input.mp4"
            valuable = root / "valuable.mp4"
            output = root / "chosen.mp4"
            source.write_bytes(b"source")
            valuable.write_bytes(b"keep")
            try:
                output.symlink_to(valuable)
            except OSError as exc:
                self.skipTest(f"Symlinks sind nicht verfügbar: {exc}")
            pipeline = VideoDubbingPipeline(
                AppConfig(overwrite=True),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            with self.assertRaisesRegex(ConfigurationError, "symbolische Links"):
                pipeline.run_path(source, output)
            self.assertEqual(valuable.read_bytes(), b"keep")

    def test_existing_srt_skips_transcription(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "folge.mp4"
            source.write_bytes(b"source")
            (root / "folge.srt").write_text(
                "1\n00:00:00,500 --> 00:00:02,000\nHello world\n",
                encoding="utf-8",
            )
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=ForbiddenTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            result = pipeline.run_path(source, root / "output.mp4")
            self.assertEqual(len(result.completed), 1)
            original = result.completed[0].original_subtitles.read_text("utf-8")
            self.assertIn("Hello world", original)
            self.assertIn("Hallo Welt", result.completed[0].translated_subtitles.read_text("utf-8"))

    def test_disabled_existing_subtitles_still_transcribes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "folge.mp4"
            source.write_bytes(b"source")
            (root / "folge.srt").write_text(
                "1\n00:00:00,500 --> 00:00:02,000\nFalscher Text\n",
                encoding="utf-8",
            )
            pipeline = VideoDubbingPipeline(
                AppConfig(use_existing_subtitles=False),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            result = pipeline.run_path(source, root / "output.mp4")
            original = result.completed[0].original_subtitles.read_text("utf-8")
            self.assertIn("Hello world", original)

    def test_long_but_valid_paths_write_partial_subtitles(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            partial_name = "03-Tunnelblick.translated-uk.original.srt.00000000.partial"
            padding = 250 - len(str(root)) - 1 - len(partial_name)
            self.assertGreater(padding, 10)
            folder = root / ("k" * padding)
            folder.mkdir()
            source = folder / "03-Tunnelblick.mp4"
            source.write_bytes(b"source")
            source.with_suffix(".srt").write_text(
                "1\n00:00:00,500 --> 00:00:02,000\nHello world\n",
                encoding="utf-8",
            )
            pipeline = VideoDubbingPipeline(
                AppConfig(target_language="uk"),
                media=FakeMedia(),
                transcriber=ForbiddenTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            output = folder / "03-Tunnelblick.translated-uk.mp4"
            result = pipeline.run_path(source, output)
            self.assertEqual(result.failed, ())
            self.assertTrue(output.exists())
            self.assertTrue(result.completed[0].translated_subtitles.exists())

    @unittest.skipUnless(os.name == "nt", "Windows-Pfadlimit")
    def test_paths_beyond_windows_limit_are_reported_clearly(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input.mp4"
            source.write_bytes(b"source")
            output = root / (("x" * 240) + ".mp4")
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            with self.assertRaisesRegex(ConfigurationError, "zu lang"):
                pipeline.run_path(source, output)

    def test_folder_processing_includes_subfolders_and_uses_srt(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            target = source / "fertige Ergebnisse"
            target.mkdir(parents=True)
            (target / "schon-übersetzt.mp4").touch()
            (source / "kapitel-1").mkdir(parents=True)
            (source / "kapitel-2" / "teil-a").mkdir(parents=True)
            plan = (
                (source / "kapitel-1" / "folge-01.mp4", "Erste Folge"),
                (source / "kapitel-2" / "teil-a" / "folge-02.mp4", "Zweite Folge"),
            )
            for video, text in plan:
                video.write_bytes(b"source")
                video.with_suffix(".de.srt").write_text(
                    f"1\n00:00:00,500 --> 00:00:02,000\n{text}\n",
                    encoding="utf-8",
                )
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=ForbiddenTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            result = pipeline.run_path(source, target)
            self.assertEqual(result.failed, ())
            self.assertEqual(
                {item.output_path.relative_to(target).as_posix() for item in result.completed},
                {
                    "kapitel-1/folge-01.translated-en.mp4",
                    "kapitel-2/teil-a/folge-02.translated-en.mp4",
                },
            )

    def test_folder_files_with_same_stem_get_distinct_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            target = root / "target"
            source.mkdir()
            (source / "demo.mp4").write_bytes(b"one")
            (source / "demo.mkv").write_bytes(b"two")
            pipeline = VideoDubbingPipeline(
                AppConfig(),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
            )
            result = pipeline.run_path(source, target)
            self.assertEqual(len(result.completed), 2)
            self.assertEqual(
                {item.output_path.name for item in result.completed},
                {"demo-mkv.translated-en.mp4", "demo-mp4.translated-en.mp4"},
            )

    def test_study_summary_generates_pdf_and_graphics_artifacts(self) -> None:
        from linguoai.study_summary import StudyFact, StudySection, StudySummary

        class FakeSummarizer:
            def __init__(self) -> None:
                self.preflighted = False
                self.closed = False
                self.seen_texts: list[str] = []

            def preflight(self) -> None:
                self.preflighted = True

            def close(self) -> None:
                self.closed = True

            def summarize(self, segments, **kwargs):
                self.seen_texts = [seg.text for seg in segments]
                return StudySummary(
                    title="Fakten-Lernhilfe",
                    tldr="Kurze Übersicht wichtiger Fakten.",
                    language="de",
                    duration_label="00:02",
                    key_facts=(StudyFact("Kernfakt eins", "Details.", "00:00"),),
                    sections=(StudySection("Grundlagen", ("Regel 1 beachten",)),),
                    key_terms=(),
                    review_questions=(),
                )

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input.mp4"
            source.write_bytes(b"video")
            output = root / "out" / "lesson.mp4"
            summarizer = FakeSummarizer()
            stages: list[str] = []
            pipeline = VideoDubbingPipeline(
                AppConfig(
                    target_language="de",
                    adaptive_timing=False,
                    study_summary=True,
                    study_summary_mode="graphics",
                ),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
                summarizer=summarizer,
                event_sink=lambda update: stages.append(update.stage.value),
            )
            result = pipeline.run_path(source, output)
            self.assertEqual(len(result.completed), 1)
            item = result.completed[0]
            self.assertIsNotNone(item.summary_pdf)
            self.assertIsNotNone(item.summary_html)
            assert item.summary_pdf is not None and item.summary_html is not None
            self.assertTrue(item.summary_pdf.read_bytes().startswith(b"%PDF-"))
            self.assertIn("<!doctype html>", item.summary_html.read_text(encoding="utf-8"))
            self.assertTrue(summarizer.preflighted)
            self.assertTrue(summarizer.closed)
            self.assertIn("summarizing", stages)

    def test_study_summary_text_mode_and_fallback_when_summarizer_fails(self) -> None:
        class FailingSummarizer:
            def summarize(self, segments, **kwargs):
                raise RuntimeError("quota unavailable")

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input.mp4"
            source.write_bytes(b"video")
            output = root / "lesson.mp4"
            pipeline = VideoDubbingPipeline(
                AppConfig(
                    target_language="de",
                    adaptive_timing=False,
                    study_summary=True,
                    study_summary_mode="text",
                ),
                media=FakeMedia(),
                transcriber=FakeTranscriber(),
                translator=FakeTranslator(),
                synthesizer=FakeSynthesizer(),
                summarizer=FailingSummarizer(),
            )
            result = pipeline.run_path(source, output)
            self.assertEqual(len(result.completed), 1)
            item = result.completed[0]
            self.assertIsNotNone(item.summary_pdf)
            self.assertIsNone(item.summary_html)
            assert item.summary_pdf is not None
            self.assertTrue(item.summary_pdf.read_bytes().startswith(b"%PDF-"))
            self.assertFalse(output.with_name("lesson.summary.html").exists())
            self.assertTrue(any("Offline" in w or "lokale" in w for w in item.warnings))

            # Ein zweiter Lauf ohne --overwrite erkennt bestehende Summary-Dateien.
            with self.assertRaises(ConfigurationError):
                VideoDubbingPipeline(
                    AppConfig(
                        target_language="de",
                        adaptive_timing=False,
                        study_summary=True,
                        study_summary_mode="text",
                        overwrite=False,
                    ),
                    media=FakeMedia(),
                    transcriber=FakeTranscriber(),
                    translator=FakeTranslator(),
                    synthesizer=FakeSynthesizer(),
                ).run_path(source, output)


if __name__ == "__main__":
    unittest.main()
