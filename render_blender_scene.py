import sys
import json
import math
import subprocess
from pathlib import Path
from types import SimpleNamespace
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

def import_fbx_clean(fbx_path: Path):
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

def make_mat(name: str, color, roughness=0.45, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if emission > 0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat

def setup_world_and_set(accent_hex: str):
    scene = bpy.context.scene
    engines = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.04, 0.06, 0.12, 1.0)
    bg.inputs[1].default_value = 0.8

    r = int(accent_hex[1:3], 16) / 255.0
    g = int(accent_hex[3:5], 16) / 255.0
    b = int(accent_hex[5:7], 16) / 255.0

    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("FloorMat", (0.08, 0.11, 0.19), roughness=0.35))

    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 2.4, 3.0), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("WallMat", (0.06, 0.09, 0.16), roughness=0.6))

    props = []
    for p_i in range(4):
        px = -1.1 + p_i * 0.75
        pz = 1.05 + (p_i % 2) * 0.55
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.14, location=(px, 1.55, pz))
        obj = bpy.context.active_object
        obj.data.materials.append(make_mat(f"PropMat_{p_i}", (r, g, b), roughness=0.2, emission=2.8))
        props.append((obj, px, pz, p_i))

    key = bpy.data.lights.new("Key", type="AREA")
    key.energy = 1800
    key.size = 2.5
    key.color = (1.0, 0.96, 0.90)
    key_obj = bpy.data.objects.new("Key", key)
    bpy.context.collection.objects.link(key_obj)
    key_obj.location = (1.8, -2.2, 2.3)
    key_obj.rotation_euler = (math.radians(62), 0, math.radians(38))

    rim = bpy.data.lights.new("Rim", type="AREA")
    rim.energy = 2600
    rim.size = 2.0
    rim.color = (r, g, b)
    rim_obj = bpy.data.objects.new("Rim", rim)
    bpy.context.collection.objects.link(rim_obj)
    rim_obj.location = (-1.6, 1.5, 2.1)
    rim_obj.rotation_euler = (math.radians(-58), 0, math.radians(-135))

    fill = bpy.data.lights.new("Fill", type="AREA")
    fill.energy = 650
    fill.size = 3.0
    fill.color = (0.65, 0.80, 1.0)
    fill_obj = bpy.data.objects.new("Fill", fill)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.location = (-2.0, -1.8, 1.5)
    fill_obj.rotation_euler = (math.radians(70), 0, math.radians(-45))

    return props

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
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == main_arm]
    if not meshes:
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and "Plane" not in o.name and "Icosphere" not in o.name]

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
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    shots = [
        (Vector((0.18, -1.35, 1.38)), Vector((-0.12, -1.15, 1.42)), Vector((0.0, 0.0, 1.36))),
        (Vector((-0.25, -1.55, 1.32)), Vector((0.15, -1.35, 1.36)), Vector((0.0, 0.0, 1.30))),
        (Vector((0.0, -1.18, 1.45)), Vector((0.08, -1.05, 1.47)), Vector((0.0, 0.0, 1.43))),
        (Vector((0.28, -1.50, 1.28)), Vector((-0.18, -1.30, 1.35)), Vector((0.0, 0.0, 1.30))),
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
        t = i / fps
        for obj, px, pz, p_i in props:
            obj.location.z = pz + math.sin(t * 3.0 + p_i) * 0.08
            obj.rotation_euler.z = t * 1.4 + p_i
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
