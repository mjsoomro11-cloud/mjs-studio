# MJS Studio v7.28 — Owner: Muhammad Javaid Soomro <mjsoomro11@gmail.com>
# Audio/script -> video: free Wikimedia stock, Openverse photos,
# free AI images (Pollinations), free Edge voices. No setup needed.
# editing timeline, word-timed captions, music, edge-tts voices.
import hashlib, asyncio, base64, os, sys, hashlib, io, zipfile, hmac, json, math, random, re, secrets, shutil, ssl, struct, subprocess, wave
from concurrent.futures import ThreadPoolExecutor
import threading, time, urllib.parse, urllib.request, webbrowser
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import certifi, imageio_ffmpeg

def _root():
    if getattr(sys,"frozen",False):
        import platform as _pl
        if _pl.system()=="Windows": base=Path(os.environ.get("LOCALAPPDATA",Path.home()))/"MJS Studio"
        elif _pl.system()=="Darwin": base=Path.home()/"Library"/"Application Support"/"MJS Studio"
        else: base=Path.home()/".local"/"share"/"MJS Studio"
        base.mkdir(parents=True,exist_ok=True)
        res=Path(getattr(sys,"_MEIPASS",Path(sys.executable).parent))
        for name in ("index.html","update_url.txt","library","templates","demo","models"):
            src,dst=res/name,base/name
            if src.exists() and not dst.exists():
                shutil.copytree(src,dst) if src.is_dir() else shutil.copy2(src,dst)
        return base
    return Path(__file__).parent
ROOT = _root(); WORK = ROOT / "work"; WORK.mkdir(exist_ok=True)
USERS = ROOT / "users.json"; TOKENS = {}; JOBS = {}
FF = imageio_ffmpeg.get_ffmpeg_exe()
SSL = ssl.create_default_context(cafile=certifi.where()); MODELS = {}
CACHE = WORK / "cache"; CACHE.mkdir(exist_ok=True)
ADMIN = "jmuhammad647@gmail.com"  # admin LOGIN email
OLD_ADMIN = "mjsoomro11@gmail.com"  # previous admin login, migrated on load
CONTACT_EMAIL = "mjsoomro11@gmail.com"  # contact/show email (dashboard, sidebar, About)
VERSION = "7.28"
SCENE_TIMEOUT = 40  # v7.25 watchdog: slow scene auto-skips to library

# ---------- v7.20 license: admin.key holder is admin; signed buyer codes ----------
LICENSE_PUB = "f1072d8c7c5f6da1eed1bd6877a6df5b4c89c049e6e5a5c6bc087708ddf470b2:b71e176e7f62d672ac82dc34aa42fbc83dded4073807d380174afb2908ec8104"
ADMIN_KEY = ROOT / "admin.key"
_P=2**256-2**32-977
_N=0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141
_G=(0x79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798,0x483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8)
def _ec_add(P,Q):
    if P is None: return Q
    if Q is None: return P
    x1,y1=P; x2,y2=Q
    if x1==x2 and (y1+y2)%_P==0: return None
    m=((3*x1*x1)*pow(2*y1,-1,_P) if P==Q else (y2-y1)*pow(x2-x1,-1,_P))%_P
    x=(m*m-x1-x2)%_P; return x,(m*(x1-x)-y1)%_P
def _ec_mul(k,P):
    R=None
    while k:
        if k&1: R=_ec_add(R,P)
        P=_ec_add(P,P); k>>=1
    return R
CUSTOMER = (ROOT/"CUSTOMER").exists() or os.environ.get("MJS_CUSTOMER")=="1"
def _admin_priv():
    if CUSTOMER: return None
    for p in (ADMIN_KEY, ROOT/"admin.key.txt", ROOT/"MJS_Admin_Key"/"admin.key"):
        try:
            d=int(p.read_text(encoding="utf-8-sig").strip().strip('"').strip(),16)
            q=_ec_mul(d,_G)
            if f"{q[0]:064x}:{q[1]:064x}"==LICENSE_PUB: return d
        except Exception: pass
    return None
def has_admin_key(): return _admin_priv() is not None
def _b64(b): return base64.urlsafe_b64encode(b).decode().rstrip("=")
def _unb64(t): return base64.urlsafe_b64decode(t+"="*(-len(t)%4))
def make_license(email,plan,until):
    d=_admin_priv()
    if d is None: raise ValueError("Admin key not found on this computer. Put admin.key in the MJS-Studio folder.")
    payload=json.dumps({"e":email,"p":plan,"u":until,"n":secrets.token_hex(4)},separators=(",",":")).encode()
    z=int.from_bytes(hashlib.sha256(payload).digest(),"big")
    while True:
        k=secrets.randbelow(_N-1)+1; r=_ec_mul(k,_G)[0]%_N
        if r:
            sig_s=(pow(k,-1,_N)*(z+r*d))%_N
            if sig_s: break
    return "MJS1."+_b64(payload)+"."+_b64(r.to_bytes(32,"big")+sig_s.to_bytes(32,"big"))
def verify_license(code):
    try:
        _,pb,sb=str(code).strip().split(".")
        payload=_unb64(pb); sig=_unb64(sb)
        r=int.from_bytes(sig[:32],"big"); ss=int.from_bytes(sig[32:],"big")
        if not (1<=r<_N and 1<=ss<_N): return None
        qx,qy=[int(x,16) for x in LICENSE_PUB.split(":")]
        z=int.from_bytes(hashlib.sha256(payload).digest(),"big")
        w=pow(ss,-1,_N); pt=_ec_add(_ec_mul(z*w%_N,_G),_ec_mul(r*w%_N,(qx,qy)))
        if pt is None or pt[0]%_N!=r: return None
        d=json.loads(payload)
        if d.get("p") in PLANS and "@" in str(d.get("e","")) and d.get("u"): return d
    except Exception: pass
    return None

# ---------- persistent jobs / recent videos (v7.5) ----------
JOB_LOCK = threading.Lock()
INDEX = WORK / "projects.json"
STAGE_LABELS = {"wait": "Waiting to start", "scenes": "Making scenes",
                "join": "Joining scenes, captions and sound", "export": "Exporting from cached scenes",
                "done": "Video ready", "error": "Could not make video",
                "cancelled": "Cancelled"}
def _pct(st):
    if st.get("stage") == "done": return 100
    total = max(int(st.get("total") or 0), 0); done = int(st.get("done") or 0)
    if st.get("stage") == "export":
        t0=float(st.get("exportStarted") or time.time())
        return min(99, 92 + (time.time()-t0)/3)
    if st.get("stage") == "join": return 92
    if total:
        base = done / total * 88 + (2 if done else 1)
        # v7.25 heartbeat creep: percent keeps moving while a scene is
        # fetching, up to just before the next scene's percent.
        last = float(st.get("lastProgress") or st.get("started") or 0)
        if st.get("stage") == "scenes" and last and done < total:
            step = 88 / total
            base += min(step * 0.85, max(0.0, time.time() - last) / 20 * step * 0.85)
        return max(1, min(90, round(base, 1)))
    return 1 if st.get("stage") == "scenes" else 0
def _eta(st):
    # v7.13: never extrapolate from tiny % (3% gave a fake 54 min),
    # never show ETA on error/done; rate from finished scenes, capped.
    if st.get("stage") in ("error", "cancelled", "done"): return None
    pct = _pct(st); started = float(st.get("started") or 0)
    if pct < 12 or not started: return None
    elapsed = time.time() - started
    if elapsed < 8: return None
    done = int(st.get("done") or 0); total = int(st.get("total") or 0)
    if st.get("stage") == "join": return 20
    if done >= 1 and total > done:
        eta = elapsed / done * (total - done) + 15  # + join allowance
    else:
        eta = elapsed / pct * (100 - pct)
    return max(5, min(1800, round(eta)))
def job_view(job_id, st):
    return {"job": job_id, "done": st.get("done", 0), "total": st.get("total", 0),
            "stage": st.get("stage", "wait"), "stageLabel": STAGE_LABELS.get(st.get("stage"), "Making video"),
            "pct": _pct(st), "etaSeconds": _eta(st), "error": st.get("error", ""),
            "url": st.get("url", ""), "title": st.get("title", "My video"),
            "template": st.get("template", ""), "started": st.get("started", 0),
            "finished": st.get("finished", 0), "duration": st.get("duration", 0),
            "timings": st.get("timings", {}),
            "detail": st.get("detail", ""), "heartbeat": st.get("heartbeat", 0),
            "poster": f"/poster/{job_id}" if (WORK / job_id / "poster.jpg").exists() else "",
            "scenes": st.get("scenes", []), "paused": bool(st.get("paused"))}
def _index_load():
    try: return json.loads(INDEX.read_text()) if INDEX.exists() else {}
    except Exception: return {}
def _save_job(job_id):
    st = JOBS.get(job_id)
    if not st: return
    clean = {k: v for k, v in st.items() if k != "proc"}
    clean["updated"] = time.time()
    try:
        folder = WORK / job_id; folder.mkdir(exist_ok=True)
        (folder / "job.json").write_text(json.dumps(clean))
        with JOB_LOCK:
            idx = _index_load(); idx[job_id] = clean
            INDEX.write_text(json.dumps(idx))
    except Exception: pass
def _load_jobs():
    idx = _index_load()
    for folder in WORK.iterdir() if WORK.exists() else []:
        if not folder.is_dir() or not folder.name.isalnum(): continue
        jf = folder / "job.json"
        if jf.exists():
            try: idx.setdefault(folder.name, json.loads(jf.read_text()))
            except Exception: pass
        elif (folder / "final.mp4").exists():
            idx.setdefault(folder.name, {"done": 1, "total": 1, "stage": "done",
                "error": "", "url": f"/video/{folder.name}", "title": "My video",
                "template": "", "owner": "", "started": folder.stat().st_mtime,
                "finished": (folder / "final.mp4").stat().st_mtime, "duration": 0})
    for jid, st in idx.items():
        if jid not in JOBS and st.get("stage") in ("scenes", "join", "wait"):
            st = dict(st); st["stage"] = "error"
            st["error"] = "Making was interrupted when the studio closed. Press Make video again."
            idx[jid] = st
    return idx
def jobs_for(who):
    idx = _load_jobs(); active, recent = [], []
    for jid, st in idx.items():
        owner = st.get("owner") or ""
        if owner and owner != who: continue
        if not owner and who != ADMIN: continue
        live = JOBS.get(jid, st)
        if live.get("stage") in ("scenes", "join", "wait"):
            active.append(job_view(jid, live))
        elif live.get("stage") == "done" and (WORK / jid / "final.mp4").exists():
            v = job_view(jid, live)
            if not v["url"]: v["url"] = f"/video/{jid}"
            v["download"] = f"/video/{jid}?dl=1"
            recent.append(v)
    active.sort(key=lambda x: -x["started"]); recent.sort(key=lambda x: -x["finished"])
    return {"active": active, "recent": recent[:24]}
def _make_poster(job_id):
    f = WORK / job_id / "final.mp4"; out = WORK / job_id / "poster.jpg"
    if not f.exists(): return
    try:
        subprocess.run([FF, "-y", "-ss", "0.5", "-i", str(f), "-frames:v", "1",
                        "-vf", "scale=480:-2", str(out)],
                       capture_output=True, timeout=60)
    except Exception: pass

def hashed(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200000).hex()
def save(users): USERS.write_text(json.dumps(users))
def load():
    users = json.loads(USERS.read_text()) if USERS.exists() else {}
    # v7.14: admin login email changed; migrate old admin row (same password)
    if OLD_ADMIN in users and ADMIN not in users:
        users[ADMIN] = users.pop(OLD_ADMIN); save(users)
    elif OLD_ADMIN in users and ADMIN in users:
        users.pop(OLD_ADMIN); save(users)
    return users

PLANS = ("audio", "video", "full")
# user row: [salt, hash, until, plan, token_version, disabled, failed, lock_until]
def _row(users, email):
    u = users.get(email)
    if u is None: return None
    while len(u) < 9: u.append(0 if len(u)<8 else '')
    return u
def plan_of(email):
    if email == ADMIN: return "full"
    u = load().get(email) or []
    return u[3] if len(u) > 3 and u[3] in PLANS else "full"
def check_password(pw):
    if len(pw or "") < 8 or not any(c.isalpha() for c in pw) or not any(c.isdigit() for c in pw):
        raise ValueError("Password must be at least 8 characters with a letter and a number")
def make_user(users, email, pw, days=None, plan="full"):
    check_password(pw)
    old = users.get(email) or []
    salt = secrets.token_hex(16)
    until = str(date.today() + timedelta(days=days)) if days else (old[2] if len(old) > 2 else None)
    version = (old[4] if len(old) > 4 and isinstance(old[4], int) else 0) + 1
    users[email] = [salt, hashed(pw, salt), until,
                    plan if plan in PLANS else "full", version,
                    False if days else (bool(old[5]) if len(old) > 5 else False), 0, 0,
                    old[8] if len(old) > 8 else ""]
    save(users)
def bump(users, email):
    u = _row(users, email)
    if u is not None:
        u[4] = (u[4] if isinstance(u[4], int) else 0) + 1
        save(users)
    for t in [t for t, v in TOKENS.items() if v[0] == email]:
        TOKENS.pop(t, None)
def active(email):
    u = load().get(email)
    if not u: return False
    if len(u) > 5 and u[5]: return False
    if email == ADMIN: return True
    lic = verify_license(u[8]) if len(u) > 8 and u[8] else None
    if not lic or lic["e"] != email: return False
    return str(date.today()) <= lic["u"] and u[2] == lic["u"] and u[3] == lic["p"]
def auth_who(token):
    v = TOKENS.get(token or "")
    if not v: return None
    email, version, exp = v
    u = load().get(email)
    if not u or time.time() > exp or (len(u) > 4 and u[4] != version) or not active(email):
        TOKENS.pop(token, None); return None
    return email

def setup_status():
    return {"adminExists": ADMIN in load(), "canSetup": has_admin_key(),
            "canResetAdmin": has_admin_key(), "version": VERSION}

def setup_admin(d):
    # v7.21: admin.key holder can always set OR reset the admin password,
    # fresh install or old users.json alike. Without the key: buyer copy.
    users = load()
    if not has_admin_key():
        raise ValueError("This copy is for buyers. Enter your license code, or contact support on WhatsApp.")
    if d.get("password") != d.get("confirm"):
        raise ValueError("Both passwords do not match")
    make_user(users, ADMIN, d["password"])
    for t in [t for t, v in TOKENS.items() if v[0] == ADMIN]:
        TOKENS.pop(t, None)
    return login({"email": ADMIN, "password": d["password"]})

def user_rows():
    rows = []
    for e, u in sorted(load().items()):
        if e == ADMIN: continue
        until = u[2] or ""
        try: left = (date.fromisoformat(until) - date.today()).days
        except Exception: left = -1
        disabled = bool(u[5]) if len(u) > 5 else False
        rows.append({"email": e, "until": until, "daysLeft": left,
                     "active": left >= 0 and not disabled,
                     "disabled": disabled,
                     "status": "Disabled" if disabled else ("Active" if left >= 0 else "Expired"),
                     "plan": plan_of(e)})
    return rows

def expiry_info(email):
    if email == ADMIN: return {"until": None, "expiresAt": None}
    until = (load().get(email) or [None,None,None])[2]
    return {"until": until,
            "expiresAt": (until + "T23:59:59") if until else None}

def login(d):
    users = load(); raw = str(d.get("email", "")).strip(); email = raw.lower(); pw = d.get("password", "")
    if raw.startswith("MJS1."):
        lic = verify_license(d.get("email", ""))
        if not lic: raise ValueError("This license code is not valid - contact the admin")
        email = lic["e"]
        if str(date.today()) > lic["u"]:
            raise ValueError("Your access has expired - ask the admin to renew it")
        if email not in users:
            check_password(pw)
            salt = secrets.token_hex(16)
            users[email] = [salt, hashed(pw, salt), lic["u"], lic["p"], 1, False, 0, 0, str(d.get("email","")).strip()]
            save(users)
        else:
            u0 = _row(users, email)
            if not hmac.compare_digest(u0[1], hashed(pw, u0[0])):
                raise ValueError("Wrong password")
            u0[2] = lic["u"]; u0[3] = lic["p"]; u0[8] = str(d.get("email","")).strip(); save(users)
    if email not in users:
        if email == ADMIN and has_admin_key():
            raise ValueError("Admin key found on this computer. Click 'Admin: set / reset password' below and create your admin password.")
        if email == ADMIN:
            raise ValueError("Admin login needs admin.key in the MJS-Studio folder on this computer.")
        raise ValueError("No access - contact the admin")
    u = _row(users, email); salt, h = u[0], u[1]
    if u[7] and time.time() < u[7]:
        mins = max(1, math.ceil((u[7] - time.time()) / 60))
        raise ValueError(f"Too many wrong attempts. Try again in {mins} minute(s).")
    if not hmac.compare_digest(h, hashed(pw, salt)):
        u[6] = (u[6] if isinstance(u[6], int) else 0) + 1
        if u[6] >= 5:
            u[7] = time.time() + 300; u[6] = 0; save(users)
            raise ValueError("Too many wrong attempts. Try again in 5 minutes.")
        save(users)
        raise ValueError("Wrong password")
    if u[5]:
        raise ValueError("Your access is disabled - contact the admin")
    if not active(email):
        raise ValueError("Your access has expired - ask the admin to renew it")
    u[6] = 0; u[7] = 0; save(users)
    t = secrets.token_hex(32)
    TOKENS[t] = (email, u[4] if isinstance(u[4], int) else 0, time.time() + 12 * 3600)
    return {"token": t, "admin": email == ADMIN, "email": email,
            "plan": plan_of(email),
            "version": VERSION, **expiry_info(email)}

def admin(d, who):
    if who != ADMIN or not has_admin_key(): raise PermissionError("Admin only")
    license_code = ""
    users = load(); email = str(d.get("email", "")).strip().lower()
    days = max(int(d.get("days") or 30), 1)
    do = d.get("do")
    if do == "list":
        pass
    elif do == "add" and email and email != ADMIN:
        if "@" not in email: raise ValueError("Enter a valid Gmail address")
        plan = d.get("plan", "full") if d.get("plan") in PLANS else "full"
        until = str(date.today() + timedelta(days=days))
        license_code = make_license(email, plan, until)
        if email in users:
            u = _row(users, email); u[2] = until; u[3] = plan; u[8] = license_code; u[5] = False; save(users)
        else:
            salt = secrets.token_hex(16)
            users[email] = [salt, hashed(secrets.token_hex(16), salt), until, plan, 1, False, 0, 0, license_code]
            save(users)
        bump(load(), email)
    elif do == "extend" and email in users and email != ADMIN:
        u = _row(users, email); cur = u[2]
        base = max(date.today(), date.fromisoformat(cur) if cur else date.today())
        u[2] = str(base + timedelta(days=days))
        license_code = make_license(email, plan_of(email), u[2]); u[8] = license_code
        save(users); bump(load(), email)
    elif do == "password" and email in users and email != ADMIN:
        make_user(users, email, d.get("password", ""), plan=plan_of(email))
        bump(load(), email)
    elif do == "plan" and email in users and email != ADMIN:
        u = _row(users, email)
        u[3] = d.get("plan") if d.get("plan") in PLANS else "full"
        license_code = make_license(email, u[3], u[2] or str(date.today())); u[8] = license_code
        save(users); bump(load(), email)
    elif do == "code" and email in users and email != ADMIN:
        u = _row(users, email)
        license_code = make_license(email, plan_of(email), u[2] or str(date.today()))
        u[8] = license_code; save(users)
    elif do in ("disable", "enable") and email in users and email != ADMIN:
        u = _row(users, email); u[5] = (do == "disable"); save(users); bump(load(), email)
    elif do == "remove" and email != ADMIN:
        users.pop(email, None); save(users)
        for t in [t for t, v in TOKENS.items() if v[0] == email]: TOKENS.pop(t, None)
    else:
        raise ValueError("That admin action is not available")
    return {"users": user_rows(), "licenseCode": license_code}

def change_password(d, who):
    users = load(); u = _row(users, who); salt, h = u[0], u[1]
    if not hmac.compare_digest(h, hashed(d.get("old", ""), salt)):
        raise ValueError("Old password is wrong")
    if d.get("new") != d.get("confirm"):
        raise ValueError("Both new passwords do not match")
    check_password(d.get("new", ""))
    if d.get("new") == d.get("old"):
        raise ValueError("New password must be different from the old password")
    make_user(users, who, d["new"], plan=plan_of(who))
    bump(load(), who)
    return {"ok": True, "message": "Password changed. Please log in again."}

def get(url, headers=None, data=None, timeout=90):
    # v7.25 HARD deadline: urlopen timeout is only socket inactivity, so a
    # slow-drip source could hang a scene for many minutes (the 35% stall).
    req = urllib.request.Request(url, data=data,
        headers={"User-Agent": "MJS-Studio/7.28 (mjsoomro11@gmail.com)", **(headers or {})})
    deadline = time.time() + timeout
    with urllib.request.urlopen(req, context=SSL, timeout=min(timeout, 15)) as r:
        chunks, size = [], 0
        while True:
            if time.time() > deadline:
                raise TimeoutError(f"source took over {timeout}s")
            chunk = r.read1(65536) if hasattr(r, 'read1') else r.read(65536)
            if not chunk: break
            chunks.append(chunk); size += len(chunk)
            if size > 80_000_000: raise ValueError("file too large from source")
    return b"".join(chunks)


# ---------- friendly errors (v7.9): never show raw Python errors ----------
def friendly(e):
    msg = str(e)
    print("error detail:", type(e).__name__, msg)
    if isinstance(e, ValueError) and msg and not any(x in msg for x in
            ("metadata_errors", "ffmpeg:", "Traceback", "unexpected keyword",
             "HTTP Error", "urlopen", "[Errno", "Detail:")):
        return msg
    low = msg.lower()
    if "metadata_errors" in low or "unexpected keyword" in low:
        return ("Listening component needs repair. Close the studio, open "
                "start.command again so it reinstalls, then press Retry.")
    if "ffmpeg" in low:
        return "Video making failed while joining clips. Press Retry."
    if "timed out" in low or "timeout" in low:
        return "The internet service took too long. Check your internet and press Retry."
    if "urlopen" in low or "http error" in low or "connection" in low:
        return "Internet service did not answer. Check your internet and press Retry."
    if "no speech" in low:
        return "No speech found in the audio. Use a clear voice recording."
    if "cancel" in low:
        return "Cancelled"
    return "Something went wrong. Press Retry - if it happens again, restart the studio."

def _patch_av_open():
    """PyAV 19 removed av.open(metadata_errors=...); faster-whisper 1.2.1
    still passes it. Strip it so any av version works (v7.9)."""
    try:
        import av, inspect
        if "metadata_errors" not in inspect.signature(av.open).parameters:
            _orig = av.open
            def _open(*a, **kw):
                kw.pop("metadata_errors", None)
                return _orig(*a, **kw)
            av.open = _open
    except Exception as e:
        print("av patch skipped:", e)

# ---------- transcription: fast model + cache (v7.9) ----------
WHISPER_MODELS = {"fast": "tiny", "balanced": "base", "best": "base"}
def _whisper(quality):
    name = WHISPER_MODELS.get(quality, "tiny")
    if name not in MODELS:
        _patch_av_open()
        from faster_whisper import WhisperModel
        _local = ROOT/"models"/("whisper-"+name)
        MODELS[name] = WhisperModel(str(_local) if _local.exists() else name, compute_type="int8",
            cpu_threads=max(2, min(8, os.cpu_count() or 4)))
    return MODELS[name]
def _audio_duration(path):
    try:
        r = subprocess.run([FF, "-i", str(path)], capture_output=True,
                           text=True, timeout=20)
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
        if m: return int(m.group(1))*3600 + int(m.group(2))*60 + float(m.group(3))
    except Exception: pass
    return 30.0
def _transcribe_fallback(path, t0):
    """v7.13: listening failed -> still make the video: even scenes,
    generic visuals, no captions text. Never a dead end."""
    dur = max(_audio_duration(path), 1.0); scenes = []; t = 0.0
    while t < dur:
        end = min(t + 5.0, dur)
        scenes.append({"start": round(t,3), "end": round(end,3),
                       "dur": round(max(end-t,0.5),3), "text": "", "words": [],
                       "query": "person speaking natural scene"})
        t = end
    return {"scenes": scenes, "duration": round(dur,3), "language": "auto",
            "cached": False, "fallback": True,
            "listenSec": round(time.time()-t0,2)}
def transcribe(path, language=None, quality="fast"):
    quality = quality if quality in WHISPER_MODELS else "fast"
    t0 = time.time()
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()[:24]
    cache = CACHE / f"transcript_{digest}_{language or 'auto'}_{quality}.json"
    if cache.exists():
        try:
            out = json.loads(cache.read_text())
            out["listenSec"] = round(time.time() - t0, 2); out["cached"] = True
            return out
        except Exception: pass
    try: model = _whisper(quality)
    except Exception as e:
        print('whisper load fallback:', e); return _transcribe_fallback(path, t0)
    kw = {"word_timestamps": True, "vad_filter": True,
          "beam_size": 1 if quality == "fast" else 5,
          "condition_on_previous_text": False}
    if language and language != "auto": kw["language"] = language
    try:
        segs, info = model.transcribe(str(path), **kw); segs = list(segs)
    except Exception as e:
        _patch_av_open()
        try:
            segs, info = model.transcribe(str(path), **kw); segs = list(segs)
        except Exception as e2:
            print("transcribe fallback:", e2)
            return _transcribe_fallback(path, t0)
    if not segs: return _transcribe_fallback(path, t0)
    en = segs
    if info.language != "en" and quality == "best":
        try: en = list(model.transcribe(str(path), task="translate",
                                        beam_size=1, vad_filter=True)[0])
        except Exception: en = segs
    scenes = []
    for x in segs:
        words = [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)}
                 for w in (x.words or []) if w.word.strip()]
        if scenes and x.start - scenes[-1]["start"] < 4:
            scenes[-1]["text"] += " " + x.text.strip(); scenes[-1]["words"] += words
        else:
            scenes.append({"start": round(x.start, 3), "text": x.text.strip(), "words": words})
    scenes[0]["start"] = 0
    for i, c in enumerate(scenes):
        c["end"] = round(scenes[i+1]["start"] if i+1 < len(scenes) else info.duration, 3)
        c["dur"] = round(max(c["end"] - c["start"], 0.5), 3)
        c["query"] = " ".join(e.text.strip() for e in en
                              if c["start"] <= (e.start+e.end)/2 < c["end"]) or c["text"]
    out = {"scenes": scenes, "duration": round(info.duration, 3),
           "language": info.language, "cached": False}
    try: cache.write_text(json.dumps(out))
    except Exception: pass
    out["listenSec"] = round(time.time() - t0, 2)
    return out

# ---------- free AI images: turbo (fast) / flux (quality) ----------
def pollinations_url(prompt, w, h, seed, mode, key=""):
    model = "flux" if mode == "flux" else "z-image-turbo"
    q = urllib.parse.quote(prompt[:400], safe="")
    return (f"https://image.pollinations.ai/prompt/{q}?width={w}&height={h}"
            f"&seed={int(seed)}&nologo=true", {})

AI_LOCK = threading.Semaphore(1)  # free source limit: respect it, others queue
def picture(prompt, out, w=720, h=1280, seed=7, mode="turbo"):
    key = hashlib.md5(f"{prompt}|{w}x{h}|{seed}|{mode}".encode()).hexdigest()
    cached = CACHE / f"img_{key}.img"
    if cached.exists() and cached.stat().st_size > 1000:
        return out.write_bytes(cached.read_bytes())
    url, head = pollinations_url(prompt, w, h, seed, mode, "")
    last = None
    for attempt in range(2):
        t_att = time.time()
        try:
            # v7.25: never queue behind other scenes waiting for the free
            # AI source - if busy >8s, fail fast and use the library.
            if not AI_LOCK.acquire(timeout=8):
                raise TimeoutError("AI picture source busy")
            try:
                data = get(url, head, timeout=20)
            finally:
                AI_LOCK.release()
            if data[:2] == b"\xff\xd8" or data[:4] == b"\x89PNG":
                try: cached.write_bytes(data)
                except Exception: pass
                return out.write_bytes(data)
            last = "bad image data"
        except Exception as e:
            last = e; print("image retry:", e)
            # Anonymous free limit is 1 image / 45s per IP (verified 2026-12-12):
            # wait it out once so the video still completes.
            if "402" in str(e) or "busy" in str(e):
                break  # don't stall; scene fallback completes from library
            if time.time() - t_att > 6:
                break  # slow failure: no second long wait
        time.sleep(1)
    raise ValueError("The free AI service did not return an image. "
                     "Try again later or add your own image")

# ---------- free natural stock video: Wikimedia Commons (no key) ----------
def stock(query, keys, out, pick, W, H):
    try:
        return vid_wikimedia(query, out, pick)
    except Exception as e:
        print("wikimedia video failed:", e)
    return False


# ---------- source stack: 7+ image sources, 3+ video sources ----------
def _dl_image(url, out):
    data = get(url, timeout=8)
    if data[:2] == b"\xff\xd8" or data[:4] == b"\x89PNG" or data[8:12] == b"WEBP":
        return out.write_bytes(data)
    raise ValueError("bad image from source")

def img_openverse(query, out, pick=0):
    q = urllib.parse.urlencode({"q": query[:100], "page_size": 10,
                                "license": "cc0,pdm"})
    r = json.loads(get("https://api.openverse.org/v1/images/?" + q, timeout=6))["results"]
    for k in range(min(len(r), 3)):
        try:
            _dl_image(r[(pick + k) % len(r)]["url"], out); return True
        except Exception as e:
            print("openverse image retry:", e)
    return False

def _commons(query, kind, limit=10):
    q = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"{query[:80]} filetype:{kind}", "gsrnamespace": 6,
        "gsrlimit": limit, "prop": "imageinfo",
        "iiprop": "url|mime|size|extmetadata", "iiurlwidth": 1280})
    data = json.loads(get("https://commons.wikimedia.org/w/api.php?" + q, timeout=6))
    pages = (data.get("query") or {}).get("pages") or {}
    out = []
    for pg in pages.values():
        if not pg.get("imageinfo"): continue
        info = pg["imageinfo"][0]
        lic = str(((info.get("extmetadata") or {}).get("LicenseShortName") or {}).get("value") or "").lower()
        if "cc0" in lic or "public domain" in lic or lic in ("pd", "pdm"):
            out.append(info)
    return out

def img_wikimedia(query, out, pick=0):
    infos = [i for i in _commons(query, "bitmap")
             if i.get("mime", "").startswith("image/")]
    for k in range(min(len(infos), 3)):
        info = infos[(pick + k) % len(infos)]
        try:
            _dl_image(info.get("thumburl") or info["url"], out); return True
        except Exception as e:
            print("wikimedia image retry:", e)
    return False

def vid_wikimedia(query, out, pick=0):
    infos = [i for i in _commons(query, "video")
             if i.get("mime", "").startswith("video/")
             and (i.get("size") or 0) < 60_000_000]
    if not infos: return False
    info = sorted(infos, key=lambda i: i.get("size") or 0)[pick % len(infos)]
    out.write_bytes(get(info["url"], timeout=15)); return True

PHOTO_SOURCES = ("openverse", "wikimedia")

def fetch_photo(source, query, out, pick, W, H, keys):
    """One named photo source. Returns True/False, never raises."""
    try:
        if source == "openverse": return img_openverse(query, out, pick)
        if source == "wikimedia": return img_wikimedia(query, out, pick)
    except Exception as e:
        print("photo source failed:", source, e)
    return False

def fetch_any_photo(query, out, pick, W, H, keys):
    # v7.25: sources in PARALLEL with a hard total budget; first success
    # wins, slow source can no longer hold the scene hostage.
    from concurrent.futures import wait as _wait
    temps = {src: out.with_name(out.name + "." + src) for src in PHOTO_SOURCES}
    ex = ThreadPoolExecutor(max_workers=len(PHOTO_SOURCES))
    futs = {ex.submit(fetch_photo, src, query, temps[src], pick, W, H, keys): src
            for src in PHOTO_SOURCES}
    try:
        done, _ = _wait(futs, timeout=14)
        for f in done:
            try:
                if f.result() and temps[futs[f]].exists():
                    out.write_bytes(temps[futs[f]].read_bytes())
                    return futs[f]
            except Exception: pass
    finally:
        ex.shutdown(wait=False)
        for t in temps.values():
            try: t.unlink(missing_ok=True)
            except Exception: pass
    return ""

# ---------- render ----------
def run(job_id, *a):
    p = subprocess.Popen([FF, "-y", "-loglevel", "error", *map(str, a)],
                         stderr=subprocess.PIPE)
    if job_id in JOBS: JOBS[job_id]["proc"] = p
    try:
        _, err = p.communicate(timeout=240)
    except subprocess.TimeoutExpired:
        p.kill(); _, err = p.communicate()
        raise ValueError("Video making failed while joining clips. Press Retry.")
    if JOBS.get(job_id, {}).get("cancel"): raise ValueError("Cancelled")
    if p.returncode: print("ffmpeg detail:", err.decode(errors="ignore")[-400:]); raise ValueError("Video making failed while joining clips. Press Retry.")

def zoom_filter(kind, frames, W, H):
    bw, bh = round(W * 1.2 / 2) * 2, round(H * 1.2 / 2) * 2
    base = (f"scale={bw}:{bh}:force_original_aspect_ratio=increase,"
            f"crop={bw}:{bh},")
    if kind == "out":
        z = f"z='1.15-0.15*on/{frames}'"; x = "x='iw/2-iw/zoom/2'"; y = "y='ih/2-ih/zoom/2'"
    elif kind == "pan-r":
        z = "z='1.12'"; x = f"x='(iw-iw/zoom)*(1-on/{frames})'"; y = "y='ih/2-ih/zoom/2'"
    elif kind == "pan":
        z = "z='1.12'"; x = f"x='(iw-iw/zoom)*on/{frames}'"; y = "y='ih/2-ih/zoom/2'"
    elif kind == "static":
        return (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
                f"crop={W}:{H},fps=30")
    else:  # in
        z = f"z='1+0.15*on/{frames}'"; x = "x='iw/2-iw/zoom/2'"; y = "y='ih/2-ih/zoom/2'"
    return base + f"zoompan={z}:{x}:{y}:d={frames}:s={W}x{H}:fps=30"


def make_sfx(path, boundaries, starts, total, whoosh=True, pop=True, kind=""):
    rate = 44100; frames = int(total * rate)
    buf = [0.0] * frames; rnd = random.Random(7)
    if whoosh:
        for b in boundaries:
            start = int(b * rate); length = int(0.35 * rate); prev = 0.0
            for n in range(length):
                if start + n >= frames: break
                env = math.sin(math.pi * n / length) ** 2
                prev = prev * 0.7 + rnd.uniform(-1, 1) * 0.3
                buf[start + n] += prev * env * 0.5
    if pop:
        for b in starts:
            start = int(b * rate); length = int(0.12 * rate)
            for n in range(length):
                if start + n >= frames: break
                t = n / rate
                env = math.exp(-t * 28)
                buf[start + n] += math.sin(2 * math.pi * (620 + 500 * t) * t) * env * 0.35
    if kind == "riser":
        for b in boundaries:
            start = int(max(b - 0.6, 0) * rate); length = int(0.6 * rate)
            for n in range(length):
                if start + n >= frames: break
                t = n / rate
                buf[start + n] += math.sin(2*math.pi*(180+900*t)*t) * (n/length) * 0.22
    if kind == "ambience":
        prev = 0.0
        for n in range(frames):
            prev = prev*0.995 + rnd.uniform(-1,1)*0.005
            buf[n] += prev * 0.35
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(rate)
        wf.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32767))
                                 for x in buf))

def make_whoosh(path, boundaries, total):
    """Short filtered-noise 'whoosh' at each scene boundary (stdlib only)."""
    rate = 44100; frames = int(total * rate)
    buf = [0.0] * frames; rnd = random.Random(7)
    for b in boundaries:
        start = int(b * rate); length = int(0.35 * rate); prev = 0.0
        for n in range(length):
            if start + n >= frames: break
            env = math.sin(math.pi * n / length) ** 2
            noise = rnd.uniform(-1, 1)
            prev = prev * 0.7 + noise * 0.3  # low-pass sweep feel
            buf[start + n] += prev * env * 0.5
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(rate)
        wf.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32767))
                                 for x in buf))

def _library_pick(d, i, kind, query=""):
    fam = str(d.get("styleFamily") or d.get("category") or "").lower()
    try:
        _idx = json.loads((ROOT / "library" / "index.json").read_text())
        # v7.28 CRITICAL: template preview/demo assets are NEVER scene
        # visuals. Scene pool = bundled library frames only (distinct
        # topic pictures; clips are animated from these frames below).
        items = [x for x in _idx.get("pictures", [])
                 if str(x.get("path","")).startswith("library/")]
    except Exception:
        return None
    if not items: return None
    words = {w for w in re.findall(r"[a-z]{3,}", (query or "").lower())}
    def score(x):
        hay = (str(x.get("topic","")) + " " + str(x.get("family","")) + " " +
               str(x.get("path",""))).lower()
        s = 3 * len(words & set(re.findall(r"[a-z]{3,}", hay)))
        if fam and fam in str(x.get("family","")).lower(): s += 2
        return s
    ranked = sorted(items, key=score, reverse=True)
    # v7.28 long-video variety: whole ranked library is the pool and every
    # asset handed out is reserved for this job, so a 9-minute video never
    # repeats the same library clip/picture until the library is exhausted.
    pool = ranked
    step = 7 if kind == "pictures" else 5
    lock = d.setdefault("_usedLock", threading.Lock())
    with lock:
        used = d.setdefault("_usedAssets", set())
        start = (i * step + int(d.get("seed", 0) or 0)) % len(pool)
        order = [(start + k * step) % len(pool) for k in range(len(pool))]
        # stride order can cycle early when step shares a factor with pool
        # size; append any missed indexes so every asset is reachable.
        seen_idx = set(order)
        order += [j for j in range(len(pool)) if j not in seen_idx]
        for j in order:
            cand = ROOT / pool[j]["path"]
            key = str(cand)
            if cand.exists() and key not in used:
                used.add(key); d["_lastAsset"] = key; return cand
        # Library exhausted (more scenes than assets): start a fresh cycle
        # but never repeat the immediately previous asset.
        last = d.get("_lastAsset", "")
        for j in order:
            cand = ROOT / pool[j]["path"]
            if cand.exists() and str(cand) != last:
                d["_usedAssets"] = {str(cand)}; d["_lastAsset"] = str(cand)
                return cand
    return None
def _library_img(d, i=0, query=""):
    return _library_pick(d, i, "pictures", query) or _preview_img(d)
def _library_clip(d, i=0, query=""):
    """Distinct topic motion clip animated from a library frame.
    Never a template demo video (that was the same-clip-repeated bug)."""
    frame = _library_pick(d, i, "clips", query)
    if not frame: return None
    outdir = WORK / "cache" / "sceneclips"; outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / (frame.stem + ".mp4")
    if out.exists() and out.stat().st_size > 1000: return out
    try:
        subprocess.run([FF, "-y", "-loop", "1", "-i", str(frame),
            "-vf", "scale=832:468:force_original_aspect_ratio=increase,"
                   "crop=640:360:x='(iw-640)*t/4':y='(ih-360)/2',fps=30,"
                   "eq=saturation=1.05,format=yuv420p",
            "-t", "4", "-an", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "28", str(out)], capture_output=True, timeout=60)
    except Exception: pass
    return out if out.exists() and out.stat().st_size > 1000 else frame
def _preview_img(d):
    """Template preview picture: emergency visual so a scene never kills
    the whole video when every online source fails (v7.13)."""
    imgs = sorted((ROOT/"library"/"frames").glob("*.jpg"))
    return imgs[0] if imgs else None
def effect_filter(name, k=1.0):
    """v7.22 effects library: grades/glitch/retro/grain/vignette/flash/shake.
    k = intensity 0..1.5 scaling the strength where the filter allows."""
    k=max(0.0,min(float(k or 1),1.5))
    E={
     "vivid":f"eq=saturation={1+0.45*k:.2f}:contrast={1+0.08*k:.2f}",
     "warm":f"colorbalance=rs={0.18*k:.2f}:gs={0.05*k:.2f}:bs={-0.18*k:.2f}",
     "cool":f"colorbalance=rs={-0.15*k:.2f}:bs={0.20*k:.2f}",
     "bw":"hue=s=0",
     "vintage":f"eq=saturation={1-0.35*k:.2f}:contrast=0.95,colorbalance=rs=0.12:bs=-0.10,vignette",
     "sepia":"colorchannelmixer=0.393:0.769:0.189:0:0.349:0.686:0.168:0:0.272:0.534:0.131",
     "bright":f"eq=brightness={0.12*k:.2f}:saturation=1.10",
     "dark":f"eq=brightness={-0.14*k:.2f}:contrast=1.15:saturation=0.85",
     "blur":f"gblur=sigma={max(1,6*k):.0f}",
     "sharpen":"unsharp=5:5:1.2",
     "vignette":"vignette=PI/4",
     "neon":f"eq=saturation={1+0.8*k:.2f}:contrast=1.2,hue=h=12",
     "cinema":"eq=contrast=1.12:saturation=0.88,colorbalance=rs=0.06:bs=-0.08,vignette=PI/5",
     "teal-orange":"colorbalance=rs=0.14:gs=-0.02:bs=-0.16:rm=-0.10:bm=0.14,eq=saturation=1.15:contrast=1.08",
     "golden":f"colorbalance=rs={0.22*k:.2f}:gs={0.08*k:.2f}:bs={-0.22*k:.2f},eq=brightness=0.04",
     "moonlight":"eq=brightness=-0.08:saturation=0.55,colorbalance=rs=-0.12:bs=0.22",
     "sunset":"colorbalance=rs=0.25:gs=0.02:bs=-0.25,eq=saturation=1.25",
     "forest":"colorbalance=gs=0.16:rs=-0.06:bs=-0.06,eq=saturation=1.15",
     "rose":"colorbalance=rs=0.18:bs=0.08,eq=saturation=1.1:brightness=0.03",
     "mono-red":"hue=s=0,colorbalance=rs=0.25",
     "grain":f"noise=alls={max(4,int(28*k))}:allf=t",
     "retro":f"eq=saturation={1-0.3*k:.2f}:contrast=0.92,noise=alls=14:allf=t,vignette",
     "vhs":"eq=saturation=0.8:contrast=0.95,noise=alls=18:allf=t,rgbashift=rh=3:bh=-3",
     "glitch":"rgbashift=rh=6:bh=-6,noise=alls=10:allf=t",
     "rgb-split":"rgbashift=rh=8:bh=-8",
     "flash":f"eq=brightness='0.35*{k:.2f}*exp(-6*t)':eval=frame",
     "shake":"crop=iw-24:ih-24:x='12+10*sin(28*t)':y='12+8*cos(31*t)',scale=iw+24:ih+24",
     "pulse":"eq=brightness='0.06*sin(6.28*t)':eval=frame",
     "dream":"gblur=sigma=3,eq=brightness=0.08:saturation=1.15",
     "crisp":"unsharp=7:7:1.6,eq=contrast=1.08",
     "soft":"gblur=sigma=2,eq=brightness=0.05:saturation=0.92",
     "hdr":f"eq=contrast={1+0.18*k:.2f}:saturation={1+0.25*k:.2f},unsharp=5:5:0.8",
     "faded":"eq=saturation=0.55:contrast=0.88:brightness=0.06",
     "noir":"hue=s=0,eq=contrast=1.35:brightness=-0.04,vignette=PI/4",
     "candy":f"eq=saturation={1+0.7*k:.2f}:brightness=0.05,hue=h=8",
     "ice":"colorbalance=bs=0.25:rs=-0.1,eq=brightness=0.06:saturation=0.8",
     "ember":"colorbalance=rs=0.28:gs=0.05:bs=-0.28,eq=contrast=1.1",
    }
    return E.get(name,"")
EFFECT_NAMES=["none","vivid","warm","cool","bw","vintage","sepia","bright","dark","blur","sharpen","vignette","neon","cinema","teal-orange","golden","moonlight","sunset","forest","rose","mono-red","grain","retro","vhs","glitch","rgb-split","flash","shake","pulse","dream","crisp","soft","hdr","faded","noir","candy","ice","ember"]

def _scene_part(d, job, W, H, i, s):
    """Render one scene (cached). Returns part filename."""
    dur = max(float(s.get("dur") or (s["end"] - s["start"])), 0.5)
    frames = max(round(dur * 30), 1)
    caps = s.get("caps") or []
    if not caps and s.get("pngs"):
        n = len(s["pngs"])
        caps = [{"png": u, "t0": dur*k/n, "t1": dur*(k+1)/n}
                for k, u in enumerate(s["pngs"])]
    uid = re.sub(r"[^A-Za-z0-9_-]", "", str(s.get("uid", i)))
    own = job / f"{uid}_user"; kind = s.get("media")
    # cache key: everything that changes this scene's pixels
    media_sig = ""
    if kind and own.exists():
        st = own.stat(); media_sig = f"{kind}:{st.st_size}:{int(st.st_mtime)}"
    sig = json.dumps({"s": {k: s.get(k) for k in
        ("uid","media","pick","seed","dur","query","source","effect","effects","fxIntensity","kf","altPath","sticker","stickerX","stickerY","stickerSize","overlayPath","overlayX","overlayY","overlaySize","filter","cinematic","bright","cont","sat","motion","trans","fit","flip","mirror","rotate","scale","posX","posY")},
        "caps": [hashlib.md5(c["png"].encode()).hexdigest() for c in caps],
        "media_sig": media_sig, "size": [W, H], "capSafe": 27, "style": d.get("style"),
        "natural": d.get("natural"), "visual": d.get("visual"),
        "frame": d.get("frame"), "imgMode": d.get("imgMode"),
        "transition": d.get("transition"), "zoom": d.get("zoom"),
        "mediaType": d.get("mediaType"), "demoClip": d.get("demoClip"), "sketch": d.get("sketch"), "cinematic": d.get("cinematic"), "imgStyle": d.get("imgStyle"), "category": d.get("category"), "brandColor": d.get("brandColor"),
        "logo": [d.get("logo"), d.get("logoPos"),
        d.get("logoSize"),
        (job / "logo").stat().st_size if (job / "logo").exists() else 0]},
        sort_keys=True)
    part = job / ("cache_" + hashlib.md5(sig.encode()).hexdigest() + ".mp4")
    if part.exists() and part.stat().st_size > 1000:
        return part.name  # unchanged scene: reuse, re-render stays fast
    png_args = []
    for k, c in enumerate(caps):
        pp = job / f"r{i}_{k}.png"
        pp.write_bytes(base64.b64decode(c["png"].split(",")[1]))
        png_args += ["-i", pp]
    clip = job / f"r{i}_stock.mp4"; still = False
    source = s.get("source") or "auto"
    keys = d.get("keys", {})
    media_type = d.get("mediaType") or "mix"
    _alt_early = None
    if s.get("altPath"):
        _c = (ROOT / str(s["altPath"])).resolve()
        if str(_c).startswith(str(ROOT.resolve())) and _c.exists() and "templates" not in _c.parts:
            _alt_early = _c
    if media_type == "mix" and not (kind and own.exists()):
        media_type = "videos" if i % 2 == 0 else "pictures"
    if _alt_early is not None:
        # v7.25 fallback/library scene: no online fetching at all
        if _alt_early.suffix.lower() == ".mp4":
            src = ["-stream_loop", "-1", "-i", _alt_early]; still = False
        else:
            src = ["-i", _alt_early]; still = True
    elif media_type == "videos" and not (kind == "video" and own.exists()):
        # ONLY VIDEOS: motion clips only, never a picture.
        got = stock(s["query"], keys, clip, int(s.get("pick", 0)) + i, W, H)
        if not got:
            short = " ".join(s["query"].split()[:3])
            got = stock(short, keys, clip, int(s.get("pick", 0)) + i, W, H)
        if got:
            src = ["-stream_loop", "-1", "-i", clip]
        else:
            demo = _library_clip(d, i, s.get('query',''))
            if not demo or not Path(demo).exists():
                raise ValueError("No motion clip available - press Retry")
            src = ["-stream_loop", "-1", "-i", demo]
        still = False
    elif kind and own.exists() and not (media_type == "pictures"
                                         and kind == "video"):
        src = ["-stream_loop", "-1", "-i", own] if kind == "video" else ["-i", own]
        still = kind == "image"
    elif kind == "video" and own.exists() and media_type == "pictures":
        frame = job / f"r{i}_frame.jpg"
        run("", "-i", own, "-frames:v", "1", "-q:v", "3", frame)
        src = ["-i", frame]; still = True
    elif source in PHOTO_SOURCES:
        img = job / f"r{i}_photo.img"
        if fetch_photo(source, s["query"], img, int(s.get("pick", 0)) + i, W, H, keys) or \
           fetch_any_photo(s["query"], img, int(s.get("pick", 0)) + i, W, H, keys):
            src = ["-i", img]
        else:
            src = ["-i", _library_img(d, i, s.get('query',''))]
        still = True
    elif media_type == "pictures" and d.get("visual") in ("video", "photo", "mix"):
        # ONLY PICTURES: real photo or AI picture with zoom/motion, no clips.
        img = job / f"r{i}_photo.img"
        if fetch_any_photo(s["query"], img, int(s.get("pick", 0)) + i, W, H, keys):
            src = ["-i", img]; still = True
        else:
            prompt = f"{s['query']}, {d['style']}, {d.get('imgStyle') or ''}, no text"
            ai = job / (hashlib.md5((prompt+str(s.get("seed",7))).encode())
                        .hexdigest() + ".img")
            if not ai.exists():
                try: picture(prompt, ai, W*3//4 if d.get("draft") else W, H*3//4 if d.get("draft") else H, seed=s.get("seed", 7),
                        mode=d.get("imgMode", "turbo"))
                except Exception: ai = _library_img(d, i, s.get('query',''))
            src = ["-i", ai]; still = True
    elif d.get("visual") in ("video", "photo", "mix") or d.get("natural"):
        visual = d.get("visual") or "video"
        if visual == "mix":
            visual = "video" if i % 2 == 0 else "photo"
        # TEMPLATE TRUTH: natural templates try real stock video first
        # Wikimedia video first, then a real photo, then an AI image.
        if visual == "video" and stock(s["query"], keys, clip, int(s.get("pick", 0)) + i, W, H):
            src = ["-stream_loop", "-1", "-i", clip]
        else:
            img = job / f"r{i}_photo.img"
            if fetch_any_photo(s["query"], img, int(s.get("pick", 0)) + i, W, H, keys):
                src = ["-i", img]; still = True
            else:
                prompt = f"{s['query']}, {d['style']}, {d.get('imgStyle') or ''}, no text"
                ai = job / (hashlib.md5((prompt+str(s.get("seed",7))).encode())
                            .hexdigest() + ".img")
                if not ai.exists():
                    try: picture(prompt, ai, W*3//4 if d.get("draft") else W, H*3//4 if d.get("draft") else H, seed=s.get("seed", 7),
                            mode=d.get("imgMode", "turbo"))
                    except Exception: ai = _library_img(d, i, s.get('query',''))
                src = ["-i", ai]; still = True
    else:
        # TEMPLATE TRUTH: styled templates (2D/3D/anime/cartoon/comic/
        # watercolor/chalkboard/historical/cinema/health-info) generate
        # AI images in that exact style — never a silent stock photo.
        prompt = f"{s['query']}, {d['style']}, {d.get('imgStyle') or ''}, no text"
        ai = job / (hashlib.md5((prompt+str(s.get("seed",7))).encode())
                    .hexdigest() + ".img")
        if not ai.exists():
            try:
                picture(prompt, ai, W*3//4 if d.get("draft") else W, H*3//4 if d.get("draft") else H, seed=s.get("seed", 7),
                        mode=d.get("imgMode", "turbo"))
            except Exception as e:
                print("styled fallback to template preview:", e)
                ai = _library_img(d, i, s.get('query',''))
        src = ["-i", ai]; still = True
    _cine = s.get("cinematic") or d.get("cinematic") or ""
    if _cine:
        _cb = ROOT / "templates" / "cinematic" / (re.sub(r"[^a-z0-9-]","",str(_cine)) + ".jpg")
        if _cb.exists():
            src = ["-i", _cb]; still = True
    if s.get("altPath"):
        _alt = (ROOT / str(s["altPath"])).resolve()
        if str(_alt).startswith(str(ROOT.resolve())) and _alt.exists() and "templates" not in _alt.parts:
            if _alt.suffix.lower() == ".mp4":
                src = ["-stream_loop", "-1", "-i", _alt]; still = False
            else:
                src = ["-i", _alt]; still = True
    trans = s.get("trans") or d.get("transition", "fade")
    motion = s.get("motion") or d.get("zoom", "variety")
    if still:
        # v7.22 picture rule: fade between pictures ONLY.
        # No zoom-in/out pulsing, no slide back-and-forth.
        motion = "static"
        if trans != "cut": trans = "fade"
    elif trans in ("slide-left", "slide-right", "zoom"):
        trans = "slide" if trans != "zoom" else "fade"
    if motion == "variety": motion = "static"
    pre = ("hflip," if (s.get("flip") or s.get("mirror")) else "") + \
          ("transpose=1," if s.get("rotate") else "")
    fitmode = s.get("fit") or "fill"
    if fitmode == "crop":
        fit = (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
               f"crop={W}:{H},fps=30")
    elif fitmode == "fit-blur":
        fit = (f"split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,"
               f"crop={W}:{H},gblur=sigma=24[bg];"
               f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
               f"[bg][fg]overlay=(W-w)/2:(H-h)/2")
    elif fitmode == "fit-color":
        fit = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
               f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x14162e")
    elif still:
        fit = zoom_filter(motion, frames, W, H)
    else:
        fit = (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
               f"crop={W}:{H},fps=30")
    _fxnames = list(s.get("effects") or ([s.get("effect")] if s.get("effect") not in (None,"","none") else []))
    if s.get("filter") and s["filter"] not in ("none","") and s["filter"] not in _fxnames:
        _fxnames.append(s["filter"])
    fx = ",".join(f for f in (effect_filter(n, s.get("fxIntensity",1)) for n in _fxnames) if f)
    adj = (f"eq=brightness={float(s.get('bright',0)):.3f}:"
           f"contrast={float(s.get('cont',1)):.3f}:"
           f"saturation={float(s.get('sat',1)):.3f}")
    # Size & Position: scale scene, offset inside frame (real render)
    try: sc = max(0.5, min(float(s.get("scale", 1) or 1), 2.0))
    except Exception: sc = 1.0
    px = int(max(-W, min(float(s.get("posX", 0) or 0), W)))
    py = int(max(-H, min(float(s.get("posY", 0) or 0), H)))
    sizepos = ""
    kf = s.get("kf") or {}
    if kf.get("on"):
        # v7.22 basic keyframes: position/scale/opacity start -> end
        def _kf(key, default):
            try: return float(kf.get(key, default))
            except Exception: return default
        x0,x1=_kf("x0",0),_kf("x1",0); y0,y1=_kf("y0",0),_kf("y1",0)
        s0,s1=max(.5,min(_kf("scale0",1),2)),max(.5,min(_kf("scale1",1),2))
        o0,o1=max(0,min(_kf("opacity0",1),1)),max(0,min(_kf("opacity1",1),1))
        p=f"(t/{max(dur,0.1):.3f})"
        sizepos=(f",scale=w='trunc(iw*({s0:.3f}+({s1-s0:.3f})*{p})/2)*2':"
                 f"h='trunc(ih*({s0:.3f}+({s1-s0:.3f})*{p})/2)*2':eval=frame"
                 f",crop={W}:{H}:x='max(0\\,min(iw-{W}\\,(iw-{W})/2+({x0:.0f}+({x1-x0:.0f})*{p})))'"
                 f":y='max(0\\,min(ih-{H}\\,(ih-{H})/2+({y0:.0f}+({y1-y0:.0f})*{p})))'"
                 f",format=rgba,colorchannelmixer=aa='{o0:.2f}+({o1-o0:.2f})*{p}'")
    elif sc != 1.0 or px or py:
        sw = max(2, round(W * sc / 2) * 2); sh = max(2, round(H * sc / 2) * 2)
        pw, ph = max(sw, W), max(sh, H)
        cx = max(0, min(pw - W, (pw - W) // 2 + px))
        cy = max(0, min(ph - H, (ph - H) // 2 + py))
        sizepos = (f",scale={sw}:{sh},pad={pw}:{ph}:{(pw-sw)//2}:{(ph-sh)//2}:color=black"
                   f",crop={W}:{H}:{cx}:{cy}")
    if _cine and still:
        reveal = max(dur * 0.85, 0.4)
        paper = {"chalkboard":"0x164630","glassboard":"0x122030","blueprint":"0x123e96",
                 "neon-glow":"0x0c0a1c","motion-explainer":"0x18246e"}.get(str(_cine),"white")
        flt = (f"[0:v]{pre}scale={W}:{H}:force_original_aspect_ratio=increase,"
               f"crop={W}:{H},loop=loop=-1:size=1:start=0,fps=30,"
               f"setpts=N/(30*TB)[base];"
               f"color={paper}:s={W}x{H}:r=30[paper];"
               f"color=0xf4530a:s=7x{H}:r=30[pencil];"
               f"[base][paper]overlay=x='W*clip(t/{reveal:.3f},0,1)':y=0:eval=frame[rev];"
               f"[rev][pencil]overlay=x='W*clip(t/{reveal:.3f},0,1)-7':y=0:eval=frame")
        if fx: flt += f",{fx}"
    elif d.get("sketch") and still:
        # v7.13 sketch DRAWING: lines reveal progressively left-to-right
        # over paper, pencil line moves with the reveal, scene by scene.
        reveal = max(dur * 0.85, 0.4)
        paper = "0x14532d" if "chalk" in str(d.get("template","")).lower() else "white"
        flt = (f"[0:v]{pre}scale={W}:{H}:force_original_aspect_ratio=increase,"
               f"crop={W}:{H},loop=loop=-1:size=1:start=0,fps=30,"
               f"setpts=N/(30*TB)[base];"
               f"color={paper}:s={W}x{H}:r=30[paper];"
               f"color=0x222222:s=7x{H}:r=30[pencil];"
               f"[base][paper]overlay=x='W*clip(t/{reveal:.3f},0,1)':y=0:eval=frame[rev];"
               f"[rev][pencil]overlay=x='W*clip(t/{reveal:.3f},0,1)-7':y=0:eval=frame")
    else:
        flt = f"[0:v]{pre}{fit}{sizepos},setsar=1,{adj}" + (f",{fx}" if fx else "")
    if trans == "dissolve":
        flt += f",fade=t=in:d=0.45,fade=t=out:st={max(dur-.45,0):.3f}:d=0.45"
    elif trans == "slide" and not still:
        flt += (f",scale={W+180}:{H},crop={W}:{H}:"
                f"x='180*(1-min(n/11,1))':y=0,"
                f"fade=t=out:st={max(dur-.2,0):.3f}:d=0.2")
    elif trans in ("fade", "blur-fade"):
        flt += f",fade=t=in:d=0.25,fade=t=out:st={max(dur-.25,0):.3f}:d=0.25"
    if trans == "blur-fade":
        flt += (f",gblur=sigma=9:enable='lt(t,0.3)+"
                f"gt(t,{max(dur-.3,0):.3f})'")
    # v7.22 2D motion: animated character walks across animated-style
    # scenes so 2D is motion video, never a standing picture.
    _cat = str(d.get("category") or "")
    _anim = None
    if still and not d.get("sketch") and _cat in ("Animation","Cartoon","Kids","Storybook"):
        _cand = ROOT / "templates" / "anim" / ("stick.mov" if "stick" in str(d.get("template","")).lower() else "roundhead.mov")
        if _cand.exists(): _anim = _cand
    if _anim:
        flt += "[vbase]"
    else:
        flt += "[v0]"
    logo = job / "logo"
    _cap_off = 1
    _next_idx = 1 + len(caps)
    _logo_idx = _anim_idx = _sticker_idx = _overlay_idx = None
    if d.get("logo") and logo.exists():
        _logo_idx = _next_idx; _next_idx += 1
    if _anim:
        _anim_idx = _next_idx; _next_idx += 1
    _sticker = None
    if s.get("sticker"):
        _sp = ROOT / "templates" / "stickers" / (re.sub(r"[^a-z0-9-]","",str(s["sticker"])) + ".png")
        if _sp.exists(): _sticker = _sp; _sticker_idx = _next_idx; _next_idx += 1
    _overlay = None
    if s.get("overlayPath"):
        _op = (ROOT / str(s["overlayPath"])).resolve()
        if str(_op).startswith(str(ROOT.resolve())) and _op.exists() and _op.suffix.lower() in (".jpg",".jpeg",".png",".webp"):
            _overlay = _op; _overlay_idx = _next_idx; _next_idx += 1
    if _anim:
        _aw = max(120, W//3)
        flt += (f";[{_anim_idx}:v]scale={_aw}:-1[anim];[vbase][anim]overlay="
                f"x='-w+(W+w)*min(t/{max(dur,0.1):.3f},1)':y=H-h-{max(20,H//14)}:eval=frame[v0]")
    for k, c in enumerate(caps):
        # v7.28 caption cutoff fix: caption PNGs are drawn at the selected
        # size, but draft render may downscale the frame (1080p -> 720p).
        # Always scale the caption layer to the actual render frame first,
        # otherwise captions overflow the bottom/right and look half cut.
        flt += (f";[{k+_cap_off}:v]scale={W}:{H}[cap{k}];[v{k}][cap{k}]overlay="
                f"enable='gte(t,{float(c['t0']):.3f})*lt(t,{float(c['t1']):.3f})'"
                f"[v{k+1}]")
    _lbl = len(caps)
    if _overlay_idx is not None:
        _ow = max(60, int(W * float(s.get("overlaySize", 32) or 32) / 100))
        _ox = max(0, min(92, float(s.get("overlayX", 62) or 0)))
        _oy = max(0, min(92, float(s.get("overlayY", 8) or 0)))
        flt += (f";[{_overlay_idx}:v]scale={_ow}:-1,format=rgba,"
                f"colorchannelmixer=aa=0.92[ovl];[v{_lbl}][ovl]overlay="
                f"x='(W-w)*{_ox/100:.3f}':y='(H-h)*{_oy/100:.3f}'[v{_lbl+1}]")
        _lbl += 1
    if _sticker_idx is not None:
        _sw = max(70, int(W * float(s.get("stickerSize", 34) or 34) / 100))
        _sx = max(0, min(92, float(s.get("stickerX", 58) or 0)))
        _sy = max(0, min(92, float(s.get("stickerY", 74) or 0)))
        # animated sticker: gentle pulse + bounce, drawn asset, own design
        flt += (f";[{_sticker_idx}:v]format=rgba,scale=w='{_sw}*(1+0.07*sin(6*t))':"
                f"h=-1:eval=frame[stk];[v{_lbl}][stk]overlay="
                f"x='(W-w)*{_sx/100:.3f}':y='(H-h)*{_sy/100:.3f}-8*abs(sin(3*t))':eval=frame[v{_lbl+1}]")
        _lbl += 1
    if _logo_idx is not None:
        lw = max(int(W * float(d.get("logoSize", 18)) / 100), 24)
        pos = {"top-left": "24:24", "top-right": "W-w-24:24",
               "bottom-left": "24:H-h-24", "bottom-right": "W-w-24:H-h-24",
               "centre": "(W-w)/2:(H-h)/2"}.get(d.get("logoPos"), "W-w-24:24")
        flt += (f";[{_logo_idx}:v]scale={lw}:-1[logo];"
                f"[v{_lbl}][logo]overlay={pos}[v{_lbl+1}]")
        _lbl += 1
    caps = caps + [{}] * (_lbl - len(caps))
    frame = d.get("frame") or ""
    fb = {"border": f"drawbox=x=10:y=10:w=iw-20:h=ih-20:color=0xe63950:t=14,"
                    f"drawbox=x=30:y=30:w=iw-60:h=ih-60:color=0xf2a81d:t=4",
          "news": "drawbox=x=0:y=ih-110:w=iw:h=110:color=0xb41423:t=fill,"
                  "drawbox=x=0:y=ih-140:w=iw*0.4:h=30:color=0x14162e:t=fill",
          "quote": "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=22",
          "polaroid": "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=34,"
                      "drawbox=x=0:y=ih-90:w=iw:h=90:color=white:t=fill",
          "split": "drawbox=x=0:y=ih/2-4:w=iw:h=8:color=white:t=fill",
          "magazine": "drawbox=x=0:y=0:w=iw:h=80:color=0x14162e:t=fill,"
                      "drawbox=x=0:y=ih-56:w=iw:h=56:color=0xe63950:t=fill"}.get(frame, "")
    flt += f";[v{len(caps)}]" + (fb + "," if fb else "") + "format=yuv420p[out]"
    preset = "ultrafast" if d.get("draft") else "superfast"
    crf = "30" if d.get("draft") else "23"
    encoders = []
    hw = _hw_encoder()
    if hw and d.get("hwEncode", True): encoders.append(hw)
    encoders.append(["-c:v", "libx264", "-preset", preset, "-crf", crf])
    last = None
    for enc in encoders:
        try:
            logo_args = ["-i", job / "logo"] if _logo_idx is not None else []
            anim_args = ["-stream_loop", "-1", "-i", _anim] if _anim else []
            sticker_args = ["-loop", "1", "-i", _sticker] if _sticker else []
            overlay_args = ["-loop", "1", "-i", _overlay] if _overlay else []
            run(d["job"], *src, *png_args, *logo_args, *anim_args, *sticker_args, *overlay_args, "-filter_complex", flt,
                "-map", "[out]", "-frames:v", frames, "-an", *enc, part)
            last = None; break
        except ValueError as e:
            last = e
            if JOBS.get(d["job"], {}).get("cancel"): raise
    if last:
        # v7.13 last-resort simple render (no caps/logo/filter extras)
        simple = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,"
                  f"crop={W}:{H},fps=30,format=yuv420p[out]")
        run(d["job"], *src, "-filter_complex", simple, "-map", "[out]",
            "-frames:v", frames, "-an", "-c:v", "libx264",
            "-preset", "ultrafast", "-crf", "26", part)
    return part.name

_HW = None
def _hw_encoder():
    global _HW
    if _HW is not None: return _HW or None
    _HW = []
    try:
        out = subprocess.run([FF, "-hide_banner", "-encoders"],
                             capture_output=True, text=True, timeout=15).stdout
        import platform
        if platform.system() == "Darwin" and "h264_videotoolbox" in out:
            _HW = ["-c:v", "h264_videotoolbox", "-b:v", "6M", "-allow_sw", "1"]
        elif platform.system() == "Windows" and "h264_nvenc" in out:
            _HW = ["-c:v", "h264_nvenc", "-preset", "p1", "-cq", "23"]
        elif platform.system() == "Windows" and "h264_qsv" in out:
            _HW = ["-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "23"]
    except Exception: pass
    return _HW or None

def _fallback_part(d, job, W, H, i, s):
    """v7.25: instant library scene (respecting pictures/videos choice)
    when online fetching is slow or fails - video never stops."""
    mt = d.get("mediaType") or "mix"
    want_video = mt == "videos" or (mt == "mix" and i % 2 == 0)
    asset = _library_clip(d, i, s.get('query','')) if want_video else _library_img(d, i, s.get('query',''))
    if not asset or not Path(asset).exists():
        asset = _library_img(d, i, s.get('query','')) or _library_clip(d, i, s.get('query',''))
    if not asset: raise ValueError("No library visual available - press Retry")
    s2 = dict(s); s2["altPath"] = str(Path(asset).resolve().relative_to(ROOT.resolve()))
    return _scene_part(d, job, W, H, i, s2)

def render(d, owner=""):
    job_id = d["job"]; job = WORK / job_id
    W, H = d.get("size", [720, 1280])
    if d.get("draft") and max(W, H) > 1280:
        W, H = (864, 1080) if abs(W/H-0.8)<0.05 else ((720, 1280) if H > W else ((1280, 720) if W > H else (720, 720)))
    if (W, H) not in [(720,1280),(1280,720),(720,720),(1080,1920),(1920,1080),(1080,1080),(864,1080),(1080,1350),(3840,2160),(2160,3840),(2160,2160),(2160,2700)]:
        raise ValueError("size")
    scenes = d["scenes"]; total = len(scenes)
    title = str(d.get("title") or d.get("template") or
                (scenes[0].get("text") if scenes else "") or "My video")[:90]
    _prev = {}
    try:
        _pj = json.loads((job / "job.json").read_text())
        _prev = {int(x["i"]): x.get("part","") for x in _pj.get("scenes",[])
                 if x.get("part") and (job / x["part"]).exists()}
        if _pj.get("size") and list(_pj["size"]) != [W, H]:
            _prev = {}  # export quality changed: cached parts are wrong size
    except Exception: pass
    JOBS[job_id] = {"done": 0, "total": total, "stage": "scenes",
                    "error": "", "url": "", "cancel": False, "owner": owner,
                    "title": title, "template": str(d.get("template") or ""),
                    "started": time.time(), "finished": 0, "duration": 0,
                    "lastProgress": time.time(), "heartbeat": time.time(),
                    "size": [W, H],
                    "detail": "Making scenes - slow scenes auto-skip to the library",
                    "scenes": [{"i": i, "status": "waiting", "part": "",
                                "text": str(sc.get("text") or "")[:120]}
                               for i, sc in enumerate(scenes)]}
    _save_job(job_id)
    lock = threading.Lock()
    try:
        def work(i_s):
            i, s = i_s
            while JOBS[job_id].get("paused") and not JOBS[job_id]["cancel"]:
                time.sleep(0.4)
            if JOBS[job_id]["cancel"]: raise ValueError("Cancelled")
            if d.get("exportOnly") and i in _prev:
                with lock:
                    JOBS[job_id]["scenes"][i].update(status="done", part=_prev[i])
                    JOBS[job_id]["done"] += 1; _save_job(job_id)
                return _prev[i]
            with lock:
                JOBS[job_id]["scenes"][i]["status"] = "making"; _save_job(job_id)
            # v7.25 WATCHDOG: hard per-scene deadline. A hanging picture/
            # video source can no longer freeze the job (the 35% stall):
            # after SCENE_TIMEOUT the scene auto-skips to the bundled
            # library and the video keeps moving. Same on any scene error.
            ex1 = ThreadPoolExecutor(max_workers=1)
            fut = ex1.submit(_scene_part, d, job, W, H, i, s)
            try:
                name = fut.result(timeout=SCENE_TIMEOUT)
            except Exception as e:
                if JOBS[job_id]["cancel"]: raise ValueError("Cancelled")
                print(f"scene {i+1} slow/failed ({type(e).__name__}), library fallback")
                with lock:
                    JOBS[job_id]["detail"] = (f"Scene {i+1} source was slow - "
                        "used library visual, still making")
                    _save_job(job_id)
                name = _fallback_part(d, job, W, H, i, s)
            finally:
                ex1.shutdown(wait=False)
            with lock:
                JOBS[job_id]["scenes"][i].update(status="done", part=name)
                JOBS[job_id]["done"] += 1
                JOBS[job_id]["lastProgress"] = time.time()
                JOBS[job_id]["detail"] = (f"Scene {JOBS[job_id]['done']} of {total} done"
                    + (" - making next scenes" if JOBS[job_id]["done"] < total else ""))
                _save_job(job_id)
            return name
        workers = max(3, min(6, (os.cpu_count() or 2) + 2))
        def _heartbeat():
            while JOBS.get(job_id, {}).get("stage") == "scenes":
                JOBS[job_id]["heartbeat"] = time.time(); _save_job(job_id)
                time.sleep(3)
        threading.Thread(target=_heartbeat, daemon=True).start()
        with ThreadPoolExecutor(max_workers=workers) as ex:
            parts = list(ex.map(work, enumerate(scenes)))
        JOBS[job_id].setdefault("timings", {})["scenesSec"] = round(
            time.time() - JOBS[job_id]["started"], 1)
        JOBS[job_id]["stage"] = "export" if d.get("exportOnly") else "join"
        JOBS[job_id]["exportStarted"] = time.time()
        JOBS[job_id]["detail"] = ("Exporting from cached scenes - no scene is remade"
            if d.get("exportOnly") else "Joining scenes, captions and sound")
        _save_job(job_id)
        def _export_heartbeat():
            while JOBS.get(job_id, {}).get("stage") in ("join", "export"):
                JOBS[job_id]["heartbeat"] = time.time(); _save_job(job_id)
                time.sleep(2)
        threading.Thread(target=_export_heartbeat, daemon=True).start()
        (job / "list.txt").write_text(
            "\n".join(f"file '{n}'" for n in parts))
        durs = [max(float(s.get("dur") or 0), 0.5) for s in scenes]
        total_dur = sum(durs)
        voice = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100" \
            if d.get("loudnorm") else "aresample=44100"
        vvol = max(0.0, min(float(d.get("voiceVol", 1.0)), 2.0))
        voice += f",volume={vvol}"
        if d.get("fadeIn"): voice += ",afade=t=in:d=1"
        if d.get("fadeOut"):
            voice += f",afade=t=out:st={max(total_dur-1.5,0):.2f}:d=1.5"
        speed = float(d.get("speed", 1.0))
        if speed not in (0.75, 1.0, 1.25, 1.5): speed = 1.0
        if speed != 1.0: voice += f",atempo={speed}"
        music = job / "music"
        has_music = bool(d.get("music") and music.exists())
        whoosh = job / "whoosh.wav"
        has_whoosh = bool(d.get("whoosh")) or bool(d.get("pop")) or d.get("sfxKind") in ("riser","ambience")
        if has_whoosh:
            bounds, starts, acc = [], [0.0], 0.0
            for du in durs[:-1]:
                acc += du; bounds.append(acc); starts.append(acc)
            make_sfx(whoosh, bounds, starts, total_dur,
                     whoosh=bool(d.get("whoosh")), pop=bool(d.get("pop")),
                     kind=str(d.get("sfxKind") or ""))
        inputs = ["-f", "concat", "-safe", "0", "-i", job / "list.txt",
                  "-i", job / "audio"]
        idx = 2; chains = [f"[1:a]{voice},asplit=2[v][key]"]
        vmap, vcodec = "0:v", ["-c:v", "copy"]
        if speed != 1.0:
            chains.insert(0, f"[0:v]setpts=PTS/{speed}[vout]")
            vmap, vcodec = "[vout]", ["-c:v", "libx264", "-preset",
                                      "veryfast", "-crf", "20"]
        mix_ins = ["[v]"]
        if has_music:
            vol = max(0.0, min(float(d.get("musicVol", 0.12)), 1.0))
            inputs += ["-stream_loop", "-1", "-i", music]
            chains.append(f"[{idx}:a]aresample=44100,volume={vol},"
                          f"afade=t=in:d=1,afade=t=out:st={max(total_dur-2,0):.2f}:d=2[mus]")
            chains.append("[mus][key]sidechaincompress=threshold=0.02:"
                          "ratio=8:attack=50:release=300[ducked]")
            mix_ins.append("[ducked]"); idx += 1
        if has_whoosh:
            wvol = max(0.0, min(float(d.get("whooshVol", 0.25)), 1.0))
            inputs += ["-i", whoosh]
            chains.append(f"[{idx}:a]aresample=44100,volume={wvol}[wh]")
            mix_ins.append("[wh]"); idx += 1
        sfx_up = job / "sfx"
        if d.get("sfxUpload") and sfx_up.exists():
            svol = max(0.0, min(float(d.get("sfxVol", 0.3)), 1.0))
            inputs += ["-stream_loop", "-1", "-i", sfx_up]
            chains.append(f"[{idx}:a]aresample=44100,volume={svol}[sfxup]")
            mix_ins.append("[sfxup]"); idx += 1
        if len(mix_ins) == 1:
            chains = ([chains[0]] if speed != 1.0 else []) + \
                     [f"[1:a]{voice}[aout]"]
        else:
            chains.append("".join(mix_ins) +
                f"amix=inputs={len(mix_ins)}:duration=first:"
                "dropout_transition=0[aout]")
        try:
            run(job_id, *inputs, "-filter_complex", ";".join(chains),
                "-map", vmap, "-map", "[aout]", *vcodec,
                "-c:a", "aac", "-movflags", "+faststart", "-shortest", job / "final.mp4")
        except ValueError:
            if JOBS[job_id]["cancel"]: raise
            # fallback: plain voice+music mix without ducking
            plain = ([f"[0:v]setpts=PTS/{speed}[vout]"] if speed != 1.0 else []) + [f"[1:a]{voice}[v]"]; mix = ["[v]"]; idx = 2
            if has_music:
                vol = max(0.0, min(float(d.get("musicVol", 0.12)), 1.0))
                plain.append(f"[{idx}:a]aresample=44100,volume={vol}[mus]")
                mix.append("[mus]"); idx += 1
            if has_whoosh:
                plain.append(f"[{idx}:a]aresample=44100,volume=0.25[wh]")
                mix.append("[wh]"); idx += 1
            if d.get("sfxUpload") and (job / "sfx").exists():
                plain.append(f"[{idx}:a]aresample=44100,volume=0.3[sfxup]")
                mix.append("[sfxup]")
            plain.append("".join(mix) + f"amix=inputs={len(mix)}:"
                         "duration=first:dropout_transition=0[aout]")
            try:
                run(job_id, *inputs, "-filter_complex", ";".join(plain),
                    "-map", vmap, "-map", "[aout]", *vcodec,
                    "-c:a", "aac", "-movflags", "+faststart", "-shortest", job / "final.mp4")
            except ValueError:
                if JOBS[job_id]["cancel"]: raise
                run(job_id, "-f", "concat", "-safe", "0", "-i",
                    job / "list.txt", "-i", job / "audio", "-map", "0:v",
                    "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast",
                    "-crf", "26", "-c:a", "aac", "-movflags", "+faststart", "-shortest",
                    job / "final.mp4")
        JOBS[job_id].setdefault("timings", {})["totalSec"] = round(
            time.time() - JOBS[job_id]["started"], 1)
        JOBS[job_id].update(stage="done", finished=time.time(),
                            duration=round(total_dur, 1),
                            url=f"/video/{job_id}?v={secrets.token_hex(3)}")
        _make_poster(job_id); _save_job(job_id)
        return {"url": JOBS[job_id]["url"]}
    except Exception as e:
        JOBS[job_id].update(stage="error", error=friendly(e)); _save_job(job_id); raise

# ---------- TTS: edge-tts (free, internet) with Mac say fallback ----------
async def _edge(text, voice, rate, out, pitch="+0Hz"):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate,
                               pitch=pitch).save(str(out))

def _chunks(text, limit=700):
    parts, cur = [], ""
    for piece in re.split(r"(?<=[.!?])\s+", text.strip()):
        while len(piece) > limit:
            cut = piece.rfind(" ", 0, limit) or limit
            parts.append(piece[:cut]); piece = piece[cut:].strip()
        if len(cur) + len(piece) + 1 > limit and cur:
            parts.append(cur); cur = piece
        else:
            cur = (cur + " " + piece).strip()
    if cur: parts.append(cur)
    return [x for x in parts if x] or [text[:limit]]

def edge_mp3(text, voice, rate, pitch, out):
    chunks = _chunks(text)
    if len(chunks) == 1:
        asyncio.run(_edge(chunks[0], voice, rate, out, pitch)); return
    folder = out.parent / "tts_parts"; folder.mkdir(exist_ok=True)
    names = []
    for i, c in enumerate(chunks):
        part = folder / f"p{i}.mp3"
        asyncio.run(_edge(c, voice, rate, part, pitch)); names.append(part.name)
    (folder / "list.txt").write_text("\n".join(f"file '{n}'" for n in names))
    run("", "-f", "concat", "-safe", "0", "-i", folder / "list.txt",
        "-c", "copy", out)

def tts(d, job):
    j = WORK / job; (j / "text.txt").write_text(d["text"])
    if d.get("engine") == "say":
        voice = ["-v", d["voice"]] if d.get("voice") and "-" not in d["voice"] else []
        try:
            subprocess.run(["say", *voice, "-f", str(j / "text.txt"),
                            "-o", str(j / "say.aiff")], check=True)
        except Exception:
            raise ValueError("Mac voice failed - choose an Edge voice and try again")
        run("", "-i", j / "say.aiff", "-f", "wav", j / "audio")
    else:
        rate = f"{int(d.get('rate', 0)):+d}%"
        try:
            asyncio.run(_edge(d["text"], d.get("voice") or "en-US-GuyNeural",
                              rate, j / "edge.mp3"))
        except Exception as e:
            print("edge detail:", e); raise ValueError("Voice failed - check your internet, "
                             "or choose another voice and try again")
        run("", "-i", j / "edge.mp3", "-f", "wav", j / "audio")
    return {"job": job, "url": f"/audio/{job}", **transcribe(j / "audio", d.get("language") or "en", d.get("listenQuality") or "fast")}


# ---------- Voice Clone (in-app module, auto-shift engine) ----------
VOICES = ROOT / "voices"
def _clone():
    import clone_engine; return clone_engine
def clone_status(who):
    st = _clone().status()
    clones = []
    if VOICES.exists():
        for f in sorted(VOICES.glob("*.json")):
            try:
                d = json.loads(f.read_text())
                if d.get("owner") == who:
                    clones.append({"id": f.stem, "name": d.get("name", "My Voice")})
            except Exception: pass
    return {**st, "clones": clones}
def _decode_clone_sample(src, out):
    # Cleaner sample = better clone: denoise, trim silence, normalize
    try:
        run("", "-i", src, "-ac", "1", "-ar", "22050", "-t", "30",
            "-af", "afftdn=nf=-25,silenceremove=start_periods=1:"
                   "start_threshold=-45dB:detection=peak,"
                   "loudnorm=I=-16:TP=-1.5:LRA=11", "-f", "wav", out)
    except Exception:
        _decode22(src, out, seconds=30)
def _decode22(src, out, seconds=None):
    args = ["-i", src, "-ac", "1", "-ar", "22050"]
    if seconds: args += ["-t", str(seconds)]
    run("", *args, "-f", "wav", out)
def clone_save(raw_path, name, who):
    ce = _clone()
    if not ce.status()["ready"]:
        raise ValueError("Download the clone engine first (button above)")
    VOICES.mkdir(exist_ok=True)
    cid = secrets.token_hex(6)
    wav = VOICES / f"{cid}.wav"
    _decode_clone_sample(raw_path, wav)
    import numpy as np
    x = ce.read_wav22(wav)
    if len(x) < 22050 * 3:
        wav.unlink(missing_ok=True)
        raise ValueError("Sample is too short - give 10 to 30 seconds of clear speech")
    emb = ce.embed_sample(x)
    np.save(VOICES / f"{cid}.npy", emb)
    pitch = _pitch_hz(x)
    clean = re.sub(r"[^A-Za-z0-9 _-]", "", name or "My Voice")[:40] or "My Voice"
    (VOICES / f"{cid}.json").write_text(json.dumps(
        {"name": clean, "owner": who, "consent": True, "pitchHz": pitch}))
    return {"id": cid, "name": clean}
def clone_delete(d, who):
    cid = re.sub(r"[^A-Za-z0-9]", "", str(d.get("id", "")))
    meta = VOICES / f"{cid}.json"
    if not meta.exists() or json.loads(meta.read_text()).get("owner") != who:
        raise ValueError("Clone not found")
    for ext in ("json", "npy", "wav"):
        (VOICES / f"{cid}.{ext}").unlink(missing_ok=True)
    return {"ok": True}
CLONE_JOBS = {}
def _clone_set(job, **kw):
    st = CLONE_JOBS.setdefault(job, {"job": job, "percent": 0,
        "stage": "Starting", "done": False, "started": time.time()})
    st.update(kw)
    el = time.time() - st["started"]; st["elapsed"] = round(el)
    p = st.get("percent") or 0
    st["eta"] = round(el * (100 - p) / p) if 0 < p < 100 else 0
    try:
        d = WORK / job; d.mkdir(parents=True, exist_ok=True)
        (d / "clone.json").write_text(json.dumps(st))
    except Exception: pass
    return st
def _pitch_hz(x):
    """Rough median voice pitch (autocorrelation) for base matching."""
    try:
        import numpy as np
        sr, vals = 22050, []
        for s0 in range(0, max(1, len(x) - sr), sr):
            seg = np.asarray(x[s0:s0 + sr], np.float64)
            if np.sqrt(np.mean(seg ** 2)) < 0.02: continue
            seg = seg - seg.mean()
            ac = np.correlate(seg, seg, "full")[len(seg) - 1:]
            lo, hi = sr // 350, sr // 70
            lag = lo + int(np.argmax(ac[lo:hi]))
            if ac[lag] > 0.3 * ac[0]: vals.append(sr / lag)
        return round(float(np.median(vals)), 1) if vals else 0
    except Exception:
        return 0
def clone_generate(text, voice, language, emb, job, pitch_hz=0):
    ce = _clone()
    if not ce.status()["ready"]:
        raise ValueError("Download the clone engine first (button above)")
    if not (text or "").strip():
        raise ValueError("Write the text first")
    j = WORK / job; j.mkdir(exist_ok=True)
    import numpy as np
    chunks = _chunks(text.strip(), 220)
    total = len(chunks)
    _clone_set(job, percent=2, stage=f"Preparing {total} parts")
    # Base voice for all parts in parallel (network-bound): big speed win
    def make_base(i_chunk):
        i, chunk = i_chunk
        base_mp3 = j / f"clone_base{i}.mp3"
        # pitch-match base voice toward the sample (better similarity)
        base_hz = 200 if "Neural" in (voice or "") and any(
            w in (voice or "") for w in ("Aria","Jenny","Sara","Emma",
            "Ana","Female","Woman")) else 120
        shift = 0
        if pitch_hz:
            import math as _m
            semis = max(-6, min(6, 12 * _m.log2(pitch_hz / base_hz)))
            shift = max(-40, min(40, round(base_hz * (2 ** (semis / 12))
                                           - base_hz)))
        edge_mp3(chunk, voice or "en-US-GuyNeural", "+0%",
                 f"{shift:+d}Hz", base_mp3)
        base_wav = j / f"clone_base{i}.wav"
        _decode22(base_mp3, base_wav)
        return i, base_wav
    bases = [None] * total; done_base = 0
    with ThreadPoolExecutor(max_workers=min(3, total)) as ex:
        for i, bw in ex.map(make_base, list(enumerate(chunks))):
            bases[i] = bw; done_base += 1
            _clone_set(job, percent=2 + round(28 * done_base / total),
                       stage=f"Base voice part {done_base} of {total}")
    parts = []
    for i, base_wav in enumerate(bases):
        _clone_set(job, percent=30 + round(65 * i / total),
                   stage=f"Cloning voice part {i + 1} of {total}")
        y = ce.convert(ce.read_wav22(base_wav), emb, seed=i)
        parts.append(y)
        parts.append(np.zeros(int(22050 * 0.22), np.float32))
        _clone_set(job, percent=30 + round(65 * (i + 1) / total),
                   stage=f"Cloned part {i + 1} of {total}")
    _clone_set(job, percent=97, stage="Finishing audio")
    out_wav = j / "cloned.wav"
    ce.write_wav22(out_wav, np.concatenate(parts))
    run("", "-i", out_wav, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-f", "wav", j / "audio")
    run("", "-i", j / "audio", "-codec:a", "libmp3lame", "-q:a", "3",
        j / "edge.mp3")
    dur = sum(len(x) for x in parts) / 22050
    made = round(time.time() - CLONE_JOBS.get(job, {}).get("started",
                                                           time.time()))
    result = {"job": job, "url": f"/audio/{job}", "duration": round(dur, 2),
              "language": language or "en", "madeInSec": made}
    _clone_set(job, percent=100, stage="Cloned voice ready", done=True,
               result=result)
    return result
def clone_start(text, voice, language, emb, job, who, pitch_hz=0):
    if not (text or "").strip():
        raise ValueError("Write the text first")
    _clone_set(job, percent=1, stage="Starting", owner=who, done=False)
    def work():
        try: clone_generate(text, voice, language, emb, job, pitch_hz)
        except Exception as e:
            print("clone detail:", e)
            _clone_set(job, stage="Failed", done=True, error=friendly(e))
    threading.Thread(target=work, daemon=True).start()
    return {"job": job, "percent": 1, "stage": "Starting", "done": False}
def clone_job_status(job, who):
    job = re.sub(r"[^A-Za-z0-9]", "", str(job or ""))
    st = CLONE_JOBS.get(job)
    if not st:
        f = WORK / job / "clone.json"
        if f.exists():
            try: st = json.loads(f.read_text())
            except Exception: st = None
    if not st or st.get("owner") not in (None, who):
        raise ValueError("Clone job not found")
    if not st.get("done"):
        el = time.time() - st.get("started", time.time())
        st = {**st, "elapsed": round(el)}
        p = st.get("percent") or 0
        st["eta"] = round(el * (100 - p) / p) if 0 < p < 100 else 0
    return {k: st.get(k) for k in
            ("job", "percent", "stage", "done", "elapsed", "eta",
             "error", "result")}


# ---------- auto-update (admin-hosted version file) ----------
def _ver_tuple(v):
    return tuple(int(x) if x.isdigit() else 0
                 for x in re.split(r"[^0-9]+", str(v)) if x != "")
def update_check():
    url = app_settings().get("updateUrl") or os.environ.get("MJS_UPDATE_URL","") or ((ROOT/"update_url.txt").read_text().strip() if (ROOT/"update_url.txt").exists() else "")
    if not url:
        return {"available": False, "current": VERSION, "silent": True}
    try:
        raw = get(url, timeout=20).decode("utf-8", "replace").strip()
        info = json.loads(raw) if raw.startswith("{") else {}
        if not info:
            lines = [x.strip() for x in raw.splitlines() if x.strip()]
            info = {"version": lines[0] if lines else "",
                    "url": lines[1] if len(lines) > 1 else ""}
        new = str(info.get("version") or "")
        avail = bool(new) and _ver_tuple(new) > _ver_tuple(VERSION) \
            and str(info.get("url") or "").startswith(("https://", "http://"))
        return {"available": avail, "current": VERSION, "version": new,
                "url": info.get("url") or "",
                "notes": str(info.get("notes") or "")[:300],
                "sha256": str(info.get("sha256") or "")}
    except Exception:
        return {"available": False, "current": VERSION, "silent": True}
PRESERVE = {"users.json", "settings.json", "templates_custom.json",
            "clone_engine.log"}
PRESERVE_DIRS = {"work", "voices", "models", ".venv"}
def update_apply(d):
    # SECURITY: never trust a caller-supplied URL. Re-fetch the
    # admin-configured version file server-side and use only its package.
    info = update_check()
    if not info.get("available"):
        raise ValueError("No update is available")
    url = str(info.get("url") or "")
    if not (url.startswith("https://") or
            url.startswith("http://127.0.0.1")):
        raise ValueError("Update package link must be https")
    data = get(url, timeout=600)
    want = str(info.get("sha256") or "").lower()
    if want and hashlib.sha256(data).hexdigest() != want:
        raise ValueError("Update package check failed - not installed")
    if data[:2] != b"PK":
        raise ValueError("Update package is not a zip file")
    stage = ROOT / "_update_stage"
    if stage.exists(): shutil.rmtree(stage)
    stage.mkdir()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        if not any(n.endswith("app.py") for n in names):
            raise ValueError("Update package does not contain the studio")
        for n in names:
            target = (stage / n).resolve()
            if not str(target).startswith(str(stage.resolve())):
                raise ValueError("Update package has an unsafe path")
        z.extractall(stage)
    # package may wrap files in one folder (e.g. MJS-Studio/)
    src = stage
    if not (src / "app.py").exists():
        for sub in stage.iterdir():
            if sub.is_dir() and (sub / "app.py").exists():
                src = sub; break
    backup = ROOT / "_update_backup"
    if backup.exists(): shutil.rmtree(backup)
    backup.mkdir()
    for name in ("app.py", "index.html", "clone_engine.py"):
        if (ROOT / name).exists(): shutil.copy2(ROOT / name, backup / name)
    copied = 0
    for item in src.rglob("*"):
        rel = item.relative_to(src)
        if rel.parts[0] in PRESERVE_DIRS or str(rel) in PRESERVE:
            continue
        if item.is_dir(): continue
        dst = ROOT / rel; dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, dst); copied += 1
    shutil.rmtree(stage, ignore_errors=True)
    return {"ok": True, "files": copied,
            "message": "Update installed. Restart the studio to finish."}

# ---------- app settings (contact card) + custom templates ----------
SETTINGS = ROOT / "settings.json"
TPLSTORE = ROOT / "templates_custom.json"
def app_settings():
    d = {}
    if SETTINGS.exists():
        try: d = json.loads(SETTINGS.read_text())
        except Exception: d = {}
    return {"updateUrl": d.get("updateUrl") or "",
            "contactText": d.get("contactText") or
            "Need help or want access? Contact Muhammad Javaid Soomro on WhatsApp +923081612468",
            "contactLink": d.get("contactLink") or "https://wa.me/923081612468",
            "contactEmail": CONTACT_EMAIL, "contactWhatsApp": "+923081612468"}
def save_settings(d, who):
    if who != ADMIN: raise PermissionError("Admin only")
    cur = app_settings()
    cur["contactText"] = str(d.get("contactText", cur["contactText"]))[:200]
    link = str(d.get("contactLink", cur["contactLink"]))[:300]
    if link and not link.startswith(("https://", "http://", "mailto:")):
        raise ValueError("Contact link must start with https:// or mailto:")
    cur["contactLink"] = link
    if "updateUrl" in d:
        u = str(d.get("updateUrl") or "")[:500]
        if u and not u.startswith(("https://", "http://")):
            raise ValueError("Update URL must start with https://")
        cur["updateUrl"] = u
    SETTINGS.write_text(json.dumps(cur)); return cur
def tpl_store():
    if TPLSTORE.exists():
        try:
            d = json.loads(TPLSTORE.read_text())
            return {"overrides": d.get("overrides", {}),
                    "deleted": d.get("deleted", []),
                    "custom": d.get("custom", [])}
        except Exception: pass
    return {"overrides": {}, "deleted": [], "custom": []}
def admin_template(d, who):
    if who != ADMIN: raise PermissionError("Admin only")
    st = tpl_store(); do = d.get("do")
    name = str(d.get("name", "")).strip()[:60]
    if do == "add":
        if not name: raise ValueError("Template name is required")
        tid = secrets.token_hex(6)
        preview = ""
        if d.get("preview"):
            raw = base64.b64decode(str(d["preview"]).split(",")[-1])
            if len(raw) > 5_000_000: raise ValueError("Preview picture is too large (max 5 MB)")
            if raw[:2] != b"\xff\xd8" and raw[:4] != b"\x89PNG":
                raise ValueError("Preview must be a JPG or PNG picture")
            folder = ROOT / "templates" / "custom"; folder.mkdir(parents=True, exist_ok=True)
            (folder / (tid + ".jpg")).write_bytes(raw)
            preview = "custom/" + tid + ".jpg"
        st["custom"].append({"id": tid, "name": name,
            "category": str(d.get("category", "Pictures"))[:40],
            "style": str(d.get("style", ""))[:300] or "beautiful detailed digital painting",
            "desc": str(d.get("desc", ""))[:160], "preview": preview})
    elif do == "edit":
        if d.get("id"):
            for c in st["custom"]:
                if c["id"] == d["id"]:
                    if name: c["name"] = name
                    c["desc"] = str(d.get("desc", c["desc"]))[:160]
                    if d.get("style"): c["style"] = str(d["style"])[:300]
                    if d.get("category"): c["category"] = str(d["category"])[:40]
        elif d.get("orig"):
            st["overrides"][str(d["orig"])] = {
                "name": name or str(d["orig"]),
                "desc": str(d.get("desc", ""))[:160]}
        else: raise ValueError("Template not found")
    elif do == "delete":
        if d.get("id"):
            st["custom"] = [c for c in st["custom"] if c["id"] != d["id"]]
        elif d.get("orig"):
            if str(d["orig"]) not in st["deleted"]:
                st["deleted"].append(str(d["orig"]))
        else: raise ValueError("Template not found")
    elif do == "restore":
        st["deleted"] = []; st["overrides"] = {}
    else: raise ValueError("That template action is not available")
    TPLSTORE.write_text(json.dumps(st)); return st
def bulk_image(d):
    prompt = str(d.get("prompt", "")).strip()
    if not prompt: raise ValueError("Write a prompt first")
    W, H = [int(x) for x in d.get("size", [720, 1280])]
    if (W, H) not in [(720,1280),(1280,720),(720,720),(1080,1920),(1920,1080),(1080,1080),(864,1080),(1080,1350),(3840,2160),(2160,3840),(2160,2160),(2160,2700)]:
        raise ValueError("size")
    parts = [prompt]
    if d.get("charMatch") and str(d.get("hero", "")).strip():
        parts.insert(0, str(d["hero"]).strip())
    if d.get("styleMatch") and str(d.get("style", "")).strip():
        parts.append(str(d["style"]).strip())
    folder = WORK / "_bulk"; folder.mkdir(exist_ok=True)
    bid = secrets.token_hex(8); f = folder / (bid + ".jpg")
    picture(", ".join(parts) + ", no text", f, W, H,
            seed=int(d.get("seed", 7)), mode="turbo")
    return {"id": bid, "img": "data:image/jpeg;base64," +
            base64.b64encode(f.read_bytes()).decode()}
def bulk_zip(d):
    ids = [str(x) for x in d.get("ids", []) if str(x).isalnum()]
    if not ids: raise ValueError("Select at least one image")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, bid in enumerate(ids, 1):
            f = WORK / "_bulk" / (bid + ".jpg")
            if f.exists(): z.writestr(f"image-{i:02d}.jpg", f.read_bytes())
    if buf.tell() < 100: raise ValueError("Selected images were not found")
    return {"zip": base64.b64encode(buf.getvalue()).decode()}

def clear_cache():
    removed = 0
    for f in WORK.rglob("*"):
        if f.is_file() and (f.name.startswith("cache_") or
                f.name.endswith(("_photo.img", "_stock.mp4")) or
                f.parent.name == "tts_parts"):
            try: f.unlink(); removed += 1
            except OSError: pass
    return {"ok": True, "removed": removed}

def scene_alts(d):
    """v7.22 per-scene B-roll alternatives from bundled library."""
    q = set(re.findall(r"[a-z]{3,}", str(d.get("query") or "").lower()))
    fam = str(d.get("family") or "").lower()
    try: idx = json.loads((ROOT/"library"/"index.json").read_text())
    except Exception: idx = {"pictures":[],"clips":[]}
    def score(x):
        s = 0
        text = (str(x.get("family",""))+" "+str(x.get("topic",""))+" "+x.get("path","")).lower()
        if fam and fam in text: s += 5
        s += sum(2 for w in q if w in text)
        return s
    out=[]
    for kind in ("pictures",):
        pool=sorted([x for x in idx.get(kind,[]) if str(x.get("path","")).startswith("library/")], key=score, reverse=True)
        seen=set(); picked=[]
        for x in pool:
            if x["path"] in seen: continue
            seen.add(x["path"]); picked.append(x)
            if len(picked)>=12: break
        for x in picked:
            out.append({"path":x["path"],"kind":"picture",
                        "label":Path(x["path"]).stem.replace("-"," ").title(),
                        "url":"/"+x["path"]})
    return {"alternatives": out}

class H(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        self.send_response(code); self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a): pass
    def _send_video(self, f, download=False):
        size = f.stat().st_size
        if download:
            self.send_response(200); self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Disposition", 'attachment; filename="MJS-Studio-video.mp4"')
            self.send_header("Content-Length", str(size)); self.end_headers()
            with open(f, "rb") as fh: shutil.copyfileobj(fh, self.wfile, 1 << 20)
            return
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if not m or (not m[1] and not m[2]):
            self.send_response(200); self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size)); self.end_headers()
            with open(f, "rb") as fh: shutil.copyfileobj(fh, self.wfile, 1 << 20)
            return
        if m[1]:
            a = int(m[1]); b = min(int(m[2] or size - 1), size - 1)
        else:  # suffix range bytes=-N (Chrome/Safari use this)
            a = max(0, size - int(m[2])); b = size - 1
        if a > b:
            self.send_response(416); self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0"); self.end_headers(); return
        self.send_response(206); self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Content-Length", str(b - a + 1)); self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(a); left = b - a + 1
            while left > 0:
                chunk = fh.read(min(left, 1 << 20))
                if not chunk: break
                self.wfile.write(chunk); left -= len(chunk)
    def do_GET(self):
        if self.path.startswith("/library/"):
            rel = self.path.split("?")[0].lstrip("/")
            f = (ROOT / rel).resolve()
            if str(f).startswith(str((ROOT/"library").resolve())) and f.exists():
                if f.suffix.lower()==".mp4": return self._send_video(f)
                return self.send(200, f.read_bytes(), "image/jpeg")
            return self.send(404, b"")
        if self.path.startswith("/templates/demo/"):
            name = Path(self.path.split("?")[0]).name
            f = ROOT / "templates" / "demo" / name
            if re.fullmatch(r"[a-z0-9-]+\.mp4", name) and f.exists():
                return self._send_video(f)
            return self.send(404, b"")
        if self.path.startswith("/demo/rotating/"):
            name = Path(self.path.split("?")[0]).name
            f = ROOT / "demo" / "rotating" / name
            if re.fullmatch(r"demo[0-9]+\.(mp4|jpg)", name) and f.exists():
                if name.endswith(".mp4"): return self._send_video(f)
                return self.send(200, f.read_bytes(), "image/jpeg")
            return self.send(404, b"")
        if self.path.startswith("/demo/showcase.mp4"):
            custom = WORK / "demo" / "showcase.mp4"
            f = custom if custom.exists() else ROOT / "demo" / "showcase.mp4"
            if f.exists(): return self._send_video(f)
            return self.send(404, b"")
        if self.path.startswith(("/templates/stickers/","/templates/cinematic/")):
            parts = self.path.split("?")[0].strip("/").split("/")
            if len(parts) == 3 and re.fullmatch(r"[a-z0-9-]+\.(png|jpg)", parts[2]):
                f = ROOT / "templates" / parts[1] / parts[2]
                if f.exists():
                    return self.send(200, f.read_bytes(),
                        "image/png" if parts[2].endswith(".png") else "image/jpeg")
            return self.send(404, b"")
        if self.path.startswith("/templates/captions/"):
            name = Path(self.path.split("?")[0]).name
            f = ROOT / "templates" / "captions" / name
            if re.fullmatch(r"[a-z]+\.jpg", name) and f.exists():
                return self.send(200, f.read_bytes(), "image/jpeg")
            return self.send(404, b"")
        if self.path.startswith("/templates/custom/"):
            name = Path(self.path.split("?")[0]).name
            f = ROOT / "templates" / "custom" / name
            if re.fullmatch(r"[a-z0-9]+\.jpg", name) and f.exists():
                return self.send(200, f.read_bytes(), "image/jpeg")
            return self.send(404, b"")
        if self.path.startswith("/templates/"):
            name = Path(self.path.split("?")[0]).name
            f = ROOT / "templates" / name
            if re.fullmatch(r"[a-z0-9-]+\.jpg", name) and f.exists():
                return self.send(200, f.read_bytes(), "image/jpeg")
            return self.send(404, b"")
        if self.path == "/":
            return self.send(200, (ROOT / "index.html").read_bytes(),
                             "text/html; charset=utf-8")
        name = self.path.split("?")[0].split("/")[-1]
        f = WORK / name / "final.mp4"
        if self.path.startswith(("/audio/", "/sample/")):
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(self.path).query)
            who = auth_who((q.get("t") or [""])[0])
            kind = self.path.split("/")[1]
            f = (WORK / name / "edge.mp3") if kind == "audio" else \
                (WORK / "_samples" / (name + ".mp3"))
            if who and active(who) and f.exists():
                return self.send(200, f.read_bytes(), "audio/mpeg")
            return self.send(403, b'{"error":"log in"}')
        if self.path.startswith("/scene/"):
            parts = self.path.split("?")[0].strip("/").split("/")
            if len(parts) == 3 and parts[1].isalnum() and \
                    re.fullmatch(r"cache_[a-f0-9]+\.mp4", parts[2]):
                sf = WORK / parts[1] / parts[2]
                if sf.exists(): return self._send_video(sf)
            return self.send(404, b"")
        if self.path.startswith("/poster/") and name.isalnum():
            pf = WORK / name / "poster.jpg"
            if pf.exists(): return self.send(200, pf.read_bytes(), "image/jpeg")
            return self.send(404, b"")
        if self.path.startswith("/video/") and name.isalnum() and f.exists():
            return self._send_video(f, download="dl=1" in self.path)
        self.send(404, b"")
    def do_POST(self):
        try:
            if not self.headers.get("Host", "").startswith("127.0.0.1"):
                raise ValueError("blocked")
            size = int(self.headers["Content-Length"])
            who = auth_who(self.headers.get("X-Token"))
            def save(path):
                with open(path, "wb") as f:
                    left = size
                    while left > 0:
                        chunk = self.rfile.read(min(left, 1 << 20))
                        if not chunk: raise ValueError("Upload was incomplete")
                        f.write(chunk); left -= len(chunk)
            def data(): return json.loads(self.rfile.read(size))
            def job_of(d):
                if not str(d["job"]).isalnum(): raise ValueError("bad job")
                return d["job"]
            if self.path == "/setup_status": out = setup_status()
            elif self.path == "/setup": out = setup_admin(data())
            elif self.path == "/login": out = login(data())
            elif self.path == "/logout":
                TOKENS.pop(self.headers.get("X-Token"), None); out = {"ok": True}
            elif self.path == "/me":
                if not who or not active(who): raise ValueError("Please log in again")
                out = {"email": who, "admin": who == ADMIN, "plan": plan_of(who), **expiry_info(who)}
            elif self.path == "/change_password":
                if not who or not active(who): raise ValueError("Please log in again")
                out = change_password(data(), who)
            elif not who or not active(who): raise ValueError("Please log in again")
            elif self.path == "/admin":
                if who != ADMIN:
                    self.send(403, json.dumps({"error": "Admin only"}).encode()); return
                out = admin(data(), who)
            elif self.path == "/clear_cache": out = clear_cache()
            elif self.path == "/app_settings": out = app_settings()
            elif self.path == "/update_check": out = update_check()
            elif self.path == "/update_apply": out = update_apply(data())
            elif self.path == "/restart":
                out = {"ok": True, "message": "Restarting..."}
                threading.Timer(0.6, lambda: os.execv(
                    sys.executable, [sys.executable, str(ROOT / "app.py")])).start()
            elif self.path == "/templates_list": out = tpl_store()
            elif self.path == "/admin_settings":
                if who != ADMIN:
                    self.send(403, json.dumps({"error": "Admin only"}).encode()); return
                out = save_settings(data(), who)
            elif self.path == "/admin_template":
                if who != ADMIN:
                    self.send(403, json.dumps({"error": "Admin only"}).encode()); return
                out = admin_template(data(), who)
            elif self.path == "/admin_demo":
                if who != ADMIN:
                    self.send(403, json.dumps({"error": "Admin only"}).encode()); return
                if size > 200_000_000: raise ValueError("Demo video is too large (max 200 MB)")
                folder = WORK / "demo"; folder.mkdir(exist_ok=True)
                tmp = folder / "showcase_new.mp4"; save(tmp)
                head = tmp.read_bytes()[:12]
                if len(head) < 8 or head[4:8] != b"ftyp":
                    tmp.unlink(missing_ok=True)
                    raise ValueError("Please choose an MP4 video file")
                tmp.replace(folder / "showcase.mp4")
                out = {"ok": True, "message": "Demo video replaced"}
            elif self.path in ("/tts", "/voice_sample", "/clone_status",
                    "/clone_install", "/clone_save", "/clone_delete", "/clone_job",
                    "/clone_generate", "/clone_generate_sample") and \
                    plan_of(who) not in ("audio", "full"):
                self.send(403, json.dumps({"error":
                    "Your plan does not include Text to Audio"}).encode()); return
            elif self.path in ("/upload", "/image", "/media", "/music", "/sfx",
                    "/logo", "/new_job",
                    "/copy_media", "/render_start", "/render", "/jobs", "/progress", "/cancel", "/job_control",
                    "/draft_save", "/draft_load", "/draft_upload",
                    "/bulk_image", "/bulk_zip", "/scene_alts",
                    "/transcribe_job") and \
                    plan_of(who) not in ("video", "full"):
                self.send(403, json.dumps({"error":
                    "Your plan does not include Video"}).encode()); return
            elif self.path == "/scene_alts": out = scene_alts(data())
            elif self.path == "/bulk_image": out = bulk_image(data())
            elif self.path == "/bulk_zip": out = bulk_zip(data())
            elif self.path == "/voice_sample":
                d = data(); voice = re.sub(r"[^A-Za-z0-9-]", "",
                                           d.get("voice", "en-US-GuyNeural"))
                folder = WORK / "_samples"; folder.mkdir(exist_ok=True)
                f = folder / (voice + ".mp3")
                if not f.exists():
                    edge_mp3("Hello, this is a voice sample from M J S Studio.",
                             voice, "+0%", "+0Hz", f)
                out = {"url": f"/sample/{voice}"}
            elif self.path == "/transcribe_job":
                d = data(); job = job_of(d)
                out = {"job": job, **transcribe(WORK / job / "audio",
                       d.get("language") or "en",
                       d.get("listenQuality") or "fast")}
            elif self.path == "/draft_save":
                d = data(); folder = WORK / "_drafts"; folder.mkdir(exist_ok=True)
                key = hashlib.sha256(who.encode()).hexdigest()[:24]
                (folder / f"{key}.json").write_text(json.dumps(d)[:2_000_000])
                out = {"ok": True}
            elif self.path == "/draft_load":
                data(); key = hashlib.sha256(who.encode()).hexdigest()[:24]
                f = WORK / "_drafts" / f"{key}.json"
                out = {"draft": json.loads(f.read_text()) if f.exists() else None}
                d = out["draft"] or {}
                j = str(d.get("job") or "")
                out["audioReady"] = bool(j.isalnum() and
                                         (WORK / j / "audio").exists())
            elif self.path == "/draft_upload":
                # v7.13: save uploaded voice immediately on select, so
                # page switch / reload never loses it. No listening yet.
                job = secrets.token_hex(8); (WORK / job).mkdir()
                save(WORK / job / "audio")
                name = urllib.parse.unquote(
                    self.headers.get("X-Name", "voice file"))[:120]
                (WORK / job / "audio_name.txt").write_text(name)
                out = {"job": job, "name": name,
                       "duration": round(_audio_duration(WORK / job / "audio"), 1)}
            elif self.path == "/upload":
                job = secrets.token_hex(8); (WORK / job).mkdir()
                save(WORK / job / "audio")
                out = {"job": job, **transcribe(WORK / job / "audio",
                       self.headers.get("X-Language") or "en",
                       self.headers.get("X-Listen-Quality") or "fast")}
            elif self.path == "/clone_status": out = clone_status(who)
            elif self.path == "/clone_install":
                out = _clone().install()
            elif self.path == "/clone_save":
                tmp = WORK / ("clone_up_" + secrets.token_hex(4)); save(tmp)
                try:
                    name = urllib.parse.unquote(
                        self.headers.get("X-Clone-Name", "My Voice"))
                    out = clone_save(tmp, name, who)
                finally: tmp.unlink(missing_ok=True)
            elif self.path == "/clone_job":
                out = clone_job_status(data().get("job"), who)
            elif self.path == "/clone_delete":
                out = clone_delete(data(), who)
            elif self.path == "/clone_generate":
                d = data()
                cid = re.sub(r"[^A-Za-z0-9]", "", str(d.get("cloneId", "")))
                meta = VOICES / f"{cid}.json"
                if not meta.exists() or \
                        json.loads(meta.read_text()).get("owner") != who:
                    raise ValueError("Pick a saved clone or add a sample first")
                import numpy as np
                emb = np.load(VOICES / f"{cid}.npy")
                job = secrets.token_hex(8)
                pitch = json.loads(meta.read_text()).get("pitchHz", 0)
                out = clone_start(d.get("text", ""), d.get("voice"),
                                  d.get("language"), emb, job, who, pitch)
            elif self.path == "/clone_generate_sample":
                tmp = WORK / ("clone_up_" + secrets.token_hex(4)); save(tmp)
                try:
                    wav = WORK / ("clone_ref_" + secrets.token_hex(4) + ".wav")
                    _decode_clone_sample(tmp, wav)
                    ce = _clone()
                    x = ce.read_wav22(wav)
                    if len(x) < 22050 * 3:
                        raise ValueError("Sample is too short - give 10 to "
                                         "30 seconds of clear speech")
                    emb = ce.embed_sample(x)
                    job = secrets.token_hex(8)
                    out = clone_start(
                        urllib.parse.unquote(self.headers.get("X-Clone-Text", "")),
                        self.headers.get("X-Clone-Voice"),
                        self.headers.get("X-Clone-Language"), emb, job,
                        who, _pitch_hz(x))
                finally:
                    tmp.unlink(missing_ok=True)
                    try: wav.unlink(missing_ok=True)
                    except Exception: pass
            elif self.path == "/tts":
                job = secrets.token_hex(8); (WORK / job).mkdir()
                out = tts(data(), job)
            elif self.path == "/image":
                d = data(); W, H = d["size"]; job = job_of(d)
                uid = re.sub(r"[^A-Za-z0-9_-]", "", str(d["uid"]))
                f = WORK / job / f"{uid}_user"
                picture(d["prompt"], f, int(W), int(H), d.get("seed", 7),
                        mode=d.get("imgMode", "turbo"))
                out = {"img": "data:image/jpeg;base64," +
                       base64.b64encode(f.read_bytes()).decode()}
            elif self.path == "/media":
                job = self.headers["X-Job"]
                uid = re.sub(r"[^A-Za-z0-9_-]", "", self.headers.get("X-Uid", ""))
                if not job.isalnum() or not uid: raise ValueError("bad job")
                save(WORK / job / f"{uid}_user"); out = {}
            elif self.path == "/new_job":
                job = secrets.token_hex(8); (WORK / job).mkdir()
                run("", "-f", "lavfi", "-i",
                    "anullsrc=channel_layout=mono:sample_rate=22050",
                    "-t", "180", "-f", "wav", WORK / job / "audio")
                out = {"job": job}
            elif self.path in ("/sfx", "/logo"):
                job = self.headers["X-Job"]
                if not job.isalnum(): raise ValueError("bad job")
                save(WORK / job / self.path[1:]); out = {"ok": True}
            elif self.path == "/music":
                job = self.headers["X-Job"]
                if not job.isalnum(): raise ValueError("bad job")
                save(WORK / job / "music"); out = {}
            elif self.path == "/copy_media":
                d = data(); job = job_of(d)
                src = WORK / job / (re.sub(r"[^A-Za-z0-9_-]", "", str(d["from"])) + "_user")
                dst = WORK / job / (re.sub(r"[^A-Za-z0-9_-]", "", str(d["to"])) + "_user")
                if src.exists(): shutil.copy(src, dst)
                out = {"ok": dst.exists()}
            elif self.path == "/render_start":
                d = data(); job = job_of(d)
                live = JOBS.get(job, {})
                if live.get("stage") in ("scenes", "join"):
                    out = {"started": True, "already": True, **job_view(job, live)}
                else:
                    threading.Thread(target=lambda: _render_quiet(d, who),
                                     daemon=True).start()
                    out = {"started": True, "job": job}
            elif self.path == "/progress":
                d = data(); job = job_of(d)
                st = JOBS.get(job) or _load_jobs().get(job) or \
                    {"done": 0, "total": 0, "stage": "wait", "error": "", "url": ""}
                out = job_view(job, st)
            elif self.path == "/jobs":
                data(); out = jobs_for(who)
            elif self.path == "/job_control":
                d = data(); job = job_of(d); do = d.get("do")
                if job in JOBS:
                    if do == "pause": JOBS[job]["paused"] = True
                    elif do == "resume": JOBS[job]["paused"] = False
                    elif do == "cancel":
                        JOBS[job]["cancel"] = True; JOBS[job]["paused"] = False
                        JOBS[job]["stage"] = "cancelled"
                        p = JOBS[job].get("proc")
                        if p and p.poll() is None: p.kill()
                    _save_job(job)
                out = {"ok": True, "paused": bool(JOBS.get(job, {}).get("paused"))}
            elif self.path == "/cancel":
                d = data(); job = job_of(d)
                if job in JOBS:
                    JOBS[job]["cancel"] = True
                    JOBS[job]["stage"] = "cancelled"; _save_job(job)
                    p = JOBS[job].get("proc")
                    if p and p.poll() is None: p.kill()
                out = {"cancelled": True}
            elif self.path == "/render":  # synchronous (tests / fallback)
                d = data(); job_of(d); out = render(d, who)
            else:
                raise ValueError("unknown path")
            self.send(200, json.dumps(out).encode())
        except Exception as e:
            self.send(400, json.dumps({"error": friendly(e)}).encode())

def _render_quiet(d, owner=""):
    try: render(d, owner)
    except Exception: pass  # error already recorded in JOBS

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8790), H)
    print(f"MJS Studio v{VERSION} — http://127.0.0.1:8790")
    webbrowser.open("http://127.0.0.1:8790"); server.serve_forever()
