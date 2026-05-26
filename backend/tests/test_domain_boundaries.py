"""DDD public API smoke tests."""

from __future__ import annotations

import pytest

from backend.domains.agent_orchestration import Orchestrator, parse_mentions, parse_verdict
from backend.domains.configuration import ConfigurationService
from backend.domains.session_management import SessionService
from backend.domains.workspace import WorkspaceService
from backend.errors import ValidationError
from backend.teams import TeamRegistry


def test_agent_orchestration_public_api_matches_legacy():
    assert Orchestrator._parse_mentions("@pm @qa") == ["pm", "qa"]
    assert parse_mentions("@developer") == ["developer"]
    assert parse_verdict("판정: APPROVED") == "APPROVED"


def test_session_service_create_patch_and_history(storage):
    service = SessionService(storage, TeamRegistry(storage), current_backend=lambda: "ollama")

    session = service.create_session(name="domain session", team_id="research")
    assert session["backend"] == "ollama"
    assert session["team_id"] == "research"

    patched = service.patch_session(session["id"], name="renamed", team_id="ops")
    assert patched["name"] == "renamed"
    assert patched["team_id"] == "ops"

    service.record_user_message(session["id"], "hello")
    histories = service.load_agent_histories(session["id"], ["planner"])
    assert histories == {"planner": []}


def test_workspace_service_tree_and_path_policy(tmp_workspace):
    from backend import config

    sid = "ddd-ws"
    root = config.WORKSPACE_DIR / sid
    root.mkdir(parents=True)
    (root / "hello.py").write_text("print('hi')", encoding="utf-8")

    service = WorkspaceService(config.WORKSPACE_DIR)
    assert service.tree(sid)["entries"] == [{"path": "hello.py", "size": 11}]
    assert service.read_file(sid, "hello.py")["content"] == "print('hi')"

    with pytest.raises(ValidationError):
        service.safe_path(sid, "../escape.py")


def test_configuration_service_prompt_model_and_template(storage):
    service = ConfigurationService(storage, current_backend=lambda: "ollama")

    created = service.create_template(title="T", body="B", tags="x", pinned=True)
    assert created["title"] == "T"
    assert service.list_templates()[0]["title"] == "T"

    assert service.set_prompt("pm", "custom") == {"ok": True, "reset": False}
    assert service.get_prompt("pm")["prompt"] == "custom"
    assert service.set_prompt("pm", "") == {"ok": True, "reset": True}

    service.set_model("ollama", "pm", "custom:latest")
    pm = next(item for item in service.list_models("ollama")["models"] if item["agent"] == "pm")
    assert pm["model"] == "custom:latest"
