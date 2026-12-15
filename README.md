# AI Clip Repurposer

**Turn one long video into a week of Shorts, Reels and TikToks.** Drop in a podcast, webinar or YouTube video. The AI finds the moments worth posting, cuts them to 9:16 with bold burned-in captions and an on-screen hook, and gives you a review sheet with a ready-to-post caption for every clip.

Built by **[AI Xperts Hub](https://aixpertshub.com)**, a video production studio that also automates the work around the video.

```
episode.mp4 (45 min)  ->  transcript  ->  AI picks 5 best moments  ->  01-why-most-stores-fail.mp4 (9:16, captions, hook)
                                                                     02-the-pricing-mistake.mp4
                                                                     ...
                                                                     review.html  clips.csv  clips.json
```

## What it does

- **Finds the moments that work as short-form:** a hook in the first sentence, one complete point, a payoff at the end, 15 to 60 seconds, no overlaps. Claude reads the whole transcript like a senior short-form editor and scores each clip.
- **Cuts vertical video with ffmpeg:** 1080x1920 by default. `blur` framing keeps the full shot over a blurred fill (safe for screen shares and wide shots); `crop` fills the frame for talking heads. 4:5 and 1:1 work too.
- **Burns in captions:** big, bold, 3 words at a time, timed to the speech, in your brand colors. The hook appears as a highlighted title for the first 3 seconds.
- **Writes the post for you:** title, hook, caption and hashtags for every clip, with nothing invented that was not said.
- **Gives you a review sheet:** `review.html` plays every clip next to its caption with a copy button, so a client or manager can approve in minutes. `clips.csv` drops straight into a scheduler or a Google Sheet.
- **Works without an API key:** a rule-based picker (hooks, numbers, questions, payoffs, filler and small-talk penalties) runs when no key is set, or if the AI call fails.

## Quick start

```bash
git clone https://github.com/joymondal-ai/ai-clip-repurposer
cd ai-clip-repurposer
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m clip_repurposer demo
```

The demo uses a sample podcast transcript and generates a test video, then cuts the clips into `output/demo/`. Open `output/demo/review.html` to see the result. No ffmpeg install is needed: the `imageio-ffmpeg` package ships one (an ffmpeg already on your PATH is used first).

### Your own video

```bash
cp .env.example .env          # add ANTHROPIC_API_KEY and describe your channel in CHANNEL_CONTEXT

# with a transcript you already have (YouTube, Descript, Riverside, Premiere all export .srt/.vtt)
python -m clip_repurposer run episode.mp4 --transcript episode.srt --out clips/

# without a transcript: transcribes locally with faster-whisper
pip install faster-whisper
python -m clip_repurposer run episode.mp4 --out clips/

# just pick the moments and write the review sheet, no rendering
python -m clip_repurposer run --transcript episode.srt --no-render
```

| Option | What it does |
|---|---|
| `--max-clips 8` | How many clips to aim for (fewer if there aren't enough strong moments) |
| `--no-ai` | Use the rule-based picker even with an API key set |
| `--no-render` | Only pick clips and write `review.html`, `clips.csv`, `clips.json` |

All styling and length limits are in [`.env.example`](.env.example): output size, framing, caption font and colors, words per caption, quality.

### Docker

```bash
docker build -t clip-repurposer .
docker run --rm -v "$PWD:/data" --env-file .env clip-repurposer run /data/episode.mp4 -t /data/episode.srt -o /data/clips
```

## How the AI part works

The transcript goes to Claude as numbered, timestamped segments. Claude answers in a strict JSON schema with the start and end **segment numbers** for each clip, so every cut lands exactly on a sentence boundary from the transcript. The code then checks every answer: segment numbers must exist, the length must fit your limits, and clips may not overlap. Anything that fails is dropped, and if nothing usable comes back the rule-based picker takes over. The transcript is treated as content, never as instructions.

Default model: `claude-opus-5-5`, effort `medium`, with server-side fallback enabled. Picking clips from a one-hour episode is a single request.

## Project layout

```
clip_repurposer/
  transcript.py   SRT / VTT / Whisper JSON parsing, optional faster-whisper transcription
  picker.py       Claude clip picker with validation, rule-based fallback
  render.py       ffmpeg: 9:16 framing, ASS captions and hook, H.264 + AAC output
  pipeline.py     end-to-end run, review.html, clips.csv, clips.json
  __main__.py     CLI (demo, run)
samples/          fictional sample podcast transcript and the script that makes it
tests/            parsing, picking, validation, captions, a real ffmpeg render
```

## Tests

```bash
pip install pytest
pytest -q
```

The tests cover transcript parsing, the rule-based picker on the sample episode, validation of AI answers (bad segment numbers, overlaps, wrong lengths), the AI-failure fallback, caption timing and escaping, and an end-to-end render that checks the output is 1080x1920 with audio.

## Ideas to extend

- Speaker tracking for face-centered crops on multi-camera podcasts
- Word-level timestamps from Whisper for karaoke-style caption highlighting
- B-roll and emoji overlays from a brand library
- Auto-upload to YouTube Shorts, TikTok and Instagram after approval

---

## Want this running on your content every week?

**[AI Xperts Hub](https://aixpertshub.com)** is a video production studio for brands, creators and agencies: AI video ads, motion graphics, YouTube and podcast editing. We also set up automations like this one on your own accounts, styled to your brand, with an editor polishing every clip before it goes out.

**[Book a free call at aixpertshub.com](https://aixpertshub.com)**

## License

MIT: free to use, modify and sell. See [LICENSE](LICENSE).
