"""The goal from the 29th minute, from the tracks the program made during a real match.

Player tracks are smoothed; the ball is attached to the player who had it (a single camera cannot place a ball
in the air on the pitch), the two goalkeepers and the referee complete the picture. Then the virtual camera of
the program (sportcam.director) frames the play. Output: play.json for pitch.py.
"""
import json
import sys

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, "src")
from sportcam import director as dr            # noqa: E402
from sportcam.appliance import director_config  # noqa: E402
from sportcam.sports import SPORTS             # noqa: E402

FPS, T0, T1 = 25, -8.0, 2.6
T = np.arange(round((T1 - T0) * FPS)) / FPS + T0
p, _ = pd.read_pickle(sys.argv[1])[0]
p["t"] = (p.frame - (31 * 60 + 37) * 25) / 25
RED = [[8117], [8176], [8298], [8123], [8318], [8377], [8143], [8220], [8133], [8371, 8400]]
PINK = [[8273], [8337], [8348], [8378], [8136], [8167], [8362], [8308], [8319, 8449], [8291, 8427]]


def track(ids):
    g = pd.concat([p[p.id == i] for i in ids]).sort_values("t").drop_duplicates("t")
    t, x, y = g.t.to_numpy(), g.X.to_numpy(), g.Y.to_numpy()
    f = np.arange(-13, 4.01, 0.04)
    X, Y = np.interp(f, t, x), np.interp(f, t, y)
    e = t[-1]
    if e < T1:                      # left the picture: slow down instead of freezing
        m = t > e - 1.6
        k = 1.6 * (1 - np.exp(-np.clip(f - e, 0, None) / 1.6))
        X, Y = X + np.clip(np.polyfit(t[m], x[m], 1)[0], -4, 4) * k, Y + np.clip(np.polyfit(t[m], y[m], 1)[0], -4, 4) * k
    X, Y = gaussian_filter1d(X, 12), gaussian_filter1d(Y, 12)
    return np.stack([np.interp(T, f, X), np.interp(T, f, Y)], 1)


red, pink = [track(i) for i in RED], [track(i) for i in PINK]
gk_red = np.stack([9 + 0.8 * np.sin(T * 0.7), 37.4 + 0.9 * np.sin(T * 0.45)], 1)
side = 1 / (1 + np.exp(-(T + 1.05) / 0.10))
gk_pink = np.stack([103.4 - 1.2 * np.exp(-((T + 1.8) / 0.9) ** 2), 38.3 - 1.7 * side], 1)
P = np.array(red + [gk_red] + pink + [gk_pink] + [track([7838])])
for _ in range(60):                 # two overlapping tracks: keep people apart
    push = np.zeros_like(P)
    for i in range(len(P)):
        for j in range(i):
            d = P[i] - P[j]
            n = np.hypot(*d.T)[:, None] + 1e-6
            f = np.clip(1.25 - n, 0, None) * 0.25 * (d / n + 1e-3)
            push[i] += f
            push[j] -= f
    P = P + gaussian_filter1d(push, 6, axis=1)
P = gaussian_filter1d(P, 3, axis=1)

# ball: pass, run, through ball, shot
V = np.gradient(P, 1 / FPS, axis=1)
S = np.hypot(V[..., 0], V[..., 1])


def foot(i, lead=0.75):
    d = gaussian_filter1d(V[i], 6, axis=0)
    d = d / (np.hypot(*d.T)[:, None] + 0.3)
    return P[i] + d * (lead + 0.35 * np.sin(T * 7.5)[:, None] * np.clip(S[i] / 5, 0, 1)[:, None])


PASSER, RUNNER, SCORER = 9, 3, 4
at = lambda a, t: a[int(round((t - T0) * FPS))]
keys = [(-7.5, foot(PASSER)), (-6.25, foot(RUNNER)), (-3.75, foot(RUNNER)), (-2.75, foot(SCORER)), (-1.45, foot(SCORER))]
ball = np.zeros((len(T), 3))
for k, t in enumerate(T):
    if t < -7.5:
        xy, z = foot(PASSER)[k], 0
    elif t < -6.25:
        u = (t + 7.5) / 1.25
        u = 1 - (1 - u) ** 1.35
        xy, z = (1 - u) * at(foot(PASSER), -7.5) + u * at(foot(RUNNER), -6.25), 0
    elif t < -3.75:
        xy, z = foot(RUNNER)[k], 0
    elif t < -2.75:
        u = (t + 3.75) / 1.0
        u = 1 - (1 - u) ** 1.4
        xy, z = (1 - u) * at(foot(RUNNER), -3.75) + u * at(foot(SCORER), -2.75), 0
    elif t < -1.45:
        xy, z = foot(SCORER)[k], 0
    elif t < -0.80:
        u = (t + 1.45) / 0.65
        a, b = at(foot(SCORER), -1.45), np.array([106.9, 35.4])
        xy, z = a + u * (b - a), 1.75 * np.sin(u * 1.75) / np.sin(1.75)
    else:                            # net, then the ground
        u = t + 0.80
        xy, z = np.array([106.9 + 0.75 * (1 - np.exp(-u * 9)), 35.4 + 0.25 * u / (1 + u)]), max(1.75 - 4.9 * u * u, 0)
    ball[k] = (*xy, z + 0.16)

# view of the fixed camera (pinhole), the same numbers as in pitch.py
W, H, HFOV = 3840, 2160, 98.0
EYE, AIM = np.array([53.0, 75.1 + 39.0, 17.0]), np.array([53.0, 39.0, 0.0])
fw = (AIM - EYE) / np.linalg.norm(AIM - EYE)
rt = np.array([1.0, 0, 0])
up = np.cross(rt, fw) * -1
up = up if up[2] > 0 else -up
F = W / 2 / np.tan(np.radians(HFOV / 2))


def project(X):
    d = np.asarray(X, float) - EYE
    z = d @ fw
    return np.stack([W / 2 + F * (d @ rt) / z, H / 2 - F * (d @ up) / z], -1)


frames = []
for k in range(len(T)):
    feet = project(np.c_[P[:, k], np.zeros(len(P))])
    head = project(np.c_[P[:, k], np.full(len(P), 1.8)])
    h = feet[:, 1] - head[:, 1]
    k2 = min(k + 1, len(T) - 1)
    v = (project(np.c_[P[:, k2], np.zeros(len(P))]) - feet) * FPS
    frames.append(dr.FrameInput(boxes=np.c_[feet[:, 0] - 0.2 * h, head[:, 1], 0.4 * h, h], vel=v, ball=tuple(project(ball[k]))))
cfg = director_config(SPORTS["soccer"], FPS, W, 1.5)
crop = np.asarray(dr.run(frames, W, H, cfg)[0])
print("crop shape", crop.shape, "width share", (crop[:, 2] / W).min().round(3), (crop[:, 2] / W).max().round(3))
json.dump({"fps": FPS, "players": np.round(P, 3).tolist(), "ball": np.round(ball, 3).tolist(), "t": T.round(3).tolist(),
           "eye": EYE.tolist(), "aim": AIM.tolist(), "hfov": HFOV, "size": [W, H], "crop": np.round(crop / W, 5).tolist()},
          open(sys.argv[2], "w"))
print("max km/h", (S.max(1) * 3.6).round(0))
