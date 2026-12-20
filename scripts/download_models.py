"""Download detector weights into models/ and print their class names.

python scripts/download_models.py
"""
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parents[1]))

from pathlib import Path
import shutil

MODELS = Path("models")
MODELS.mkdir(exist_ok=True)

# Candidate file names in the iisc-aim/UVH-26 Hugging Face repo. If all fail, open
# https://huggingface.co/iisc-aim/UVH-26/tree/main, find the YOLOv11-S .pt file and
# put its path first in this list.
UVH_CANDIDATES = [
    "YOLOv11-S/UVH-26-MV-YOLOv11-S.pt",
    "UVH-26-MV-YOLOv11-S.pt",
    "YOLOv11-S/UVH-26-MV-YOLOv11-S/weights/best.pt",
]


def get_uvh():
    from huggingface_hub import hf_hub_download, list_repo_files

    target = MODELS / "uvh26_yolov11s.pt"
    if target.exists():
        return target
    try:
        files = list_repo_files("iisc-aim/UVH-26")
        guesses = [f for f in files if f.endswith(".pt") and "11" in f and "-S" in f.upper()]
        candidates = guesses + UVH_CANDIDATES
    except Exception:
        candidates = UVH_CANDIDATES
    for name in candidates:
        try:
            p = hf_hub_download("iisc-aim/UVH-26", name)
            shutil.copy(p, target)
            print("UVH-26 weights:", name)
            return target
        except Exception:
            continue
    print("Could not fetch UVH-26 weights automatically; the pipeline will fall back to COCO vehicles.")
    return None


def get_coco():
    from ultralytics import YOLO

    target = MODELS / "yolo11s.pt"
    if not target.exists():
        YOLO("yolo11s.pt")  # downloads to the working directory
        src = Path("yolo11s.pt")
        if src.exists():
            shutil.move(str(src), target)
    return target


if __name__ == "__main__":
    from ultralytics import YOLO
    from safegap.classes import to_group

    coco = get_coco()
    uvh = get_uvh()
    for p in (uvh, coco):
        if p and Path(p).exists():
            names = YOLO(str(p)).names
            print(f"\n{p}:")
            for i, n in names.items():
                print(f"  {i:>2} {n:<28} -> {to_group(n)}")
    print("\nCheck that every vehicle class maps to a sensible group; edit safegap/classes.py if not.")
