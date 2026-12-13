import json
from urllib.error import URLError

import pytest

from ai.llm_client import NarrativeError, narrative
from ai.rule_based_agent import analyze
from database.demo_formula import example_formula


def test_narrative_sends_only_summary_and_returns_text(monkeypatch):
    captured = {}
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": "Review process conditions."}}]}).encode()
    class Opener:
        def open(self, request, timeout):
            captured["body"] = json.loads(request.data)
            captured["url"] = request.full_url
            return Response()
    monkeypatch.setattr("ai.llm_client.build_opener", lambda *args: Opener())
    result = narrative("test-key", analyze(example_formula(), False))
    assert result == "Review process conditions."
    assert captured["url"].startswith("https://api.fireworks.ai/")
    assert "test-key" not in json.dumps(captured["body"])
    assert "DEMO-MILK" not in json.dumps(captured["body"])
    assert '"demo_data": true' in captured["body"]["messages"][1]["content"]


def test_provider_failure_does_not_expose_credentials(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            raise URLError("sensitive-provider-details")
    monkeypatch.setattr("ai.llm_client.build_opener", lambda *args: Opener())
    with pytest.raises(NarrativeError) as error:
        narrative("secret-key", analyze(example_formula(), False))
    assert "secret-key" not in str(error.value)
    assert "sensitive-provider-details" not in str(error.value)
