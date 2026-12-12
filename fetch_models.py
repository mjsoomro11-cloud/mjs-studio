# Run at BUILD time only (cloud runner): downloads models to bundle inside app.
# Customer never downloads these.
import hashlib, pathlib, urllib.request
ROOT=pathlib.Path(__file__).parent/"app"/"models"
CLONE={"fp16":{"converter.onnx":"22a79ab872d1fd3b9da5853f7725b97fddac1a6eee18f8478ea5d010973fa4c3","ref_encoder.onnx":"50742432520f98aabe70148674109fbe66a33f3a73fa5cd014edd600830b6321","config.json":"9dfff60350b8c63f2c664efd92a61b2516efb22671466960f0e5dfebd881fa47"},
"int8":{"converter.onnx":"17c254cb33ca437f192d80e3bdc9cfdde39620aeb995a472345352e393955b64","ref_encoder.onnx":"2e8b8b34c880b6f5759b31e7a8ee4ac0a5eeeca2362ec5d1270c10793703ad02","config.json":"9dfff60350b8c63f2c664efd92a61b2516efb22671466960f0e5dfebd881fa47"}}
for folder,files in CLONE.items():
    for name,sha in files.items():
        out=ROOT/"clone"/folder/name; out.parent.mkdir(parents=True,exist_ok=True)
        if out.exists() and hashlib.sha256(out.read_bytes()).hexdigest()==sha: continue
        print("clone",folder,name)
        urllib.request.urlretrieve(f"https://huggingface.co/moonbox-dev/OpenVoiceV2-ONNX/resolve/main/{folder}/{name}",out)
        assert hashlib.sha256(out.read_bytes()).hexdigest()==sha, name
from faster_whisper import download_model
for name in ("tiny","base")  # best quality uses base in packaged app; size limit:
    print("whisper",name)
    download_model(name, output_dir=str(ROOT/f"whisper-{name}"))
print("models ready", ROOT)
