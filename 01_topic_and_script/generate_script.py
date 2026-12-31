import os
import json
import time
import random
from pathlib import Path
from typing import List
import feedparser
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

WORK_DIR = Path("workspace")
WORK_DIR.mkdir(exist_ok=True)
HISTORY_FILE = Path("used_topics.txt")
HISTORY_FILE.touch(exist_ok=True)

STICKMAN_TREND_FEEDS = [
    "https://" + "google.com" + "/rss/search?q=viral+stickman+animation+shorts+motivation+OR+psychology&hl=en-IN&gl=IN&ceid=IN:en",
    "https://" + "google.com" + "/trending/rss?geo=IN",
]

BACKUP_VIRAL_ANGLES = [
    "Why disciplined people stay silent while others brag",
    "The hidden cost of trying to impress everyone",
    "How 1 percent daily consistency changes everything in 1 year",
    "Why the smartest person in the room rarely argues",
    "The harsh truth about comfort zones and wasted potential",
    "How your brain tricks you into delaying your biggest goals",
    "Why losing fake friends is actually your biggest upgrade",
    "The 5-minute rule that beats overthinking forever",
]


class Scene(BaseModel):
    narration: str = Field(description="1 calm, emotionally engaging spoken sentence in Hinglish (Hindi in Devanagari, English words/numbers spelled out cleanly without symbols), 10-14 words")
    bg_prompt: str = Field(description="Rich cinematic 2D anime/digital painting background prompt WITHOUT any people or stickmen (e.g., 'Warm golden hour cozy bedroom study desk with glowing lamp and window rain, Makoto Shinkai inspired 2D digital art, no people, vertical 9:16')")
    mood_palette: str = Field(description="Must be one of: 'warm_sunset', 'rainy_blue', 'midnight_gold', 'soft_dawn', 'dark_focus'")
    hero_pose: str = Field(description="Must be one of: 'standing_calm', 'holding_paper', 'arms_crossed', 'sitting_desk', 'walking_away', 'head_down_sad', 'hands_raised_win'")
    hero_emotion: str = Field(description="Must be one of: 'calm', 'hopeful', 'sad', 'angry', 'shocked', 'determined'")
    has_second_char: bool = Field(description="True if a second stickman (parent, mentor, rival, friend) stands on the right side of the frame")
    second_pose: str = Field(description="Must be one of: 'arms_crossed', 'pointing_finger', 'standing_calm', 'walking_away', 'clapping'")
    second_emotion: str = Field(description="Must be one of: 'stern', 'angry', 'calm', 'proud', 'sad'")
    camera_move: str = Field(description="Must be one of: 'slow_zoom_in', 'slow_zoom_out', 'pan_left_to_right', 'pan_right_to_left'")


class ShortCandidate(BaseModel):
    title: str
    description: str
    tags: List[str]
    hook_score: int
    emotion_score: int
    clarity_score: int
    scenes: List[Scene]


class CandidateBatch(BaseModel):
    candidates: List[ShortCandidate]


def pick_trending_stickman_topic() -> str:
    used = {line.strip().lower() for line in HISTORY_FILE.read_text(encoding="utf-8").splitlines() if line.strip()}
    for url in STICKMAN_TREND_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:25]:
                title = entry.get("title", "").split(" - ")[0].strip()
                if title and title.isascii() and len(title) > 12 and title.lower() not in used:
                    return title
        except Exception as e:
            print(f"[STAGE 1/6] Feed check note: {e}")

    available = [t for t in BACKUP_VIRAL_ANGLES if t.lower() not in used]
    return random.choice(available) if available else f"The silent rule of self-mastery #{int(time.time()) % 1000}"


def run() -> None:
    topic = pick_trending_stickman_topic()
    print(f"[STAGE 1/6] Selected Trending Stickman Topic: {topic}")

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
Create 3 distinct 38-to-42 second viral 2D Stickman storytelling YouTube Short scripts inspired by trending topic: "{topic}".
Style & Tone:
- Deeply relatable human psychology, discipline, silent hard work, or emotional life realization (like viral stickman motivation/storytelling Shorts).
- Calm, mature, thought-provoking storytelling—no shouting or cringe clickbait.
- Every scene should feel like a visual storyboard panel with clear character emotions and atmospheric 2D painted backgrounds.

Rules for each candidate:
- Return exactly 7 scenes (total spoken length: 38 to 42 seconds).
- narration: Calm, gripping Hinglish (Hindi words in clean Devanagari script, English words and numbers spelled out clearly without currency/math symbols, 10 to 14 words per scene). Scene 1 must hook emotionally in 2 seconds; Scene 7 must end with "...kyunki" (क्योंकि) so it loops smoothly back into Scene 1!
- bg_prompt: Describe ONLY the empty 2D painted environment (e.g., study desk at night, rainy city street, quiet rooftop sunset, empty hallway) with warm cinematic lighting and NO characters inside the prompt.
- Pick matching `mood_palette`, `hero_pose`, `hero_emotion`, `has_second_char`, `second_pose`, `second_emotion`, and `camera_move` for every scene.
- Keep title punchy, emotional, and viral in English/Hinglish under 70 characters (like "He Worked In Silence. Nobody Expected This. #Shorts").
- Score hook_score, emotion_score, and clarity_score honestly from 1 to 10.
"""
    last_err = None
    best = None
    for model_name in ["gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-3.5-flash", "gemini-3.5-flash-lite"]:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=CandidateBatch,
                    temperature=0.85,
                ),
            )
            batch = CandidateBatch.model_validate_json(resp.text)
            best = max(batch.candidates, key=lambda c: c.hook_score + c.emotion_score + c.clarity_score)
            break
        except Exception as e:
            last_err = e
            print(f"[STAGE 1/6] {model_name} temporary error: {e}")
            time.sleep(3)

    if not best:
        raise RuntimeError(f"Stage 1 failed: {last_err}")

    out_data = {
        "topic": topic,
        "title": best.title,
        "description": best.description,
        "tags": best.tags,
        "scenes": [s.model_dump() for s in best.scenes],
    }
    Path("workspace/01_script.json").write_text(json.dumps(out_data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[STAGE 1/6] Saved workspace/01_script.json -> {best.title} ({len(best.scenes)} scenes)")


if __name__ == "__main__":
    run()

