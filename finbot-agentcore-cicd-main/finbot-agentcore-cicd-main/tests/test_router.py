"""Hermetic tests for IntentRouter — no network, no Groq tokens.

IntentRouter takes its LLM via the constructor, so we inject a fake that
returns canned content. We are testing the router's parsing/validation
logic, not Groq.
"""
import pytest

from router import IntentRouter


class _FakeResponse:
    def __init__(self, content: str):
        self.content = content


class _FakeLLM:
    """Stand-in for ChatGroq: returns canned content, never hits the network."""

    def __init__(self, content: str):
        self._content = content

    def invoke(self, messages):  # signature matches ChatGroq.invoke usage
        return _FakeResponse(self._content)


def _router_returning(content: str) -> IntentRouter:
    return IntentRouter(_FakeLLM(content))


def test_valid_intent_passes_through():
    router = _router_returning('{"intent": "stock_analysis"}')
    assert router.classify("How is NVDA doing?") == "stock_analysis"


def test_out_of_scope_returns_none():
    router = _router_returning('{"intent": "none"}')
    assert router.classify("What's the weather?") is None


def test_malformed_json_returns_none():
    router = _router_returning("not json at all")
    assert router.classify("hello") is None


def test_unknown_label_returns_none():
    router = _router_returning('{"intent": "weather"}')
    assert router.classify("hi") is None


@pytest.mark.parametrize(
    "intent", ["stock_analysis", "market_news", "general_finance", "meta"]
)
def test_all_valid_intents(intent):
    router = _router_returning('{"intent": "%s"}' % intent)
    assert router.classify("q") == intent
