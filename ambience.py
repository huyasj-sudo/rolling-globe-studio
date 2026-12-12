"""Optional external sound beds (CC0 from Openverse), switched in sounds/config.json.

bed(episode, n, sr, duck=None) -> float32 array of length n (zeros if disabled
or if the episode is listed in skip_episodes). The bed loops if shorter than n,
fades in/out, and dips under the narration when a duck curve is given.
"""
import json, os, subprocess
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))


def _cfg():
    p = os.path.join(ROOT, "sounds", "config.json")
    return json.load(open(p)) if os.path.exists(p) else {}


def _decode(path, sr):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1",
                          "-ar", str(sr), "-af", "lowpass=f=1800", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def bed(episode, n, sr, duck=None):
    out = np.zeros(n, np.float32)
    c = _cfg().get("ocean_bed")
    if not c or not c.get("enabled") or episode in c.get("skip_episodes", []):
        return out
    a = _decode(os.path.join(ROOT, c["file"]), sr)
    a /= (np.sqrt(np.mean(a ** 2)) + 1e-9) * 10  # normalise to ~-20 dBFS RMS
    reps = int(np.ceil(n / len(a)))
    a = np.tile(a, reps)[:n]
    f = min(n // 4, int(1.5 * sr))
    a[:f] *= np.linspace(0, 1, f); a[-f:] *= np.linspace(1, 0, f)
    if duck is not None:
        a *= 0.55 + 0.45 * duck[:n]
    out[:] = a * c.get("gain", 0.18)
    print("ambience: ocean_bed on", episode)
    return out


def cues(ep_dir, n, sr):
    """Short CC0 effects at chosen moments, from <ep_dir>/cues.json:
    [{"sound": "cannon_boom", "at": 30.4, "gain": 0.6}, ...]  (files in sounds/sfx/).
    Each clip is already 2-3 s long. Returns float32 array of length n."""
    out = np.zeros(n, np.float32)
    p = os.path.join(ep_dir, "cues.json")
    if not os.path.exists(p):
        return out
    for c in json.load(open(p)):
        a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i",
            os.path.join(ROOT, "sounds", "sfx", c["sound"] + ".mp3"), "-f", "f32le", "-ac", "1",
            "-ar", str(sr), "-"], capture_output=True, check=True).stdout, np.float32).copy()
        a /= np.abs(a).max() + 1e-9
        s0 = int(c["at"] * sr)
        if s0 >= n:
            continue
        a = a[: n - s0]
        out[s0:s0 + len(a)] += a * c.get("gain", 0.5)
    print("cues:", len(json.load(open(p))), "effects")
    return out


def soft_limit(x, k=0.89):
    """Keep peaks under k without lowering the whole mix."""
    t = k * 0.8
    o = np.abs(x) > t
    x[o] = np.sign(x[o]) * (t + (k - t) * np.tanh((np.abs(x[o]) - t) / (k - t)))
    return x
