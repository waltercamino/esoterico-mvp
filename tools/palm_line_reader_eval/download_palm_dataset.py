import os
import json
import urllib.request

OWNER = "kartikchaudhary07"
REPO = "palm-recognition-dataset"
BASE = "contactless-palmprint-sample"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples", "dataset_palmprint")
os.makedirs(OUT, exist_ok=True)

def api_tree(path):
    url = f"https://huggingface.co/api/datasets/{OWNER}/{REPO}/tree/main/{path}"
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)

def resolve_url(path):
    return f"https://huggingface.co/datasets/{OWNER}/{REPO}/resolve/main/{path}"

def download(url, dest):
    with urllib.request.urlopen(url, timeout=60) as r, open(dest, "wb") as f:
        f.write(r.read())

count = 0
for user in range(1, 31):
    if count >= 30:
        break
    # Priorizar front_cam (palma), probar left primero, luego right
    for cam in ("left_hand_front_cam", "right_hand_front_cam"):
        if count >= 30:
            break
        folder = f"{BASE}/user_{user}/{cam}"
        try:
            entries = api_tree(folder)
        except Exception as e:
            print(f"[skip] {folder}: {e}")
            continue
        # Tomar solo la primera imagen válida
        for entry in entries:
            p = entry.get("path", "")
            if p.lower().endswith((".jpg", ".jpeg", ".png")):
                dest = os.path.join(OUT, f"user_{user:02d}_{cam.replace('_hand_front_cam','')}.jpg")
                try:
                    download(resolve_url(p), dest)
                    size = os.path.getsize(dest)
                    if size > 1000:
                        count += 1
                        print(f"[ok] {count}: user_{user:02d} {cam} ({size} bytes)")
                        break  # solo 1 por usuario
                    else:
                        os.remove(dest)
                except Exception as e:
                    print(f"[fail] {p}: {e}")
                break

print(f"\nListo: {count} palmas crudas en {OUT}")