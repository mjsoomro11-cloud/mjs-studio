# PyInstaller spec: onedir app, everything bundled (Python, deps, ffmpeg via
# imageio-ffmpeg, whisper + clone models, library/templates/demo).
import os, sys
from PyInstaller.utils.hooks import collect_all
datas=[("app/index.html","."),("app/update_url.txt","."),("app/library","library"),("app/templates","templates"),
       ("app/demo","demo"),("app/models","models")]
if os.environ.get("MJS_CUSTOMER")=="1":
    open("app/CUSTOMER","w").write("customer")
    datas.append(("app/CUSTOMER","."))
else:
    try: os.remove("app/CUSTOMER")
    except FileNotFoundError: pass
binaries=[]; hidden=["clone_engine","edge_tts","faster_whisper","av","onnxruntime","numpy","PIL"]
for pkg in ("faster_whisper","ctranslate2","onnxruntime","imageio_ffmpeg","av","edge_tts","tokenizers"):
    try:
        d,b,h=collect_all(pkg); datas+=d; binaries+=b; hidden+=h
    except Exception as e: print("collect skip",pkg,e)
a=Analysis(["app/app.py"],pathex=["app"],binaries=binaries,datas=datas,hiddenimports=hidden)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name="MJS Studio",console=False)
coll=COLLECT(exe,a.binaries,a.datas,name="MJS Studio")
app= BUNDLE(coll,name="MJS Studio.app",bundle_identifier="com.mjs.studio") if sys.platform=="darwin" else None
