import tempfile
import unittest
from pathlib import Path

from linguoai.domain import Segment
from linguoai.errors import ConfigurationError
from linguoai.subtitles import (
    find_sibling_subtitles,
    format_srt_timestamp,
    parse_srt,
    parse_srt_timestamp,
    read_srt,
    render_srt,
    speech_segments,
)


class SubtitleTests(unittest.TestCase):
    def test_import_preserves_multiline_text_and_authored_times(self) -> None:
        cues = [
            Segment(0.25, 2.0, "<i>Erste</i> Zeile\nZweite Zeile"),
            Segment(1.5, 2.75, "Überlappung"),
            Segment(3.0, 4.25, "Ende"),
        ]
        text = "\ufeff" + render_srt(cues).replace("\n", "\r\n")
        self.assertEqual(parse_srt(text, preserve_formatting=True), cues)
        self.assertEqual(
            speech_segments(cues, 4.0),
            [
                Segment(0.25, 2.75, "Erste Zeile\nZweite Zeile\nÜberlappung"),
                Segment(3.0, 4.0, "Ende"),
            ],
        )

    def test_invalid_cues_fail_without_discarding_text(self) -> None:
        for text in (
            "",
            "1\n00:89:00,000 --> 00:00:02,000\nHallo",
            "00:00:01,000 --> 00:00:00,000\nHallo",
            "1\n00:00:01,000 --> 00:00:02,000\n",
        ):
            with self.subTest(text=text), self.assertRaises(ConfigurationError):
                parse_srt(text)

    def test_auto_discovered_subtitles_recover_valid_blocks(self) -> None:
        mixed = "kein Untertitel\n\n1\n0:0:1,5 --> 0:0:2,000\n{\\an8}<i>Größe</i>!"
        with self.assertRaisesRegex(ConfigurationError, "Block 1"):
            parse_srt(mixed)
        self.assertEqual(parse_srt(mixed, strict=False), [Segment(1.5, 2.0, "Größe!")])

    def test_timestamp_rounds_across_second_boundary(self) -> None:
        self.assertEqual(format_srt_timestamp(59.9996), "00:01:00,000")

    def test_render_srt(self) -> None:
        rendered = render_srt([Segment(0.0, 1.25, "Hallo")])
        self.assertIn("00:00:00,000 --> 00:00:01,250", rendered)
        self.assertIn("Hallo", rendered)

    def test_parse_srt_timestamp_accepts_dot_and_short_fraction(self) -> None:
        self.assertEqual(parse_srt_timestamp("00:01:02.5"), 62.5)
        self.assertEqual(parse_srt_timestamp("01:00:00,250"), 3_600.25)

    def test_parse_srt_reads_bom_crlf_and_multiline_text(self) -> None:
        content = (
            "\ufeff1\r\n00:00:01,500 --> 00:00:03,000\r\nErste Zeile\r\nzweite Zeile\r\n\r\n"
            "2\r\n00:00:04.000 --> 00:00:05,250\r\n<i>Kursiv</i>\r\n"
        )
        segments = parse_srt(content)
        self.assertEqual([(item.start, item.end) for item in segments], [(1.5, 3.0), (4.0, 5.25)])
        self.assertEqual(segments[0].text, "Erste Zeile zweite Zeile")
        self.assertEqual(segments[1].text, "Kursiv")

    def test_parse_srt_roundtrips_rendered_cues(self) -> None:
        original = [Segment(0.5, 2.0, "Hallo Welt"), Segment(2.5, 4.25, "Zweiter Cue")]
        self.assertEqual(parse_srt(render_srt(original)), original)

    def test_read_srt_accepts_windows_1252(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "folge.srt"
            path.write_bytes("1\n00:00:01,000 --> 00:00:02,000\nGröße\n".encode("cp1252"))
            self.assertEqual(read_srt(path), [Segment(1.0, 2.0, "Größe")])

    def test_find_sibling_subtitles_prefers_exact_match(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video = root / "folge.mp4"
            video.write_bytes(b"video")
            tagged = root / "folge.de.srt"
            tagged.write_text("1\n00:00:01,000 --> 00:00:02,000\nHallo\n", encoding="utf-8")
            translated = root / "folge.translated-en.original.srt"
            translated.write_text("1\n00:00:01,000 --> 00:00:02,000\nHallo\n", encoding="utf-8")
            self.assertEqual(find_sibling_subtitles(video), tagged)
            exact = root / "folge.srt"
            exact.write_text("1\n00:00:01,000 --> 00:00:02,000\nHallo\n", encoding="utf-8")
            self.assertEqual(find_sibling_subtitles(video), exact)


if __name__ == "__main__":
    unittest.main()
