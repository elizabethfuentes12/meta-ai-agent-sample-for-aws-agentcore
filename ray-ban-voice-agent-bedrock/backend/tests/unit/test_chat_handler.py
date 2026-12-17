import importlib
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "lambdas", "code", "chat_handler"))


class FakeAgentCore:
    calls = []

    def __init__(self, arn):
        pass

    def invoke_agent(self, user_id, prompt, session_id):
        FakeAgentCore.calls.append((user_id, session_id))
        return "ok"


@pytest.fixture
def handler(monkeypatch):
    lambda_function = importlib.import_module("lambda_function")
    monkeypatch.setattr(lambda_function, "AgentCoreService", FakeAgentCore)
    FakeAgentCore.calls = []
    return lambda_function.lambda_handler


def _event(sub, session_id=None):
    body = {"prompt": "hi"}
    if session_id:
        body["session_id"] = session_id
    return {
        "httpMethod": "POST",
        "path": "/chat",
        "requestContext": {"authorizer": {"claims": {"sub": sub}}},
        "body": json.dumps(body),
    }


def test_runtime_session_is_prefixed_with_cognito_sub(handler):
    handler(_event("user-a", "conv-1"), None)
    _, session_id = FakeAgentCore.calls[-1]
    assert session_id.startswith("ioschat-user-a-")


def test_same_client_session_id_is_isolated_per_user(handler):
    handler(_event("user-a", "conv-1"), None)
    handler(_event("user-b", "conv-1"), None)
    (_, session_a), (_, session_b) = FakeAgentCore.calls
    assert session_a != session_b
    assert session_a.startswith("ioschat-user-a-")
    assert session_b.startswith("ioschat-user-b-")


def test_client_cannot_choose_another_users_session(handler):
    handler(_event("user-b", "ioschat-user-a-abc"), None)
    _, session_id = FakeAgentCore.calls[-1]
    assert session_id.startswith("ioschat-user-b-")
    assert "ioschat-user-a-" not in session_id


def test_same_user_and_conversation_keep_the_same_session(handler):
    handler(_event("user-a", "conv-1"), None)
    handler(_event("user-a", "conv-1"), None)
    (_, first), (_, second) = FakeAgentCore.calls
    assert first == second
