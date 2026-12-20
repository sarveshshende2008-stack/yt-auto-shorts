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
Create 3 distinct 35-to-45 second YouTube Short concepts about: "{topic}".
Angles:
1. Curiosity gap / mystery hook
2. Common myth vs reality
3. One surprising number or consequence

Rules for each candidate:
- Return exactly 6 scenes.
- Write every narration line in natural conversational Hinglish using English letters only (for example: "Aaj ke match mein ek aisa twist aaya jo kisi ne nahi socha tha").
- Each scene narration must be 1 punchy spoken sentence (10 to 14 words), no emojis or hashtags.
- Start scene 1 with an instant curiosity hook.
- Every image_prompt MUST show people, animals, or objects actively moving mid-action (running, jumping, pointing, flying sparks, rushing crowd, dynamic camera angle, subtle motion lines) matching: {STYLE_GUIDE}.
- Keep title catchy in Hinglish under 85 characters.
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
        voices = ["en-IN-PrabhatNeural", "en-IN-NeerjaNeural", "en-US-AndrewNeural"]
        for attempt in range(3):
        voice = voices[attempt]
        result = subprocess.run(
            [
                "edge-tts",
                "--voice",
                voice,
                "--rate=+10%",
                "--pitch=-2Hz",

                "--text",
                text,
                "--write-media",
                str(mp3_path),
                "--write-subtitles",
                str(srt_path),
            ]
        )
        if result.returncode == 0:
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


def render_scene_clip(img_path: Path, audio_path: Path, clip_path: Path, idx: int) -> None:
    dur = media_duration(audio_path)
    fps = 30
    frames = int(dur * fps) + 1
    motion = idx % 4
    if motion == 0:
        z_expr = "min(zoom+0.0014,1.20)"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == 1:
        z_expr = "1.18"
        x_expr = f"(iw-iw/zoom)*(on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == 2:
        z_expr = "1.18"
        x_expr = f"(iw-iw/zoom)*(1-on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    else:
        z_expr = "1.18"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(1-on/{frames})"

    vf = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':"
        f"d={frames}:s=1080x1920:fps={fps},"
        "format=yuv420p"
    )

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(img_path),
            "-i",
            str(audio_path),
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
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

    def to_ms(ts: str) -> int:
        hh, mm, rest = ts.replace(".", ",").split(":")
        ss, ms = rest.split(",")
        return ((int(hh) * 60 + int(mm)) * 60 + int(ss)) * 1000 + int(ms)

    def fmt_ms(total_ms: int) -> str:
        hh, rem = divmod(total_ms, 3_600_000)
        mm, rem = divmod(rem, 60_000)
        ss, ms = divmod(rem, 1_000)
        return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

    offset_ms = 0
    cue_num = 1
    srt_blocks = []
    for srt_path, dur in zip(srts, durations):
        raw = srt_path.read_text(encoding="utf-8").strip()
        for block in raw.split("\n\n"):
            lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
            if len(lines) >= 3 and "-->" in lines[1]:
                start_s, end_s = [p.strip() for p in lines[1].split("-->")]
                text = " ".join(lines[2:])
                srt_blocks.append(
                    f"{cue_num}\n{fmt_ms(to_ms(start_s) + offset_ms)} --> "
                    f"{fmt_ms(to_ms(end_s) + offset_ms)}\n{text}"
                )
                cue_num += 1
        offset_ms += int(dur * 1000)

    full_srt = WORK_DIR / "captions.srt"
    full_srt.write_text("\n\n".join(srt_blocks) + "\n", encoding="utf-8")
    
    style = (
        "FontName=DejaVu Sans,FontSize=13,Bold=1,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
        "BackColour=&H80000000,BorderStyle=3,Outline=2,Shadow=0,"
        "Alignment=2,MarginV=65,MarginL=24,MarginR=24"
    )

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(merged),
            "-vf",
            f"subtitles={full_srt.as_posix()}:force_style='{style}'",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "22",
            "-c:a",
            "copy",
            str(output_mp4),
        ],
        check=True,
    )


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

        generate_image(scene.image_prompt, img_p)
        generate_voice_and_srt(scene.narration, mp3_p, srt_p)
        render_scene_clip(img_p, mp3_p, clip_p, idx)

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
