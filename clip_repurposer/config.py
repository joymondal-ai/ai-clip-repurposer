"""Settings from environment variables (or a .env file next to the project)."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    # What the channel or brand is about. Helps the AI judge which moments land with the audience.
    channel_context: str = os.getenv(
        "CHANNEL_CONTEXT",
        "A podcast for founders of small online businesses: marketing, pricing and growth.",
    )
    max_clips: int = int(os.getenv("MAX_CLIPS", "5"))
    min_seconds: float = float(os.getenv("MIN_CLIP_SECONDS", "15"))
    max_seconds: float = float(os.getenv("MAX_CLIP_SECONDS", "60"))

    # Output video
    width: int = int(os.getenv("OUTPUT_WIDTH", "1080"))
    height: int = int(os.getenv("OUTPUT_HEIGHT", "1920"))
    framing: str = os.getenv("FRAMING", "blur")  # "blur" = full frame on blurred fill, "crop" = center crop
    burn_captions: bool = os.getenv("BURN_CAPTIONS", "true").lower() == "true"
    caption_font: str = os.getenv("CAPTION_FONT", "Arial")
    caption_color: str = os.getenv("CAPTION_COLOR", "FFFFFF")
    highlight_color: str = os.getenv("HIGHLIGHT_COLOR", "FFD23F")
    words_per_caption: int = int(os.getenv("WORDS_PER_CAPTION", "3"))
    crf: int = int(os.getenv("VIDEO_CRF", "21"))
    preset: str = os.getenv("VIDEO_PRESET", "veryfast")

    # Optional local transcription with faster-whisper (pip install faster-whisper)
    whisper_model: str = os.getenv("WHISPER_MODEL", "small")

    claude_model: str = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
    claude_effort: str = os.getenv("CLAUDE_EFFORT", "medium")

    @property
    def ai_enabled(self) -> bool:
        return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


settings = Settings()
