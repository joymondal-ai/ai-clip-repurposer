"""Cut vertical clips with ffmpeg: 9:16 framing, burned-in captions and an on-screen hook."""

import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .config import settings
from .picker import Clip
from .transcript import Segment

log = logging.getLogger(__name__)


def ffmpeg_path() -> str:
    """ffmpeg on PATH, or the static build that ships with the imageio-ffmpeg package."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - depends on the machine
        raise RuntimeError("ffmpeg not found. Install it, or run: pip install imageio-ffmpeg") from exc


@dataclass
class VideoInfo:
    width: int
    height: int
    duration: float
    has_audio: bool


def probe(video: str | Path) -> VideoInfo:
    proc = subprocess.run([ffmpeg_path(), "-hide_banner", "-i", str(video)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    info = proc.stderr
    size = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", info)
    dur = re.search(r"Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)", info)
    if not size or not dur:
        raise RuntimeError(f"Could not read video info from {video}")
    h, m, s = dur.groups()
    return VideoInfo(int(size.group(1)), int(size.group(2)),
                     int(h) * 3600 + int(m) * 60 + float(s), "Audio:" in info)


# ---------------------------------------------------------------- captions (ASS)

def _ass_color(rrggbb: str) -> str:
    rrggbb = rrggbb.strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", rrggbb):
        rrggbb = "FFFFFF"
    return f"&H00{rrggbb[4:6]}{rrggbb[2:4]}{rrggbb[0:2]}".upper()


def _ass_time(t: float) -> str:
    t = max(t, 0)
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def word_timings(segments: list[Segment], start: float, end: float) -> list[tuple[float, float, str]]:
    """Spread each segment's time over its words (by length), relative to the clip start."""
    words = []
    for seg in segments:
        if seg.end <= start or seg.start >= end:
            continue
        tokens = seg.text.split()
        if not tokens:
            continue
        weights = [len(t) + 2 for t in tokens]
        total = sum(weights)
        t = seg.start
        for tok, w in zip(tokens, weights):
            dt = seg.duration * w / total
            if t + dt > start and t < end:
                words.append((max(t, start) - start, min(t + dt, end) - start, tok))
            t += dt
    return words


def build_ass(clip: Clip, segments: list[Segment], width: int, height: int,
              words_per_caption: int | None = None) -> str:
    n = max(1, words_per_caption or settings.words_per_caption)
    font = settings.caption_font
    size = round(height * 0.047)
    hook_size = round(height * 0.04)
    white = _ass_color(settings.caption_color)
    accent = _ass_color(settings.highlight_color)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{font},{size},{white},{accent},&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{max(3, size // 14)},2,2,60,60,{round(height * 0.24)},1
Style: Hook,{font},{hook_size},&H00000000,&H00000000,{accent},{accent},-1,0,0,0,100,100,0,0,3,{max(10, hook_size // 4)},0,8,80,80,{round(height * 0.11)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    if clip.hook:
        events.append(f"Dialogue: 1,{_ass_time(0)},{_ass_time(min(3.0, clip.duration))},Hook,,0,0,0,,"
                      f"{_ass_escape(clip.hook.upper())}")
    words = word_timings(segments, clip.start, clip.end)
    for k in range(0, len(words), n):
        chunk = words[k : k + n]
        text = " ".join(w[2] for w in chunk).upper()
        events.append(f"Dialogue: 0,{_ass_time(chunk[0][0])},{_ass_time(chunk[-1][1])},Caption,,0,0,0,,"
                      f"{_ass_escape(text)}")
    return header + "\n".join(events) + "\n"


# ---------------------------------------------------------------- ffmpeg

def video_filter(framing: str, width: int, height: int, subtitle_file: str | None) -> str:
    if framing == "crop":
        chain = (f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                 f"crop={width}:{height},setsar=1[v0]")
    else:
        chain = (f"[0:v]split=2[bg][fg];"
                 f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
                 f"gblur=sigma=40,eq=brightness=-0.08[bgb];"
                 f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs];"
                 f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1[v0]")
    if subtitle_file:
        chain += f";[v0]subtitles={subtitle_file}[v]"
    else:
        chain += ";[v0]null[v]"
    return chain


def safe_name(text: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50]
    return slug or fallback


def render_clip(video: Path, clip: Clip, segments: list[Segment], out_dir: Path, index: int,
                info: VideoInfo | None = None) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    info = info or probe(video)
    width, height = settings.width, settings.height
    stem = f"{index:02d}-{safe_name(clip.title, f'clip-{index:02d}')}"
    ass_name = None
    if settings.burn_captions:
        ass_name = f"{stem}.ass"
        (out_dir / ass_name).write_text(build_ass(clip, segments, width, height), encoding="utf-8")
    out_file = out_dir / f"{stem}.mp4"
    cmd = [
        ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{clip.start:.3f}", "-i", str(Path(video).resolve()), "-t", f"{clip.duration:.3f}",
        "-filter_complex", video_filter(settings.framing, width, height, ass_name),
        "-map", "[v]",
    ]
    if info.has_audio:
        cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-c:v", "libx264", "-preset", settings.preset, "-crf", str(settings.crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_file.name]
    # run inside out_dir so the subtitles filter gets a plain relative file name (no Windows path escaping)
    proc = subprocess.run(cmd, cwd=out_dir, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for clip {index}: {proc.stderr.strip()[-800:]}")
    return out_file
