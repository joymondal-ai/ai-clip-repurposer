"""Long video in, reviewed vertical clips out."""

import csv
import html
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from .config import settings
from .picker import Clip, pick_clips
from .render import probe, render_clip
from .transcript import Segment, load_transcript, text_between, to_srt, transcribe

log = logging.getLogger(__name__)


@dataclass
class Result:
    clips: list[Clip]
    files: list[Path]
    out_dir: Path
    report: Path


def run(video: str | Path | None, transcript: str | Path | None, out_dir: str | Path,
        max_clips: int | None = None, render: bool = True, use_ai: bool | None = None) -> Result:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if transcript:
        segments = load_transcript(transcript)
    elif video:
        log.info("No transcript given, transcribing with faster-whisper…")
        segments = transcribe(video, settings.whisper_model)
        (out_dir / "transcript.srt").write_text(to_srt(segments), encoding="utf-8")
    else:
        raise ValueError("Give a video, a transcript, or both")
    if not segments:
        raise ValueError("The transcript is empty")

    info = None
    if video and render:
        info = probe(video)
        segments = [s for s in segments if s.start < info.duration]

    clips = pick_clips(segments, max_clips=max_clips, use_ai=use_ai)
    log.info("Picked %d clips (%s)", len(clips), clips[0].source if clips else "none")

    files: list[Path] = []
    if video and render:
        for i, clip in enumerate(clips, 1):
            clip.end = min(clip.end, info.duration)
            log.info("Rendering clip %d/%d: %s", i, len(clips), clip.title)
            files.append(render_clip(Path(video), clip, segments, out_dir, i, info))

    write_outputs(clips, files, segments, out_dir)
    return Result(clips, files, out_dir, out_dir / "review.html")


def write_outputs(clips: list[Clip], files: list[Path], segments: list[Segment], out_dir: Path) -> None:
    rows = []
    for i, clip in enumerate(clips):
        d = clip.to_dict()
        d["file"] = files[i].name if i < len(files) else ""
        d["transcript"] = text_between(segments, clip.start, clip.end)
        rows.append(d)
    (out_dir / "clips.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    with (out_dir / "clips.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        cols = ["file", "title", "hook", "caption", "hashtags", "start_ts", "end_ts", "duration", "score", "source"]
        writer = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow({**r, "hashtags": " ".join(r["hashtags"])})

    (out_dir / "review.html").write_text(review_html(rows), encoding="utf-8")


def review_html(rows: list[dict]) -> str:
    e = html.escape
    cards = []
    for r in rows:
        media = (f'<video src="{e(r["file"])}" controls preload="metadata"></video>' if r["file"]
                 else '<div class="ph">Not rendered</div>')
        post = f'{r["caption"]}\n\n{" ".join(r["hashtags"])}'
        cards.append(f"""<article>
  {media}
  <div class="bd">
    <p class="meta">{e(r["start_ts"])} → {e(r["end_ts"])} · {r["duration"]:.0f}s · score {r["score"]}/10 · {e(r["source"])}</p>
    <h2>{e(r["title"])}</h2>
    <p><b>Hook:</b> {e(r["hook"])}</p>
    <p class="why">{e(r["reason"])}</p>
    <label>Post caption</label>
    <textarea readonly>{e(post)}</textarea>
    <button type="button" onclick="navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent='Copied'">Copy caption</button>
    <details><summary>Transcript</summary><p>{e(r["transcript"])}</p></details>
  </div>
</article>""")
    body = "\n".join(cards) or "<p>No clips found. Try a longer video or lower MIN_CLIP_SECONDS.</p>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Clip review</title>
<style>
body{{margin:0;font:15px/1.5 system-ui,sans-serif;background:#0b0f17;color:#e8ecf3}}
header{{padding:28px 32px 8px}}h1{{margin:0 0 4px;font-size:1.5rem}}header p{{margin:0;color:#9aa4b5}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:20px;padding:24px 32px 48px}}
article{{background:#131a26;border:1px solid #243047;border-radius:16px;overflow:hidden;display:flex;flex-direction:column}}
video,.ph{{width:100%;aspect-ratio:9/16;background:#000;display:block}}.ph{{display:grid;place-items:center;color:#6b778c}}
.bd{{padding:16px 18px 20px}}h2{{font-size:1.05rem;margin:4px 0 8px}}.meta{{color:#9aa4b5;font-size:.8rem;margin:0}}
.why{{color:#b9c2d0;font-size:.9rem}}label{{display:block;font-size:.8rem;color:#9aa4b5;margin-top:10px}}
textarea{{width:100%;box-sizing:border-box;min-height:90px;background:#0b0f17;color:#e8ecf3;border:1px solid #243047;border-radius:8px;padding:8px;font:inherit}}
button{{margin-top:8px;background:#ffd23f;color:#111;border:0;border-radius:8px;padding:8px 14px;font-weight:600;cursor:pointer}}
details{{margin-top:12px;color:#b9c2d0;font-size:.9rem}}
</style></head><body>
<header><h1>Clip review</h1><p>{len(rows)} clips ready for approval. Watch, copy the caption, and post or send back for changes.</p></header>
<main>
{body}
</main></body></html>
"""
