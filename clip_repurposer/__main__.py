"""Command line: python -m clip_repurposer demo | run VIDEO [--transcript FILE] [--out DIR]"""

import argparse
import logging
import subprocess
import sys
from pathlib import Path

from .config import ROOT, settings
from .pipeline import run
from .render import ffmpeg_path
from .transcript import load_transcript

SAMPLE_SRT = ROOT / "samples" / "podcast-episode.srt"


def make_demo_video(path: Path, seconds: float) -> Path:
    """A 16:9 test video with a tone, so the demo runs without any real footage."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=960x540:rate=15:duration={seconds:.2f}",
        "-f", "lavfi", "-i", f"sine=frequency=220:sample_rate=44100:duration={seconds:.2f}",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "35", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path),
    ]
    subprocess.run(cmd, check=True)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="clip_repurposer", description="Turn long videos into short vertical clips.")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="Run on the bundled sample transcript and a generated test video")
    d.add_argument("--out", default="output/demo")
    d.add_argument("--no-render", action="store_true", help="Only pick clips, do not cut video")

    r = sub.add_parser("run", help="Pick and cut clips from your own video")
    r.add_argument("video", nargs="?", help="Long video (mp4, mov, mkv…)")
    r.add_argument("--transcript", "-t", help=".srt, .vtt or Whisper .json (otherwise faster-whisper is used)")
    r.add_argument("--out", "-o", default="output/clips")
    r.add_argument("--max-clips", "-n", type=int)
    r.add_argument("--no-render", action="store_true", help="Only pick clips and write the review sheet")
    r.add_argument("--no-ai", action="store_true", help="Use the rule-based picker even if an API key is set")

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.cmd == "demo":
        out = Path(args.out)
        video = None
        if not args.no_render:
            length = load_transcript(SAMPLE_SRT)[-1].end + 1
            print(f"Making a {length:.0f}s test video...")
            video = make_demo_video(out / "source-test-video.mp4", length)
        result = run(video, SAMPLE_SRT, out, render=not args.no_render)
    else:
        if not args.video and not args.transcript:
            parser.error("give a video, a --transcript, or both")
        if args.video and not Path(args.video).exists():
            parser.error(f"video not found: {args.video}")
        result = run(args.video, args.transcript, args.out, max_clips=args.max_clips,
                     render=bool(args.video) and not args.no_render, use_ai=False if args.no_ai else None)

    mode = "Claude" if result.clips and result.clips[0].source == "ai" else "rules (no API key)"
    print(f"\n{len(result.clips)} clips picked with {mode}:")
    for i, c in enumerate(result.clips, 1):
        print(f"  {i}. [{c.start:7.1f}s -> {c.end:7.1f}s] {c.duration:4.0f}s  score {c.score:2d}  {c.title}")
    print(f"\nReview sheet: {result.report.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
