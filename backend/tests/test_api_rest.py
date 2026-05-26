"""REST 엔드포인트 스모크 테스트."""
import sys

from backend import config


def test_root_and_static(rest_client):
    c, _ = rest_client
    assert c.get("/").status_code == 200
    r = c.get("/src/app.js")
    assert r.status_code == 200 and len(r.content) > 0


def test_session_crud_rest(rest_client):
    c, _ = rest_client
    r = c.post("/api/sessions", json={"name": "S1"})
    assert r.status_code == 200
    sid = r.json()["id"]

    r = c.patch(f"/api/sessions/{sid}", json={"name": "S1-renamed"})
    assert r.status_code == 200
    assert r.json()["name"] == "S1-renamed"

    r = c.get(f"/api/sessions/{sid}/messages")
    assert r.status_code == 200
    assert r.json() == []

    r = c.delete(f"/api/sessions/{sid}")
    assert r.status_code == 200

    # 삭제 후 메시지 조회는 404
    assert c.get(f"/api/sessions/{sid}/messages").status_code == 404


def test_prompts_defaults(rest_client):
    c, _ = rest_client
    r = c.get("/api/prompts")
    assert r.status_code == 200
    data = r.json()
    names = [p["agent"] for p in data]
    assert set(names) == {"pm", "architect", "developer", "qa"}
    # 기본값 상태는 is_custom=False
    for p in data:
        assert p["is_custom"] is False


def test_prompts_override_and_reset(rest_client):
    c, _ = rest_client
    r = c.post("/api/prompts/pm", json={"prompt": "you are pm"})
    assert r.status_code == 200
    assert c.get("/api/prompts/pm").json()["is_custom"] is True
    r = c.post("/api/prompts/pm", json={"prompt": ""})  # reset
    assert r.status_code == 200
    assert c.get("/api/prompts/pm").json()["is_custom"] is False


def test_models_list_and_update(rest_client):
    c, _ = rest_client
    r = c.get("/api/models?backend=ollama")
    assert r.status_code == 200
    agents = [m["agent"] for m in r.json()["models"]]
    assert set(agents) == {"pm", "architect", "developer", "qa"}

    r = c.post(
        "/api/models",
        json={"backend": "ollama", "agent": "pm", "model": "custom:tag"},
    )
    assert r.status_code == 200

    updated = c.get("/api/models?backend=ollama").json()["models"]
    pm = next(m for m in updated if m["agent"] == "pm")
    assert pm["model"] == "custom:tag"
    assert pm["is_custom"] is True


def test_config_endpoint(rest_client):
    c, _ = rest_client
    r = c.get("/api/config")
    assert r.status_code == 200
    data = r.json()
    assert "current_backend" in data
    assert data["backends"] == ["ollama", "mlx"]


def test_workspace_empty(rest_client):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "ws"}).json()["id"]
    r = c.get(f"/api/workspace/{sid}")
    assert r.status_code == 200
    assert r.json()["entries"] == []


def test_workspace_file_path_traversal_rejected(rest_client, tmp_workspace):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "ws"}).json()["id"]
    # ".." 경로는 거부
    r = c.get(f"/api/workspace/{sid}/file", params={"path": "../../../etc/passwd"})
    assert r.status_code == 400


def test_workspace_run_python_file(rest_client):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "run"}).json()["id"]
    root = config.WORKSPACE_DIR / sid
    root.mkdir(parents=True)
    (root / "hello.py").write_text("print('hello runner')\n", encoding="utf-8")

    r = c.post(f"/api/workspace/{sid}/run", json={"path": "hello.py"})

    assert r.status_code == 200
    data = r.json()
    assert data["returncode"] == 0
    assert "hello runner" in data["stdout"]
    assert data["cwd"] == "."


def test_workspace_run_project_command_with_cwd(rest_client):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "cmd"}).json()["id"]
    root = config.WORKSPACE_DIR / sid
    (root / "tools").mkdir(parents=True)

    r = c.post(
        f"/api/workspace/{sid}/run",
        json={
            "command": [sys.executable, "-c", "from pathlib import Path; print(Path.cwd().name)"],
            "cwd": "tools",
            "label": "cwd check",
        },
    )

    assert r.status_code == 200
    assert r.json()["stdout"].strip() == "tools"


def test_workspace_run_options_detect_project_entries(rest_client):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "opts"}).json()["id"]
    root = config.WORKSPACE_DIR / sid
    root.mkdir(parents=True)
    (root / "index.html").write_text("<script src='app.js'></script>", encoding="utf-8")
    (root / "main.py").write_text("print('main')", encoding="utf-8")
    (root / "package.json").write_text(
        '{"scripts":{"test":"node -e \\"console.log(1)\\"","build":"echo build"}}',
        encoding="utf-8",
    )

    r = c.get(f"/api/workspace/{sid}/run-options")

    assert r.status_code == 200
    option_ids = {o["id"] for o in r.json()["options"]}
    assert "preview:index.html" in option_ids
    assert "python:main.py" in option_ids
    assert "npm:.:test" in option_ids


def test_workspace_preview_serves_relative_assets(rest_client):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "preview"}).json()["id"]
    root = config.WORKSPACE_DIR / sid
    root.mkdir(parents=True)
    (root / "index.html").write_text("<link rel='stylesheet' href='style.css'>", encoding="utf-8")
    (root / "style.css").write_text("body{color:red}", encoding="utf-8")

    html = c.get(f"/preview/{sid}/index.html")
    css = c.get(f"/preview/{sid}/style.css")

    assert html.status_code == 200
    assert css.status_code == 200
    assert "body{color:red}" in css.text


def test_workspace_reveal_dry_run_returns_path(rest_client):
    c, _ = rest_client
    sid = c.post("/api/sessions", json={"name": "reveal"}).json()["id"]
    root = config.WORKSPACE_DIR / sid
    root.mkdir(parents=True)
    (root / "x.txt").write_text("x", encoding="utf-8")

    r = c.post(
        f"/api/workspace/{sid}/reveal",
        json={"path": "x.txt", "dryRun": True},
    )

    assert r.status_code == 200
    assert r.json()["path"].endswith("x.txt")


def test_unknown_session_returns_404(rest_client):
    c, _ = rest_client
    r = c.get("/api/sessions/nonexistent/messages")
    assert r.status_code == 404
