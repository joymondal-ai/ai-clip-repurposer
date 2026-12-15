"""Load a transcript (SRT, VTT or Whisper JSON) or create one with faster-whisper."""

import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Segment:
    start: float
    end: float
    text: str

    @property
    def duration(self) -> float:
        return self.end - self.start


_TS = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")


def parse_timestamp(value: str) -> float:
    m = _TS.search(value.strip())
    if not m:
        raise ValueError(f"Not a timestamp: {value!r}")
    hours, minutes, seconds, frac = m.groups()
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(frac.ljust(3, "0")) / 1000


def format_timestamp(seconds: float, sep: str = ",") -> str:
    ms = int(round(max(seconds, 0) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)  # VTT/SRT styling tags
    text = re.sub(r"\{[^}]*\}", "", text)  # ASS override tags
    return re.sub(r"\s+", " ", text).strip()


def parse_srt_or_vtt(content: str) -> list[Segment]:
    content = content.replace("\r\n", "\n").replace("﻿", "")
    segments: list[Segment] = []
    for block in re.split(r"\n\s*\n", content):
        lines = [ln for ln in block.strip().split("\n") if ln.strip()]
        for i, line in enumerate(lines):
            if "-->" in line:
                left, right = line.split("-->", 1)
                try:
                    start, end = parse_timestamp(left), parse_timestamp(right)
                except ValueError:
                    break
                text = _clean(" ".join(lines[i + 1 :]))
                if text and end > start:
                    segments.append(Segment(start, end, text))
                break
    segments.sort(key=lambda s: s.start)
    return segments


def parse_whisper_json(content: str) -> list[Segment]:
    data = json.loads(content)
    items = data.get("segments", data) if isinstance(data, dict) else data
    segments = [
        Segment(float(s["start"]), float(s["end"]), _clean(str(s["text"])))
        for s in items
        if str(s.get("text", "")).strip() and float(s["end"]) > float(s["start"])
    ]
    segments.sort(key=lambda s: s.start)
    return segments


def load_transcript(path: str | Path) -> list[Segment]:
    path = Path(path)
    content = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return parse_whisper_json(content)
    return parse_srt_or_vtt(content)


def transcribe(video: str | Path, model_size: str = "small") -> list[Segment]:
    """Transcribe locally with faster-whisper, if it is installed."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "No transcript given and faster-whisper is not installed. Either pass --transcript "
            "with an .srt/.vtt/.json file, or run: pip install faster-whisper"
        ) from exc
    model = WhisperModel(model_size, device="auto", compute_type="int8")
    result, _info = model.transcribe(str(video), vad_filter=True)
    return [Segment(s.start, s.end, _clean(s.text)) for s in result if s.text.strip()]


def to_srt(segments: list[Segment], offset: float = 0.0) -> str:
    out = []
    for i, seg in enumerate(segments, 1):
        out.append(
            f"{i}\n{format_timestamp(seg.start - offset)} --> {format_timestamp(seg.end - offset)}\n{seg.text}\n"
        )
    return "\n".join(out)


def text_between(segments: list[Segment], start: float, end: float) -> str:
    return " ".join(s.text for s in segments if s.end > start + 0.05 and s.start < end - 0.05)
