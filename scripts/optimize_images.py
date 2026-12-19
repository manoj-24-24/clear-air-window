"""Resize the Muffy and scene images so the page loads faster.

Run once after replacing the images:
    .venv/Scripts/python.exe scripts/optimize_images.py
"""

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "frontend" / "assets" / "muffy"


def optimize(name: str, width: int, quality: int) -> None:
    path = ASSETS / name
    with Image.open(path) as image:
        image = image.convert("RGB")
        height = round(image.height * (width / image.width))
        resized = image.resize((width, height), Image.LANCZOS)
        resized.save(path, "JPEG", quality=quality, optimize=True, progressive=True)
    print(f"{name}: {width}x{height}, {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    optimize("scene.jpg", 1600, 82)
    optimize("muffy.jpg", 800, 85)
