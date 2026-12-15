"""Writes samples/podcast-episode.srt: a fictional 4-minute podcast segment used by the demo.

Run: python samples/make_sample.py
"""

from pathlib import Path

LINES = [
    "Welcome back to Small Store, Big Results. Today I'm talking with Maya, who runs a candle shop online.",
    "Maya, thanks for coming on.",
    "Thanks for having me, I'm a big fan of the show.",
    "So let's start at the beginning. How did the shop get going?",
    "Um, honestly it was kind of a hobby at first. I made candles for friends, you know.",
    "Then a friend said I should sell them, so I opened a store on a weekend.",
    "And the first few months, I mean, it was slow. Like, really slow.",
    "Why do most small online stores never get past their first hundred orders?",
    "Because they spend all their time on the product and almost none on the first three seconds of their ads.",
    "Nobody scrolls past a great hook. But everybody scrolls past a great product with a boring opening.",
    "When I changed only the first line of my videos, my cost per sale dropped by almost half in two weeks.",
    "That's why I now write ten hooks before I film anything.",
    "Ten hooks for one video? Walk me through that.",
    "Sure. I write one that asks a question, one with a number, one that names a mistake, and so on.",
    "Then I test three of them as separate ads with the same video behind it.",
    "The winner usually beats the loser by two or three times. Same candle, same price, same video.",
    "Okay, let's talk pricing, because a lot of listeners struggle with that.",
    "Here's the biggest pricing mistake I see: people price to be the cheapest, and then they can't afford to advertise.",
    "I raised my prices by thirty percent last spring, and I was terrified.",
    "Turns out, my conversion rate barely moved, and my profit per order doubled.",
    "So the lesson is, if you can't afford ads, your price is probably the problem, not your ads.",
    "What about content? Are you posting every day?",
    "I post five short videos a week, and honestly most of them come from one long video.",
    "Every Monday I record a twenty minute video about how a candle is made.",
    "Then an editor cuts it into five clips with captions, and I schedule them for the week.",
    "It takes me one hour a week instead of one hour a day.",
    "That's a great system. What would you tell someone starting today?",
    "Stop waiting for the perfect product. Your first customers will tell you what to fix.",
    "I learned more from my first fifty reviews than from six months of planning.",
    "And answer every message within an hour if you can. Speed is the cheapest marketing there is.",
    "Maya, where can people find you?",
    "Search for Lumen Candle Co, we're on Instagram and TikTok.",
    "Thanks so much, this was great.",
    "Thank you, this was fun.",
]


def main() -> None:
    out, t = [], 1.0
    for i, line in enumerate(LINES, 1):
        dur = max(2.2, len(line.split()) * 0.36)
        start, end = t, t + dur
        fmt = lambda s: f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d},{int(round(s % 1 * 1000)) % 1000:03d}"
        out.append(f"{i}\n{fmt(start)} --> {fmt(end)}\n{line}\n")
        t = end + 0.35
    path = Path(__file__).with_name("podcast-episode.srt")
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {path} ({t:.0f} seconds)")


if __name__ == "__main__":
    main()
