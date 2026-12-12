"""Live-action / AI B-roll clips mixed over the map animation.

An episode lists clips in <episode>/clips.json:
  [{"file": "clips/hook.mp4", "at": 0.0, "dur": 2.6, "src": 0.5, "fade": 0.35}, ...]
  at   = time in the episode (s) where the clip starts
  dur  = how long it is shown
  src  = where to start reading inside the source clip
  fade = cross-fade in/out length
Frames are extracted once (cover-cropped to 1080x1920, graded toward the
channel's dark navy palette) into <episode>/clips/_frames/<name>/.
"""
import json, os, subprocess
from PIL import Image

W, H, FPS = 1080, 1920, 30
GRADE = ("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
         "eq=saturation=0.82:contrast=1.06:brightness=-0.03,"
         "colorbalance=bs=0.06:bm=0.03:bh=-0.02,vignette=PI/4.5")

def load(ep_dir):
    p = os.path.join(ep_dir, "clips.json")
    if not os.path.exists(p): return []
    out = []
    for c in json.load(open(p)):
        src = os.path.join(ep_dir, c["file"])
        if not os.path.exists(src):
            print("clip missing, skipped:", src); continue
        name = os.path.splitext(os.path.basename(c["file"]))[0]
        fdir = os.path.join(ep_dir, "clips", "_frames", name)
        stamp = os.path.join(fdir, ".stamp")
        key = json.dumps([c.get("src", 0), c["dur"], os.path.getmtime(src)])
        if not (os.path.exists(stamp) and open(stamp).read() == key):
            os.makedirs(fdir, exist_ok=True)
            for f in os.listdir(fdir): os.remove(os.path.join(fdir, f))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(c.get("src", 0)), "-t", str(c["dur"] + 0.5), "-i", src,
                            "-vf", f"fps={FPS},{GRADE}", "-q:v", "2", os.path.join(fdir, "%04d.jpg")], check=True)
            open(stamp, "w").write(key)
        n = len([f for f in os.listdir(fdir) if f.endswith(".jpg")])
        out.append(dict(c, frames=fdir, n=n))
    return out

def frame_at(clips, t):
    """-> (RGBA image, alpha) of the clip visible at t, or None."""
    for c in clips:
        a, d, fd = c["at"], c["dur"], c.get("fade", 0.35)
        if not (a - fd <= t <= a + d): continue
        u = t - a
        alpha = 1.0
        if fd > 0:
            alpha = min(1.0, (u + fd) / fd) if u < 0 else alpha
            alpha = min(alpha, max(0.0, (d - u) / fd))
        if u < 0: continue  # clip starts hard at 'at', fades out at the end
        i = min(c["n"], max(1, int(u * FPS) + 1))
        im = Image.open(os.path.join(c["frames"], f"{i:04d}.jpg")).convert("RGB")
        z = 1.0 + 0.05 * (u / max(d, 0.1))  # slow push-in
        if z > 1.001:
            cw, ch = int(W / z), int(H / z)
            im = im.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)).resize((W, H), Image.BILINEAR)
        return im.convert("RGBA"), alpha
    return None
