import sys
import json
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path("03_3d_world_builder").resolve()))
from build_3d_sets import build_scene_html

SCRIPT_FILE = Path("workspace/01_script.json")
AUDIO_DIR = Path("workspace/02_audio")
WORLD_DIR = Path("workspace/03_world")
CLIPS_DIR = Path("workspace/04_clips")
CLIPS_DIR.mkdir(parents=True, exist_ok=True)

def audio_duration(mp3_path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3_path)],
        text=True,
    ).strip()
    return max(1.0, float(out))

def run() -> None:
    plan = json.loads(SCRIPT_FILE.read_text(encoding="utf-8"))
    scenes = plan["scenes"]
    fps = 24
    print(f"[STAGE 4/6] Rendering {len(scenes)} 3D Three.js stickman scenes at {fps} FPS...")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"],
        )
        page = browser.new_page(viewport={"width": 540, "height": 960})

        for idx, scene in enumerate(scenes):
            dur = audio_duration(AUDIO_DIR / f"scene_{idx}.mp3")
            total_frames = max(12, int(dur * fps))
            html_path = WORLD_DIR / f"scene_{idx}.html"
            build_scene_html(scene, html_path)

            page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
            page.wait_for_function("typeof window.renderAtTime === 'function'")

            raw_mp4 = CLIPS_DIR / f"raw_{idx}.mp4"
            ffmpeg = subprocess.Popen(
                [
                    "ffmpeg", "-y",
                    "-f", "image2pipe",
                    "-vcodec", "png",
                    "-r", str(fps),
                    "-i", "-",
                    "-vf", "scale=1080:1920:flags=lanczos",
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-preset", "veryfast",
                    str(raw_mp4),
                ],
                stdin=subprocess.PIPE,
            )

            for f in range(total_frames):
                t = f / fps
                page.evaluate(f"window.renderAtTime({t:.4f}, {dur:.4f})")
                png_bytes = page.screenshot(type="png")
                ffmpeg.stdin.write(png_bytes)

            ffmpeg.stdin.close()
            ffmpeg.wait()
            if ffmpeg.returncode != 0:
                raise RuntimeError(f"FFmpeg failed encoding scene {idx}")
            print(f"[STAGE 4/6] Rendered {raw_mp4.name} ({dur:.1f}s)")

        browser.close()

    print("[STAGE 4/6] All 3D stickman clips saved in workspace/04_clips/")

if __name__ == "__main__":
    run()
