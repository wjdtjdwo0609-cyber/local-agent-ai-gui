"""Storage CRUD + load_agent_histories."""


def test_session_crud(storage):
    s1 = storage.create_session("alpha", "ollama")
    s2 = storage.create_session("beta", "mlx")
    lst = storage.list_sessions()
    names = [s["name"] for s in lst]
    assert "alpha" in names and "beta" in names

    got = storage.get_session(s1["id"])
    assert got["name"] == "alpha"

    storage.rename_session(s1["id"], "alpha2")
    assert storage.get_session(s1["id"])["name"] == "alpha2"

    storage.delete_session(s1["id"])
    assert storage.get_session(s1["id"]) is None
    assert storage.get_session(s2["id"])["id"] == s2["id"]


def test_message_and_history(storage):
    s = storage.create_session("t", "ollama")
    sid = s["id"]

    # 사용자 원 요청
    storage.add_message(sid, "user", "user", "앱 만들어줘")
    # pm 페어
    storage.add_message(sid, "pm", "user", "앱 만들어줘")
    storage.add_message(sid, "pm", "assistant", "분석 완료 @architect")
    # architect 페어
    storage.add_message(sid, "architect", "user", "분석 완료 @architect")
    storage.add_message(sid, "architect", "assistant", "설계 @developer")

    hist = storage.load_agent_histories(sid)
    assert len(hist["pm"]) == 2
    assert hist["pm"][0] == {"role": "user", "content": "앱 만들어줘"}
    assert hist["pm"][1]["role"] == "assistant"
    assert len(hist["architect"]) == 2
    assert len(hist["developer"]) == 0
    assert len(hist["qa"]) == 0


def test_history_excludes_user_role_rows(storage):
    """agent='user' 행은 히스토리에 포함되지 않아야 함 (사용자 원 요청 로그용)."""
    s = storage.create_session("t", "ollama")
    sid = s["id"]
    storage.add_message(sid, "user", "user", "요청")
    hist = storage.load_agent_histories(sid)
    assert all(len(h) == 0 for h in hist.values())


def test_prompt_storage(storage):
    storage.set_prompt("pm", "custom prompt")
    assert storage.get_prompt("pm") == "custom prompt"
    assert storage.all_prompts()["pm"] == "custom prompt"
    storage.reset_prompt("pm")
    assert storage.get_prompt("pm") is None


def test_model_mapping(storage):
    storage.set_model("ollama", "pm", "llama3")
    storage.set_model("ollama", "pm", "llama3:70b")  # upsert
    storage.set_model("mlx", "pm", "mlx/X")
    ollama = storage.get_models("ollama")
    assert ollama == {"pm": "llama3:70b"}
    assert storage.get_models("mlx") == {"pm": "mlx/X"}


def test_turn_stats(storage):
    s = storage.create_session("t", "ollama")
    sid = s["id"]
    storage.add_turn_stat(sid, "pm", "m1", 10, 20, 1000)
    storage.add_turn_stat(sid, "qa", "m1", 5, 10, 500)
    stats = storage.session_stats(sid)
    assert stats["turns"] == 2
    assert stats["tokens_in"] == 15
    assert stats["tokens_out"] == 30
    assert stats["elapsed_ms"] == 1500


def test_delete_cascades_messages(storage):
    s = storage.create_session("t", "ollama")
    sid = s["id"]
    storage.add_message(sid, "pm", "assistant", "x")
    storage.add_turn_stat(sid, "pm", "m", 1, 1, 1)
    storage.delete_session(sid)
    assert storage.list_messages(sid) == []
    assert storage.session_stats(sid)["turns"] == 0
