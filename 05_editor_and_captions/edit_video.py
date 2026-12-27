import json
import subprocess
from pathlib import Path

SCRIPT_FILE = Path("workspace/01_script.json")
AUDIO_DIR = Path("workspace/02_audio")
CLIPS_DIR = Path("workspace/04_clips")
FINAL_DIR = Path("workspace/05_final")
FINAL_DIR.mkdir(parents=True, exist_ok=True)

def media_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip()
    return max(0.5, float(out))

def fmt_srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def build_scene_subtitles(narration: str, dur: float, srt_path: Path) -> None:
    words = narration.split()
    chunks = [" ".join(words[k:k+3]) for k in range(0, len(words), 3)] or [narration]
    step = dur / len(chunks)
    lines = []
    for i, ch in enumerate(chunks):
        lines.append(f"{i+1}\n{fmt_srt_time(i * step)} --> {fmt_srt_time((i + 1) * step)}\n{ch}\n")
    srt_path.write_text("\n".join(lines), encoding="utf-8")

def run() -> None:
    plan = json.loads(SCRIPT_FILE.read_text(encoding="utf-8"))
    scenes = plan["scenes"]
    print(f"[STAGE 5/6] Editing with flash cuts, impact SFX & captions for {len(scenes)} scenes...")

    synced_clips = []
    for idx, scene in enumerate(scenes):
        raw_mp4 = CLIPS_DIR / f"raw_{idx}.mp4"
        mp3_path = AUDIO_DIR / f"scene_{idx}.mp3"
        out_mp4 = FINAL_DIR / f"synced_{idx}.mp4"
        srt_path = FINAL_DIR / f"sub_{idx}.srt"

        dur = media_duration(mp3_path)
        vid_dur = media_duration(raw_mp4)
        pts_scale = dur / vid_dur
        build_scene_subtitles(scene["narration"], dur, srt_path)

        badge_text = (scene.get("level_badge") or f"LEVEL {idx}").replace("'", "").replace(":", " -")
        sub_style = (
            "FontName=Noto Sans Devanagari,FontSize=16,Bold=1,"
            "PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,"
            "BackColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,"
            "Alignment=2,MarginV=58,MarginL=24,MarginR=24"
        )
        # Flash-cut entry (white fade-in over 0.14s) + styled top Level Badge + bottom captions
        vf = (
            f"setpts={pts_scale:.4f}*PTS,"
            "fade=t=in:st=0:d=0.14:color=white,"
            f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
            f"text='{badge_text}':fontcolor=white:fontsize=36:"
            f"box=1:boxcolor=0x090d16@0.82:boxborderw=18:"
            f"x=(w-text_w)/2:y=125,"
            f"subtitles={srt_path}:force_style='{sub_style}'"
        )

        # Mix voiceover + crisp whoosh + deep bass impact hit on every scene cut
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(raw_mp4),
                "-i", str(mp3_path),
                "-f", "lavfi", "-t", "0.24", "-i", "anoisesrc=color=pink:amplitude=0.16:sample_rate=44100",
                "-f", "lavfi", "-t", "0.28", "-i", "aevalsrc=0.22*sin(2*PI*(95-180*t)*t)*exp(-10*t):s=44100",
                "-filter_complex",
                "[2:a]afade=t=in:ss=0:d=0.04,afade=t=out:st=0.08:d=0.16[whoosh];"
                "[1:a][whoosh][3:a]amix=inputs=3:duration=first:normalize=0[a]",
                "-map", "0:v", "-map", "[a]",
                "-vf", vf,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
                "-c:a", "aac", "-b:a", "128k",
                "-t", f"{dur:.3f}",
                str(out_mp4),
            ],
            check=True,
        )
        synced_clips.append(out_mp4)

    concat_txt = FINAL_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.resolve()}'" for c in synced_clips), encoding="utf-8")
    merged = FINAL_DIR / "merged.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(merged)], check=True)

    final_mp4 = FINAL_DIR / "final_short.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(merged),
            "-f", "lavfi", "-i", "aevalsrc=0.032*sin(2*PI*55*t)*(0.6+0.4*sin(2*PI*2.2*t)):s=44100",
            "-filter_complex", "[0:a]volume=1.18[v];[1:a]volume=0.14[bg];[v][bg]amix=inputs=2:duration=first:normalize=0[a]",
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            str(final_mp4),
        ],
        check=True,
    )
    print(f"[STAGE 5/6] Final edited Short ready -> {final_mp4}")

if __name__ == "__main__":
    run()

