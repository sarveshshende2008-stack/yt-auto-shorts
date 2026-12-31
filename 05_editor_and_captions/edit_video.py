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


def fmt_ass_time(sec: float) -> str:
    cs = int(round(sec * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_clean_story_ass(narration: str, dur: float, ass_path: Path) -> None:
    words = narration.split() or [narration]
    groups = [words[i:i + 4] for i in range(0, len(words), 4)]
    total_words = len(words)
    word_dur = dur / max(1, total_words)

    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: StoryCap,Noto Sans Devanagari,68,&H00F8FAFC,&H0060D5FF,&H00080A10,&H90000000,-1,0,0,0,100,100,1,0,1,3.5,2.5,2,64,64,240,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    word_idx = 0
    for grp in groups:
        grp_start = word_idx * word_dur
        grp_end = min(dur, (word_idx + len(grp)) * word_dur)
        for local_i in range(len(grp)):
            w_start = (word_idx + local_i) * word_dur
            w_end = min(grp_end, (word_idx + local_i + 1) * word_dur)
            styled_tokens = []
            for j, token in enumerate(grp):
                if j == local_i:
                    styled_tokens.append(r"{\c&H0060D5FF&}" + token + r"{\c&H00F8FAFC&}")
                else:
                    styled_tokens.append(token)
            line_text = r"{\fad(80,60)}" + " ".join(styled_tokens)
            events.append(f"Dialogue: 0,{fmt_ass_time(w_start)},{fmt_ass_time(w_end)},StoryCap,,0,0,0,,{line_text}")
        word_idx += len(grp)

    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def run() -> None:
    plan = json.loads(SCRIPT_FILE.read_text(encoding="utf-8"))
    scenes = plan["scenes"]
    print(f"[STAGE 5/6] Polishing cinematic dissolves, story captions & warm audio for {len(scenes)} scenes...")

    styled_clips = []
    durations = []

    for idx, scene in enumerate(scenes):
        raw_mp4 = CLIPS_DIR / f"raw_{idx}.mp4"
        mp3_path = AUDIO_DIR / f"scene_{idx}.mp3"
        out_mp4 = FINAL_DIR / f"styled_{idx}.mp4"
        ass_path = FINAL_DIR / f"cap_{idx}.ass"

        dur = media_duration(mp3_path)
        vid_dur = media_duration(raw_mp4)
        pts_scale = dur / vid_dur
        build_clean_story_ass(scene["narration"], dur, ass_path)

        # Clean film look: soft vignette, warm contrast, clean bottom captions (no top neon box)
        vf = (
            f"setpts={pts_scale:.4f}*PTS,"
            "eq=contrast=1.05:saturation=1.12:brightness=0.01,"
            "vignette=PI/5.5,"
            f"ass={ass_path}"
        )

        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(raw_mp4),
                "-i", str(mp3_path),
                "-map", "0:v", "-map", "1:a",
                "-vf", vf,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
                "-c:a", "aac", "-b:a", "160k",
                "-t", f"{dur:.3f}",
                str(out_mp4),
            ],
            check=True,
        )
        styled_clips.append(out_mp4)
        durations.append(dur)

    # Smooth 0.24s cinematic dissolves between storyboard panels
    xfade_dur = 0.24
    inputs = []
    for clip in styled_clips:
        inputs.extend(["-i", str(clip)])

    if len(styled_clips) == 1:
        merged = styled_clips[0]
    else:
        merged = FINAL_DIR / "merged_dissolve.mp4"
        v_filters = []
        a_filters = []
        cur_v = "[0:v]"
        cur_a = "[0:a]"
        offset = durations[0] - xfade_dur

        for i in range(1, len(styled_clips)):
            out_v = f"[v{i}]" if i < len(styled_clips) - 1 else "[vout]"
            out_a = f"[a{i}]" if i < len(styled_clips) - 1 else "[aout]"
            v_filters.append(f"{cur_v}[{i}:v]xfade=transition=dissolve:duration={xfade_dur}:offset={max(0.1, offset):.3f}{out_v}")
            a_filters.append(f"{cur_a}[{i}:a]acrossfade=d={xfade_dur}{out_a}")
            cur_v = out_v
            cur_a = out_a
            offset += durations[i] - xfade_dur

        subprocess.run(
            [
                "ffmpeg", "-y",
                *inputs,
                "-filter_complex", ";".join(v_filters + a_filters),
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
                "-c:a", "aac", "-b:a", "160k",
                str(merged),
            ],
            check=True,
        )

    # Gentle warm ambient harmonic pad underneath calm voiceover + YouTube -14 LUFS loudness normalization
    final_mp4 = FINAL_DIR / "final_short.mp4"
    pad_expr = (
        "0.018*(sin(2*PI*220*t)+0.7*sin(2*PI*261.63*t)+0.6*sin(2*PI*329.63*t))"
        "*(0.65+0.35*sin(2*PI*0.35*t))"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(merged),
            "-f", "lavfi", "-i", f"aevalsrc={pad_expr}:s=44100",
            "-filter_complex",
            "[0:a][1:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]",
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
            str(final_mp4),
        ],
        check=True,
    )
    print(f"[STAGE 5/6] Final cinematic Short ready -> {final_mp4}")


if __name__ == "__main__":
    run()
