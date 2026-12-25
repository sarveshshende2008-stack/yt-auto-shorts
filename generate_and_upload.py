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
from gradio_client import Client, handle_file
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

WORK_DIR = Path("build")
WORK_DIR.mkdir(exist_ok=True)
HERO_IMAGE = Path("hero_2d.png")
HISTORY_FILE = Path("used_topics.txt")
HISTORY_FILE.touch(exist_ok=True)

RSS_FEEDS = [
    "https://" + "google.com",
    "https://" + "google.com",
]

HERO_DESC = (
    "the exact same 20-year-old Indian boy mascot in clean 2D flat-shaded cartoon "
    "animation style with thin dark ink outlines, royal blue hoodie, dark joggers, "
    "white sneakers, messy black hair, expressive large cartoon eyes"
)

class Scene(BaseModel):
    narration: str = Field(description="1 punchy spoken sentence in Hinglish (Hindi in Devanagari, English words/numbers in English letters), 8-11 words")
    motion_prompt: str = Field(description="Detailed step-by-step biomechanical action choreography, prop interaction, 3D room environment, and camera angle")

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
        for entry in feed.entries[:25]:
            title = entry.get("title", "").strip()
            if not title or not title.isascii() or title.lower() in used:
                continue
            return title
    return f"Unbelievable real-world mystery #{int(time.time()) % 1000}"

def build_best_plan(topic: str) -> ShortCandidate:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
Create 3 distinct 24-to-30 second viral 2D-character-in-3D-world YouTube Short story scripts inspired by: "{topic}".
Styles:
1. Shocking true historical event or survival story with real names and numbers
2. Wild human psychology experiment or mind-bending science fact
3. Crazy real-world heist, book secret, or invention

Rules for each candidate:
- Return exactly 5 fast-paced scenes (total spoken length: 24 to 30 seconds).
- narration: Write Hindi words in clean Devanagari script, and ALWAYS write English words and numbers in English letters/digits (8 to 11 words per scene, no emojis/hashtags). Scene 1 must hook in 2 seconds; Scene 5 must end with "...kyunki" (क्योंकि) so it loops seamlessly into Scene 1.
- motion_prompt: Write a rich 45-to-60 word English video-generation prompt starting with "{HERO_DESC}". Describe:
  1) Exact 3D environment (e.g., cozy 3D library, sunlit 3D bedroom, dark 3D vault, rooftop at night)
  2) Exact starting pose and step-by-step physical motion (e.g., picking up a thick red hardcover book, opening the pages with both hands, pointing at a glowing diagram while explaining)
  3) Facial expression & camera shot (e.g., wide shocked eyes, medium tracking shot, 24fps smooth animation).
- Keep title catchy in English/Hinglish under 75 characters.
- Score hook_score, clarity_score, and visual_variety_score honestly from 1 to 10.
"""
    last_err = None
    for model_name in ["gemini-3.5-flash-lite", "gemini-2.5-flash"]:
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
            return max(batch.candidates, key=lambda c: c.hook_score + c.clarity_score + c.visual_variety_score)
        except Exception as e:
            last_err = e
            print(f"{model_name} temporary error: {e}")
            time.sleep(3)
    raise RuntimeError(f"All Gemini models failed: {last_err}")

def generate_ai_video_clip(motion_prompt: str, raw_mp4: Path, idx: int) -> bool:
    if not HERO_IMAGE.exists():
        return False

    try:
        print(f"Scene {idx}: requesting Wan 2.2 ZeroGPU I2V...")
        client = Client("zerogpu-aoti/wan2-2-fp8da-aoti-faster", verbose=False)
        res = client.predict(
            input_image=handle_file(str(HERO_IMAGE)),
            prompt=motion_prompt,
            steps=6,
            duration_seconds=3.5,
            guidance_scale=1.0,
            guidance_scale_2=1.0,
            seed=42 + idx,
            randomize_seed=True,
            api_name="/generate_video",
        )
        vid_path = res[0]["video"] if isinstance(res[0], dict) else res[0]
        if vid_path and Path(vid_path).exists():
            shutil.copy2(vid_path, raw_mp4)
            print(f"Scene {idx}: Wan 2.2 clip ready!")
            return True
    except Exception as e:
        print(f"Scene {idx}: Wan 2.2 Space busy/unavailable ({e}), trying LTX-Video...")

    try:
        client = Client("Lightricks/ltx-video-distilled", verbose=False)
        res = client.predict(
            prompt=motion_prompt,
            negative_prompt="worst quality, inconsistent motion, blurry, jittery, distorted",
            input_image_filepath=handle_file(str(HERO_IMAGE)),
            input_video_filepath=None,
            height_ui=768,
            width_ui=512,
            mode="image-to-video",
            duration_ui=3.5,
            ui_frames_to_use=9,
            seed_ui=100 + idx,
            randomize_seed=True,
            ui_guidance_scale=1.0,
            improve_texture_flag=True,
            api_name="/image_to_video",
        )
        vid_path = res[0]["video"] if isinstance(res[0], dict) else res[0]
        if vid_path and Path(vid_path).exists():
            shutil.copy2(vid_path, raw_mp4)
            print(f"Scene {idx}: LTX-Video clip ready!")
            return True
    except Exception as e:
        print(f"Scene {idx}: LTX-Video Space unavailable ({e}), using kinetic hero fallback.")

    return False

def generate_voiceover(text: str, mp3_path: Path) -> None:
    raw_mp3 = mp3_path.with_name(mp3_path.stem + "_raw.mp3")
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
    success = False

    if api_key and voice_id:
        r = requests.post(
    "https://" + f"api.elevenlabs.io/v1/text-to-speech/{voice_id}",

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

def build_synced_scene_clip(scene: Scene, idx: int, audio_path: Path, out_mp4: Path) -> None:
    dur = media_duration(audio_path)
    raw_ai_mp4 = WORK_DIR / f"ai_raw_{idx}.mp4"
    got_ai_video = generate_ai_video_clip(scene.motion_prompt, raw_ai_mp4, idx)

    srt_file = out_mp4.with_suffix(".srt")
    words = scene.narration.split()
    chunks = [" ".join(words[k:k+3]) for k in range(0, len(words), 3)] or [scene.narration]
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

    if got_ai_video:
        src_dur = media_duration(raw_ai_mp4)
        speed_factor = dur / src_dur
        vf = (
            f"setpts={speed_factor:.4f}*PTS,"
            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            f"subtitles={srt_file}:force_style='{style}'"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(raw_ai_mp4),
                "-i", str(audio_path),
                "-vf", vf,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
                "-c:a", "aac", "-b:a", "128k",
                "-t", f"{dur:.3f}",
                str(out_mp4),
            ],
            check=True,
        )
    else:
        frames = int(dur * 24) + 2
        zoom = "1.0+0.0018*on" if idx % 2 == 0 else "1.12-0.0015*on"
        vf = (
            "scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
            f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=24,"
            f"subtitles={srt_file}:force_style='{style}'"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-loop", "1", "-i", str(HERO_IMAGE),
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
        token_uri="https://" + "oauth2." + "googleapis.com" + "/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://" + "www." + "googleapis.com" + "/auth/youtube.force-ssl"],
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
    topic = pick_fresh_topic()
    print(f"Selected fresh topic: {topic}")
    plan = build_best_plan(topic)
    print(f"Winning title: {plan.title}")

    synced_clips = []
    for idx, scene in enumerate(plan.scenes):
        mp3_p = WORK_DIR / f"voice_{idx}.mp3"
        out_p = WORK_DIR / f"synced_{idx}.mp4"
        generate_voiceover(scene.narration, mp3_p)
        build_synced_scene_clip(scene, idx, mp3_p, out_p)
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
        fh.write(f"{topic}\n")

if __name__ == "__main__":
    main()
