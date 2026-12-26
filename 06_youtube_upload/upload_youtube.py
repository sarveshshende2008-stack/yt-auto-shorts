import os
import json
from pathlib import Path
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCRIPT_FILE = Path("workspace/01_script.json")
FINAL_VIDEO = Path("workspace/05_final/final_short.mp4")
HISTORY_FILE = Path("used_topics.txt")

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

def run() -> None:
    plan = json.loads(SCRIPT_FILE.read_text(encoding="utf-8"))
    youtube = get_youtube_client()

    raw_title = plan["title"]
    title = raw_title if "#Shorts" in raw_title else f"{raw_title[:88]} #Shorts"
    body = {
        "snippet": {
            "title": title[:100],
            "description": f"{plan['description']}\n\n#Shorts #Animation #HindiFacts",
            "tags": list(dict.fromkeys(plan.get("tags", []) + ["Shorts", "Animation", "Hindi"]))[:15],
            "categoryId": "27",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    media = MediaFileUpload(str(FINAL_VIDEO), mimetype="video/mp4", resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()

    video_id = resp["id"]
    print("[STAGE 6/6] Uploaded YouTube Short: https://" + "youtube.com" + f"/shorts/{video_id}")

    with HISTORY_FILE.open("a", encoding="utf-8") as fh:
        fh.write(f"{plan['topic']}\n")

if __name__ == "__main__":
    run()
