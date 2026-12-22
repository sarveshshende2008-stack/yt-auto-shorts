import sys
import json
import math
import subprocess
from pathlib import Path
import bpy
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def find_fbx(keyword: str) -> Path:
    files = sorted(Path(".").glob("*.fbx"))
    for f in files:
        if keyword.lower() in f.name.lower():
            return f
    if not files:
        raise FileNotFoundError("No .fbx files found in repository root")
    return files[0]

def setup_world_and_lights(accent_hex: str):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.02, 0.03, 0.06, 1.0)
    bg.inputs[1].default_value = 1.0

    r = int(accent_hex[1:3], 16) / 255.0
    g = int(accent_hex[3:5], 16) / 255.0
    b = int(accent_hex[5:7], 16) / 255.0

    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.25, depth=0.05, location=(0, 1.4, 1.35), rotation=(math.radians(90), 0, 0))
    ring = bpy.context.active_object
    mat = bpy.data.materials.new("RingMat")
    mat.diffuse_color = (r, g, b, 1.0)
    ring.data.materials.append(mat)

def import_fbx_clean(fbx_path: Path):
    from types import SimpleNamespace
    import sys
    for mod_path in ["/usr/lib/blender/scripts/addons_core", "/usr/share/blender/scripts/addons_core"]:
        if mod_path not in sys.path:
            sys.path.append(mod_path)
    from io_scene_fbx import import_fbx
    op = SimpleNamespace(
        filepath=str(fbx_path.resolve()),
        directory=str(fbx_path.parent.resolve()),
        files=[SimpleNamespace(name=fbx_path.name)],
        report=lambda *a, **kw: None,
    )
    import_fbx.load(
        op,
        bpy.context,
        filepath=str(fbx_path.resolve()),
        use_manual_orientation=False,
        global_scale=1.0,
        bake_space_transform=False,
        use_custom_normals=True,
        use_image_search=True,
        use_alpha_decals=False,
        decal_offset=0.0,
        use_anim=True,
        anim_offset=1.0,
        use_subsurf=False,
        use_custom_props=True,
        use_custom_props_enum_as_string=True,
        ignore_leaf_bones=False,
        force_connect_children=False,
        automatic_bone_orientation=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        use_prepost_rot=True,
        axis_forward="-Z",
        axis_up="Y",
    )

def load_character_with_action(action_keyword: str):
    skin_fbx = find_fbx("reacting")
    import_fbx_clean(skin_fbx)

    armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not armatures:
        raise RuntimeError("No armature found in skin FBX")
    main_arm = armatures[0]

    anim_fbx = find_fbx(action_keyword)
    if anim_fbx.resolve() != skin_fbx.resolve():
        before = set(bpy.context.scene.objects)
        import_fbx_clean(anim_fbx)
        added = [o for o in bpy.context.scene.objects if o not in before]
        anim_arms = [o for o in added if o.type == "ARMATURE"]
        if anim_arms and anim_arms[0].animation_data and anim_arms[0].animation_data.action:
            new_act = anim_arms[0].animation_data.action.copy()
            if not main_arm.animation_data:
                main_arm.animation_data_create()
            main_arm.animation_data.action = new_act
        for obj in added:
            bpy.data.objects.remove(obj, do_unlink=True)

    bpy.context.view_layer.update()
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name != "Cylinder"]
    for m in meshes:
        for slot in m.material_slots:
            if slot.material and slot.material.use_nodes:
                bsdf = slot.material.node_tree.nodes.get("Principled BSDF")
                if bsdf:
                    slot.material.diffuse_color = bsdf.inputs["Base Color"].default_value

    min_z, max_z = 999.0, -999.0
    for m in meshes:
        for v in m.bound_box:
            w = m.matrix_world @ Vector(v)
            min_z = min(min_z, w.z)
            max_z = max(max_z, w.z)
    height = max(0.01, max_z - min_z)
    scale_factor = 1.75 / height
    main_arm.scale = (
        main_arm.scale.x * scale_factor,
        main_arm.scale.y * scale_factor,
        main_arm.scale.z * scale_factor,
    )
    bpy.context.view_layer.update()
    main_arm.location.z -= min_z * scale_factor
    return main_arm

def setup_camera(total_frames: int, scene_idx: int):
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 42
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    side = 1 if scene_idx % 2 == 0 else -1
    start_loc = Vector((0.28 * side, -2.55, 1.18))
    end_loc = Vector((-0.24 * side, -2.20, 1.24))

    for f, loc in [(1, start_loc), (total_frames, end_loc)]:
        cam_obj.location = loc
        direction = Vector((0.0, 0.0, 1.12)) - loc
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
    setup_world_and_lights(accent)
    arm = load_character_with_action(gesture)
    setup_camera(total_frames, scene_idx)

    act_len = 60
    if arm.animation_data and arm.animation_data.action:
        fr = arm.animation_data.action.frame_range
        act_len = max(10, int(fr[1] - fr[0]))

    frames_dir = Path(cfg_path).with_name(Path(cfg_path).stem + "_frames")
    frames_dir.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    scene.render.fps = fps
    for i in range(total_frames):
        scene.frame_set(1 + (i % act_len))
        scene.render.filepath = str(frames_dir / f"frame_{i:04d}.png")
        bpy.ops.render.render(write_still=True)

    raw_3d = Path(cfg_path).with_name(Path(cfg_path).stem + "_3d.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-i", str(frames_dir / "frame_%04d.png"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "veryfast",
            str(raw_3d),
        ],
        check=True,
    )

    srt_overlay = Path(cfg_path).with_suffix(".srt")
    words = caption.split()
    chunks = [" ".join(words[k:k+4]) for k in range(0, len(words), 4)] or [caption]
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
        "FontName=Noto Sans Devanagari,FontSize=14,Bold=1,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
        "BackColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,"
        "Alignment=2,MarginV=58,MarginL=24,MarginR=24"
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
