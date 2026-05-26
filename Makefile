.PHONY: help install dev test lint check e2e build clean

PY := ./.venv/bin/python
PIP := ./.venv/bin/pip

help: ## 이 도움말
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## 런타임 의존성 설치
	$(PIP) install -r requirements.txt

dev: ## 개발 의존성 설치 (pytest, mypy, ruff)
	$(PIP) install -r requirements-dev.txt

test: ## pytest 실행
	$(PY) -m pytest backend/tests/ -v

lint: ## ruff 검사
	$(PY) -m ruff check backend/

typecheck: ## mypy 검사
	$(PY) -m mypy backend/

check: lint typecheck test ## 전체 품질 게이트

e2e: ## Playwright E2E
	npx playwright test

run: ## 앱 실행
	$(PY) launcher.py

build: ## .app 빌드 (ad-hoc 서명 포함)
	$(PY) build_app.py --sign

dmg: ## DMG 생성
	$(PY) build_app.py --sign --dmg

icon: ## 앱 아이콘 생성
	cd assets && ./make_icon.sh

clean: ## 빌드 산출물 정리
	rm -rf build dist data/.e2e.db data/.e2e.db-wal data/.e2e.db-shm test-results playwright-report node_modules/.cache
