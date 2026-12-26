import subprocess

STAGES = [
    ("Stage 1: Topic & Escalation Script", "01_topic_and_script/generate_script.py"),
    ("Stage 2: Locked Calm Voiceover", "02_locked_voice/generate_voice.py"),
    ("Stage 3: 3D World Builder Check", "03_3d_world_builder/build_3d_sets.py"),
    ("Stage 4: 3D Stickman Renderer", "04_stickman_animator/render_threejs.py"),
    ("Stage 5: Video Editor & Captions", "05_editor_and_captions/edit_video.py"),
    ("Stage 6: YouTube Shorts Upload", "06_youtube_upload/upload_youtube.py"),
]

def main() -> None:
    for label, script_path in STAGES:
        print(f"\n========== {label} ==========")
        subprocess.run(["python", script_path], check=True)
    print("\n========== ALL 6 STAGES COMPLETED! ==========")

if __name__ == "__main__":
    main()
