import os
import json
import time
import random
from pathlib import Path
from typing import List
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

WORK_DIR = Path("workspace")
WORK_DIR.mkdir(exist_ok=True)
HISTORY_FILE = Path("used_topics.txt")
HISTORY_FILE.touch(exist_ok=True)

ESCALATION_TOPICS = [
    "Levels of Pirate Cannonballs and Naval Weapons",
    "Levels of Medieval Castle Siege Weapons",
    "Levels of Ancient Warrior Armor from Wood to Steel",
    "Levels of Deep Ocean Submarine Dives",
    "Levels of Historical Prison Escapes",
    "Levels of Rocket Engines in Space History",
    "Levels of Cold War Spy Gadgets",
    "Levels of Venomous Creatures on Earth",
    "Levels of Samurai Swords and Forging Secrets",
    "Levels of Bunker Buster Bombs",
    "Levels of Extreme Mountain Survival Gear",
    "Levels of Ancient Traps in Royal Tombs",
]

class Scene(BaseModel):
    level_badge: str = Field(description="Short uppercase top badge like 'THE HOOK', 'LEVEL 1: WOOD', 'LEVEL 2: IRON', ..., 'LEVEL 5: TITANIUM' (max 24 chars)")
    narration: str = Field(description="1 calm, gripping spoken sentence in Hinglish (Hindi in Devanagari, English terms and numbers spelled out cleanly without symbols), 10-14 words")
    set_theme: str = Field(description="Must be one of: 'ship_deck', 'castle_siege', 'bank_vault', 'deep_ocean', 'snow_peak', 'secret_lab'")
    prop_type: str = Field(description="Must be one of: 'cannon', 'shield', 'gold_bars', 'submarine', 'rocket', 'crate'")
    hero_action: str = Field(description="Must be one of: 'explaining', 'shocked', 'pointing', 'loading_prop', 'dodging', 'celebrating'")
    has_second_char: bool = Field(description="True if a second stickman character (crewmate, rival, guard) appears in this scene")
    accent_hex: str = Field(description="Vibrant hex accent color for rim lighting and level badge, e.g. '#00e5ff', '#ff3d71', '#ffd600', '#00e676', '#a855f7'")

class ShortCandidate(BaseModel):
    title: str
    description: str
    tags: List[str]
    hook_score: int
    escalation_score: int
    visual_detail_score: int
    scenes: List[Scene]

class CandidateBatch(BaseModel):
    candidates: List[ShortCandidate]

def pick_fresh_topic() -> str:
    used = {line.strip().lower() for line in HISTORY_FILE.read_text(encoding="utf-8").splitlines() if line.strip()}
    available = [t for t in ESCALATION_TOPICS if t.lower() not in used]
    if available:
        return random.choice(available)
    return f"Levels of Extreme Survival Engineering #{int(time.time()) % 1000}"

def run() -> None:
    topic = pick_fresh_topic()
    print(f"[STAGE 1/6] Selected Escalation Topic: {topic}")

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
Create 3 distinct 40-to-45 second viral "Levels of X" 3D Stickman YouTube Short scripts inspired by: "{topic}".
Model the storytelling after top viral escalation Shorts (like Ricks Clips "Levels of Pirate Cannonballs"):
- Start with a shocking comparison hook ("Agar aapko lagta hai basic cannonball khatarnak thi, toh Level 5 dekh kar hosh ud jayenge...").
- Escalate through 5 real, historically or scientifically accurate tiers from basic -> clever/weird -> brutal -> insane -> ultimate extreme.
- Every single scene must explain vivid physical mechanics (how the object is loaded, fired, worn, or triggered) rather than vague adjectives.

Rules for each candidate:
- Return exactly 6 scenes (Scene 0 = Hook, Scenes 1 to 5 = Level 1 through Level 5; total spoken length: 40 to 45 seconds).
- level_badge: Short uppercase English label (e.g., "THE HOOK", "LEVEL 1: ROUND SHOT", ..., "LEVEL 5: RODMAN GUN").
- narration: Calm, gripping storytelling in Hinglish (Hindi in clean Devanagari script, English technical names and numbers spelled out clearly without currency/math symbols like $ or %, 10 to 14 words per scene). Scene 5 must end with "...kyunki" (क्योंकि) so it loops smoothly back into Scene 0!
- Pick matching set_theme, prop_type, hero_action, has_second_char, and accent_hex for every scene so the 3D world changes and escalates visually.
- Keep title catchy like "{topic} #Shorts" under 75 characters.
- Score hook_score, escalation_score, and visual_detail_score honestly from 1 to 10.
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
            best = max(batch.candidates, key=lambda c: c.hook_score + c.escalation_score + c.visual_detail_score)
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
