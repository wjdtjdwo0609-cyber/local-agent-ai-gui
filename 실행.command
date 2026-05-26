#!/bin/bash
# -*- coding: utf-8 -*-
export LANG=ko_KR.UTF-8
export LC_ALL=ko_KR.UTF-8
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

cd "$(dirname "$0")"
clear

echo "============================================"
echo "  로컬 Agent AI — GUI 앱"
echo "============================================"
echo ""

# Python venv 자동 구성
if [ ! -d ".venv" ]; then
    echo "[1/2] Python venv 생성 중..."
    if ! /opt/homebrew/bin/python3 -m venv .venv; then
        echo "❌ venv 생성 실패. Python 3.11+ 가 설치돼있는지 확인하세요:"
        echo "   brew install python@3.12"
        read -p "Enter를 눌러 종료..."
        exit 1
    fi
    echo "[2/2] 의존성 설치 중..."
    ./.venv/bin/pip install -q --upgrade pip
    if ! ./.venv/bin/pip install -q -r requirements.txt; then
        echo "❌ 의존성 설치 실패. 인터넷 연결을 확인하세요."
        read -p "Enter를 눌러 종료..."
        exit 1
    fi
    echo "준비 완료!"
    echo ""
fi

# MLX는 선택 설치
if [ "$1" = "--mlx" ]; then
    if [ ! -f ".venv/.mlx_installed" ]; then
        echo "MLX 의존성 설치 중..."
        ./.venv/bin/pip install -q -r requirements-mlx.txt
        touch .venv/.mlx_installed
    fi
fi

# 실행 (포트 충돌 시 자동 폴백)
./.venv/bin/python launcher.py
EXIT_CODE=$?

# 비정상 종료 시 창 유지 (사용자가 에러 메시지 읽을 수 있게)
if [ $EXIT_CODE -ne 0 ] && [ $EXIT_CODE -ne 130 ]; then
    echo ""
    echo "⚠️  프로그램이 비정상 종료됨 (exit code: $EXIT_CODE)"
    echo ""
    read -p "Enter를 눌러 창 닫기..."
fi
