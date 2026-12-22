import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "agent_files"))
os.environ.setdefault("AWS_REGION", "us-east-1")

import chat_agent  # noqa: E402
from memory.agentcore_memory import FACTS_NAMESPACE, PREFERENCES_NAMESPACE  # noqa: E402


class FakeAgent:
    instances = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.calls = []
        FakeAgent.instances.append(self)

    def __call__(self, prompt, **kwargs):
        self.calls.append((prompt, kwargs))
        return "Answer.\n"


class FakeSessionManager:
    configs = []

    def __init__(self, config, region):
        FakeSessionManager.configs.append(config)
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True


@pytest.fixture
def fakes(monkeypatch):
    FakeAgent.instances.clear()
    FakeSessionManager.configs.clear()
    monkeypatch.setattr(chat_agent, "Agent", FakeAgent)
    monkeypatch.setattr(chat_agent, "AgentCoreMemorySessionManager", FakeSessionManager)
    monkeypatch.setattr(chat_agent, "_build_model", lambda: "model")
    monkeypatch.setattr(chat_agent, "MEMORY_ID", "mem-1")


def test_default_model_is_current_haiku():
    assert chat_agent.MODEL_ID == "global.anthropic.claude-haiku-5-5"


def test_agent_namespaces_match_memory_strategies():
    assert chat_agent.FACTS_NAMESPACE == FACTS_NAMESPACE
    assert chat_agent.PREFERENCES_NAMESPACE == PREFERENCES_NAMESPACE


def test_new_agent_and_session_per_request(fakes):
    ctx_a = SimpleNamespace(session_id="ioschat-a")
    ctx_b = SimpleNamespace(session_id="ioschat-b")
    assert chat_agent.invoke({"prompt": "hi", "actor_id": "alice"}, ctx_a) == {"result": "Answer."}
    chat_agent.invoke({"prompt": "hi", "actor_id": "bob"}, ctx_b)

    assert len(FakeAgent.instances) == 2
    first, second = FakeSessionManager.configs
    assert (first.actor_id, first.session_id) == ("alice", "ioschat-a")
    assert (second.actor_id, second.session_id) == ("bob", "ioschat-b")
    assert set(first.retrieval_config) == {FACTS_NAMESPACE, PREFERENCES_NAMESPACE}
    for agent in FakeAgent.instances:
        assert agent.calls[0][1]["limits"] == chat_agent.AGENT_LIMITS


@pytest.mark.parametrize("configured, expected", [
    (False, {"web_search", "search_imdb"}),
    (True, {"web_search", "search_imdb", "save_to_obsidian", "search_github_repos", "search_github_code"}),
])
def test_agent_tools_and_time_injector(fakes, monkeypatch, configured, expected):
    monkeypatch.setattr(chat_agent, "OBSIDIAN_BUCKET", "notes-bucket" if configured else "")
    monkeypatch.setattr(chat_agent, "GITHUB_PAT", "pat" if configured else "")
    chat_agent.invoke({"prompt": "what time is it"})
    kwargs = FakeAgent.instances[0].kwargs
    assert {t.tool_name for t in kwargs["tools"]} == expected
    assert [type(p).__name__ for p in kwargs["plugins"]] == ["ContextInjector"]
    assert chat_agent._current_time(None).startswith("<now>")


def test_no_memory_runs_without_session_manager(fakes, monkeypatch):
    monkeypatch.setattr(chat_agent, "MEMORY_ID", None)
    chat_agent.invoke({"prompt": "hi"})
    assert FakeAgent.instances[0].kwargs["session_manager"] is None
    assert FakeSessionManager.configs == []


def test_empty_answer_gets_fallback(fakes, monkeypatch):
    monkeypatch.setattr(FakeAgent, "__call__", lambda self, prompt, **kw: "")
    assert "try again" in chat_agent.invoke({"prompt": "hi"})["result"]


def test_web_search_formats_results(monkeypatch):
    calls = []

    class FakeClient:
        def search(self, query, max_results):
            calls.append((query, max_results))
            return SimpleNamespace(results=[SimpleNamespace(title="Title", url="https://x", text="Snippet")])

    monkeypatch.setattr(chat_agent, "_web_search", FakeClient())
    out = chat_agent.web_search(query="q" * 300, max_results=50)
    assert out == "Title: Snippet"
    assert calls == [("q" * 200, 10)]


def test_web_search_reports_errors(monkeypatch):
    class Failing:
        def search(self, *a, **k):
            raise RuntimeError("AccessDenied")

    monkeypatch.setattr(chat_agent, "_web_search", Failing())
    assert "AccessDenied" in chat_agent.web_search(query="q")


def test_build_model_uses_openai_gpt_6_luna(monkeypatch):
    monkeypatch.setattr(chat_agent, "ANTHROPIC_API_KEY", "")
    monkeypatch.setattr(chat_agent, "OPENAI_API_KEY", "sk-test")
    model = chat_agent._build_model()
    assert model.config["model_id"] == "gpt-6-luna"
