# MJS Studio voice clone engine (in-app module).
# Tone-colour conversion based on OpenVoice V2 (MyShell, MIT licence,
# free for commercial use) ONNX build (MIT). No watermark.
# Auto-shift: quality model first; if it cannot load/run on this
# computer, automatically shifts in the background to the lighter
# model. The user only sees sample -> text -> generate -> result.
from pathlib import Path
import hashlib, json, os, platform, subprocess, sys, urllib.request, wave

import os as _os, platform as _pl
def _root():
    if getattr(sys,"frozen",False):
        if _pl.system()=="Windows": return Path(_os.environ.get("LOCALAPPDATA",Path.home()))/"MJS Studio"
        if _pl.system()=="Darwin": return Path.home()/"Library"/"Application Support"/"MJS Studio"
        return Path.home()/".local"/"share"/"MJS Studio"
    return Path(__file__).parent
ROOT = _root()
MODELS = ROOT / "models" / "clone"
SR, N_FFT, HOP = 22050, 1024, 256
# priority first, lighter fallback second (admin log only, not buyer UI)
BUILDS = [
    {"name": "quality", "folder": "fp16", "mb": 66,
     "files": {"converter.onnx": "22a79ab872d1fd3b9da5853f7725b97fddac1a6eee18f8478ea5d010973fa4c3",
               "ref_encoder.onnx": "50742432520f98aabe70148674109fbe66a33f3a73fa5cd014edd600830b6321",
               "config.json": "9dfff60350b8c63f2c664efd92a61b2516efb22671466960f0e5dfebd881fa47"}},
    {"name": "light", "folder": "int8", "mb": 34,
     "files": {"converter.onnx": "17c254cb33ca437f192d80e3bdc9cfdde39620aeb995a472345352e393955b64",
               "ref_encoder.onnx": "2e8b8b34c880b6f5759b31e7a8ee4ac0a5eeeca2362ec5d1270c10793703ad02",
               "config.json": "9dfff60350b8c63f2c664efd92a61b2516efb22671466960f0e5dfebd881fa47"}},
]
BASE_URL = "https://huggingface.co/moonbox-dev/OpenVoiceV2-ONNX/resolve/main"
LOG = ROOT / "clone_engine.log"

def _log(msg):
    try:
        with open(LOG, "a") as f: f.write(msg + "\n")
    except Exception: pass

def capability():
    """(supported, buyer-safe message). No engine names in UI."""
    system, machine = platform.system(), platform.machine().lower()
    if system == "Darwin" and machine in ("x86_64", "amd64"):
        ver = platform.mac_ver()[0] or "0"
        try: major = int(ver.split(".")[0])
        except Exception: major = 0
        if major < 13:
            return False, ("Voice Clone needs Windows, an Apple-silicon Mac, "
                           "or an Intel Mac on macOS 13 or newer. This Mac "
                           "can't run it - all other Studio features work "
                           "normally.")
    return True, ""

def build_order():
    intel = platform.machine().lower() in ("x86_64", "amd64")
    if intel or (os.cpu_count() or 4) <= 4:
        return [BUILDS[1], BUILDS[0]]  # light first: much faster on old Intel
    return BUILDS
def installed_build():
    for b in build_order():
        folder = MODELS / b["folder"]
        if all((folder / f).exists() and (folder / f).stat().st_size > 100
               for f in b["files"]):
            return b
    return None

def deps_ready():
    try:
        import numpy, onnxruntime  # noqa
        return True
    except Exception:
        return False

def status():
    ok, msg = capability()
    if not ok:
        return {"supported": False, "ready": False, "message": msg,
                "installInfo": ""}
    ready = bool(installed_build()) and deps_ready()
    return {"supported": True, "ready": ready,
            "message": ("Voice Clone is ready. Add a sample, write text, "
                        "generate in the copied voice." if ready else
                        "Voice Clone needs a one-time download inside the "
                        "app (about 90 MB). Press the button below - "
                        "nothing else to install."),
            "installInfo": "One-time in-app download, about 90 MB. "
                           "Keep the studio open while it downloads."}

def _download(url, out, sha):
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "MJS-Studio"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk: break
            h.update(chunk); f.write(chunk)
    if h.hexdigest() != sha:
        tmp.unlink(missing_ok=True)
        raise ValueError("Clone download check failed - please try again")
    tmp.replace(out)

def install():
    ok, msg = capability()
    if not ok: raise ValueError(msg)
    if not deps_ready():
        subprocess.run([sys.executable, "-m", "pip", "install", "-q",
                        "--prefer-binary", "onnxruntime==1.23.2", "numpy"],
                       check=True, timeout=900)
    last = None
    for b in build_order():  # fastest suitable first, auto-shift
        try:
            for fname, sha in b["files"].items():
                out = MODELS / b["folder"] / fname
                if out.exists() and hashlib.sha256(
                        out.read_bytes()).hexdigest() == sha:
                    continue
                _download(f"{BASE_URL}/{b['folder']}/{fname}", out, sha)
            _load(b)  # prove it loads on this computer
            _log(f"installed build={b['name']}")
            return {"ok": True, "message": "Voice Clone is ready."}
        except Exception as e:
            last = e; _log(f"build {b['name']} failed: {e}; shifting")
    raise ValueError("Voice Clone could not be prepared on this computer. "
                     "Check your internet and try again. Detail: "
                     + str(last)[:160])

def _spectrogram(wav):
    import numpy as np
    x = np.pad(np.asarray(wav, np.float32),
               ((N_FFT - HOP) // 2, (N_FFT - HOP) // 2), mode="reflect")
    win = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)
    n = 1 + (len(x) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n)[:, None]
    s = np.fft.rfft(x[idx] * win, axis=1)
    return np.sqrt(s.real.astype(np.float64) ** 2 +
                   s.imag.astype(np.float64) ** 2 + 1e-6).T[None].astype(np.float32)

_CACHE = {}
def _load(build):
    if build["name"] in _CACHE: return _CACHE[build["name"]]
    import onnxruntime as ort
    so = ort.SessionOptions()
    so.intra_op_num_threads = min(8, max(2, (os.cpu_count() or 4) - 1))
    so.inter_op_num_threads = 1
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    folder = MODELS / build["folder"]
    sess = {n: ort.InferenceSession(str(folder / f"{n}.onnx"), so,
                                    providers=["CPUExecutionProvider"])
            for n in ("ref_encoder", "converter")}
    _CACHE[build["name"]] = sess
    return sess

def read_wav22(path):
    """Read mono 16-bit WAV at 22050 Hz (app decodes with ffmpeg first)."""
    import numpy as np
    with wave.open(str(path), "rb") as w:
        n, ch, sw, rate = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    if sw != 2: raise ValueError("Unsupported audio format")
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1: x = x.reshape(-1, ch).mean(1)
    if rate != SR: raise ValueError("Audio must be prepared at 22050 Hz")
    return x

def write_wav22(path, x):
    import numpy as np
    y = np.clip(np.asarray(x, np.float32), -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype(np.int16).tobytes())

def _embed(sess, wav22):
    return sess["ref_encoder"].run(
        None, {"spec": _spectrogram(wav22).transpose(0, 2, 1).copy()})[0][..., None]

def embed_sample(wav22):
    """Target embedding: average over up to 5 windows of the sample
    (stronger identity than one pass), auto-shift across builds."""
    import numpy as np
    x = np.asarray(wav22, np.float32)
    # trim near-silence edges
    idx = np.where(np.abs(x) > 0.02)[0]
    if len(idx): x = x[idx[0]:idx[-1] + 1]
    win = SR * 6
    starts = [0] if len(x) <= win else \
        [int(v) for v in np.linspace(0, len(x) - win, min(5, len(x) // win + 1))]
    last = None
    for b in build_order():
        if not (MODELS / b["folder"] / "converter.onnx").exists(): continue
        try:
            sess = _load(b)
            embs = [_embed(sess, x[s:s + win]) for s in starts]
            emb = np.mean(embs, axis=0).astype(np.float32)
            _log(f"embed build={b['name']}")
            return emb
        except Exception as e:
            last = e; _log(f"embed {b['name']} failed: {e}; shifting")
    raise ValueError("Voice Clone is not ready yet - download it first."
                     + (f" Detail: {str(last)[:120]}" if last else ""))

def _convert_window(sess, src, tgt_emb, seed):
    import numpy as np
    spec = _spectrogram(src)
    noise = np.random.default_rng(seed).standard_normal(
        (1, 192, spec.shape[2])).astype(np.float32)
    y = sess["converter"].run(None, {
        "spec": spec, "noise": noise,
        "src_se": _embed(sess, src),
        "tgt_se": np.asarray(tgt_emb, np.float32)})[0]
    return y[0, 0].astype(np.float32)

def convert(src_wav22, tgt_emb, seed=0):
    """Re-voice src into target embedding; auto-shift on failure.
    Long audio converts in 10-second windows (faster, less memory on
    old computers) with a short crossfade between windows."""
    import numpy as np
    src = np.asarray(src_wav22, np.float32)
    last = None
    for b in build_order():
        if not (MODELS / b["folder"] / "converter.onnx").exists(): continue
        try:
            sess = _load(b)
            win, ov = SR * 10, int(SR * 0.25)
            if len(src) <= win:
                y = _convert_window(sess, src, tgt_emb, seed)
            else:
                out = np.zeros(len(src), np.float32); pos = 0; k = 0
                while pos < len(src):
                    seg = src[pos:pos + win]
                    y = _convert_window(sess, seg, tgt_emb, seed + k)
                    y = y[:len(seg)]
                    if pos == 0:
                        out[:len(y)] = y
                    else:
                        n = min(ov, len(y))
                        fade = np.linspace(0, 1, n, dtype=np.float32)
                        out[pos:pos + n] = out[pos:pos + n] * (1 - fade) + y[:n] * fade
                        out[pos + n:pos + len(y)] = y[n:]
                    pos += win - ov; k += 1
                y = out
            _log(f"convert build={b['name']} seconds={len(src)/SR:.1f}")
            return y.astype(np.float32)
        except Exception as e:
            last = e; _log(f"convert {b['name']} failed: {e}; shifting")
            if b["name"] == "quality":
                try: install()
                except Exception: pass
    raise ValueError("Cloned voice generation failed on this computer. "
                     "Try a shorter text. Detail: " + str(last)[:160])
