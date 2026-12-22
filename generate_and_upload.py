import base64
import os
import subprocess
import time
from pathlib import Path

import feedparser
import requests
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from pydantic import BaseModel

# Change between "3D" and "2D" anytime
VISUAL_STYLE = "3D"
STYLE_GUIDE = {
    "2D": (
        "2D flat vector animation frame, bold clean outlines, expressive character "
        "design, vibrant editorial colors, vertical 9:16 composition, no text or watermarks"
    ),
    "3D": (
        "3D stylized animated movie render, soft global illumination, rich textures, "
        "expressive lighting, vertical 9:16 composition, no text or watermarks"
    ),
}[VISUAL_STYLE]

SCHEME = "https://"
YOUTUBE_SCOPES = [SCHEME + "www." + "googleapis.com" + "/auth/youtube.force-ssl"]

RSS_FEEDS = [
    SCHEME + "trends." + "google.com" + "/trending/rss?geo=IN",
    SCHEME + "feeds." + "feedburner.com" + "/gadgets360-latest",
]
HISTORY_FILE = Path("used_topics.txt")
WORK_DIR = Path("build")
WORK_DIR.mkdir(exist_ok=True)

class Scene(BaseModel):
    narration: str
    image_prompt: str

class ShortPlan(BaseModel):
    title: str
    description: str
    tags: list[str]
    scenes: list[Scene]

class CandidatePlan(BaseModel):
    angle: str
    hook_score: int
    clarity_score: int
    visual_variety_score: int
    plan: ShortPlan

class CandidateBatch(BaseModel):
    candidates: list[CandidatePlan]

def get_youtube_client():
    creds = Credentials(
        token=None,
        refresh_token="".join(os.environ["YT_REFRESH_TOKEN"].split()).strip("\"'}"),
        token_uri=SCHEME + "oauth2." + "googleapis.com" + "/token",
        client_id="".join(os.environ["YT_CLIENT_ID"].split()),
        client_secret="".join(os.environ["YT_CLIENT_SECRET"].split()),
        scopes=YOUTUBE_SCOPES,
    )
    return build("youtube", "v3", credentials=creds)


  


def pick_fresh_topic() -> str:
    used = (
        set(HISTORY_FILE.read_text(encoding="utf-8").splitlines())
        if HISTORY_FILE.exists()
        else set()
    )
    candidates = []
    for url in RSS_FEEDS:
        feed = feedparser.parse(url)
        for rank, entry in enumerate(feed.entries[:15]):
            title = entry.get("title", "").strip()
            if not title or title in used:
                continue
            raw_traffic = str(entry.get("ht_approx_traffic", "0"))
            digits = "".join(ch for ch in raw_traffic if ch.isdigit())
            traffic = int(digits) if digits else 0
            if "M" in raw_traffic.upper():
                traffic *= 1_000_000
            elif "K" in raw_traffic.upper():
                traffic *= 1_000
            summary = entry.get("ht_news_item_title", "") or entry.get("summary", "")
            label = f"{title} — {summary[:120]}" if summary else title
            candidates.append((traffic, -rank, title, label))

    if not candidates:
        return "One wild everyday science fact most people miss"
    candidates.sort(reverse=True)
    return candidates[0][3]



def build_best_plan(topic: str) -> ShortPlan:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
Create 3 distinct 26-to-32 second viral YouTube Short story scripts inspired by: "{topic}".
Styles:
1. Unbelievable true historical or survival story
2. Wild human experiment or psychological twist
3. Crazy real-world heist, invention, or record

Rules for each candidate:
- Return exactly 5 fast-paced scenes (total spoken length: 25 to 32 seconds).
- Write every narration line in natural conversational Hindi using Devanagari script, keeping English words (like YouTube, phone, police, bank, AI) in English letters.
- Each scene narration must be 1 punchy, high-energy sentence (8 to 11 words), no emojis or hashtags.
- Scene 1 must hook the viewer in the very first 2 seconds with a shocking twist.
- Scene 5 must end with a loop phrase (like "...kyunki") that flows straight back into Scene 1 on replay.
- Keep title catchy under 80 characters.
- Score hook_score, clarity_score, and visual_variety_score honestly from 1 to 10.
"""

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema=CandidateBatch.model_json_schema(),
                ),
            )
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(15)

         
    batch = CandidateBatch.model_validate_json(response.text)
    best = max(
        batch.candidates,
        key=lambda c: c.hook_score + c.clarity_score + c.visual_variety_score,
    )
    print(f"Selected angle: {best.angle}")
    return best.plan


def generate_image(prompt: str, out_path: Path) -> None:
    account_id = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    token = os.environ["CLOUDFLARE_API_TOKEN"] 
    url = (
        "https://"
        + "api."
        + "cloudflare.com"
        + f"/client/v4/accounts/{account_id}"
        + "/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )


    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}"},
        json={"prompt": f"{prompt}, {STYLE_GUIDE}", "steps": 4},
        timeout=90,
    )
    resp.raise_for_status()
    img_b64 = resp.json()["result"]["image"]
    out_path.write_bytes(base64.b64decode(img_b64))


def generate_voice_and_srt(text: str, mp3_path: Path, srt_path: Path) -> None:
    voices = ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural", "en-IN-PrabhatNeural"]
    raw_mp3 = mp3_path.with_name(mp3_path.stem + "_raw.mp3")
    for attempt in range(3):
        voice = voices[attempt]
        result = subprocess.run(
            [
                "edge-tts",
                "--voice",
                voice,
                "--rate=+14%",
                "--pitch=-2Hz",
                "--text",
                text,
                "--write-media",
                str(raw_mp3),
                "--write-subtitles",
                str(srt_path),
            ]
        )
        if result.returncode == 0 and raw_mp3.exists():
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", str(raw_mp3),
                    "-af", "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB:stop_periods=-1:stop_duration=0.14:stop_threshold=-45dB",
                    str(mp3_path),
                ],
                check=True,
            )
            return
        time.sleep(3)
    raise RuntimeError("edge-tts failed across all fallback voices")



def media_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return max(float(out), 2.5)


def render_scene_clip(img_path: Path, audio_path: Path, clip_path: Path, idx: int, caption_text: str = "") -> None:
    import json
    dur = media_duration(audio_path)
    gestures = ["reacting", "talking", "talking", "pointing", "thoughtful"]
    accents = ["#00e5ff", "#ff3d71", "#ffd600", "#00e676", "#a855f7"]
    cfg = {
        "duration": dur,
        "fps": 24,
        "scene_idx": idx,
        "gesture": gestures[idx % len(gestures)],
        "accent": accents[idx % len(accents)],
        "caption": caption_text,
    }
    raw_mp4 = clip_path.with_name(clip_path.stem + "_raw.mp4")
    cfg_path = clip_path.with_suffix(".json")
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    subprocess.run(
        ["blender", "-b", "--python-exit-code", "1", "-P", "render_blender_scene.py", "--", str(cfg_path), str(raw_mp4)],
        check=True,
    )
    
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(raw_mp4),
            "-i", str(audio_path),
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            str(clip_path),
        ],
        check=True,
    )

def combine_with_captions(
    clips: list[Path], srts: list[Path], durations: list[float], output_mp4: Path
) -> None:
    concat_file = WORK_DIR / "concat.txt"
    concat_file.write_text(
        "\n".join(f"file '{c.resolve()}'" for c in clips) + "\n", encoding="utf-8"
    )
    merged = WORK_DIR / "merged.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c",
            "copy",
            str(merged),
        ],
        check=True,
    )
    import shutil
    shutil.copy2(merged, output_mp4)

    
def upload_short(youtube, video_path: Path, plan: ShortPlan) -> str:
    body = {
        "snippet": {
            "title": f"{plan.title[:85]} #Shorts",
            "description": f"{plan.description}\n\n#Shorts #AIAnimation",
            "tags": plan.tags[:12],
            "categoryId": "24",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video_path), chunksize=-1, resumable=True),
    )
    return request.execute()["id"]


def reply_to_new_comments(youtube, max_replies: int = 5) -> None:
    channel_id = (
        youtube.channels().list(part="id", mine=True).execute()["items"][0]["id"]
    )
    threads = (
        youtube.commentThreads()
        .list(
            part="snippet,replies",
            allThreadsRelatedToChannelId=channel_id,
            maxResults=15,
            order="time",
        )
        .execute()
        .get("items", [])
    )
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    sent = 0
    for item in threads:
        if sent >= max_replies:
            break
        top = item["snippet"]["topLevelComment"]
        author_id = top["snippet"].get("authorChannelId", {}).get("value")
        existing_replies = item.get("replies", {}).get("comments", [])
        already_replied = any(
            r["snippet"].get("authorChannelId", {}).get("value") == channel_id
            for r in existing_replies
        )
        if author_id == channel_id or already_replied:
            continue

        viewer_text = top["snippet"]["textOriginal"]
        reply = client.models.generate_content(
            model="gemini-3.5-flash",
            contents=(
                "Write one friendly, natural YouTube comment reply (under 18 words, "
                f"no spam links or hashtags) to: {viewer_text}"
            ),
        ).text.strip()
        youtube.comments().insert(
            part="snippet",
            body={
                "snippet": {
                    "parentId": top["id"],
                    "textOriginal": reply,
                }
            },
        ).execute()
        sent += 1


def main() -> None:
    topic = pick_fresh_topic()
    print(f"Selected topic: {topic}")
    plan = build_best_plan(topic)

    clips, srts, durations = [], [], []
    for idx, scene in enumerate(plan.scenes):
        img_p = WORK_DIR / f"scene_{idx}.jpg"
        mp3_p = WORK_DIR / f"scene_{idx}.mp3"
        srt_p = WORK_DIR / f"scene_{idx}.srt"
        clip_p = WORK_DIR / f"clip_{idx}.mp4"

        # generate_image(scene.image_prompt, img_p)
        generate_voice_and_srt(scene.narration, mp3_p, srt_p)
        render_scene_clip(img_p, mp3_p, clip_p, idx, scene.narration)


        clips.append(clip_p)
        srts.append(srt_p)
        durations.append(media_duration(clip_p))

    final_mp4 = WORK_DIR / "final_short.mp4"
    combine_with_captions(clips, srts, durations, final_mp4)

    youtube = get_youtube_client()
    video_id = upload_short(youtube, final_mp4, plan)
    print(f"Uploaded YouTube Short: https://youtube.com{video_id}")

    with HISTORY_FILE.open("a", encoding="utf-8") as fh:
            fh.write(f"{topic.split(' — ')[0]}\n")


    reply_to_new_comments(youtube, max_replies=5)


if __name__ == "__main__":
    main()
