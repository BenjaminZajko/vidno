"""Rendered frames -> files for the website: camera frames as WebP (large and small) and the goal as one stacked video."""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

src, site, what = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]


def camera(p):
    im = Image.open(p).convert("RGBA")
    for name, k, q in (("l", 1.0, 80), ("s", 0.52, 78)):
        d = site / "cam" / name
        d.mkdir(parents=True, exist_ok=True)
        o = im if k == 1 else im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        o.save(d / (p.stem + ".webp"), quality=q, alpha_quality=85, method=6)


if what == "cam":
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(camera, sorted(src.glob("[0-9]*.png"))))
else:
    for name, w, crf in (("gol", 1920, 25), ("gol-s", 1280, 26)):
        h = w * 9 // 16
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "25", "-i", src / "wide_%03d.png", "-framerate", "25", "-i", src / "crop_%03d.png",
                        "-filter_complex", f"[0]scale={w}:{h}:flags=lanczos[a];[1]scale={w}:{h}:flags=lanczos[b];[a][b]vstack,format=yuv420p",
                        "-c:v", "libx264", "-preset", "veryslow", "-crf", str(crf), "-g", "50", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-colorspace", "bt709", "-movflags", "+faststart", site / f"{name}.mp4"], check=True)
    a, b = (Image.open(src / f"{v}_000.png").convert("RGB") for v in ("wide", "crop"))
    s = Image.new("RGB", (a.width, a.height * 2))
    s.paste(a, (0, 0))
    s.paste(b, (0, a.height))
    s.resize((1280, 1440), Image.LANCZOS).save(site / "img/gol.jpg", quality=82, optimize=True, progressive=True)
    play = json.load(open(sys.argv[4]))
    json.dump([[round(v, 4) for v in c] for c in play["crop"]], open(site / "gol.json", "w"), separators=(",", ":"))
