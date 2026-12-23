"""One picture: the camera on its pole at the touchline, the pitch with the players behind it. Uses camera.py and pitch.py.

  Blender -b --factory-startup -P still.py -- --play play.json --out DIR --width 2400 --samples 128
"""
import math
import os
import sys

from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
pitch = open(HERE + "/pitch.py").read().split("# ---------- cameras ----------")[0]
exec(pitch)                                    # scene, players, light (its own Vector import stays)
FRAME = arg("frame", 118)
for k in range(FRAME + 1):
    pose_all(k)
model = open(HERE + "/camera.py").read()
exec(model[model.index("# ---------- materials"):model.index("# ---------- light")].replace("rig = bpy", "SEG = 192\nrig = bpy", 1))

SPOT = Vector((-20.0, -41.5, 4.4))
for o in (rig, stand):
    o.location, o.scale = SPOT, (0.1, 0.1, 0.1)
rig.rotation_euler = (math.radians(0), 0, math.radians(180 - 34))

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens, cam.data.sensor_width, cam.data.clip_start, cam.data.clip_end = 34, 36, 0.01, 900
cam.location = SPOT + Vector((0.082, -0.44, 0.060))
aim = SPOT + Vector((0.098, 0, -0.006))
cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.dof.use_dof = True
cam.data.dof.focus_distance = 0.40
cam.data.dof.aperture_fstop = arg("fstop", 9.0)

scene.render.engine = "CYCLES"
DEV = arg("device", "GPU")
if DEV == "GPU":
    pr = bpy.context.preferences.addons["cycles"].preferences
    pr.compute_device_type = "METAL"
    pr.metalrt, pr.kernel_optimization_level = "OFF", "OFF"
    pr.get_devices()
    for d in pr.devices:
        d.use = True
c = scene.cycles
c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = DEV, SAMPLES, True, 0.01
c.use_denoising, c.denoiser, c.max_bounces, c.transparent_max_bounces = True, "OPENIMAGEDENOISE", 8, 16
scene.render.resolution_x, scene.render.resolution_y = WIDTH, WIDTH * 9 // 16
scene.view_settings.view_transform = "Khronos PBR Neutral"
scene.view_settings.exposure = arg("exposure", -0.42)
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = OUT + "/still.png"
bpy.ops.render.render(write_still=True)
print("DONE")
