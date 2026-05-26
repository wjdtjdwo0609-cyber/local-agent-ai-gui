#!/bin/bash
# 간단한 앱 아이콘 생성 — 보라/파란 그라데이션 사각형
set -e
cd "$(dirname "$0")"

PY="${PY:-../.venv/bin/python}"
[ -x "$PY" ] || PY="python3"

ICONSET="icon.iconset"
rm -rf "$ICONSET"
mkdir -p "$ICONSET"

$PY <<'PYEOF'
import os
from PIL import Image, ImageDraw

def render(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y in range(size):
        t = y / size
        r = int(122 * (1 - t) + 176 * t)
        g = int(162 * (1 - t) + 132 * t)
        b = 255
        d.rectangle([0, y, size, y + 1], fill=(r, g, b, 255))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size, size], radius=int(size * 0.22), fill=255)
    img.putalpha(mask)
    # 로고 글리프 — "Ai" 느낌의 단순 기하
    d2 = ImageDraw.Draw(img)
    s = size / 1024
    def rect(x1, y1, x2, y2):
        d2.rectangle([x1 * s, y1 * s, x2 * s, y2 * s], fill=(13, 17, 23, 255))
    rect(300, 340, 410, 680)
    rect(540, 340, 650, 470)
    rect(540, 530, 650, 680)
    return img

out_dir = "icon.iconset"
for size in (16, 32, 64, 128, 256, 512, 1024):
    render(size).save(os.path.join(out_dir, f"icon_{size}x{size}.png"))
# @2x
for base in (16, 32, 128, 256, 512):
    img = render(base * 2)
    img.save(os.path.join(out_dir, f"icon_{base}x{base}@2x.png"))
print("PNG set OK")
PYEOF

iconutil -c icns -o icon.icns "$ICONSET"
rm -rf "$ICONSET"
echo "✅ icon.icns 생성"
