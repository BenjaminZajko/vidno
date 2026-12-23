"""3D model of the camera, rendered with Blender (Cycles).

  Blender -b --factory-startup -P camera.py -- --out DIR --frames 0,40,80 --width 1400 --samples 96

1 unit = 10 cm. The body is a cylinder lying on its side, it turns on a vertical pole.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default):
    return type(default)(A[A.index("--" + name) + 1]) if "--" + name in A else default


OUT, WIDTH, SAMPLES = arg("out", "/tmp"), arg("width", 1400), arg("samples", 96)
SEG = 192
scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)


# ---------- materials ----------
def mat(name, color, rough=0.5, metal=0.0, coat=0.0, coat_rough=0.05, ior=1.5, bump=0.0, emit=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    p = n["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["IOR"].default_value = ior
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = coat_rough
    p.inputs["Specular IOR Level"].default_value = spec
    if emit:
        p.inputs["Emission Color"].default_value = (*color, 1)
        p.inputs["Emission Strength"].default_value = emit
    if bump:
        t = n.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = 260
        t.inputs["Detail"].default_value = 3
        b = n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.004
        c = n.new("ShaderNodeTexCoord")
        m.node_tree.links.new(c.outputs["Object"], t.inputs["Vector"])
        m.node_tree.links.new(t.outputs["Fac"], b.inputs["Height"])
        m.node_tree.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


SHELL = mat("shell", (0.83, 0.83, 0.82), rough=0.40, bump=0.10)
GAP = mat("gap", (0.012, 0.012, 0.013), rough=0.7)
BLACK = mat("black", (0.008, 0.008, 0.009), rough=0.32)
FACE = mat("face", (0.0015, 0.0015, 0.002), rough=0.09, spec=0.55)
RING = mat("ring", (0.045, 0.045, 0.05), rough=0.30, metal=1.0)
ALU = mat("alu", (0.50, 0.505, 0.515), rough=0.24, metal=1.0)
ORANGE = mat("orange", (0.90, 0.090, 0.004), rough=0.48, spec=0.30)
LED = mat("led", (0.95, 0.30, 0.06), emit=5.0)


def glass(name, tint, rough=0.0):
    """Lens element: dark, with a coloured anti-reflective coating that changes with the angle."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    tr = n.new("ShaderNodeBsdfTransparent")
    tr.inputs[0].default_value = (0.80, 0.82, 0.86, 1)
    gl = n.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = rough
    lw = n.new("ShaderNodeLayerWeight")
    lw.inputs[0].default_value = 0.30
    ramp = n.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].color, e[1].color = (*tint, 1), (1, 1, 1, 1)
    e[1].position = 0.92
    mix = n.new("ShaderNodeMixShader")
    fac = n.new("ShaderNodeMapRange")
    fac.inputs["To Min"].default_value = 0.10
    fac.inputs["To Max"].default_value = 0.85
    l.new(lw.outputs["Facing"], ramp.inputs[0])
    l.new(lw.outputs["Fresnel"], fac.inputs["Value"])
    l.new(ramp.outputs[0], gl.inputs["Color"])
    l.new(fac.outputs[0], mix.inputs[0])
    l.new(tr.outputs[0], mix.inputs[1])
    l.new(gl.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs[0])
    return m


COAT_A = glass("coat_a", (0.30, 0.16, 0.95))
COAT_B = glass("coat_b", (0.10, 0.75, 0.50))
COAT_C = glass("coat_c", (0.95, 0.35, 0.20))


# ---------- geometry ----------
rig = bpy.data.objects.new("rig", None)
scene.collection.objects.link(rig)


def fillet(pts, steps=10):
    """pts = [(y, r, fillet_radius)] -> smooth profile."""
    out = []
    for i, (y, r, f) in enumerate(pts):
        p = Vector((y, r))
        if f <= 0 or i in (0, len(pts) - 1):
            out.append(p)
            continue
        a = (Vector(pts[i - 1][:2]) - p)
        b = (Vector(pts[i + 1][:2]) - p)
        ang = a.angle(b)
        d = min(f / math.tan(ang / 2), a.length * 0.499, b.length * 0.499)
        rr = d * math.tan(ang / 2)
        c = p + (a.normalized() + b.normalized()).normalized() * (rr / math.sin(ang / 2))
        s, e = p + a.normalized() * d, p + b.normalized() * d
        a0, a1 = math.atan2(*(s - c).yx), math.atan2(*(e - c).yx)
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [c + rr * Vector((math.cos(a0 + da * k / steps), math.sin(a0 + da * k / steps))) for k in range(steps + 1)]
    return out


def lathe(name, pts, material, warp=None, parent=rig, axis="Y", loc=(0, 0, 0), steps=10, sharp=40):
    prof = fillet(pts, steps)
    bm = bmesh.new()
    rings = []
    for v in prof:
        y, r = v
        if r < 1e-6:
            rings.append([bm.verts.new((0, y, 0))])
        else:
            rings.append([bm.verts.new((r * math.sin(2 * math.pi * k / SEG), y, r * math.cos(2 * math.pi * k / SEG))) for k in range(SEG)])
    for a, b in zip(rings, rings[1:]):
        for k in range(SEG):
            j = (k + 1) % SEG
            f = [a[k % len(a)], a[j % len(a)], b[j % len(b)], b[k % len(b)]]
            f = list(dict.fromkeys(f))
            if len(f) > 2:
                bm.faces.new(f)
    if warp:
        for v in bm.verts:
            v.co = warp(v.co)
    if axis == "Z":
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(sharp))
    o.parent, o.location = parent, loc
    return o


R, FRONT, BACK = 0.50, -0.58, 0.44
VISOR = 0.15                      # how far the top edge reaches over the lens


def visor(co):
    w = max(0.0, min(1.0, (-0.10 - co.y) / (-0.10 - FRONT)))
    w = w * w * (3 - 2 * w)
    return Vector((co.x, co.y - w * VISOR * (co.z / R), co.z))


# front shell with the visor; the inside wall runs back to the glass
lathe("shell_front", [(0.205, 0.40, 0), (0.205, R, 0.010), (FRONT, R, 0.022), (FRONT, R - 0.045, 0.018), (-0.30, R - 0.055, 0)],
      SHELL, warp=visor)
lathe("gap", [(0.17, 0.30, 0), (0.17, R - 0.02, 0), (0.25, R - 0.02, 0), (0.25, 0.30, 0)], GAP)
# rear cap with a dish for the button
lathe("shell_back", [(0.219, 0.40, 0), (0.219, R, 0.010), (BACK, R, 0.085), (BACK + 0.012, 0.215, 0.012), (BACK - 0.035, 0.200, 0.008),
                     (BACK - 0.035, 0, 0)], SHELL, steps=16)
lathe("btn_gap", [(BACK - 0.030, 0.199, 0), (BACK - 0.030, 0.0, 0)], GAP)
lathe("button", [(BACK - 0.05, 0.183, 0), (BACK + 0.010, 0.183, 0.016), (BACK + 0.001, 0.0, 0)], ORANGE, steps=12)

# glass face and lens
FY = -0.375
lathe("face", [(FY + 0.10, R - 0.052, 0), (FY, R - 0.052, 0.012), (FY - 0.004, 0.262, 0.004), (FY + 0.03, 0.262, 0)], FACE)
lathe("lens_ring", [(FY + 0.05, 0.262, 0), (FY - 0.030, 0.262, 0.012), (FY - 0.030, 0.232, 0.008), (FY + 0.02, 0.222, 0)], RING)
steps_ = [(FY - 0.012, 0.226, 0)]
for k in range(7):               # stepped black barrel
    y, r = FY + 0.006 + k * 0.020, 0.222 - k * 0.013
    steps_ += [(y, r, 0.002), (y + 0.016, r - 0.002, 0.002)]
steps_ += [(FY + 0.20, 0.10, 0), (FY + 0.24, 0.0, 0)]
lathe("barrel", steps_, BLACK, steps=2, sharp=25)


def dome(name, y, r, h, m):
    n = 26
    rad = (r * r + h * h) / (2 * h)
    pts = [(y + rad - h - math.sqrt(max(rad * rad - (r * (1 - k / n)) ** 2, 0)) + 0.0, r * (1 - k / n), 0) for k in range(n + 1)]
    return lathe(name, pts, m, steps=1, sharp=180)


dome("el1", FY + 0.000, 0.224, 0.075, COAT_A)
dome("el2", FY + 0.060, 0.165, 0.055, COAT_B)
dome("el3", FY + 0.120, 0.115, 0.035, COAT_C)
lathe("pupil", [(FY + 0.165, 0.10, 0), (FY + 0.165, 0.052, 0.002), (FY + 0.19, 0.050, 0), (FY + 0.19, 0, 0)], GAP)
# status light and microphone on the glass
for x, z, r, m in ((0.0, -0.350, 0.0085, LED),):
    o = lathe("led", [(FY - 0.0055, r, 0), (FY - 0.0056, 0, 0)], m)
    o.location = (x, 0, z)


def pill(name, w, h, d, y, z, m, x=0.0):
    """Rounded slot on the back."""
    bm = bmesh.new()
    n, vs = 24, []
    for s in (1, -1):
        for k in range(n + 1):
            a = -math.pi / 2 + math.pi * k / n
            vs.append((s * (w / 2 - h / 2) + s * math.cos(a) * h / 2, s * math.sin(a) * h / 2))
    f = bm.faces.new([bm.verts.new((p[0], 0, p[1])) for p in vs])
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)], vec=(0, d, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.parent, o.location = rig, (x, y, z)
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments = 0.004, 3
    return o


# rubber cover for the memory card and charging port, under the button
pill("cover_gap", 0.250, 0.074, 0.05, BACK - 0.040, -0.315, GAP)
pill("cover", 0.238, 0.062, 0.05, BACK - 0.0375, -0.315, SHELL)
# microphones on both sides
for s in (1, -1):
    for k in range(5):
        o = lathe("mic", [(0, 0.0075, 0), (0.004, 0, 0)], GAP)
        o.rotation_euler = (0, 0, -s * math.pi / 2)
        o.location = (s * (R + 0.0005), 0.10 - k * 0.032, 0)

# neck, joint and pole (they do not turn with the camera)
stand = bpy.data.objects.new("stand", None)
scene.collection.objects.link(stand)
lathe("foot", [(-0.462, 0, 0), (-0.462, 0.135, 0), (-0.535, 0.135, 0.012), (-0.535, 0, 0)], RING, axis="Z")
lathe("neck", [(-0.52, 0.062, 0), (-0.66, 0.062, 0)], ALU, axis="Z")
lathe("pole", [(-0.64, 0, 0), (-0.64, 0.115, 0.014), (-9.0, 0.115, 0)], ALU, axis="Z", parent=stand)
lathe("pole_ring", [(-0.80, 0.116, 0), (-0.80, 0.1175, 0), (-0.812, 0.1175, 0), (-0.812, 0.116, 0)], GAP, axis="Z", parent=stand)

for o in scene.objects:           # lathe(axis="Z") maps y -> z
    if o.type == "MESH" and o.name in ("foot", "neck", "pole", "pole_ring"):
        o.rotation_euler = (0, 0, 0)


# ---------- light ----------
def area(name, loc, size, power, target=(0, 0, 0), color=(1, 1, 1), size_y=None):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color = power, size, color
    if size_y:
        d.shape, d.size_y = "RECTANGLE", size_y
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    return o


area("top", (-0.4, -0.6, 4.0), 2.6, 175)
area("key", (-3.6, -3.0, 1.7), 1.1, 165, size_y=3.6)
area("rim", (3.6, 1.4, 0.0), 0.7, 170, size_y=6.0)
area("rim2", (-3.4, 2.4, 0.0), 0.6, 85, size_y=6.0)
area("fill", (2.6, -4.6, 0.6), 1.0, 30, size_y=3.0)
w = bpy.data.worlds.new("w")
scene.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.95, 0.97, 1, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.40

# ---------- camera move ----------
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens, cam.data.sensor_width, cam.data.clip_start = 85, 36, 0.01

TURN, DIVE = 190, 26             # frames of the turn and of the flight towards the lens
N = TURN + DIVE
START, END, FAR, NEAR = -40.0, 360.0, 5.6, 2.55


def ease(t):
    return t * t * (3 - 2 * t)


def pose(i):
    """frame -> (turn of the body in degrees, camera position, camera target)"""
    if i < TURN:
        t = i / (TURN - 1)
        up = 1 - ease(max(0, (t - 0.72) / 0.28))                # slightly from above, level at the end
        return START + (END - START) * t, Vector((0, -FAR, 0.34 * up)), Vector((0, 0, -0.10 * up))
    t = (i - TURN + 1) / DIVE
    return END, Vector((0, -FAR * (NEAR / FAR) ** (t ** 1.25), 0)), Vector((0, 0, 0))


def apply(i):
    yaw, loc, tgt = pose(i)
    rig.rotation_euler = (0, 0, math.radians(yaw))
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()


scene.render.engine = "CYCLES"
p = bpy.context.preferences.addons["cycles"].preferences
p.compute_device_type = "METAL"
p.metalrt, p.kernel_optimization_level = "OFF", "OFF"     # much shorter kernel compilation
p.get_devices()
for d in p.devices:
    d.use = d.type == "METAL" or arg("cpu", 0) == 1
scene.cycles.device = arg("device", "GPU")
scene.cycles.samples = SAMPLES
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.015
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.max_bounces = 10
scene.cycles.transparent_max_bounces = 16
scene.cycles.seed = 7
scene.render.use_persistent_data = True
scene.render.film_transparent = True
scene.render.resolution_x, scene.render.resolution_y = WIDTH, WIDTH
scene.view_settings.view_transform = "Khronos PBR Neutral"
scene.view_settings.exposure = arg("exposure", -0.10)
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
sel = arg("frames", "all")
if sel == "all":
    todo = list(dict.fromkeys(i for st in (16, 8, 4, 2, 1) for i in range(0, N, st)))      # coarse set first
    todo = [i for i in todo if not os.path.exists(f"{OUT}/{i:03d}.png")]                      # can be resumed
else:
    todo = [int(x) for x in sel.split(",")]
for i in todo:
    apply(i)
    r = scene.render                  # the turn fits into a part of the square; the flight needs all of it
    r.use_border = r.use_crop_to_border = i < TURN
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = 0.16, 0.84, 0.0, 0.80
    scene.render.filepath = f"{OUT}/{i:03d}.png"
    bpy.ops.render.render(write_still=True)
print("DONE", len(list(todo)))
