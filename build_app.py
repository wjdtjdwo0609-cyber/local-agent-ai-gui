"""PyInstaller로 macOS .app 빌드.

사용:
  ./.venv/bin/pip install pyinstaller
  ./.venv/bin/python build_app.py
  → dist/LocalAgentAI.app 생성

옵션:
  --dmg    DMG 이미지까지 생성 (hdiutil 사용)
  --sign   ad-hoc 서명 (codesign -)
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_NAME = "LocalAgentAI"


def build(sign: bool = False) -> Path:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller가 없습니다. 설치:\n  ./.venv/bin/pip install pyinstaller")
        sys.exit(1)

    dist_dir = HERE / "dist"
    build_dir = HERE / "build"
    for d in (build_dir, dist_dir):
        if d.exists():
            shutil.rmtree(d)

    sep = ";" if sys.platform == "win32" else ":"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--name",
        APP_NAME,
        "--add-data",
        f"{HERE / 'frontend'}{sep}frontend",
        "--add-data",
        f"{HERE / 'backend' / 'teams' / 'presets'}{sep}backend/teams/presets",
        "--hidden-import",
        "backend.api",
        "--hidden-import",
        "backend.teams",
        "--hidden-import",
        "backend.teams.registry",
        "--hidden-import",
        "backend.teams.models",
        "--hidden-import",
        "uvicorn.logging",
        "--hidden-import",
        "uvicorn.loops.asyncio",
        "--hidden-import",
        "uvicorn.loops.auto",
        "--hidden-import",
        "uvicorn.protocols.http.auto",
        "--hidden-import",
        "uvicorn.protocols.http.h11_impl",
        "--hidden-import",
        "uvicorn.protocols.websockets.auto",
        "--hidden-import",
        "uvicorn.protocols.websockets.websockets_impl",
        "--hidden-import",
        "uvicorn.lifespan.on",
        "--collect-all",
        "fastapi",
        "--collect-submodules",
        "pydantic",
    ]
    icon = HERE / "assets" / "icon.icns"
    if icon.exists():
        cmd += ["--icon", str(icon)]
    cmd.append(str(HERE / "launcher.py"))

    print(" ".join(cmd))
    subprocess.check_call(cmd, cwd=HERE)

    app_path = dist_dir / f"{APP_NAME}.app"
    if not app_path.exists():
        print(f"❌ 빌드 실패: {app_path} 없음")
        sys.exit(1)

    if sign:
        print("🔏 ad-hoc 서명...")
        subprocess.check_call(
            ["codesign", "--force", "--deep", "--sign", "-", str(app_path)]
        )

    print(f"\n✅ 빌드 완료: {app_path}")
    return app_path


def make_dmg(app_path: Path) -> Path:
    dmg_path = HERE / "dist" / f"{APP_NAME}.dmg"
    if dmg_path.exists():
        dmg_path.unlink()
    staging = HERE / "dist" / "dmg_staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    shutil.copytree(app_path, staging / app_path.name)
    (staging / "Applications").symlink_to("/Applications")

    subprocess.check_call(
        [
            "hdiutil",
            "create",
            "-volname",
            APP_NAME,
            "-srcfolder",
            str(staging),
            "-ov",
            "-format",
            "UDZO",
            str(dmg_path),
        ]
    )
    shutil.rmtree(staging)
    print(f"\n📦 DMG: {dmg_path}")
    return dmg_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dmg", action="store_true", help="DMG 이미지 생성")
    parser.add_argument("--sign", action="store_true", help="ad-hoc 서명")
    args = parser.parse_args()

    app_path = build(sign=args.sign)
    if args.dmg:
        make_dmg(app_path)


if __name__ == "__main__":
    main()
