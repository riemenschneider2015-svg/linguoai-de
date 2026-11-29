"""SRT-Ein- und Ausgabe mit millisekundengenauen Zeitmarken."""

from __future__ import annotations

import html
import os
import re
import uuid
from pathlib import Path

from .domain import Segment
from .errors import ConfigurationError
from .text import clean_text

_TIME = r"([0-9]{1,6}):([0-5]?[0-9]):([0-5]?[0-9])[,.]([0-9]{1,3})"
_INTERVAL = re.compile(rf"{_TIME}[ \t]*-->[ \t]*{_TIME}(?:[ \t]+[XY][12]:[0-9]+)*")
_STYLE_TAG = re.compile(r"</?[A-Za-z][^<>\n]*>|\{\\[^}]*\}")
_LANGUAGE_SUFFIX = re.compile(r"\.[a-z]{2,3}(?:[-_][a-z0-9]{2,8})?")


def find_sibling_subtitles(video: Path) -> Path | None:
    """Bevorzugt den Videonamen ohne Sprachkürzel, danach sprachmarkierte SRTs."""
    candidate = video.with_suffix(".srt")
    if candidate.is_file() or candidate.is_symlink():
        return candidate
    base = video.stem.casefold()
    tagged: list[Path] = []
    for entry in sorted(video.parent.iterdir(), key=lambda p: (p.name.casefold(), p.name)):
        stem = entry.stem.casefold()
        if entry.suffix.casefold() != ".srt" or not stem.startswith(base) or not entry.is_file():
            continue
        if stem == base:
            return entry
        if _LANGUAGE_SUFFIX.fullmatch(stem[len(base) :]):
            tagged.append(entry)
    return tagged[0] if tagged else None


find_sidecar = find_sibling_subtitles


def _seconds(hours: str, minutes: str, seconds: str, fraction: str) -> float:
    whole = int(hours) * 3600 + int(minutes) * 60 + int(seconds)
    return whole + int(fraction.ljust(3, "0")) / 1000


def parse_srt_timestamp(value: str) -> float:
    stamp = re.fullmatch(_TIME, value.strip())
    if stamp is None:
        raise ValueError(f"Ungültige SRT-Zeitangabe: {value!r}")
    return _seconds(*stamp.groups())


def _parse_cue(block: str, index: int, preserve_formatting: bool) -> Segment:
    lines = block.split("\n")
    if lines[0].strip().isdigit():
        lines = lines[1:]
    interval = _INTERVAL.fullmatch(lines[0].strip()) if lines else None
    if interval is None:
        raise ConfigurationError(f"SRT-Block {index} enthält keine gültige Zeitangabe.")
    start = _seconds(*interval.groups()[:4])
    end = _seconds(*interval.groups()[4:])
    cue = "\n".join(lines[1:]).strip()
    if not preserve_formatting:
        cue = clean_text(html.unescape(_STYLE_TAG.sub("", cue)))
    if end <= start or not cue:
        raise ConfigurationError(f"SRT-Block {index} benötigt ein Zeitfenster und Text.")
    if any(_INTERVAL.fullmatch(line.strip()) for line in lines[1:]):
        raise ConfigurationError(f"In SRT-Block {index} fehlt eine Leerzeile zwischen Cues.")
    return Segment(start, end, cue)


def parse_srt(
    text: str, *, strict: bool = True, preserve_formatting: bool = False
) -> list[Segment]:
    """Liest nummerierte und unnummerierte SRT-Blöcke einschließlich mehrzeiligem Text."""
    content = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    segments = []
    for index, block in enumerate(re.split(r"\n(?:[ \t]*\n)+", content), start=1):
        try:
            segments.append(_parse_cue(block, index, preserve_formatting))
        except ConfigurationError:
            if strict:
                raise
    if not segments:
        raise ConfigurationError("Die SRT-Datei enthält keine nutzbaren Untertitel.")
    return segments


def read_srt(
    path: Path, *, strict: bool = True, preserve_formatting: bool = False
) -> list[Segment]:
    raw = path.read_bytes()
    has_utf16_bom = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    encodings = ("utf-16",) if has_utf16_bom else ("utf-8-sig", "cp1252")
    for encoding in encodings:
        try:
            content = raw.decode(encoding)
        except UnicodeError:
            continue
        return parse_srt(content, strict=strict, preserve_formatting=preserve_formatting)
    raise ConfigurationError(f"Speichere {path.name} als UTF-8, UTF-16 mit BOM oder Windows-1252.")


def speech_segments(cues: list[Segment], media_duration: float) -> list[Segment]:
    """Ordnet Cues auf einer Sprachspur an. Gleichzeitiger Text wird gemeinsam gesprochen."""
    timeline: list[Segment] = []
    texts: list[str] = []
    group_start = group_end = 0.0
    for cue in sorted(cues, key=lambda item: item.start):
        end = min(cue.end, media_duration)
        if cue.start >= end:
            continue
        spoken_text = html.unescape(_STYLE_TAG.sub("", cue.text)).strip()
        if not spoken_text:
            raise ConfigurationError("Ein SRT-Untertitel enthält keinen sprechbaren Text.")
        if texts and cue.start >= group_end:
            timeline.append(Segment(group_start, group_end, "\n".join(texts)))
            texts = []
        if not texts:
            group_start = cue.start
        group_end = max(group_end, end)
        texts.append(spoken_text)
    if texts:
        timeline.append(Segment(group_start, group_end, "\n".join(texts)))
    if not timeline:
        raise ConfigurationError("Die SRT enthält keine Untertitel innerhalb des Videos.")
    return timeline


def format_srt_timestamp(seconds: float) -> str:
    total_milliseconds = max(0, round(seconds * 1_000))
    hours, remainder = divmod(total_milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1_000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{milliseconds:03d}"


def render_srt(segments: list[Segment] | tuple[Segment, ...]) -> str:
    blocks: list[str] = []
    for index, segment in enumerate(segments, start=1):
        text = segment.text.strip().replace("\r\n", "\n").replace("\r", "\n")
        blocks.append(
            f"{index}\n"
            f"{format_srt_timestamp(segment.start)} --> {format_srt_timestamp(segment.end)}\n"
            f"{text}\n"
        )
    return "\n".join(blocks)


def write_srt_atomic(path: Path, segments: list[Segment] | tuple[Segment, ...]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.partial")
    try:
        temporary.write_text(render_srt(segments), encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
