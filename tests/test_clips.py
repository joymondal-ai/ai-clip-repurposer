import json
from pathlib import Path

import pytest

from clip_repurposer import picker
from clip_repurposer.picker import Clip, _validate, pick_clips, pick_with_rules
from clip_repurposer.render import build_ass, probe, render_clip, video_filter, word_timings
from clip_repurposer.transcript import (
    Segment, format_timestamp, load_transcript, parse_srt_or_vtt, parse_timestamp, parse_whisper_json, to_srt,
)

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "podcast-episode.srt"


def test_timestamps_round_trip():
    assert parse_timestamp("01:02:03,450") == pytest.approx(3723.45)
    assert parse_timestamp("02:03.5") == pytest.approx(123.5)
    assert format_timestamp(3723.45) == "01:02:03,450"


def test_parse_srt_and_vtt():
    srt = "1\n00:00:01,000 --> 00:00:03,000\n<i>Hello</i> there\n\n2\n00:00:03,500 --> 00:00:05,000\nSecond line\n"
    vtt = "WEBVTT\n\n00:01.000 --> 00:03.000\nHello there\n\n00:03.500 --> 00:05.000\nSecond line\n"
    for content in (srt, vtt):
        segs = parse_srt_or_vtt(content)
        assert [s.text for s in segs] == ["Hello there", "Second line"]
        assert segs[1].start == pytest.approx(3.5)


def test_parse_whisper_json_and_to_srt():
    segs = parse_whisper_json(json.dumps({"segments": [{"start": 0, "end": 2, "text": " Hi "}, {"start": 2, "end": 2, "text": "x"}]}))
    assert len(segs) == 1 and segs[0].text == "Hi"
    assert "00:00:00,000 --> 00:00:02,000" in to_srt(segs)


def test_rule_picker_on_sample_finds_hooks_not_small_talk():
    segs = load_transcript(SAMPLE)
    clips = pick_with_rules(segs, 5, 15, 60)
    assert 2 <= len(clips) <= 5
    titles = " ".join(c.title.lower() for c in clips)
    assert "welcome back" not in titles
    assert any("mistake" in c.title.lower() or "why" in c.title.lower() for c in clips)
    for a, b in zip(clips, clips[1:]):
        assert a.end <= b.start  # no overlap, in time order
    for c in clips:
        assert 15 <= c.duration <= 60
        assert c.source == "rules"


def test_ai_output_is_validated(monkeypatch):
    segs = load_transcript(SAMPLE)
    raw = [
        {"start_segment": 7, "end_segment": 11, "title": "Hooks beat products", "hook": "Your ad's first 3 seconds",
         "caption": "One line changed everything.", "hashtags": ["ecommerce", "#ads"], "reason": "Strong claim", "score": 9},
        {"start_segment": 8, "end_segment": 9, "title": "overlaps", "hook": "x", "caption": "x",
         "hashtags": [], "reason": "", "score": 5},  # overlaps the first one
        {"start_segment": 40, "end_segment": 50, "title": "bad index", "hook": "x", "caption": "x",
         "hashtags": [], "reason": "", "score": 10},
        {"start_segment": 3, "end_segment": 3, "title": "too short", "hook": "x", "caption": "x",
         "hashtags": [], "reason": "", "score": 10},
    ]
    clips = _validate(raw, segs, 5, 15, 60)
    assert len(clips) == 1
    assert clips[0].hashtags == ["#ecommerce", "#ads"]
    assert clips[0].source == "ai"


def test_ai_failure_falls_back_to_rules(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no network")

    monkeypatch.setattr(picker, "pick_with_ai", boom)
    clips = pick_clips(load_transcript(SAMPLE), use_ai=True)
    assert clips and all(c.source == "rules" for c in clips)


def test_word_timings_and_ass():
    segs = [Segment(10, 12, "Hello big world"), Segment(12, 14, "second {bad} part")]
    words = word_timings(segs, 10.5, 14)
    assert words[0][0] == pytest.approx(0) and words[-1][1] == pytest.approx(3.5)
    clip = Clip(10.5, 14, "t", "My hook", "c")
    ass = build_ass(clip, segs, 1080, 1920, words_per_caption=2)
    assert "PlayResY: 1920" in ass
    assert "MY HOOK" in ass
    assert "{bad}" not in ass and "(BAD)" in ass  # override tags can't be injected


def test_filters():
    assert "crop=1080:1920" in video_filter("crop", 1080, 1920, None)
    f = video_filter("blur", 1080, 1920, "a.ass")
    assert "gblur" in f and f.endswith("subtitles=a.ass[v]")


@pytest.mark.slow
def test_render_end_to_end(tmp_path):
    from clip_repurposer.__main__ import make_demo_video

    video = make_demo_video(tmp_path / "src.mp4", 20)
    segs = [Segment(1, 6, "Why do most ads fail?"), Segment(6, 18, "Because the first three seconds are boring.")]
    clip = Clip(1, 18, "Why ads fail", "Why ads fail", "c")
    out = render_clip(video, clip, segs, tmp_path / "out", 1)
    info = probe(out)
    assert (info.width, info.height) == (1080, 1920)
    assert info.has_audio
    assert info.duration == pytest.approx(17, abs=0.6)
