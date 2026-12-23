import os
import json
import time
import shutil
import subprocess
from pathlib import Path
from typing import List
import requests
import feedparser
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

WORK_DIR = Path("build")
WORK_DIR.mkdir(exist_ok=True)
CLIPS_DIR = Path("clips")
CLIPS_DIR.mkdir(exist_ok=True)
PLAN_FILE = Path("story_plan.json")
HISTORY_FILE = Path("used_topics.txt")
HISTORY_FILE.touch(exist_ok=True)

RSS_FEEDS = [
    "https://google.com",
    "https://google.com",
]

HERO_DESC = (
    "the exact same 20-year-old Indian boy mascot in clean 2D flat-shaded cartoon "
    "animation style with thin dark ink outlines, royal blue hoodie, dark joggers, "
    "white sneakers, messy black hair, expressive large cartoon eyes"
)

class Scene(BaseModel):
    narration: str = Field(description="1 punchy spoken sentence in Hinglish (Hindi in Devanagari, English words/numbers in English letters), 8-11 words")
    motion_prompt: str = Field(description="Detailed step-by-step biomechanical action choreography, prop interaction, 3D room environment, and camera angle for Wan 2.1 I2V")

class ShortCandidate(BaseModel):
    title: str
    description: str
    tags: List[str]
    hook_score: int
    clarity_score: int
    visual_variety_score: int
    scenes: List[Scene]

class CandidateBatch(BaseModel):
    candidates: List[ShortCandidate]

def pick_fresh_topic() -> str:
    used = {line.strip().lower() for line in HISTORY_FILE.read_text(encoding="utf-8").splitlines() if line.strip()}
    for url in RSS_FEEDS:
        feed = feedparser.parse(url)
        for entry in feed.entries[:20]:
            title = entry.get("title", "").strip()
            if not title or not title.isascii() or title.lower() in used:
                continue
            return title
    return "Psychological trick that controls human focus in 5 seconds"

def build_best_plan(topic: str) -> ShortCandidate:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
Create 3 distinct 25-to-30 second viral 2D-character-in-3D-world YouTube Short story scripts inspired by: "{topic}".
Styles:
1. Shocking true historical event or survival story with real names and numbers
2. Wild human psychology experiment or physical challenge (like push-ups, focus, memory)
3. Crazy real-world heist, book secret, or invention

Rules for each candidate:
- Return exactly 5 fast-paced scenes (total spoken length: 25 to 30 seconds).
- narration: Write Hindi words in clean Devanagari script, and ALWAYS write English words and numbers in English letters/digits (8 to 11 words per scene, no emojis/hashtags). Scene 1 must hook in 2 seconds; Scene 5 must end with "...kyunki" (क्योंकि) so it loops seamlessly into Scene 1.
- motion_prompt: Write a rich 45-to-65 word English video-generation prompt starting with "{HERO_DESC}". Describe:
  1) Exact 3D environment (e.g., cozy 3D library, sunlit 3D bedroom gym, dark 3D vault, rooftop at night)
  2) Exact starting pose and step-by-step physical motion (e.g., placing palms shoulder-width on the wooden floor, bending elbows to lower chest, pushing up; OR picking up a thick red hardcover book, opening the pages with both hands, pointing at a diagram while explaining)
  3) Facial expression & camera shot (e.g., determined eyes, medium side-angle tracking shot, 24fps smooth animation).
- Keep title catchy in English/Hinglish under 75 characters.
- Score hook_score, clarity_score, and visual_variety_score honestly from 1 to 10.
"""
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=CandidateBatch,
            temperature=0.85,
        ),
    )
    batch = CandidateBatch.model_validate_json(resp.text)
    return max(batch.candidates, key=lambda c: c.hook_score + c.clarity_score + c.visual_variety_score)

def generate_voiceover(text: str, mp3_path: Path) -> None:
    raw_mp3 = mp3_path.with_name(mp3_path.stem + "_raw.mp3")
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
    success = False

    if api_key and voice_id:
        r = requests.post(
            f"https://elevenlabs.io{voice_id}",
            headers={"xi-api-key": api_key, "Content-Type": "application/json"},
            json={
                "text": text,
                "model_id": "eleven_flash_v2_5",
                "voice_settings": {"stability": 0.45, "similarity_boost": 0.78, "style": 0.35},
            },
            timeout=45,
        )
        if r.status_code == 200 and len(r.content) > 1000:
            raw_mp3.write_bytes(r.content)
            success = True
        else:
            print(f"ElevenLabs fallback triggered ({r.status_code}): {r.text[:160]}")

    if not success:
        for voice in ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural", "en-IN-PrabhatNeural"]:
            res = subprocess.run(
                ["edge-tts", "--voice", voice, "--rate=+14%", "--text", text, "--write-media", str(raw_mp3)]
            )
            if res.returncode == 0 and raw_mp3.exists():
                success = True
                break

    if not success:
        raise RuntimeError("Both ElevenLabs and edge-tts failed")

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_mp3),
            "-af", "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB:stop_periods=-1:stop_duration=0.14:stop_threshold=-45dB",
            str(mp3_path),
        ],
        check=True,
    )

def media_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip()
    return max(0.5, float(out))

def sync_clip_and_captions(src_mp4: Path, audio_path: Path, out_mp4: Path, caption: str) -> None:
    dur = media_duration(audio_path)
    src_dur = media_duration(src_mp4)
    speed_factor = dur / src_dur

    srt_file = out_mp4.with_suffix(".srt")
    words = caption.split()
    chunks = [" ".join(words[k:k+3]) for k in range(0, len(words), 3)] or [caption]
    step = dur / len(chunks)
    lines = []
    for i, ch in enumerate(chunks):
        def fmt(sec):
            ms = int(round(sec * 1000))
            h, rem = divmod(ms, 3600000)
            m, rem = divmod(rem, 60000)
            s, ms = divmod(rem, 1000)
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
        lines.append(f"{i+1}\n{fmt(i * step)} --> {fmt((i + 1) * step)}\n{ch}\n")
    srt_file.write_text("\n".join(lines), encoding="utf-8")

    style = (
        "FontName=Noto Sans Devanagari,FontSize=15,Bold=1,"
        "PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,"
        "BackColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,"
        "Alignment=2,MarginV=55,MarginL=24,MarginR=24"
    )
    vf = (
        f"setpts={speed_factor:.4f}*PTS,"
        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        f"subtitles={srt_file}:force_style='{style}'"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(src_mp4),
            "-i", str(audio_path),
            "-vf", vf,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
            "-c:a", "aac", "-b:a", "128k",
            "-t", f"{dur:.3f}",
            str(out_mp4),
        ],
        check=True,
    )

def get_youtube_client():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://googleapis.com",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://googleapis.com"],
    )
    return build("youtube", "v3", credentials=creds)

def upload_short(youtube, video_path: Path, plan: ShortCandidate) -> str:
    title = plan.title if "#Shorts" in plan.title else f"{plan.title[:88]} #Shorts"
    body = {
        "snippet": {
            "title": title[:100],
            "description": f"{plan.description}\n\n#Shorts #Animation #HindiFacts",
            "tags": list(dict.fromkeys(plan.tags + ["Shorts", "Animation", "Hindi"]))[:15],
            "categoryId": "27",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]

def main() -> None:
    uploaded_clips = sorted(CLIPS_DIR.glob("clip_*.mp4"))

    # MODE 1: No video clips in clips/ yet -> Generate detailed choreography script & save story_plan.json
    if len(uploaded_clips) < 5 or not PLAN_FILE.exists():
        topic = pick_fresh_topic()
        print(f"Generating detailed choreography plan for: {topic}")
        plan = build_best_plan(topic)
        payload = {
            "topic": topic,
            "title": plan.title,
            "description": plan.description,
            "tags": plan.tags,
            "scenes": [s.model_dump() for s in plan.scenes],
        }
        PLAN_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Saved story_plan.json! Copy the 5 motion_prompt lines into Kaggle Wan 2.1 I2V with hero_2d.png.")
        return

    # MODE 2: All 5 clips exist in clips/ -> Generate ElevenLabs voiceover, sync captions, mix audio, upload!
    raw_plan = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
    plan = ShortCandidate(
        title=raw_plan["title"],
        description=raw_plan["description"],
        tags=raw_plan["tags"],
        hook_score=10,
        clarity_score=10,
        visual_variety_score=10,
        scenes=[Scene(**s) for s in raw_plan["scenes"]],
    )

    synced_clips = []
    for idx, scene in enumerate(plan.scenes):
        mp3_p = WORK_DIR / f"voice_{idx}.mp3"
        out_p = WORK_DIR / f"synced_{idx}.mp4"
        generate_voiceover(scene.narration, mp3_p)
        sync_clip_and_captions(uploaded_clips[idx], mp3_p, out_p, scene.narration)
        synced_clips.append(out_p)

    concat_txt = WORK_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.resolve()}'" for c in synced_clips), encoding="utf-8")
    merged = WORK_DIR / "merged.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(merged)], check=True)

    final_mp4 = WORK_DIR / "final_short.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(merged),
            "-f", "lavfi", "-i", "aevalsrc=0.04*sin(2*PI*55*t)*(0.6+0.4*sin(2*PI*2.2*t)):s=44100",
            "-filter_complex", "[0:a]volume=1.15[v];[1:a]volume=0.18[bg];[v][bg]amix=inputs=2:duration=first[a]",
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            str(final_mp4),
        ],
        check=True,
    )

    youtube = get_youtube_client()
    video_id = upload_short(youtube, final_mp4, plan)
    print(f"Uploaded YouTube Short: https://youtube.com{video_id}")

    with HISTORY_FILE.open("a", encoding="utf-8") as fh:
        fh.write(f"{raw_plan['topic'].split(' — ')[0]}\n")

    for old_clip in uploaded_clips:
        old_clip.unlink()
    PLAN_FILE.unlink(missing_ok=True)

if __name__ == "__main__":
    main()

