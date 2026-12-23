"""3D pitch with the goal from play.json, seen by the fixed camera and by the virtual camera of the program.

  Blender -b --factory-startup -P pitch.py -- --play play.json --out DIR --view wide|crop --width 1600
"""
import json
import math
import random
import sys

import bmesh
import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]


def arg(name, default):
    return type(default)(A[A.index("--" + name) + 1]) if "--" + name in A else default


OUT, WIDTH, SAMPLES, VIEW = arg("out", "/tmp"), arg("width", 1600), arg("samples", 32), arg("view", "wide")
D = json.load(open(arg("play", "play.json")))
L, WID = 106.0, 75.1
random.seed(4)
scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)


def W3(x, y, z=0.0):              # pitch metres -> scene
    return Vector((x - L / 2, WID / 2 - y, z))


def mat(name, color, rough=0.6, spec=0.3):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = spec
    return m


WHITE = mat("team_a", (0.88, 0.87, 0.84), 0.45)
INK = mat("team_b", (0.010, 0.018, 0.040), 0.55, 0.25)
REF = mat("ref", (0.30, 0.31, 0.32), 0.5)
BALL = mat("ball", (1.0, 0.13, 0.010), 0.35)
LINE = mat("line", (0.86, 0.88, 0.84), 0.8, 0.0)
POST = mat("post", (0.90, 0.90, 0.90), 0.35)
TREE = mat("tree", (0.035, 0.085, 0.040), 0.9, 0.0)
tn, tl = TREE.node_tree.nodes, TREE.node_tree.links
info, tr, no, bu, co = (tn.new("ShaderNode" + k) for k in ("ObjectInfo", "ValToRGB", "TexNoise", "Bump", "NewGeometry"))
tr.color_ramp.elements[0].color, tr.color_ramp.elements[1].color = (0.022, 0.066, 0.030, 1), (0.045, 0.100, 0.036, 1)
no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 0.5, 3
bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 0.45, 0.8
tl.new(info.outputs["Random"], tr.inputs[0])
tl.new(tr.outputs[0], tn["Principled BSDF"].inputs["Base Color"])
tl.new(co.outputs["Position"], no.inputs["Vector"])
tl.new(no.outputs["Fac"], bu.inputs["Height"])
tl.new(bu.outputs["Normal"], tn["Principled BSDF"].inputs["Normal"])
FLAG = mat("flag", (1.0, 0.13, 0.010), 0.6)

# grass with mowing stripes and fine grain
GRASS = bpy.data.materials.new("grass")
GRASS.use_nodes = True
nt = GRASS.node_tree
n, l = nt.nodes, nt.links
bs = n["Principled BSDF"]
bs.inputs["Roughness"].default_value = 0.9
bs.inputs["Specular IOR Level"].default_value = 0.05
geo = n.new("ShaderNodeNewGeometry")
sep = n.new("ShaderNodeSeparateXYZ")
l.new(geo.outputs["Position"], sep.inputs[0])


def math_node(op, a, b=None):
    m = n.new("ShaderNodeMath")
    m.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            l.new(v, m.inputs[i])
    return m.outputs[0]


stripe = math_node("GREATER_THAN", math_node("SINE", math_node("MULTIPLY", sep.outputs[0], math.pi / (L / 18))), 0)
big, fine = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeTexNoise")
big.inputs["Scale"].default_value, fine.inputs["Scale"].default_value = 0.09, 5.0
for t in (big, fine):
    l.new(geo.outputs["Position"], t.inputs["Vector"])
val = math_node("ADD", math_node("MULTIPLY", stripe, 0.30),
                math_node("ADD", math_node("MULTIPLY", big.outputs["Fac"], 0.55), math_node("MULTIPLY", fine.outputs["Fac"], 0.22)))
ramp = n.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (0.030, 0.120, 0.034, 1)
ramp.color_ramp.elements[1].color = (0.085, 0.235, 0.060, 1)
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.15, 0.95
l.new(val, ramp.inputs[0])
l.new(ramp.outputs[0], bs.inputs["Base Color"])


def mesh(name, verts, faces, m, smooth=False, parent=None, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.parent, o.location = parent, loc
    return o


mesh("ground", [(-400, -300, 0), (400, -300, 0), (400, 92, 0), (-400, 92, 0)], [(0, 1, 2, 3)], GRASS)

# lines
LW, Z = 0.13, 0.012


def strip(pts, closed=False, w=LW):
    vs, fs, m = [], [], len(pts)
    for i, p in enumerate(pts):
        a = pts[(i - 1) % m] if closed or i else pts[i]
        b = pts[(i + 1) % m] if closed or i < m - 1 else pts[i]
        t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        c = W3(*p, Z)
        nrm = Vector((t.y, t.x, 0)) * w / 2
        vs += [c + nrm, c - nrm]
    for i in range(m if closed else m - 1):
        j = (i + 1) % m
        fs.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    mesh("line", vs, fs, LINE)


def seg(x0, y0, x1, y1):
    e = LW / 2
    if x0 == x1:
        strip([(x0, y0 - e), (x1, y1 + e)])
    else:
        strip([(x0 - e, y0), (x1 + e, y1)])


C = WID / 2
for s in ((0, 0, L, 0), (0, WID, L, WID), (0, 0, 0, WID), (L, 0, L, WID), (L / 2, 0, L / 2, WID)):
    seg(*s)
for x, d in ((0, 1), (L, -1)):
    for depth, half in ((16.5, 20.16), (5.5, 9.16)):
        seg(x + d * depth, C - half, x + d * depth, C + half)
        for s in (-1, 1):
            a, b = sorted((x, x + d * depth))
            seg(a, C + s * half, b, C + s * half)
    a0 = math.acos(5.5 / 9.15)
    strip([(x + d * (11 + 9.15 * math.cos(a)), C + 9.15 * math.sin(a)) for a in [(-a0 + 2 * a0 * k / 40) for k in range(41)]])
    strip([(x + d * 11 + 0.14 * math.cos(a * math.pi / 8), C + 0.14 * math.sin(a * math.pi / 8)) for a in range(16)], True, 0.14)
strip([(L / 2 + 9.15 * math.cos(a * math.pi / 64), C + 9.15 * math.sin(a * math.pi / 64)) for a in range(128)], True)


def rod(a, b, r, m, seg_=12):
    a, b = Vector(a), Vector(b)
    q = (b - a).to_track_quat("Z", "Y")
    vs = [p + q @ Vector((r * math.cos(2 * math.pi * k / seg_), r * math.sin(2 * math.pi * k / seg_), 0)) for p in (a, b) for k in range(seg_)]
    fs = [(k, (k + 1) % seg_, seg_ + (k + 1) % seg_, seg_ + k) for k in range(seg_)] + [tuple(range(seg_)), tuple(range(seg_, 2 * seg_))]
    return mesh("rod", vs, fs, m, True)


# goals with a net
NET = bpy.data.materials.new("net")
NET.use_nodes = True
NET.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.9, 0.9, 1)
for x, d in ((0, -1), (L, 1)):
    y0, y1, h, dep = C - 3.66, C + 3.66, 2.44, 2.0
    for y in (y0, y1):
        rod(W3(x, y, 0), W3(x, y, h), 0.07, POST)
        rod(W3(x, y, h), W3(x + d * 0.9, y, h), 0.025, POST)
        rod(W3(x + d * 0.9, y, h), W3(x + d * dep, y, 0), 0.025, POST)
    rod(W3(x, y0, h), W3(x, y1, h), 0.07, POST)
    rod(W3(x + d * dep, y0, 0.02), W3(x + d * dep, y1, 0.02), 0.025, POST)
    top, bot = [(x, h), (x + d * 0.9, h), (x + d * dep, 0.0)], None
    st = 0.22
    m = int((y1 - y0) / st)
    for k in range(m + 1):
        y = y0 + (y1 - y0) * k / m
        rod(W3(top[0][0], y, top[0][1]), W3(top[1][0], y, top[1][1]), 0.010, NET, 4)
        rod(W3(top[1][0], y, top[1][1]), W3(top[2][0], y, top[2][1]), 0.010, NET, 4)
    for (xa, za), (xb, zb) in zip(top, top[1:]):
        m = int(math.hypot(xb - xa, zb - za) / st)
        for k in range(m + 1):
            X, Zz = xa + (xb - xa) * k / m, za + (zb - za) * k / m
            rod(W3(X, y0, Zz), W3(X, y1, Zz), 0.010, NET, 4)
            for y in (y0, y1):
                if k and Zz < h:
                    rod(W3(x, y, Zz), W3(X, y, Zz), 0.010, NET, 4)
for x in (0, L):
    for y in (0, WID):
        rod(W3(x, y, 0), W3(x, y, 1.5), 0.02, POST)
        a = W3(x, y, 1.5)
        mesh("flag", [a, a + Vector((0.45, 0, -0.16)), a + Vector((0, 0, -0.34))], [(0, 1, 2)], FLAG)

# trees behind the pitch
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
for v in bm.verts:
    v.co *= 1 + 0.10 * math.sin(v.co.x * 5 + v.co.z * 3) * math.cos(v.co.y * 4 + v.co.z * 4)
tm = bpy.data.meshes.new("tree")
bm.to_mesh(tm)
bm.free()
tm.materials.append(TREE)
for p in tm.polygons:
    p.use_smooth = True
for row, (yy, cnt, hh) in enumerate(((64, 74, 7.0), (74, 80, 10.0), (88, 76, 13.5))):
    for k in range(cnt):
        o = bpy.data.objects.new("tree", tm)
        scene.collection.objects.link(o)
        h = hh * random.uniform(0.7, 1.15)
        o.scale = (h * random.uniform(0.34, 0.50), h * 0.40, h * random.uniform(0.55, 0.72))
        o.location = (-215 + 430 * (k + random.uniform(-0.4, 0.4)) / cnt, yy + random.uniform(-3, 3), h * 0.40)
        o.rotation_euler = (0, 0, random.uniform(0, 6))


# ---------- figures ----------
def capsule(name, h, r0, r1, m, parent, loc, up=False):
    """Limb hanging from its joint (or standing on it): radius r0 at the joint, r1 at the end."""
    s, ring, prof = 1 if up else -1, 14, []
    for k in range(6):
        a = math.pi / 2 * (1 - k / 5)
        prof.append((-r0 * math.sin(a), r0 * math.cos(a)))
    for k in range(6):
        a = math.pi / 2 * k / 5
        prof.append((h + r1 * math.sin(a), r1 * math.cos(a)))
    vs = [(max(r, 1e-4) * math.cos(2 * math.pi * j / ring), max(r, 1e-4) * math.sin(2 * math.pi * j / ring), s * z) for z, r in prof for j in range(ring)]
    fs = [(i * ring + j, i * ring + (j + 1) % ring, (i + 1) * ring + (j + 1) % ring, (i + 1) * ring + j) for i in range(len(prof) - 1) for j in range(ring)]
    return mesh(name, vs, fs, m, True, parent, loc)


def empty(parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new("e", None)
    scene.collection.objects.link(o)
    o.parent, o.location = parent, loc
    return o


SCALE = 1.34


class Figure:
    def __init__(self, m, seed):
        self.root = empty()
        self.root.scale = (SCALE,) * 3
        self.body = empty(self.root, (0, 0, 0.90))
        t = capsule("torso", 0.48, 0.150, 0.205, m, self.body, (0, 0, 0.04), up=True)
        t.scale = (0.78, 1.05, 1)
        capsule("neck", 0.10, 0.06, 0.06, m, self.body, (0, 0, 0.62), up=True)
        capsule("head", 0.05, 0.118, 0.125, m, self.body, (0.015, 0, 0.80), up=True)
        self.arm = [capsule("arm", 0.27, 0.062, 0.050, m, self.body, (0, s * 0.235, 0.50)) for s in (1, -1)]
        self.fore = [capsule("fore", 0.24, 0.050, 0.042, m, a, (0, 0, -0.27)) for a in self.arm]
        self.leg = [capsule("leg", 0.40, 0.098, 0.072, m, self.root, (0, s * 0.10, 0.88)) for s in (1, -1)]
        self.shin = [capsule("shin", 0.40, 0.070, 0.050, m, g, (0, 0, -0.40)) for g in self.leg]
        for s in self.shin:
            f = capsule("foot", 0.15, 0.052, 0.045, m, s, (0, 0, -0.42))
            f.rotation_euler = (0, -math.pi / 2, 0)
        self.phase = seed * 1.7

    def pose(self, x, y, yaw, speed, dt, kick=0.0, dive=0.0):
        v = min(speed / 7.0, 1.0)
        self.phase += dt * (2.2 + 1.25 * speed) * (1 if speed > 0.25 else 0.1) * 1.55
        a = self.phase
        sw = 0.12 * min(speed, 1) + 0.80 * v
        self.root.location = W3(x, y, abs(math.sin(a)) * 0.05 * v)
        self.root.rotation_euler = (dive, 0, yaw)
        self.body.rotation_euler = (0, 0.05 + 0.24 * v, 0.10 * math.sin(a) * v)
        for i, s in enumerate((1, -1)):
            q = a if s > 0 else a + math.pi
            hip = sw * math.sin(q) + 0.18 * v
            knee = 0.12 + (0.35 + 1.15 * v) * max(0, math.sin(q + 2.2)) * min(1, speed)
            if kick and s > 0:
                hip, knee = hip * (1 - kick) + kick * 1.15, knee * (1 - kick) + kick * 0.15
            self.leg[i].rotation_euler = (0, -hip, 0)
            self.shin[i].rotation_euler = (0, knee, 0)
            self.arm[i].rotation_euler = (s * (0.14 + dive * 0), 0.85 * sw * math.sin(q), 0)
            self.fore[i].rotation_euler = (0, -(0.35 + 1.0 * v), 0)


P, B, T = D["players"], D["ball"], D["t"]
FPS = D["fps"]
figs = [Figure(WHITE if i < 11 else INK if i < 22 else REF, i) for i in range(len(P))]
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=4, radius=0.20)
me = bpy.data.meshes.new("ball")
bm.to_mesh(me)
bm.free()
me.materials.append(BALL)
for p_ in me.polygons:
    p_.use_smooth = True
ball = bpy.data.objects.new("ball", me)
scene.collection.objects.link(ball)

# motion prepared for all frames, so that any part can be rendered alone
yaws, speeds = [], []
for tr in P:
    ys, ss, last = [], [], None
    for k in range(len(tr)):
        a, b = tr[max(k - 3, 0)], tr[min(k + 3, len(tr) - 1)]
        dt = (min(k + 3, len(tr) - 1) - max(k - 3, 0)) / FPS
        vx, vy = (b[0] - a[0]) / dt, -(b[1] - a[1]) / dt
        s = math.hypot(vx, vy)
        to_ball = math.atan2(-(B[k][1] - tr[k][1]), B[k][0] - tr[k][0])
        want = math.atan2(vy, vx) if s > 1.6 else to_ball
        if last is None:
            last = want
        d = (want - last + math.pi) % (2 * math.pi) - math.pi
        last += max(-0.16, min(0.16, d * 0.22))
        ys.append(last)
        ss.append(s)
    yaws.append(ys)
    speeds.append(ss)


def bump(t, c, w):
    return math.exp(-((t - c) / w) ** 2)


KICKS = {9: [-7.5], 3: [-3.75], 4: [-1.45]}


def pose_all(k, dt=1 / FPS):
    t = T[k]
    for i, f in enumerate(figs):
        kick = sum(bump(t, c, 0.13) for c in KICKS.get(i, []))
        dive = -0.95 * max(0, min(1, (t + 1.05) / 0.35)) if i == 21 else 0.0
        f.pose(P[i][k][0], P[i][k][1], yaws[i][k], speeds[i][k], dt, min(kick, 1), dive)
    ball.location = W3(*B[k])


# ---------- light ----------
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
scene.collection.objects.link(sun)
sun.data.energy, sun.data.angle, sun.data.color = 5.2, math.radians(1.4), (1.0, 0.90, 0.76)
sun.rotation_euler = Vector((0.80, 0.42, -0.46)).to_track_quat("-Z", "Y").to_euler()
w = bpy.data.worlds.new("w")
scene.world = w
w.use_nodes = True
wn, wl = w.node_tree.nodes, w.node_tree.links
tc, sp, rp = wn.new("ShaderNodeTexCoord"), wn.new("ShaderNodeSeparateXYZ"), wn.new("ShaderNodeValToRGB")
wl.new(tc.outputs["Generated"], sp.inputs[0])
wl.new(sp.outputs[2], rp.inputs[0])
rp.color_ramp.elements[0].color, rp.color_ramp.elements[1].color = (0.98, 0.95, 0.90, 1), (0.42, 0.62, 0.90, 1)
rp.color_ramp.elements[1].position = 0.45
wl.new(rp.outputs[0], wn["Background"].inputs[0])
wn["Background"].inputs[1].default_value = 1.15

# ---------- cameras ----------
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
eye, aim = W3(*D["eye"]), W3(*D["aim"])
cam.location = eye
cam.rotation_euler = (aim - eye).to_track_quat("-Z", "Y").to_euler()
cam.data.sensor_width, cam.data.clip_end = 36, 900
BASE = 18 / math.tan(math.radians(D["hfov"] / 2))


def view(k):
    if VIEW == "wide":
        cam.data.lens, cam.data.shift_x, cam.data.shift_y = BASE, 0, 0
        return
    cx, cy, cw = D["crop"][k]                    # shares of the image width
    asp = D["size"][1] / D["size"][0]
    cam.data.lens = BASE / cw
    cam.data.shift_x = (cx - 0.5) / cw
    cam.data.shift_y = -(cy - asp / 2) / cw


if arg("engine", "EEVEE") == "EEVEE":
    scene.render.engine = "BLENDER_EEVEE"
    e = scene.eevee
    e.taa_render_samples = SAMPLES
    e.use_raytracing = False
    e.use_shadows = True
    e.shadow_ray_count, e.shadow_step_count = 2, 8
    e.use_fast_gi = True                         # soft contact shadows
    e.fast_gi_distance = 6
    e.fast_gi_method = "AMBIENT_OCCLUSION_ONLY"
    sun.data.shadow_maximum_resolution = 0.004
else:
    scene.render.engine = "CYCLES"
    pr = bpy.context.preferences.addons["cycles"].preferences
    DEV = arg("device", "GPU")
    if DEV == "GPU":
        pr.compute_device_type = "METAL"
        pr.metalrt, pr.kernel_optimization_level = "OFF", "OFF"     # much shorter kernel compilation
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type == "METAL"
    scene.cycles.device = DEV
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 4
    scene.cycles.seed = 3
scene.render.use_persistent_data = True
scene.render.resolution_x, scene.render.resolution_y = WIDTH, WIDTH * 9 // 16
scene.view_settings.view_transform = "Khronos PBR Neutral"
scene.view_settings.exposure = arg("exposure", -0.20)
scene.render.image_settings.file_format = "PNG"
sel = arg("frames", "all")
todo = list(range(arg("first", 0), len(T), arg("step", 1))) if sel == "all" else [int(x) for x in sel.split(",")]
last = -1
for k in range(max(todo) + 1):
    pose_all(k)
    if k in todo:
        view(k)
        scene.render.filepath = f"{OUT}/{VIEW}_{k:03d}.png"
        bpy.ops.render.render(write_still=True)
print("DONE", len(todo))
