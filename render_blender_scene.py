import sys
import json
import math
import subprocess
from pathlib import Path
import bpy
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def make_mat(name: str, color, roughness=0.35, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if emission > 0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat

def add_beveled_box(name: str, size, loc, mat, bevel_width=0.03):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    bev = obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = bevel_width
    bev.segments = 3
    obj.data.materials.append(mat)
    return obj

def setup_world_and_set(accent_hex: str):
    scene = bpy.context.scene
    engines = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_freestyle = True
    if scene.view_layers:
        scene.view_layers[0].freestyle_settings.crease_angle = math.radians(135)

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.04, 0.06, 0.13, 1.0)
    bg.inputs[1].default_value = 0.85

    r = int(accent_hex[1:3], 16) / 255.0
    g = int(accent_hex[3:5], 16) / 255.0
    b = int(accent_hex[5:7], 16) / 255.0

    # 3D Room Floor & Back Wall
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("FloorMat", (0.08, 0.11, 0.19), roughness=0.35))

    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 2.4, 3.0), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("WallMat", (0.06, 0.09, 0.17), roughness=0.55))

    # Glowing 3D Floating Props
    props = []
    for p_i in range(4):
        px = -1.05 + p_i * 0.70
        pz = 1.15 + (p_i % 2) * 0.48
        bpy.ops.mesh.primitive_cube_add(size=0.22, location=(px, 1.55, pz))
        obj = bpy.context.active_object
        obj.data.materials.append(make_mat(f"PropMat_{p_i}", (r, g, b), roughness=0.2, emission=3.0))
        props.append((obj, px, pz, p_i))

    # 3-Point Studio Lighting
    key = bpy.data.lights.new("Key", type="AREA")
    key.energy = 1900
    key.size = 2.6
    key.color = (1.0, 0.96, 0.90)
    key_obj = bpy.data.objects.new("Key", key)
    bpy.context.collection.objects.link(key_obj)
    key_obj.location = (1.8, -2.2, 2.4)
    key_obj.rotation_euler = (math.radians(60), 0, math.radians(38))

    rim = bpy.data.lights.new("Rim", type="AREA")
    rim.energy = 2800
    rim.size = 2.0
    rim.color = (r, g, b)
    rim_obj = bpy.data.objects.new("Rim", rim)
    bpy.context.collection.objects.link(rim_obj)
    rim_obj.location = (-1.6, 1.5, 2.1)
    rim_obj.rotation_euler = (math.radians(-58), 0, math.radians(-135))

    fill = bpy.data.lights.new("Fill", type="AREA")
    fill.energy = 700
    fill.size = 3.0
    fill.color = (0.65, 0.82, 1.0)
    fill_obj = bpy.data.objects.new("Fill", fill)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.location = (-2.0, -1.8, 1.5)
    fill_obj.rotation_euler = (math.radians(70), 0, math.radians(-45))

    return props

def build_zonked_character(accent_hex: str, gesture: str):
    r = int(accent_hex[1:3], 16) / 255.0
    g = int(accent_hex[3:5], 16) / 255.0
    b = int(accent_hex[5:7], 16) / 255.0

    skin_mat = make_mat("Skin", (0.96, 0.76, 0.58), roughness=0.4)
    hoodie_mat = make_mat("Hoodie", (0.12, 0.14, 0.22), roughness=0.45)
    stripe_mat = make_mat("AccentStripe", (r, g, b), roughness=0.3, emission=0.4)
    pants_mat = make_mat("Pants", (0.07, 0.08, 0.12), roughness=0.5)
    hair_mat = make_mat("Hair", (0.09, 0.07, 0.06), roughness=0.45)
    eye_white = make_mat("EyeWhite", (0.98, 0.98, 1.0), roughness=0.15)
    pupil_mat = make_mat("Pupil", (0.03, 0.03, 0.05), roughness=0.1)

    root = bpy.data.objects.new("CharRoot", None)
    bpy.context.collection.objects.link(root)

    # Legs & Torso
    leg_l = add_beveled_box("LegL", (0.20, 0.22, 0.62), (-0.12, 0, 0.31), pants_mat, 0.025)
    leg_r = add_beveled_box("LegR", (0.20, 0.22, 0.62), (0.12, 0, 0.31), pants_mat, 0.025)
    torso = add_beveled_box("Torso", (0.48, 0.28, 0.62), (0, 0, 0.93), hoodie_mat, 0.035)
    stripe = add_beveled_box("Stripe", (0.50, 0.29, 0.09), (0, 0, 0.96), stripe_mat, 0.015)
    for part in (leg_l, leg_r, torso, stripe):
        part.parent = root

    # Head Pivot & Stylized Block Head
    head_pivot = bpy.data.objects.new("HeadPivot", None)
    bpy.context.collection.objects.link(head_pivot)
    head_pivot.location = (0, 0, 1.26)
    head_pivot.parent = root

    head = add_beveled_box("Head", (0.46, 0.44, 0.44), (0, 0, 0.24), skin_mat, 0.055)
    hair_top = add_beveled_box("HairTop", (0.50, 0.48, 0.14), (0, 0.01, 0.44), hair_mat, 0.04)
    hair_back = add_beveled_box("HairBack", (0.49, 0.12, 0.34), (0, 0.20, 0.28), hair_mat, 0.03)
    head.parent = head_pivot
    hair_top.parent = head_pivot
    hair_back.parent = head_pivot

    # Expressive Eyes & Eyebrows
    eye_scale_z = 1.25 if gesture == "reacting" else 1.0
    eyes = []
    for side, ex in [("L", -0.10), ("R", 0.10)]:
        ew = add_beveled_box(f"EyeW_{side}", (0.09, 0.04, 0.10 * eye_scale_z), (ex, -0.215, 0.25), eye_white, 0.01)
        ep = add_beveled_box(f"Pupil_{side}", (0.048, 0.045, 0.062 * eye_scale_z), (ex, -0.222, 0.25), pupil_mat, 0.008)
        brow_tilt = math.radians(14 if side == "L" else -14) if gesture in ("reacting", "thoughtful") else 0.0
        eb = add_beveled_box(f"Brow_{side}", (0.11, 0.045, 0.028), (ex, -0.222, 0.33), hair_mat, 0.006)
        eb.rotation_euler.y = brow_tilt
        for e_part in (ew, ep, eb):
            e_part.parent = head_pivot
        eyes.append((ew, ep))

    # Mouth expression
    mouth_w = 0.11 if gesture == "reacting" else 0.14
    mouth_h = 0.075 if gesture == "reacting" else 0.032
    mouth = add_beveled_box("Mouth", (mouth_w, 0.04, mouth_h), (0, -0.218, 0.13), pupil_mat, 0.008)
    mouth.parent = head_pivot

    # Articulated Arms (pivoted at shoulders)
    arm_l_pivot = bpy.data.objects.new("ArmLPivot", None)
    arm_r_pivot = bpy.data.objects.new("ArmRPivot", None)
    bpy.context.collection.objects.link(arm_l_pivot)
    bpy.context.collection.objects.link(arm_r_pivot)
    arm_l_pivot.location = (-0.33, 0, 1.18)
    arm_r_pivot.location = (0.33, 0, 1.18)
    arm_l_pivot.parent = root
    arm_r_pivot.parent = root

    arm_l = add_beveled_box("ArmL", (0.15, 0.16, 0.44), (0, 0, -0.20), hoodie_mat, 0.025)
    hand_l = add_beveled_box("HandL", (0.14, 0.15, 0.13), (0, 0, -0.45), skin_mat, 0.025)
    arm_l.parent = arm_l_pivot
    hand_l.parent = arm_l_pivot

    arm_r = add_beveled_box("ArmR", (0.15, 0.16, 0.44), (0, 0, -0.20), hoodie_mat, 0.025)
    hand_r = add_beveled_box("HandR", (0.14, 0.15, 0.13), (0, 0, -0.45), skin_mat, 0.025)
    arm_r.parent = arm_r_pivot
    hand_r.parent = arm_r_pivot

    return root, head_pivot, arm_l_pivot, arm_r_pivot, eyes, mouth

def setup_camera(total_frames: int, scene_idx: int):
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 48
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    shots = [
        (Vector((0.16, -1.32, 1.38)), Vector((-0.10, -1.14, 1.42)), Vector((0.0, 0.0, 1.34))),
        (Vector((-0.24, -1.52, 1.30)), Vector((0.14, -1.32, 1.35)), Vector((0.0, 0.0, 1.26))),
        (Vector((0.0, -1.15, 1.44)), Vector((0.08, -1.04, 1.46)), Vector((0.0, 0.0, 1.40))),
        (Vector((0.26, -1.48, 1.26)), Vector((-0.16, -1.28, 1.34)), Vector((0.0, 0.0, 1.26))),
    ]
    start_loc, end_loc, target = shots[scene_idx % len(shots)]
    for f, loc in [(1, start_loc), (total_frames, end_loc)]:
        cam_obj.location = loc
        direction = target - loc
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cam_obj.keyframe_insert(data_path="location", frame=f)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)

def render_scene(cfg_path: str, out_mp4: str):
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    duration = float(cfg["duration"])
    fps = int(cfg.get("fps", 24))
    total_frames = max(12, int(duration * fps))
    scene_idx = int(cfg.get("scene_idx", 0))
    gesture = cfg.get("gesture", "talking")
    accent = cfg.get("accent", "#00e5ff")
    caption = cfg.get("caption", "")

    clear_scene()
    props = setup_world_and_set(accent)
    root, head_p, arm_l, arm_r, eyes, mouth = build_zonked_character(accent, gesture)
    setup_camera(total_frames, scene_idx)

    frames_dir = Path(cfg_path).with_name(Path(cfg_path).stem + "_frames")
    frames_dir.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    scene.render.fps = fps
    for i in range(total_frames):
        t = i / fps
        # Energetic body bounce, head talk motion, and arm acting
        root.location.z = abs(math.sin(t * 5.0)) * 0.025
        head_p.rotation_euler = (
            math.sin(t * 6.5) * 0.08,
            math.cos(t * 3.2) * 0.07,
            math.sin(t * 2.5) * 0.12,
        )
        # Talking mouth movement + periodic eye blink
        mouth.scale.z = 0.6 + abs(math.sin(t * 14.0)) * 0.9
        blink = 0.12 if (i % 65) in (0, 1, 2) else 1.0
        for ew, ep in eyes:
            ew.scale.z = blink
            ep.scale.z = blink

        if gesture == "reacting":
            arm_l.rotation_euler = (math.radians(-115) + math.sin(t * 8) * 0.15, math.radians(-18), 0)
            arm_r.rotation_euler = (math.radians(-115) - math.sin(t * 8) * 0.15, math.radians(18), 0)
        elif gesture == "pointing":
            arm_l.rotation_euler = (math.sin(t * 4) * 0.15, math.radians(-8), 0)
            arm_r.rotation_euler = (math.radians(-95) + math.sin(t * 7) * 0.12, math.radians(10), 0)
        elif gesture == "thoughtful":
            arm_l.rotation_euler = (math.radians(-20), math.radians(-10), 0)
            arm_r.rotation_euler = (math.radians(-105), math.radians(35), math.radians(20))
        else:
            arm_l.rotation_euler = (math.radians(-55) + math.sin(t * 7.5) * 0.28, math.radians(-14), 0)
            arm_r.rotation_euler = (math.radians(-55) - math.sin(t * 7.5) * 0.28, math.radians(14), 0)

        for obj, px, pz, p_i in props:
            obj.location.z = pz + math.sin(t * 3.0 + p_i) * 0.08
            obj.rotation_euler.z = t * 1.4 + p_i

        scene.frame_set(i + 1)
        scene.render.filepath = str(frames_dir / f"frame_{i:04d}.png")
        bpy.ops.render.render(write_still=True)

    raw_3d = Path(cfg_path).with_name(Path(cfg_path).stem + "_3d.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-i", str(frames_dir / "frame_%04d.png"),
            "-vf", "scale=1080:1920:flags=lanczos",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "veryfast",
            str(raw_3d),
        ],
        check=True,
    )

    srt_overlay = Path(cfg_path).with_suffix(".srt")
    words = caption.split()
    chunks = [" ".join(words[k:k+3]) for k in range(0, len(words), 3)] or [caption]
    step = duration / len(chunks)
    lines = []
    for idx_c, ch in enumerate(chunks):
        s_t = idx_c * step
        e_t = (idx_c + 1) * step
        def fmt(sec):
            ms = int(round(sec * 1000))
            h, rem = divmod(ms, 3600000)
            m, rem = divmod(rem, 60000)
            s, ms = divmod(rem, 1000)
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
        lines.append(f"{idx_c+1}\n{fmt(s_t)} --> {fmt(e_t)}\n{ch}\n")
    srt_overlay.write_text("\n".join(lines), encoding="utf-8")

    style = (
        "FontName=Noto Sans Devanagari,FontSize=15,Bold=1,"
        "PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,"
        "BackColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,"
        "Alignment=2,MarginV=55,MarginL=24,MarginR=24"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(raw_3d),
            "-vf", f"subtitles={srt_overlay}:force_style='{style}'",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            out_mp4,
        ],
        check=True,
    )

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    render_scene(args[0], args[1])
