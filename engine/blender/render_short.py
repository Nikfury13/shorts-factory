"""Shorts Factory 3D renderer (Blender, Cycles CPU).

Called by scripts/blender_renderer.py. Builds one physically-lit 3D shot per
narration scene, renders each as a short clip, and lets FFmpeg cross-dissolve
those clips into a silent master. No external asset downloads are required.
"""
import bpy
import json
import math
import os
import random
import subprocess
import glob
import sys
from mathutils import Vector

# Blender CLI: blender --background --python render_short.py -- spec.json timeline.json out_dir
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(ARGS) != 3:
    raise SystemExit("usage: blender --background --python render_short.py -- spec.json timeline.json out_dir")
SPEC_PATH, TIMELINE_PATH, OUT_DIR = ARGS
with open(SPEC_PATH, "r", encoding="utf-8") as f:
    SPEC = json.load(f)
with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
    TIMELINE = json.load(f)
os.makedirs(OUT_DIR, exist_ok=True)

FPS = int(os.environ.get("BLENDER_FPS", "30"))
RES_X = int(os.environ.get("BLENDER_RES_X", "720"))
RES_Y = int(os.environ.get("BLENDER_RES_Y", "1280"))
SAMPLES = int(os.environ.get("BLENDER_SAMPLES", "16"))
SEED_BASE = int(SPEC.get("seed", 2026))

def frame_at(seconds):
    """Round scene handles upward so FFmpeg always has the full xfade overlap."""
    return max(2, int(math.ceil(float(seconds) * FPS)))

# ---------- reusable scene / material helpers ----------
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.materials, bpy.data.curves, bpy.data.meshes, bpy.data.cameras, bpy.data.lights):
        for item in list(datablocks):
            if item.users == 0:
                datablocks.remove(item)


def rgba(hex_value, fallback=(0.04, 0.56, 0.85, 1.0)):
    if not isinstance(hex_value, str):
        return fallback
    h = hex_value.strip().lstrip('#')
    if len(h) not in (6, 8):
        return fallback
    try:
        vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        return (vals[0], vals[1], vals[2], int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0)
    except Exception:
        return fallback


def principled(name, color, metallic=0.0, roughness=0.38, transmission=0.0, emission=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = color
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        # Blender 3.x/4.x changed the socket label once; support both.
        for socket in ("Transmission", "Transmission Weight"):
            if socket in bsdf.inputs:
                bsdf.inputs[socket].default_value = transmission
                break
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = color
        elif "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = color
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission
        if transmission > 0.01:
            if hasattr(mat, "surface_render_method"):
                try: mat.surface_render_method = 'DITHERED'
                except Exception: pass
            if hasattr(mat, "blend_method"):
                try: mat.blend_method = 'BLEND'
                except Exception: pass
    return mat


def emission_mat(name, color, strength=1.0):
    return principled(name, color, roughness=0.35, emission=strength)


def assign(obj, mat):
    if mat:
        obj.data.materials.append(mat)
    return obj


def smooth(obj):
    if obj.type == 'MESH':
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def bevel(obj, width=0.06, segments=3):
    if obj.type == 'MESH':
        mod = obj.modifiers.new("Soft machined edges", 'BEVEL')
        mod.width = width
        mod.segments = segments
        mod.limit_method = 'ANGLE'
        obj.modifiers.new("Weighted corner normals", 'WEIGHTED_NORMAL')
    return obj


def cube(name, loc, scale, mat, bevel_width=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, mat)
    if bevel_width:
        bevel(obj, bevel_width, 4)
    return obj


def uv_sphere(name, loc, radius, mat, segments=32, rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=radius, location=loc)
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    smooth(obj)
    return obj


def cylinder(name, loc, radius, depth, mat, vertices=48, rotation=None, bevel_width=0.025):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc, rotation=rotation or (0, 0, 0))
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    smooth(obj)
    if bevel_width:
        bevel(obj, bevel_width, 3)
    return obj


def cone(name, loc, r1, r2, depth, mat, vertices=48, rotation=None):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rotation or (0, 0, 0))
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    smooth(obj)
    bevel(obj, 0.018, 2)
    return obj


def torus(name, loc, major, minor, mat, rotation=None):
    bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=12, location=loc, major_radius=major, minor_radius=minor, rotation=rotation or (0, 0, 0))
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    smooth(obj)
    return obj


def cylinder_between(name, a, b, radius, mat, vertices=24):
    va, vb = Vector(a), Vector(b)
    direction = vb - va
    obj = cylinder(name, (va + vb) / 2, radius, direction.length, mat, vertices=vertices, bevel_width=0.01)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = direction.to_track_quat('Z', 'Y')
    return obj


def lathe(name, profile, mat, segments=64):
    verts, faces = [], []
    for radius, z in profile:
        for i in range(segments):
            a = 2 * math.pi * i / segments
            verts.append((radius * math.cos(a), radius * math.sin(a), z))
    rings = len(profile)
    for j in range(rings - 1):
        for i in range(segments):
            a = j * segments + i
            b = j * segments + (i + 1) % segments
            c = (j + 1) * segments + (i + 1) % segments
            d = (j + 1) * segments + i
            faces.append((a, b, c, d))
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    smooth(obj)
    return obj


def add_text_camera(name, text, camera, x, y, z=-7.8, size=0.16, color=(1, 1, 1, 1), align='CENTER', outline=True):
    if not text:
        return None
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font = None
    if os.path.exists(font_path):
        try: font = bpy.data.fonts.load(font_path)
        except Exception: font = None
    def make(label, scale, material, depth):
        cu = bpy.data.curves.new(name + "Curve", type='FONT')
        cu.body = str(label)[:80]
        cu.size = size * scale
        cu.align_x = align
        cu.align_y = 'CENTER'
        cu.extrude = 0.001
        if font: cu.font = font
        ob = bpy.data.objects.new(name, cu)
        bpy.context.collection.objects.link(ob)
        ob.parent = camera
        ob.location = (x, y, z + depth)
        ob.rotation_euler = (0, 0, 0)
        assign(ob, material)
        return ob
    dark = emission_mat(name + " outline", (0.008, 0.012, 0.022, 1), 0.15)
    main = emission_mat(name + " text", color, 0.8)
    if outline:
        make(text, 1.12, dark, -0.012)
    return make(text, 1.0, main, 0.0)


def set_parented_text(name, body, cam, x, y, size=0.16, color=(1, 1, 1, 1), align='CENTER'):
    # Camera-space type stays fixed while the 3D camera moves.
    return add_text_camera(name, body, cam, x, y, size=size, color=color, align=align)


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def add_area(name, loc, power, color, size, target=(0, 0, 1.8)):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy = power
    data.color = color[:3]
    data.shape = 'DISK'
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    look_at(obj, target)
    return obj


def setup_render(scene, bg, frame_count):
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = SAMPLES
    denoise_setting = os.environ.get("BLENDER_DENOISE", "1").strip().lower()
    scene.cycles.use_denoising = denoise_setting not in ("0", "false", "off", "no")
    scene.cycles.device = 'CPU'
    print("[3D] Cycles denoising:", "enabled" if scene.cycles.use_denoising else "disabled", flush=True)
    if hasattr(scene.cycles, "use_adaptive_sampling"):
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.025
    scene.render.resolution_x = RES_X
    scene.render.resolution_y = RES_Y
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = max(2, frame_count)
    # Blender 5.2 removed the legacy FFMPEG value from ImageFormatSettings.
    # Render PNG frame sequences and encode each scene using the system FFmpeg.
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.filepath = os.path.join(OUT_DIR, "frame_####")
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("World") if not bpy.data.worlds else bpy.data.worlds[0]
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (*bg[:3], 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.55
    scene.render.use_file_extension = True
    scene.render.image_settings.color_depth = '8'
    # Color management / denoising stability.
    scene.cycles.preview_samples = 8
    try: scene.render.threads_mode = 'FIXED'; scene.render.threads = int(os.environ.get("BLENDER_THREADS", "2"))
    except Exception: pass


def setup_compositor(scene, glow=False):
    # Blender 5.x stores compositor trees as node-group datablocks;
    # Scene.node_tree and the legacy Composite output node were removed.
    old_tree = getattr(scene, "compositing_node_group", None)
    if old_tree is not None:
        scene.compositing_node_group = None
        try:
            bpy.data.node_groups.remove(old_tree)
        except Exception:
            pass
    nt = bpy.data.node_groups.new("Shorts Compositor", "CompositorNodeTree")
    scene.compositing_node_group = nt
    rl = nt.nodes.new("CompositorNodeRLayers")
    output = nt.nodes.new("NodeGroupOutput")
    nt.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    if glow:
        glare = nt.nodes.new("CompositorNodeGlare")
        glare.glare_type = "FOG_GLOW"
        glare.quality = "MEDIUM"
        glare.threshold = 1.2
        glare.size = 7
        nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
        nt.links.new(output.inputs["Image"], glare.outputs["Image"])
    else:
        nt.links.new(output.inputs["Image"], rl.outputs["Image"])


def make_camera(scene, mode, duration):
    data = bpy.data.cameras.new("Cinematic Camera")
    cam = bpy.data.objects.new("Cinematic Camera", data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    target = bpy.data.objects.new("Camera Target", None)
    bpy.context.collection.objects.link(target)
    target.empty_display_type = 'SPHERE'
    target.empty_display_size = 0.08
    con = cam.constraints.new(type='TRACK_TO')
    con.target = target
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    mode = mode or 'push'
    base = Vector((8.6, -15.5, 7.0))
    if mode == 'macro':
        base = Vector((5.6, -10.4, 4.7))
    elif mode == 'wide':
        base = Vector((11.4, -20.6, 8.8))
    center = Vector((0, 0, 2.15))
    if mode in ('orbit', 'orbit_left', 'orbit_right'):
        sign = -1 if mode == 'orbit_left' else 1
        for frame, angle in ((1, -0.16 * sign), (frame_at(duration), 0.22 * sign)):
            a = angle
            cam.location = (base.x * math.cos(a) - base.y * math.sin(a), base.x * math.sin(a) + base.y * math.cos(a), base.z)
            cam.keyframe_insert(data_path='location', frame=frame)
            target.location = center
            target.keyframe_insert(data_path='location', frame=frame)
    else:
        start = base.copy()
        end = base.copy()
        if mode == 'push':
            start *= 1.08; end *= 0.91
        elif mode == 'pull':
            start *= 0.92; end *= 1.10
        elif mode == 'pan_left':
            start.x += 0.7; end.x -= 0.7
        elif mode == 'pan_right':
            start.x -= 0.7; end.x += 0.7
        elif mode == 'tilt_up':
            start.z -= 0.7; end.z += 0.7
        elif mode == 'tilt_down':
            start.z += 0.7; end.z -= 0.7
        elif mode == 'handheld':
            start.x += 0.08; end.x -= 0.08
        elif mode in ('locked', 'macro', 'wide'):
            start = base.copy(); end = base.copy()
        elif mode == 'top_down':
            start = Vector((0.0, -0.1, 12.5)); end = start.copy()
        else:
            start = base.copy(); end = base.copy()
        for frame, loc in ((1, start), (frame_at(duration), end)):
            cam.location = loc
            cam.keyframe_insert(data_path='location', frame=frame)
            target.location = center
            target.keyframe_insert(data_path='location', frame=frame)
    # Slightly vary focal length for a natural lens push.
    if mode == 'push':
        data.lens = 58; data.keyframe_insert(data_path='lens', frame=1)
        data.lens = 66; data.keyframe_insert(data_path='lens', frame=frame_at(duration))
    elif mode == 'pull':
        data.lens = 68; data.keyframe_insert(data_path='lens', frame=1)
        data.lens = 57; data.keyframe_insert(data_path='lens', frame=frame_at(duration))
    elif mode == 'macro':
        data.lens = 82
    elif mode == 'wide':
        data.lens = 42
    elif mode == 'top_down':
        data.lens = 54
    # Keyframes use Blender's default BEZIER interpolation. Avoid direct
    # Action.fcurves access: Blender 5.2 uses layered/slotted Actions.
    return cam, target


def make_stage(bg, mats):
    floor = principled("Satin stage", (0.10, 0.13, 0.17, 1), roughness=0.6)
    cube("Ground", (0, 0, -0.28), (200, 200, 0.5), floor, 0)
    # Soft gradient is provided by world + a large emissive backdrop.
    backmat = emission_mat("Backdrop", (*bg[:3], 1), 0.55)
    cube("Backdrop", (0, 22, 10), (200, 0.2, 40), backmat, 0)
    add_area("Key softbox", (4, -7, 9), 1250, (1.0, 0.91, 0.80), 7)
    add_area("Cool fill", (-6, -4, 5), 850, (0.55, 0.78, 1.0), 6)
    add_area("Rim strip", (1, 4, 8), 1600, (0.48, 0.78, 1.0), 5)
    add_area("Front strip", (-1, -8, 3.5), 280, (1, 1, 1), 4)


def make_wood_table():
    wood = principled("Walnut wood", (0.18, 0.075, 0.032, 1), roughness=0.42)
    # Add restrained procedural grain.
    nodes = wood.node_tree.nodes
    links = wood.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    noise = nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 4.0; noise.inputs['Detail'].default_value = 3.0
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.22; ramp.color_ramp.elements[0].color = (0.055, 0.022, 0.01, 1)
    ramp.color_ramp.elements[1].position = 0.78; ramp.color_ramp.elements[1].color = (0.34, 0.15, 0.055, 1)
    links.new(noise.outputs['Fac'], ramp.inputs['Fac']); links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    cube("Tabletop", (0, 0, 0.08), (5.9, 3.7, 0.22), wood, 0.1)
    leg = principled("Table leg wood", (0.12, 0.045, 0.018, 1), roughness=0.52)
    for x in (-2.45, 2.45):
        for y in (-1.35, 1.35):
            cube("Table leg", (x, y, -1.45), (0.25, 0.28, 3.0), leg, 0.07)
    # Wood crossbars add depth in portrait compositions.
    cube("Table apron", (0, 0.0, -0.22), (4.8, 0.18, 0.42), leg, 0.04)
    return wood

# ---------- object library ----------
def build_bottle(sc, mats, duration):
    glass = principled("Blue clear bottle glass", (0.17, 0.56, 0.86, 1), metallic=0.12, roughness=0.075, transmission=0.78)
    glass_bsdf = glass.node_tree.nodes.get("Principled BSDF")
    if glass_bsdf and 'IOR' in glass_bsdf.inputs: glass_bsdf.inputs['IOR'].default_value = 1.46
    liquid_color = rgba(sc.get('liquid_color'), (0.018, 0.28, 0.74, 1))
    liquid = principled("Liquid", liquid_color, metallic=0.02, roughness=0.13, transmission=0.2)
    capmat = principled("Matte black cap", (0.018, 0.025, 0.035, 1), roughness=0.28)
    rim = principled("Glass rim highlight", (0.46, 0.78, 0.98, 1), metallic=0.3, roughness=0.14)
    # A thick-walled lathed shell with an open neck under the cap.
    profile = [(0.0, 0.13), (0.52, 0.13), (0.61, 0.19), (0.64, 0.34),
               (0.64, 3.06), (0.61, 3.25), (0.50, 3.42), (0.30, 3.57),
               (0.285, 3.90), (0.30, 3.98), (0.255, 4.02)]
    shell = lathe("Unbreakable bottle", profile, glass, 72)
    shell.location.z = 0.06
    solid = shell.modifiers.new("Glass wall thickness", 'SOLIDIFY'); solid.thickness = 0.045; solid.offset = -0.2
    shell.modifiers.new("Bottle normals", 'WEIGHTED_NORMAL')
    # Inner water fill: height responds to the per-shot fill parameter.
    fill = max(0.02, min(1.0, float(sc.get('fill', 0.25))))
    h = 2.72 * fill
    body_bottom = 0.34
    liq = cylinder("Liquid volume", (0, 0, body_bottom + h / 2 + 0.06), 0.555, h, liquid, vertices=72, bevel_width=0.035)
    # Gentle rounded surface, thin bright meniscus.
    surf = cylinder("Liquid surface", (0, 0, body_bottom + h + 0.06), 0.545, 0.035, principled("Liquid meniscus", (0.12, 0.58, 0.95, 1), roughness=0.12, transmission=0.18), vertices=72, bevel_width=0.02)
    neck = cylinder("Neck collar", (0, 0, 4.10), 0.32, 0.16, rim, vertices=72, bevel_width=0.025)
    cap = cylinder("Bottle cap", (0, 0, 4.27), 0.335, 0.30, capmat, vertices=72, bevel_width=0.035)
    cap_top = cylinder("Cap top", (0, 0, 4.43), 0.29, 0.035, capmat, vertices=72, bevel_width=0.02)
    if sc.get('action') == 'open':
        frames = frame_at(duration)
        for part in (cap, cap_top):
            part.location.z -= 0.0
            part.keyframe_insert(data_path='location', frame=1)
            part.location.z += 0.72
            part.keyframe_insert(data_path='location', frame=frames)
    # Fine vertical grip ribs make the cap read as a manufactured product.
    for i in range(20):
        a = 2 * math.pi * i / 20
        cylinder("Cap grip", (0.337 * math.cos(a), 0.337 * math.sin(a), 4.27), 0.012, 0.21, rim, vertices=8, bevel_width=0.004)
    # Specular highlight strips (real geometry, not painted 2D strokes).
    for x in (-0.47, 0.47):
        obj = cylinder("Glass glint", (x, -0.39, 1.95), 0.018, 2.65, rim, vertices=12, bevel_width=0.008)
    # Animate water level when explicitly requested (the shot still begins at fill).
    if sc.get('action') == 'fill':
        for frame, value in ((1, max(0.02, fill - 0.2)), (frame_at(duration * 0.8), fill)):
            height = 2.72 * value
            liq.location.z = body_bottom + height / 2 + 0.06
            liq.scale.z = max(0.5, value / fill)
            liq.keyframe_insert(data_path='location', frame=frame)
            liq.keyframe_insert(data_path='scale', frame=frame)
            surf.location.z = body_bottom + height + 0.06
            surf.keyframe_insert(data_path='location', frame=frame)
    return shell


def build_molecule(sc, mats, duration):
    red = principled("Oxygen red", (0.78, 0.035, 0.025, 1), roughness=0.22)
    white = principled("Hydrogen ivory", (0.88, 0.94, 1, 1), roughness=0.2)
    bond = principled("Chemical bonds", (0.43, 0.58, 0.72, 1), metallic=0.55, roughness=0.25)
    rng = random.Random(SEED_BASE + int(sc.get('fill', 0.5) * 1000))
    count = min(28, max(7, int(sc.get('particles', 24)) // 2))
    for i in range(count):
        x = rng.uniform(-1.9, 1.9); y = rng.uniform(-1.0, 1.0); z = rng.uniform(0.6, 4.6)
        o = uv_sphere("Oxygen atom", (x, y, z), 0.23, red, 24, 14)
        for j in range(2):
            a = rng.uniform(0, 2 * math.pi)
            end = (x + math.cos(a) * 0.42, y + math.sin(a) * 0.42, z + rng.uniform(-0.08, 0.08))
            cylinder_between("Covalent bond", (x, y, z), end, 0.045, bond, 12)
            uv_sphere("Hydrogen atom", end, 0.13, white, 20, 12)
        if i < 12:
            o.location.z += 0.08
            o.keyframe_insert(data_path='location', frame=1)
            o.location.z -= 0.16
            o.keyframe_insert(data_path='location', frame=frame_at(duration))


def build_sun(sc, mats, duration):
    orange = principled("Solar photosphere", (1.0, 0.19, 0.018, 1), roughness=0.27, emission=0.18)
    yellow = emission_mat("Solar plasma", (1.0, 0.54, 0.08, 1), 1.6)
    hot = emission_mat("Bright solar surface", (1.0, 0.75, 0.24, 1), 0.7)
    sun = uv_sphere("Sun", (0, 0, 2.3), 1.55, orange, 64, 40)
    # Procedural surface detail.
    bsdf = orange.node_tree.nodes.get('Principled BSDF')
    nt = orange.node_tree; noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 5.0; noise.inputs['Detail'].default_value = 5.0
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .24; bump.inputs['Distance'].default_value = .13
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    # Animated prominence arcs around the corona.
    for i in range(18):
        a = i * 2 * math.pi / 18
        r = 1.75 + 0.13 * math.sin(i * 12)
        p = (r * math.cos(a), 0.1, 2.3 + r * math.sin(a))
        flame = uv_sphere("Solar prominence", p, 0.10 + (i % 4) * 0.035, yellow, 16, 10)
        flame.scale = (0.8, 0.7, 1.7)
        flame.keyframe_insert(data_path='scale', frame=1)
        flame.scale.z *= 1.35
        flame.keyframe_insert(data_path='scale', frame=frame_at(duration))
    for i in range(3):
        torus("Corona ring", (0, 0, 2.3), 1.78 + i * .12, .012 + i * .006, hot, rotation=(math.radians(30 + i * 32), 0, math.radians(i * 23)))
    return sun


def build_blackhole(sc, mats, duration):
    black = principled("Event horizon", (0.002, 0.003, 0.009, 1), metallic=0.3, roughness=0.12)
    gold = emission_mat("Accretion hot gold", (1, 0.46, 0.08, 1), 2.0)
    white = emission_mat("Accretion white hot", (1, .84, .55, 1), 1.5)
    core = uv_sphere("Black hole event horizon", (0, 0, 2.2), 1.05, black, 64, 40)
    for i, (r, minor, mat, rot) in enumerate(((1.55, .12, gold, (math.radians(75), 0, .12)), (1.8, .035, white, (math.radians(75), 0, .12)), (2.15, .04, gold, (math.radians(68), 0, -.08)))):
        ring = torus("Accretion disk", (0, 0, 2.2), r, minor, mat, rot)
        ring.rotation_euler.z = rot[2] - .2
        ring.keyframe_insert(data_path='rotation_euler', frame=1)
        ring.rotation_euler.z = rot[2] + .55
        ring.keyframe_insert(data_path='rotation_euler', frame=frame_at(duration))
    return core


def build_atom(sc, mats, duration):
    nucleus_red = principled("Proton", (.88, .08, .06, 1), roughness=.22)
    nucleus_blue = principled("Neutron", (.12, .38, .92, 1), roughness=.22)
    electron_mat = emission_mat("Electron", (.2, .82, 1, 1), 2.0)
    for i in range(12):
        a = i * math.pi * (3 - math.sqrt(5))
        z = 2.2 + math.cos(a) * .36
        r = math.sqrt(max(0, 1 - math.cos(a) ** 2)) * .36
        uv_sphere("Nucleus nucleon", (r * math.cos(a), r * math.sin(a), z), .23, nucleus_red if i % 2 else nucleus_blue, 20, 12)
    for i, rot in enumerate(((.1, .1, .0), (1.0, .7, .8), (.7, 1.1, 2.1))):
        ring = torus("Electron orbital", (0, 0, 2.2), 1.55, .018, emission_mat("Orbital line", (.26, .6, 1, 1), .45), rot)
        e = uv_sphere("Electron", (1.55, 0, 2.2), .10, electron_mat, 20, 12)
        e.parent = ring
        e.location = (1.55, 0, 0)
        ring.rotation_euler = rot
        ring.keyframe_insert(data_path='rotation_euler', frame=1)
        ring.rotation_euler = (rot[0] + .5, rot[1] + .7, rot[2] + 3.0)
        ring.keyframe_insert(data_path='rotation_euler', frame=frame_at(duration))


def build_planet(sc, mats, duration):
    blue = principled("Planet ocean", (.025, .21, .72, 1), roughness=.29)
    bsdf = blue.node_tree.nodes.get('Principled BSDF')
    noise = blue.node_tree.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 3.0; noise.inputs['Detail'].default_value = 5
    ramp = blue.node_tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (.006, .025, .13, 1)
    ramp.color_ramp.elements[1].color = (.04, .38, .16, 1)
    ramp.color_ramp.elements[0].position = .40; ramp.color_ramp.elements[1].position = .57
    blue.node_tree.links.new(noise.outputs['Fac'], ramp.inputs['Fac']); blue.node_tree.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    cloud = principled("Atmosphere", (.15, .55, 1, 1), roughness=.34, emission=.12)
    earth = uv_sphere("Planet", (0, 0, 2.3), 1.65, blue, 72, 48)
    atmosphere = uv_sphere("Atmosphere rim", (0, 0, 2.3), 1.72, principled("Atmosphere glass", (.13, .42, .92, 1), roughness=.15, transmission=.35), 64, 40)
    atmosphere.scale = (1.02, 1.02, 1.02)
    earth.rotation_euler.z = -.4; earth.keyframe_insert(data_path='rotation_euler', frame=1)
    earth.rotation_euler.z = .6; earth.keyframe_insert(data_path='rotation_euler', frame=frame_at(duration))
    return earth


def build_cell(sc, mats, duration):
    membrane = principled("Cell membrane", (.15, .55, .82, 1), roughness=.22, transmission=.55, alpha=.42)
    nucleus = principled("Nucleus", (.56, .15, .72, 1), roughness=.3)
    organelle = principled("Organelles", (.96, .40, .12, 1), roughness=.25)
    uv_sphere("Cell membrane", (0, 0, 2.2), 1.85, membrane, 64, 40)
    uv_sphere("Nucleus", (.05, -.05, 2.25), .68, nucleus, 48, 30)
    rng = random.Random(SEED_BASE + 88)
    for i in range(10):
        a = 2 * math.pi * i / 10
        p = (1.12 * math.cos(a), 1.12 * math.sin(a), 2.2 + .25 * math.sin(a * 3))
        uv_sphere("Mitochondrion", p, .22, organelle, 20, 12)


def build_heart(sc, mats, duration):
    red = principled("Heart muscle", (.58, .025, .055, 1), roughness=.32)
    dark = principled("Vessels", (.28, .018, .034, 1), roughness=.4)
    # Stylised anatomical heart assembled from smooth lobes and major vessels.
    a = uv_sphere("Heart left ventricle", (-.42, 0, 1.85), .83, red, 40, 28); a.scale = (.78, .74, 1.25)
    b = uv_sphere("Heart right ventricle", (.38, .04, 1.85), .78, red, 40, 28); b.scale = (.8, .75, 1.18)
    cone("Aorta", (-.12, 0, 3.0), .22, .13, .95, dark, 32)
    cylinder("Pulmonary artery", (.38, -.02, 3.0), .17, .85, dark, 32)
    for x in (-.55, .55):
        cylinder("Vein", (x, .05, 2.85), .12, .85, dark, 28, rotation=(0, math.radians(15 if x < 0 else -15), 0))


def build_gear(sc, mats, duration):
    metal = principled("Machine steel", (.38, .48, .58, 1), metallic=.86, roughness=.24)
    dark = principled("Gear recess", (.055, .07, .09, 1), metallic=.72, roughness=.3)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.1, minor_radius=.22, major_segments=64, minor_segments=16, location=(0, 0, 2.2))
    tor = bpy.context.object; tor.name = "Gear ring"; assign(tor, metal); smooth(tor)
    cylinder("Gear hub", (0, 0, 2.2), .48, .42, dark, 64)
    cylinder("Gear centre", (0, 0, 2.2), .26, .45, metal, 48)
    for i in range(12):
        a = i * 2 * math.pi / 12
        tooth = cube("Gear tooth", (1.23 * math.cos(a), 1.23 * math.sin(a), 2.2), (.36, .32, .40), metal, .035)
        tooth.rotation_euler.z = a
    tor.rotation_euler.z = 0; tor.keyframe_insert(data_path='rotation_euler', frame=1)
    tor.rotation_euler.z = 1.0; tor.keyframe_insert(data_path='rotation_euler', frame=frame_at(duration))


def build_rocket(sc, mats, duration):
    body = principled("Rocket aluminium", (.78, .84, .91, 1), metallic=.62, roughness=.26)
    red = principled("Rocket red paint", (.86, .055, .035, 1), metallic=.24, roughness=.29)
    window = principled("Porthole", (.03, .35, .76, 1), metallic=.2, roughness=.08, transmission=.35)
    cylinder("Rocket fuselage", (0, 0, 2.3), .48, 2.9, body, 64, bevel_width=.05)
    cone("Rocket nose", (0, 0, 4.05), .48, 0, .75, red, 64)
    for i in range(3):
        a = i * 2 * math.pi / 3
        fin = cube("Rocket fin", (.50 * math.cos(a), .50 * math.sin(a), 1.25), (.16, .72, .88), red, .04)
        fin.rotation_euler.z = a
    uv_sphere("Rocket window", (0, -.464, 2.75), .22, window, 32, 20)
    flame = cone("Rocket flame", (0, 0, .54), .31, .04, .85, emission_mat("Engine flame", (1, .26, .025, 1), 3), 32)
    flame.scale.z = .8; flame.keyframe_insert(data_path='scale', frame=1)
    flame.scale.z = 1.35; flame.keyframe_insert(data_path='scale', frame=frame_at(duration))


def build_car(sc, mats, duration):
    paint = principled("Car paint", rgba(sc.get('color'), (.75, .045, .035, 1)), metallic=.72, roughness=.22)
    glass = principled("Car windows", (.02, .22, .38, 1), metallic=.24, roughness=.12, transmission=.25)
    rubber = principled("Tyres", (.012, .016, .021, 1), roughness=.72)
    rim = principled("Rims", (.56, .61, .68, 1), metallic=.92, roughness=.18)
    cube("Car body", (0, 0, 1.0), (3.2, 1.55, .60), paint, .28)
    cube("Car cabin", (-.15, 0, 1.62), (1.65, 1.32, .82), glass, .25)
    for x in (-1.02, 1.05):
        for y in (-.83, .83):
            wheel = cylinder("Wheel", (x, y, .55), .47, .28, rubber, 48, rotation=(math.pi / 2, 0, 0), bevel_width=.06)
            cylinder("Wheel rim", (x, y * 1.01, .55), .25, .30, rim, 48, rotation=(math.pi / 2, 0, 0), bevel_width=.04)


def build_house(sc, mats, duration):
    wall = principled("House walls", (.82, .69, .48, 1), roughness=.78)
    roof = principled("Terracotta roof", (.48, .075, .035, 1), roughness=.68)
    door = principled("Door", (.18, .075, .035, 1), roughness=.58)
    cube("House", (0, 0, 1.35), (2.9, 2.2, 2.7), wall, .06)
    # Gable roof as two pitched slabs.
    left = cube("Roof left", (-.78, 0, 2.95), (1.85, 2.55, .20), roof, .04); left.rotation_euler.y = -.58
    right = cube("Roof right", (.78, 0, 2.95), (1.85, 2.55, .20), roof, .04); right.rotation_euler.y = .58
    cube("Front door", (0, -1.12, .83), (.55, .08, 1.6), door, .025)
    cube("Window", (-.93, -1.14, 1.78), (.62, .06, .55), principled("Window blue", (.04, .34, .62, 1), roughness=.12, metallic=.1), .04)


def build_tree(sc, mats, duration):
    bark = principled("Tree bark", (.22, .085, .035, 1), roughness=.9)
    leaf = principled("Leaves", (.05, .34, .11, 1), roughness=.86)
    cylinder("Tree trunk", (0, 0, 1.15), .25, 2.3, bark, 32)
    for p, r in (((0, 0, 2.8), 1.0), ((-.55, 0, 2.45), .75), ((.55, 0, 2.45), .75), ((0, 0, 3.45), .72)):
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=r, radius2=.08, depth=1.55, location=p)
        assign(bpy.context.object, leaf); smooth(bpy.context.object)


def build_hourglass(sc, mats, duration):
    glass = principled("Hourglass glass", (.78, .87, .96, 1), roughness=.08, transmission=.8)
    wood = principled("Hourglass frame", (.25, .10, .035, 1), roughness=.4)
    sand = principled("Golden sand", (.88, .54, .12, 1), roughness=.56)
    lathe("Hourglass glass", [(.75, .1), (.62, .3), (.3, 1.45), (.12, 2.1), (.3, 2.75), (.62, 3.9), (.75, 4.1)], glass, 64)
    cylinder("Top cap", (0, 0, 4.18), .8, .16, wood, 64)
    cylinder("Bottom cap", (0, 0, .02), .8, .16, wood, 64)
    # Cone piles imply flowing sand.
    cone("Top sand", (0, 0, 3.35), .42, .04, .65, sand, 48)
    cone("Bottom sand", (0, 0, .62), .56, .05, .8, sand, 48)
    for x in (-.68, .68):
        cylinder("Hourglass pillar", (x, 0, 2.1), .055, 4.05, wood, 24)


def build_mountain(sc, mats, duration):
    rock = principled("Mountain stone", (.24, .31, .37, 1), roughness=.95)
    snow = principled("Snow", (.83, .91, .98, 1), roughness=.82)
    for i, (x, y, scale) in enumerate(((-1.0, .3, 1.0), (.7, .5, 1.35), (1.7, 1.0, .8), (-2.0, .9, .8))):
        bpy.ops.mesh.primitive_cone_add(vertices=9, radius1=1.15 * scale, radius2=.03, depth=3.5 * scale, location=(x, y, 1.55 * scale))
        m = bpy.context.object; m.name = "Mountain peak"; assign(m, rock)
        if i == 1:
            bpy.ops.mesh.primitive_cone_add(vertices=9, radius1=.55 * scale, radius2=.02, depth=1.0 * scale, location=(x, y - .03, 2.95 * scale))
            assign(bpy.context.object, snow)


def build_moon(sc, mats, duration):
    rock = principled("Moon regolith", (.35, .37, .40, 1), roughness=.96)
    dark = principled("Crater shadow", (.11, .12, .14, 1), roughness=1.0)
    moon = uv_sphere("Moon", (0, 0, 2.3), 1.62, rock, 72, 48)
    rng = random.Random(SEED_BASE + 227)
    # Crater bowls are shallow dark discs set just above the lunar surface.
    for i in range(22):
        a = rng.uniform(0, math.tau); z = rng.uniform(-.85, .85)
        r = math.sqrt(max(.03, 1 - z*z))
        loc = (1.61 * r * math.cos(a), -0.10 - .06 * rng.random(), 2.3 + 1.61 * z)
        crater = uv_sphere("Lunar crater", loc, rng.uniform(.07, .20), dark, 16, 8)
        crater.scale = (1.0, .16, .7)
    moon.rotation_euler.z = -.35; moon.keyframe_insert(data_path='rotation_euler', frame=1)
    moon.rotation_euler.z = .45; moon.keyframe_insert(data_path='rotation_euler', frame=frame_at(duration))
    return moon


def build_dna(sc, mats, duration):
    blue = principled("DNA strand blue", (.07, .35, .88, 1), roughness=.24, metallic=.18)
    pink = principled("DNA strand pink", (.86, .12, .37, 1), roughness=.25, metallic=.12)
    rung = principled("DNA base pairs", (.82, .88, .94, 1), roughness=.35, metallic=.3)
    steps = 18; height = 4.2
    for i in range(steps):
        z = .25 + i * height / (steps - 1)
        a = i * .72
        p1 = (math.cos(a) * .83, math.sin(a) * .83, z)
        p2 = (math.cos(a + math.pi) * .83, math.sin(a + math.pi) * .83, z)
        uv_sphere("DNA bead", p1, .105, blue, 16, 10)
        uv_sphere("DNA bead", p2, .105, pink, 16, 10)
        if i % 2 == 0:
            cylinder_between("DNA base pair", p1, p2, .032, rung, 12)
    for strand, material in ((0, blue), (math.pi, pink)):
        for i in range(steps - 1):
            z1 = .25 + i * height / (steps - 1); z2 = .25 + (i + 1) * height / (steps - 1)
            a1 = i * .72 + strand; a2 = (i + 1) * .72 + strand
            cylinder_between("DNA backbone", (math.cos(a1)*.83, math.sin(a1)*.83, z1), (math.cos(a2)*.83, math.sin(a2)*.83, z2), .055, material, 12)


def build_brain(sc, mats, duration):
    tissue = principled("Brain tissue", (.78, .32, .36, 1), roughness=.76)
    groove = principled("Brain grooves", (.38, .09, .15, 1), roughness=.85)
    # Bilateral lobes made from overlapping, organic folds.
    for side in (-1, 1):
        for i in range(9):
            a = i * math.tau / 9
            x = side * (.45 + .28 * math.cos(a))
            y = .30 * math.sin(a)
            z = 2.35 + .60 * math.sin(a * 1.7)
            lobe = uv_sphere("Cerebral fold", (x, y, z), .47 + .05 * (i % 3), tissue, 24, 16)
            lobe.scale = (.92, .82, 1.0)
        uv_sphere("Brain lobe", (side * .50, 0, 2.25), .82, tissue, 40, 26)
    # Midline groove and stem.
    cylinder("Brain stem", (0, .02, 1.2), .22, 1.4, tissue, 24)
    for i in range(4):
        torus("Brain sulcus", (0, -.38, 1.75 + i * .34), .20 + i * .025, .018, groove, rotation=(math.pi / 2, 0, 0))


def build_microscope(sc, mats, duration):
    metal = principled("Microscope metal", (.28, .36, .43, 1), metallic=.78, roughness=.22)
    black = principled("Microscope dark parts", (.018, .025, .035, 1), metallic=.4, roughness=.28)
    glass = principled("Objective glass", (.12, .48, .77, 1), roughness=.08, transmission=.4)
    cube("Microscope base", (0, 0, .25), (2.9, 1.8, .32), black, .16)
    cylinder("Microscope foot", (.25, 0, .62), .18, .6, metal, 32)
    cylinder_between("Microscope arm", (.25, 0, .75), (.25, 0, 3.45), .13, metal)
    cylinder_between("Microscope neck", (.25, 0, 3.4), (-.65, 0, 4.0), .16, metal)
    cylinder("Eyepiece", (-.78, 0, 4.13), .23, .58, black, 40, rotation=(0, math.radians(-25), 0))
    cylinder("Objective turret", (-.25, -.15, 2.8), .32, .25, metal, 40)
    for i in range(3):
        x = -.05 + i * .28
        cylinder("Objective lens", (x, -.28, 2.38), .11, .62, glass, 24)
    cube("Microscope stage", (.0, -.15, 1.75), (1.7, 1.35, .14), metal, .07)
    cube("Slide", (.0, -.28, 1.86), (.88, .66, .025), glass, .02)


def build_phone(sc, mats, duration):
    body = principled("Phone frame", (.045, .06, .08, 1), metallic=.88, roughness=.2)
    glass = principled("Phone glass", (.018, .075, .12, 1), metallic=.25, roughness=.08, transmission=.32)
    screen = emission_mat("Phone display", rgba(sc.get('color'), (.035, .24, .48, 1)), .45)
    cube("Smartphone body", (0, 0, 2.15), (2.25, .22, 4.25), body, .20)
    cube("Smartphone screen", (0, -.123, 2.15), (2.02, .025, 3.95), screen, .12)
    cube("Screen glass", (0, -.15, 2.15), (2.02, .012, 3.95), glass, .10)
    cylinder("Camera lens", (.72, -.16, 4.08), .075, .035, glass, 24, rotation=(math.pi/2, 0, 0))


def build_book(sc, mats, duration):
    cover = principled("Book cover", rgba(sc.get('color'), (.12, .22, .46, 1)), roughness=.7)
    pages = principled("Book pages", (.86, .82, .69, 1), roughness=.9)
    cube("Book pages", (0, 0, 2.05), (2.55, .48, 3.35), pages, .07)
    cube("Front cover", (0, -.28, 2.05), (2.68, .12, 3.48), cover, .06)
    cube("Back cover", (0, .28, 2.05), (2.68, .12, 3.48), cover, .06)
    cylinder("Book spine", (0, 0, 2.05), .16, 3.45, cover, 32, rotation=(math.pi/2, 0, 0))


def build_microchip(sc, mats, duration):
    board = principled("Circuit board", (.018, .19, .15, 1), metallic=.36, roughness=.42)
    chip = principled("Processor", (.07, .085, .10, 1), metallic=.82, roughness=.2)
    pin = principled("Gold pins", (.86, .57, .15, 1), metallic=.88, roughness=.2)
    cube("Circuit board", (0, 0, 1.8), (3.2, 2.8, .22), board, .10)
    cube("CPU package", (0, -.05, 2.25), (1.55, 1.35, .55), chip, .08)
    for side in (-1, 1):
        for i in range(12):
            y = -1.12 + i * .20
            cube("CPU contact", (side * .86, y, 2.24), (.35, .055, .10), pin, .015)
        for i in range(10):
            x = -.78 + i * .17
            cube("CPU contact", (x, side * .78, 2.24), (.055, .34, .10), pin, .015)


def build_skull(sc, mats, duration):
    bone = principled("Bone", (.78, .74, .61, 1), roughness=.64)
    shadow = principled("Eye socket shadow", (.035, .025, .025, 1), roughness=.92)
    uv_sphere("Cranium", (0, 0, 2.75), 1.08, bone, 48, 32)
    uv_sphere("Jaw", (0, -.12, 1.75), .72, bone, 40, 24).scale = (.86, .8, .65)
    for x in (-.48, .48):
        uv_sphere("Eye socket", (x, -.91, 2.64), .33, shadow, 24, 16)
        uv_sphere("Cheek bone", (x, -.55, 2.05), .35, bone, 24, 16)
    cone("Nasal cavity", (0, -.88, 2.18), .17, .025, .42, shadow, 20)
    for i in range(8):
        x = -.42 + i * .12
        cube("Teeth", (x, -.75, 1.57), (.085, .10, .20), bone, .025)


def build_beaker(sc, mats, duration):
    glass = principled("Beaker glass", (.46, .76, .90, 1), metallic=.04, roughness=.08, transmission=.84, alpha=.20)
    water_color = rgba(sc.get('liquid_color'), (.018, .30, .82, 1))
    water = principled("Beaker liquid", water_color, roughness=.12, transmission=.22)
    rim = principled("Beaker rim", (.68, .86, .96, 1), metallic=.18, roughness=.11)
    cylinder("Glass beaker", (0, 0, 1.42), .69, 2.64, glass, 72, bevel_width=.035)
    torus("Beaker rim", (0, 0, 2.76), .67, .035, rim)
    fill = min(1.0, max(.02, float(sc.get('fill', .45))))
    h = 2.25 * fill
    cylinder("Beaker water", (0, 0, .18 + h / 2), .59, h, water, 64, bevel_width=.02)
    torus("Water meniscus", (0, 0, .18 + h), .585, .012, rim)
    marks = emission_mat("Graduation marks", (.82, .94, 1, 1), .38)
    for i in range(1, 9):
        z = .36 + i * .25
        cube("Graduation mark", (0, -.686, z), (.25 if i % 2 == 0 else .14, .018, .018), marks, .004)
    return bpy.data.objects.get("Glass beaker")


def build_testtube(sc, mats, duration):
    glass = principled("Test tube glass", (.42, .72, .88, 1), metallic=.04, roughness=.08, transmission=.86, alpha=.2)
    fluid = principled("Test tube liquid", rgba(sc.get('liquid_color'), (.02, .34, .84, 1)), roughness=.12, transmission=.2)
    shell = uv_sphere("Test tube rounded bottom", (0, 0, .68), .42, glass, 40, 24)
    shell.scale = (1, 1, 1.1)
    cylinder("Test tube neck", (0, 0, 1.83), .42, 1.75, glass, 48, bevel_width=.025)
    fill = min(1.0, max(.02, float(sc.get('fill', .35))))
    h = 1.42 * fill
    cylinder("Test tube solution", (0, 0, .32 + h / 2), .34, h, fluid, 48, bevel_width=.02)
    torus("Test tube lip", (0, 0, 2.71), .42, .025, glass)
    return shell


def build_magnet(sc, mats, duration):
    red = principled("Magnet north pole", (.82, .035, .025, 1), metallic=.2, roughness=.28)
    blue = principled("Magnet south pole", (.025, .12, .78, 1), metallic=.2, roughness=.28)
    core = principled("Magnet core", (.14, .18, .23, 1), metallic=.82, roughness=.25)
    cube("Magnet crossbar", (0, 0, 1.05), (2.1, .72, .42), core, .18)
    cube("Magnet left pole", (-.84, 0, 2.0), (.42, .72, 2.0), red, .16)
    cube("Magnet right pole", (.84, 0, 2.0), (.42, .72, 2.0), blue, .16)
    return bpy.data.objects.get("Magnet crossbar")


def build_lightbulb(sc, mats, duration):
    glass = principled("Bulb glass", (.72, .86, .95, 1), roughness=.08, transmission=.78, alpha=.24)
    metal = principled("Bulb base", (.38, .42, .48, 1), metallic=.88, roughness=.24)
    filament = emission_mat("Glowing filament", (1.0, .52, .12, 1), 2.8)
    bulb = uv_sphere("Light bulb globe", (0, 0, 2.9), 1.02, glass, 48, 32)
    bulb.scale = (1.0, 1.0, 1.12)
    cylinder("Bulb neck", (0, 0, 1.72), .48, .5, glass, 48)
    cylinder("Bulb screw base", (0, 0, 1.35), .43, .42, metal, 48)
    for z in (1.18, 1.30, 1.42, 1.54):
        torus("Bulb screw ridge", (0, 0, z), .43, .045, metal)
    curve_tube("Bulb filament", [(-.22, 0, 1.95), (-.18, 0, 2.28), (0, 0, 2.45), (.18, 0, 2.28), (.22, 0, 1.95)], .035, filament)
    return bulb


def build_volcano(sc, mats, duration):
    rock = principled("Volcanic rock", (.105, .075, .065, 1), roughness=.98)
    lava = emission_mat("Molten lava", (1.0, .12, .012, 1), 2.1)
    body = cone("Volcano cone", (0, 0, 1.55), 1.85, .32, 3.1, rock, 64)
    cylinder("Volcano crater", (0, 0, 3.08), .42, .08, principled("Crater interior", (.018, .012, .01, 1), roughness=.95), 48)
    for i in range(7):
        a = i * math.tau / 7
        points = [(math.cos(a) * .35, math.sin(a) * .35, 3.1),
                  (math.cos(a) * .60, math.sin(a) * .60, 2.35),
                  (math.cos(a) * .90, math.sin(a) * .90, 1.75)]
        curve_tube("Lava flow", points, .055, lava)
    return body


def build_satellite(sc, mats, duration):
    gold = principled("Satellite gold foil", (.72, .47, .16, 1), metallic=.78, roughness=.27)
    solar = principled("Solar panel blue cells", (.018, .10, .34, 1), metallic=.55, roughness=.20)
    body = cube("Satellite bus", (0, 0, 2.2), (.95, .85, 1.05), gold, .11)
    for side in (-1, 1):
        cube("Satellite solar wing", (side * 1.55, 0, 2.2), (1.15, .10, 1.5), solar, .04)
        for j in range(5):
            cube("Solar cell divider", (side * (1.1 + j * .22), -.061, 2.2), (.018, .018, 1.42), gold, .002)
    cylinder("Satellite antenna mast", (0, 0, 3.10), .035, .85, gold, 16)
    uv_sphere("Satellite antenna dish", (0, -.12, 3.52), .32, gold, 24, 12).scale = (1, .25, 1)
    return body


def build_wind_turbine(sc, mats, duration):
    steel = principled("Wind turbine tower", (.70, .75, .79, 1), metallic=.75, roughness=.25)
    blade = principled("Wind turbine blades", (.88, .92, .95, 1), roughness=.32)
    tower = cylinder("Turbine tower", (0, 0, 1.62), .12, 3.15, steel, 32)
    hub_loc = (0, 0, 3.32)
    uv_sphere("Turbine hub", hub_loc, .24, steel, 24, 14)
    for i in range(3):
        angle = i * math.tau / 3
        length = 1.65
        blade_obj = cube("Turbine blade", (math.cos(angle) * .82, math.sin(angle) * .82, 3.32 + math.sin(angle) * .82), (.15, .12, length), blade, .055)
        blade_obj.rotation_euler.y = angle
        blade_obj.keyframe_insert(data_path='rotation_euler', frame=1)
        blade_obj.rotation_euler.y += .5
        blade_obj.keyframe_insert(data_path='rotation_euler', frame=frame_at(duration))
    return tower


def curve_tube(name, points, radius, mat):
    cu = bpy.data.curves.new(name + "Path", 'CURVE')
    cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 4
    poly = cu.splines.new('BEZIER'); poly.bezier_points.add(len(points) - 1)
    for bp, p in zip(poly.bezier_points, points):
        bp.co = p; bp.handle_left_type = 'AUTO'; bp.handle_right_type = 'AUTO'
    ob = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(ob); assign(ob, mat)
    return ob


def build_person(sc, mats, duration):
    skin = principled("Mannequin skin", (.62, .37, .24, 1), roughness=.72)
    clothes = principled("Mannequin clothes", rgba(sc.get('color'), (.08, .18, .45, 1)), roughness=.68)
    pants = principled("Mannequin trousers", (.045, .065, .10, 1), roughness=.78)
    head = uv_sphere("Character head", (0, -.04, 3.65), .48, skin, 32, 20)
    cube("Character torso", (0, 0, 2.55), (.92, .52, 1.28), clothes, .20)
    cylinder_between("Neck", (0, 0, 3.05), (0, 0, 3.28), .18, skin)
    for side in (-1, 1):
        hip = (side * .23, 0, 1.96); knee = (side * .28, -.02, 1.08); ankle = (side * .28, -.08, .30)
        cylinder_between("Upper leg", hip, knee, .17, pants)
        cylinder_between("Lower leg", knee, ankle, .13, pants)
        foot = cube("Shoe", (side * .28, -.19, .18), (.34, .55, .18), pants, .07)
        shoulder = (side * .48, 0, 2.88); elbow = (side * .72, -.01, 2.30); hand = (side * .76, -.10, 1.95)
        cylinder_between("Upper arm", shoulder, elbow, .13, clothes)
        cylinder_between("Forearm", elbow, hand, .10, skin)
        uv_sphere("Hand", hand, .12, skin, 16, 10)
    hair = principled("Character hair", (.055, .028, .018, 1), roughness=.85)
    uv_sphere("Hair", (0, .02, 3.92), .48, hair, 24, 12).scale = (1.0, .88, .52)
    return head


def build_cat(sc, mats, duration):
    fur = principled("Cat fur", rgba(sc.get('color'), (.42, .39, .35, 1)), roughness=.92)
    light = principled("Cat muzzle", (.72, .68, .60, 1), roughness=.9)
    pink = principled("Cat nose", (.8, .22, .31, 1), roughness=.55)
    eye = principled("Cat eyes", (.75, .65, .16, 1), metallic=.1, roughness=.22)
    body = uv_sphere("Cat body", (0, .10, 1.5), .86, fur, 40, 24); body.scale = (1.05, .62, .75)
    head = uv_sphere("Cat head", (0, -.48, 2.35), .58, fur, 40, 24)
    for side in (-1, 1):
        ear = cone("Cat ear", (side * .38, -.47, 2.96), .22, .02, .58, fur, 24, rotation=(0, side * math.radians(11), 0))
        uv_sphere("Cat inner ear", (side * .35, -.55, 2.91), .12, pink, 16, 10).scale = (.75, .35, 1.25)
        uv_sphere("Cat eye", (side * .21, -.98, 2.43), .075, eye, 20, 12)
        cylinder_between("Cat front leg", (side * .37, -.15, 1.30), (side * .37, -.24, .35), .13, fur)
        cylinder_between("Cat rear leg", (side * .48, .48, 1.30), (side * .48, .40, .35), .18, fur)
    uv_sphere("Cat muzzle", (0, -.94, 2.18), .21, light, 24, 14)
    uv_sphere("Cat nose", (0, -1.12, 2.25), .055, pink, 16, 8)
    curve_tube("Cat tail", [(.68, .55, 1.72), (1.10, .58, 1.95), (1.32, .44, 2.3), (1.22, .25, 2.55)], .085, fur)
    return body


def build_dog(sc, mats, duration):
    fur = principled("Dog fur", rgba(sc.get('color'), (.53, .31, .14, 1)), roughness=.94)
    cream = principled("Dog muzzle", (.82, .68, .48, 1), roughness=.9)
    black = principled("Dog nose", (.025, .025, .03, 1), roughness=.24)
    body = uv_sphere("Dog body", (0, .10, 1.55), .92, fur, 40, 24); body.scale = (1.18, .64, .68)
    head = uv_sphere("Dog head", (0, -.62, 2.25), .56, fur, 40, 24)
    uv_sphere("Dog snout", (0, -1.05, 2.08), .28, cream, 24, 16).scale = (1.0, .72, .68)
    uv_sphere("Dog nose", (0, -1.30, 2.17), .09, black, 20, 12)
    for side in (-1, 1):
        ear = uv_sphere("Dog ear", (side * .43, -.67, 2.24), .31, fur, 24, 14); ear.scale = (.6, .55, 1.25); ear.rotation_euler.y = side * .28
        uv_sphere("Dog eye", (side * .20, -1.08, 2.37), .065, black, 16, 10)
        cylinder_between("Dog leg", (side * .48, -.22, 1.36), (side * .48, -.20, .28), .15, fur)
        cylinder_between("Dog back leg", (side * .55, .45, 1.35), (side * .55, .46, .28), .16, fur)
    curve_tube("Dog tail", [(.86, .50, 1.7), (1.12, .45, 2.0), (1.35, .25, 2.25)], .09, fur)
    return body


def build_bird(sc, mats, duration):
    feather = principled("Bird feathers", rgba(sc.get('color'), (.05, .28, .65, 1)), roughness=.8)
    belly = principled("Bird belly", (.88, .82, .65, 1), roughness=.9)
    beak = principled("Bird beak", (1.0, .42, .04, 1), roughness=.45)
    body = uv_sphere("Bird body", (0, 0, 2.05), .72, feather, 40, 24); body.scale = (1.0, .62, .8)
    uv_sphere("Bird chest", (0, -.35, 1.95), .48, belly, 28, 16).scale = (.8, .38, .8)
    uv_sphere("Bird head", (0, -.12, 2.82), .44, feather, 32, 20)
    cone("Bird beak", (0, -.62, 2.73), .16, .015, .44, beak, 24, rotation=(math.pi/2, 0, 0))
    for side in (-1, 1):
        eye = principled("Bird eye", (.01, .015, .02, 1), roughness=.12)
        uv_sphere("Bird eye", (side * .19, -.49, 2.9), .06, eye, 16, 10)
        wing = uv_sphere("Bird wing", (side * .55, .02, 2.18), .47, feather, 24, 14); wing.scale = (.72, .22, .62); wing.rotation_euler.y = side * .25
        cone("Bird foot", (side * .20, -.02, 1.18), .07, .04, .35, beak, 12)
    return body


def build_dinosaur(sc, mats, duration):
    skin = principled("Dinosaur skin", rgba(sc.get('color'), (.18, .38, .20, 1)), roughness=.94)
    belly = principled("Dinosaur belly", (.62, .58, .33, 1), roughness=.9)
    body = uv_sphere("Dinosaur torso", (0, .15, 1.85), 1.0, skin, 40, 24); body.scale = (1.35, .72, .82)
    neck = cylinder_between("Dinosaur neck", (.15, -.35, 2.15), (.38, -.70, 3.15), .32, skin, 32)
    head = uv_sphere("Dinosaur head", (.42, -.83, 3.25), .50, skin, 32, 20); head.scale = (1.0, 1.25, .75)
    uv_sphere("Dinosaur jaw", (.45, -1.10, 3.02), .34, belly, 24, 14).scale = (1.0, 1.3, .45)
    curve_tube("Dinosaur tail", [(-.75, .35, 1.9), (-1.45, .45, 1.75), (-2.1, .5, 1.45), (-2.8, .52, 1.12)], .23, skin)
    for side in (-1, 1):
        cylinder_between("Dinosaur leg", (side * .65, .25, 1.55), (side * .68, .20, .30), .22, skin, 24)
        cylinder_between("Dinosaur arm", (side * .35, -.35, 2.35), (side * .45, -.55, 1.88), .10, skin, 16)
        uv_sphere("Dinosaur eye", (.75, -1.19, 3.38), .07, belly, 16, 8)
    return body



def build_fish(sc, mats, duration):
    scales = principled("Fish scales", rgba(sc.get('color'), (.08, .40, .62, 1)), roughness=.26, metallic=.18)
    fin = principled("Fish fins", (.96, .37, .08, 1), roughness=.42)
    eye = principled("Fish eye", (.012, .018, .025, 1), roughness=.12)
    body = uv_sphere("Fish body", (0, 0, 2.15), .90, scales, 40, 24); body.scale = (1.35, .62, .72)
    tail = cone("Fish tail", (-1.35, 0, 2.15), .52, .02, .72, fin, 32, rotation=(0, math.radians(-90), 0))
    for side in (-1, 1):
        uv_sphere("Fish eye", (.68, side * -.44, 2.35), .085, eye, 16, 10)
        dorsal = uv_sphere("Dorsal fin", (-.08, 0, 2.78), .50, fin, 24, 14); dorsal.scale = (.68, .20, .42)
        pectoral = uv_sphere("Pectoral fin", (.18, side * .42, 1.95), .37, fin, 24, 14); pectoral.scale = (.72, .22, .55)
    return body


def build_airplane(sc, mats, duration):
    body = principled("Aircraft fuselage", (.76, .82, .89, 1), metallic=.42, roughness=.3)
    wing = principled("Aircraft wing", rgba(sc.get('color'), (.12, .28, .55, 1)), metallic=.3, roughness=.3)
    glass = principled("Cockpit glass", (.03, .2, .35, 1), roughness=.1, transmission=.3)
    fuselage = cylinder("Aircraft fuselage", (0, 0, 2.25), .32, 4.8, body, 48, rotation=(0, math.pi/2, 0))
    cone("Aircraft nose", (2.55, 0, 2.25), .32, .025, .6, body, 48, rotation=(0, math.pi/2, 0))
    cube("Aircraft wing", (0, 0, 2.1), (1.25, 5.8, .12), wing, .05)
    cube("Aircraft tail", (-1.85, 0, 2.3), (.8, 1.8, .10), wing, .035)
    cube("Tail fin", (-1.95, 0, 2.75), (.75, .12, .9), wing, .04)
    uv_sphere("Cockpit", (1.35, -.02, 2.48), .30, glass, 24, 14).scale = (1.4, .8, .6)
    return fuselage


def build_ship(sc, mats, duration):
    hull = principled("Ship hull", (.07, .18, .28, 1), metallic=.28, roughness=.38)
    deck = principled("Ship deck", (.76, .70, .55, 1), roughness=.7)
    cabin = principled("Ship cabin", (.84, .87, .88, 1), roughness=.5)
    cube("Ship hull", (0, 0, 1.0), (4.2, 1.5, .95), hull, .20)
    cube("Ship bow", (2.05, 0, 1.15), (.42, 1.35, .70), hull, .14)
    cube("Ship deck", (0, 0, 1.55), (3.6, 1.42, .12), deck, .03)
    cube("Ship bridge", (-.55, 0, 2.1), (1.5, 1.1, 1.1), cabin, .09)
    cylinder("Ship funnel", (-1.25, 0, 2.72), .20, .68, hull, 32)


def build_train(sc, mats, duration):
    metal = principled("Train body", rgba(sc.get('color'), (.62, .08, .045, 1)), metallic=.38, roughness=.34)
    dark = principled("Train chassis", (.04, .05, .06, 1), metallic=.65, roughness=.42)
    glass = principled("Train windows", (.02, .22, .38, 1), roughness=.12, transmission=.3)
    cube("Train locomotive", (0, 0, 1.75), (3.5, 1.45, 1.85), metal, .12)
    cube("Train cabin", (-.72, 0, 2.68), (1.4, 1.30, 1.0), metal, .08)
    cube("Train window", (-.72, -.68, 2.75), (.7, .045, .52), glass, .035)
    cylinder("Train chimney", (.95, 0, 2.95), .18, .55, dark, 24)
    for x in (-1.15, 0, 1.15):
        for y in (-.78, .78):
            cylinder("Train wheel", (x, y, .72), .38, .16, dark, 36, rotation=(math.pi/2,0,0))


def build_generic(sc, mats, duration):
    mat = principled("Hero object", rgba(sc.get('color'), (.12, .45, .82, 1)), metallic=.35, roughness=.28)
    shape = sc.get('shape', 'sphere')
    if shape == 'cube':
        obj = cube("Hero cube", (0, 0, 2.1), (2.4, 2.1, 2.4), mat, .16)
    elif shape == 'cone':
        obj = cone("Hero cone", (0, 0, 2.1), 1.3, .12, 3.0, mat)
    elif shape == 'cylinder':
        obj = cylinder("Hero cylinder", (0, 0, 2.1), 1.0, 3.4, mat, 64)
    else:
        obj = uv_sphere("Hero sphere", (0, 0, 2.1), 1.45, mat, 64, 40)
    return obj


OBJECT_BUILDERS = {
    'bottle': build_bottle,
    'beaker': build_beaker,
    'testtube': build_testtube,
    'magnet': build_magnet,
    'lightbulb': build_lightbulb,
    'volcano': build_volcano,
    'satellite': build_satellite,
    'wind_turbine': build_wind_turbine,
    'molecule': build_molecule,
    'atom': build_atom,
    'sun': build_sun,
    'blackhole': build_blackhole,
    'planet': build_planet,
    'earth': build_planet,
    'moon': build_moon,
    'cell': build_cell,
    'heart': build_heart,
    'gear': build_gear,
    'rocket': build_rocket,
    'car': build_car,
    'house': build_house,
    'tree': build_tree,
    'hourglass': build_hourglass,
    'mountain': build_mountain,
    'brain': build_brain,
    'dna': build_dna,
    'microscope': build_microscope,
    'phone': build_phone,
    'book': build_book,
    'microchip': build_microchip,
    'skull': build_skull,
    'person': build_person,
    'cat': build_cat,
    'dog': build_dog,
    'bird': build_bird,
    'fish': build_fish,
    'dinosaur': build_dinosaur,
    'airplane': build_airplane,
    'ship': build_ship,
    'train': build_train,
    'cube': build_generic,
    'sphere': build_generic,
    'generic': build_generic,
}

# ---------- secondary visual language ----------
def add_particles(sc, duration, bg):
    n = max(0, min(100, int(sc.get('particles', 0))))
    if n <= 0:
        return
    rng = random.Random(SEED_BASE + int(float(sc.get('fill', .5)) * 1000) + len(str(sc.get('object', ''))))
    colors = [(.20, .78, 1, 1), (1, .56, .11, 1), (.94, .96, 1, 1), (.5, .85, .66, 1)]
    mats = [emission_mat("Particle %d" % i, c, .7) for i, c in enumerate(colors)]
    frames = frame_at(duration)
    for i in range(n):
        x = rng.uniform(-2.7, 2.7); y = rng.uniform(-.7, 1.1); z = rng.uniform(.35, 5.0)
        rad = rng.uniform(.018, .065)
        p = uv_sphere("Floating particle", (x, y, z), rad, mats[i % len(mats)], 12, 8)
        p.location.x = x - .10; p.location.z = z - .22
        p.keyframe_insert(data_path='location', frame=1)
        p.location.x = x + rng.uniform(-.45, .45); p.location.z = z + .45
        p.keyframe_insert(data_path='location', frame=frames)
        # Default BEZIER keyframes provide smooth drift and work with Blender 5.2+.


def add_pressure_arrows(sc):
    count = 4 if sc.get('pressure') or sc.get('arrows') else 0
    if not count:
        return
    orange = emission_mat("Pressure arrows", (1.0, .31, .035, 1), 1.3)
    for z in (1.2, 2.05, 2.9):
        for side in (-1, 1):
            start = (side * .72, -.15, z)
            end = (side * 1.38, -.15, z)
            cylinder_between("Pressure arrow shaft", start, end, .035, orange, 16)
            tip_loc = Vector(end) + Vector((side * .16, 0, 0))
            tip = cone("Pressure arrow head", tip_loc, .12, 0, .25, orange, 20, rotation=(0, math.radians(90 if side > 0 else -90), 0))


def animate_hero(sc, obj, duration):
    if not obj or obj.name not in bpy.data.objects:
        return
    action = sc.get('action', 'idle')
    frames = frame_at(duration)
    if action in ('spin', 'orbit'):
        obj.rotation_euler.z = 0; obj.keyframe_insert(data_path='rotation_euler', frame=1)
        obj.rotation_euler.z = math.tau; obj.keyframe_insert(data_path='rotation_euler', frame=frames)
    elif action == 'pulse':
        obj.scale = (1, 1, 1); obj.keyframe_insert(data_path='scale', frame=1)
        obj.scale = (1.10, 1.10, 1.10); obj.keyframe_insert(data_path='scale', frame=int(frames * .5))
        obj.scale = (1, 1, 1); obj.keyframe_insert(data_path='scale', frame=frames)
    elif action == 'rise':
        obj.location.z -= .6; obj.keyframe_insert(data_path='location', frame=1)
        obj.location.z += .6; obj.keyframe_insert(data_path='location', frame=frames)
    elif action == 'fall':
        obj.location.z += .7; obj.keyframe_insert(data_path='location', frame=1)
        obj.location.z -= .7; obj.keyframe_insert(data_path='location', frame=frames)
    elif action == 'shake':
        obj.rotation_euler.y = -.05; obj.keyframe_insert(data_path='rotation_euler', frame=1)
        obj.rotation_euler.y = .05; obj.keyframe_insert(data_path='rotation_euler', frame=int(frames * .5))
        obj.rotation_euler.y = -.05; obj.keyframe_insert(data_path='rotation_euler', frame=frames)


def add_environment(sc, bg):
    env = sc.get('environment', 'studio')
    if env == 'space':
        star = emission_mat("Stars", (.7, .85, 1, 1), 1.0)
        rng = random.Random(SEED_BASE + 90)
        for i in range(70):
            x, y, z = rng.uniform(-9, 9), rng.uniform(4, 9), rng.uniform(-1, 12)
            uv_sphere("Distant star", (x, y, z), rng.uniform(.012, .035), star, 8, 6)
    elif env == 'lab':
        white = principled("Lab white", (.56, .68, .75, 1), roughness=.65)
        for x in (-3.6, 3.6):
            cube("Lab side panel", (x, 1.3, 2.2), (.12, 3.5, 5.2), white, .05)
        for x in (-2.6, 2.6):
            cylinder("Lab light", (x, 0, 4.9), .06, 4.5, emission_mat("Lab light strip", (.48, .8, 1, 1), 1.4), 16, rotation=(0, math.pi / 2, 0))
    elif env == 'forest':
        bark = principled("Forest bark", (.13, .055, .02, 1), roughness=.9)
        leaves = principled("Forest canopy", (.025, .19, .055, 1), roughness=.92)
        rng = random.Random(SEED_BASE + 103)
        for i in range(10):
            x = rng.choice((-1, 1)) * rng.uniform(3.6, 7.5); y = rng.uniform(1, 6)
            cylinder("Background tree trunk", (x, y, 2.1), .22, 4.2, bark, 14)
            uv_sphere("Forest canopy", (x, y, 4.8), rng.uniform(.9, 1.6), leaves, 16, 10)
    elif env == 'city':
        buildings = principled("City silhouettes", (.045, .075, .12, 1), roughness=.85)
        rng = random.Random(SEED_BASE + 104)
        for i in range(13):
            x = -8 + i * 1.3; h = rng.uniform(3, 9)
            cube("City building", (x, 7, h / 2), (1.05, .8, h), buildings, .03)
    elif env == 'ocean':
        water = principled("Ocean", (.008, .15, .32, 1), metallic=.22, roughness=.18)
        cube("Ocean platform", (0, 2, -1.2), (200, 200, .12), water, 0)
    elif env == 'desert':
        sand = principled("Desert dunes", (.56, .34, .16, 1), roughness=.96)
        for i, x in enumerate((-9, -5, 0, 5, 9)):
            dune = uv_sphere("Desert dune", (x, 7 + (i % 2), -1.4), 4.5, sand, 24, 12)
            dune.scale = (1.5, 1.0, .55)
    elif env == 'industrial':
        steel = principled("Industrial steel", (.12, .17, .2, 1), metallic=.7, roughness=.36)
        for x in (-3.2, 3.2):
            cylinder("Factory pipe", (x, 1.3, 2), .22, 5, steel, 24)
    elif env == 'micro':
        glow = emission_mat("Microscopic cyan glow", (.10, .72, 1, 1), 1.15)
        rng = random.Random(SEED_BASE + 107)
        for i in range(34):
            x, y, z = rng.uniform(-5, 5), rng.uniform(-1.5, 3), rng.uniform(-1, 6)
            bubble = uv_sphere("Micro environment particle", (x, y, z), rng.uniform(.025, .11), glow, 12, 8)
            bubble.keyframe_insert(data_path='location', frame=1)
            bubble.location.z += rng.uniform(.15, .65)
            bubble.keyframe_insert(data_path='location', frame=max(2, int(FPS * 5)))


def render_one(sc, idx, duration, clip_duration, out_path):
    clear_scene()
    scene = bpy.context.scene
    bg = rgba(sc.get('background'), rgba(SPEC.get('background'), (.025, .55, .82, 1)))
    # Select an environment palette based on named theme when background is absent.
    theme = SPEC.get('theme', 'bright')
    if 'background' not in sc:
        bg = {
            'bright': (.025, .54, .84, 1), 'night': (.018, .025, .10, 1),
            'sunset': (.36, .12, .37, 1), 'paper': (.78, .72, .60, 1),
            'mint': (.02, .19, .17, 1)
        }.get(theme, bg)
    setup_render(scene, bg, frame_at(clip_duration))
    make_stage(bg, {})
    add_environment(sc, bg)
    table = sc.get('table', sc.get('object') == 'bottle')
    if table:
        make_wood_table()
    cam, target = make_camera(scene, sc.get('camera', 'push'), clip_duration)
    obj_type = sc.get('object', 'sphere')
    builder = OBJECT_BUILDERS.get(obj_type, build_generic)
    before_objects = set(bpy.data.objects)
    obj = builder(sc, {}, clip_duration)
    # Scale every component in the hero model together, around its visual centre.
    size = max(.55, min(1.5, float(sc.get('size', 1.0))))
    created_objects = set(bpy.data.objects) - before_objects
    center = Vector((0, 0, 2.2))
    for piece in created_objects:
        if piece.type in ('MESH', 'CURVE'):
            piece.location = center + (piece.location - center) * size
            piece.scale *= size
    # Secondary objects are composed around the hero in 3D space. Their
    # coordinates are offsets from the hero centre and are clipped by the spec validator.
    for element in sc.get('elements', [])[:4]:
        element_spec = dict(sc)
        element_spec.update(element)
        element_type = element.get('object', 'sphere')
        element_builder = OBJECT_BUILDERS.get(element_type, build_generic)
        before_element = set(bpy.data.objects)
        element_obj = element_builder(element_spec, {}, clip_duration)
        element_objects = set(bpy.data.objects) - before_element
        esize = float(element.get('size', .35))
        offset = Vector((float(element.get('x', 0)), float(element.get('y', .4)), float(element.get('z', 0))))
        rotation = float(element.get('rotation', 0))
        for piece in element_objects:
            if piece.type in ('MESH', 'CURVE'):
                piece.location = center + (piece.location - center) * esize + offset
                piece.scale *= esize
                piece.rotation_euler.z += rotation
    if obj and obj.name in bpy.data.objects:
        animate_hero(sc, obj, clip_duration)
    if sc.get('particles'):
        add_particles(sc, clip_duration, bg)
    if sc.get('pressure') or sc.get('arrows'):
        add_pressure_arrows(sc)
    if sc.get('hot') or sc.get('heat'):
        hot = emission_mat("Heat energy", (1.0, .22, .02, 1), 2.2)
        for i in range(12):
            a = i * math.tau / 12
            p = uv_sphere("Heat mote", (.8 * math.cos(a), -.5, 1.5 + .8 * math.sin(a)), .045 + (i % 3) * .025, hot, 12, 8)
            p.location.z += .1; p.keyframe_insert(data_path='location', frame=1)
            p.location.z += .7; p.keyframe_insert(data_path='location', frame=frame_at(clip_duration))
    # Visual extras for generalized science / comparison shots.
    if sc.get('explode') or sc.get('action') == 'explode':
        for i in range(18):
            a = i * math.tau / 18
            p = uv_sphere("Explosion fragment", (0, 0, 2.2), .09, principled("Fragment %d" % i, (.65, .72, .82, 1), metallic=.6), 12, 8)
            p.location = (0, 0, 2.2); p.keyframe_insert(data_path='location', frame=1)
            p.location = (2.1 * math.cos(a), .3 * math.sin(a), 2.2 + 1.7 * math.sin(a)); p.keyframe_insert(data_path='location', frame=frame_at(clip_duration))
    # Fix camera after model builder calls (all builders only add objects).
    camera_y = 1.18
    headline = sc.get('headline') or sc.get('label')
    if headline:
        font_size = min(.34, 2.90 / max(12, len(headline) * .66))
        set_parented_text("Headline", headline.upper(), cam, 0, camera_y, size=font_size)
    metric = sc.get('metric')
    if isinstance(metric, dict):
        val = str(metric.get('value', ''))
        lab = str(metric.get('label', '')).upper()
        add_text_camera("Metric value", val, cam, .67, .62, size=.38, align='RIGHT')
        add_text_camera("Metric label", lab, cam, .67, .36, size=.12, align='RIGHT')
    if sc.get('callout'):
        callout = str(sc['callout']).upper()
        font_size = min(.26, 2.20 / max(12, len(callout) * .62))
        set_parented_text("Callout", callout, cam, 0, -.83, size=font_size)
    # Optional secondary label / small explanatory cue.
    if sc.get('sub'):
        sub = str(sc['sub'])
        size2 = min(.17, 1.95 / max(12, len(sub) * .62))
        set_parented_text("Subheading", sub, cam, 0, .92, size=size2, color=(.88, .94, 1, 1), outline=False)
    # Focus and depth-of-field for product style, mild enough not to blur text.
    cam.data.dof.use_dof = False
    setup_compositor(scene, bool(sc.get('hot') or sc.get('heat') or sc.get('glow')))
    # Blender 5.2 no longer exposes 'FFMPEG' as an ImageFormatSettings
    # enum. Render an image sequence, then encode it with the system FFmpeg.
    render_stem = os.path.splitext(out_path)[0]
    frame_prefix = render_stem + "_frame_"
    frame_count = frame_at(clip_duration)
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.use_file_extension = True
    scene.render.filepath = frame_prefix + "####"
    scene.frame_set(1)
    # All keyframes were inserted with Blender's default BEZIER interpolation.
    # Do not iterate action.fcurves here: Blender 5.2 Actions are layered/slotted.
    print("[3D] Rendering scene %d/%d (%s / %s) for %.2fs -> %s" % (idx + 1, len(TIMELINE), obj_type, sc.get('environment', 'studio'), clip_duration, out_path), flush=True)
    bpy.ops.render.render(animation=True)

    rendered = sorted(glob.glob(frame_prefix + "*.png"))
    if len(rendered) != frame_count:
        raise RuntimeError(
            "Blender produced %d PNG frames; expected %d for scene %02d"
            % (len(rendered), frame_count, idx)
        )

    ffmpeg_bin = os.environ.get("FFMPEG_BIN", "ffmpeg")
    encode_cmd = [
        ffmpeg_bin, "-y", "-v", "error",
        "-framerate", str(FPS),
        "-start_number", "1",
        "-i", frame_prefix + "%04d.png",
        "-frames:v", str(frame_count),
        "-an",
        "-c:v", "libx264",
        "-preset", os.environ.get("BLENDER_ENCODE_PRESET", "veryfast"),
        "-crf", os.environ.get("BLENDER_ENCODE_CRF", "18"),
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        out_path,
    ]
    print("[3D] Encoding PNG sequence with FFmpeg -> %s" % out_path, flush=True)
    subprocess.run(encode_cmd, check=True)
    if not os.path.exists(out_path) or os.path.getsize(out_path) < 50_000:
        raise RuntimeError("FFmpeg did not create a valid scene clip: " + out_path)

    # Remove temporary frame sequences after a verified scene encode.
    for frame_path in rendered:
        try:
            os.remove(frame_path)
        except OSError:
            pass


for idx, (sc, timing) in enumerate(zip(SPEC['scenes'], TIMELINE)):
    d = max(1.6, float(timing['end']) - float(timing['start']))
    transition = 0.0 if idx == len(TIMELINE) - 1 else max(.12, min(.24, float(sc.get('transition_seconds', .18))))
    clip_d = d + transition
    frames = frame_at(clip_d)
    out_path = os.path.join(OUT_DIR, "scene_%02d" % idx + ".mp4")
    render_one(sc, idx, d, clip_d, out_path)

print("[3D] Scene rendering complete", flush=True)
