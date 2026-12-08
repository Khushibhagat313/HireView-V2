from types import SimpleNamespace

from src.agents import llm_client


def fake_client(seen):
    def create(**kwargs):
        seen.update(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))])

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def test_temperature_is_sent_only_when_given(monkeypatch):
    seen = {}
    monkeypatch.setattr(llm_client, "client", fake_client(seen))
    monkeypatch.setenv("GROQ_MODEL", "test-model")

    assert llm_client.call_llm("hello") == "ok"
    assert "temperature" not in seen
    assert "response_format" not in seen

    seen.clear()
    llm_client.call_llm("hello", json_mode=True, temperature=0)
    assert seen["temperature"] == 0
    assert seen["response_format"] == {"type": "json_object"}