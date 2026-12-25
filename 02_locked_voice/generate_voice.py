import os
import json
import subprocess
from pathlib import Path
import requests

SCRIPT_FILE = Path("workspace/01_script.json")
AUDIO_DIR = Path("workspace/02_audio")
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

def synthesize_one(text: str, out_mp3: Path) -> None:
    raw_mp3 = out_mp3.with_name(out_mp3.stem + "_raw.mp3")
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
    success = False

    if api_key and voice_id:
        r = requests.post(
            "https://" + "api.elevenlabs.io" + f"/v1/text-to-speech/{voice_id}",
            headers={"xi-api-key": api_key, "Content-Type": "application/json"},
            json={
                "text": text,
                "model_id": "eleven_flash_v2_5",
                "voice_settings": {
                    "stability": 0.65,
                    "similarity_boost": 0.80,
                    "style": 0.15,
                    "use_speaker_boost": True,
                },
            },
            timeout=45,
        )
        if r.status_code == 200 and len(r.content) > 1000:
            raw_mp3.write_bytes(r.content)
            success = True
            print(f"[STAGE 2/6] ElevenLabs OK -> {out_mp3.name}")
        else:
            print(f"[STAGE 2/6] ElevenLabs fallback ({r.status_code}): {r.text[:140]}")

    if not success:
        for voice in ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural", "en-IN-PrabhatNeural"]:
            res = subprocess.run(
                ["edge-tts", "--voice", voice, "--rate=+5%", "--text", text, "--write-media", str(raw_mp3)]
            )
            if res.returncode == 0 and raw_mp3.exists():
                success = True
                print(f"[STAGE 2/6] edge-tts ({voice}) OK -> {out_mp3.name}")
                break

    if not success:
        raise RuntimeError(f"Stage 2 voice synthesis failed for: {text}")

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_mp3),
            "-af", "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB:stop_periods=-1:stop_duration=0.14:stop_threshold=-45dB",
            str(out_mp3),
        ],
        check=True,
    )
    raw_mp3.unlink(missing_ok=True)

def run() -> None:
    plan = json.loads(SCRIPT_FILE.read_text(encoding="utf-8"))
    scenes = plan["scenes"]
    print(f"[STAGE 2/6] Generating calm voiceovers for {len(scenes)} scenes...")
    for idx, scene in enumerate(scenes):
        out_p = AUDIO_DIR / f"scene_{idx}.mp3"
        synthesize_one(scene["narration"], out_p)
    print("[STAGE 2/6] All scene voiceovers saved in workspace/02_audio/")

if __name__ == "__main__":
    run()
