"""Gemini is overloaded now and then: the answer is tried again instead of failing the customer."""
from types import SimpleNamespace
import pytest
from google.genai import errors
from services import llm_service
from services.llm_service import LLMService


def busy_llm(monkeypatch, failures, code=503):
    """(an LLMService whose first `failures` calls fail, the list of the pauses it made)"""
    pauses, calls = [], []
    monkeypatch.setattr(llm_service.time, "sleep", pauses.append)

    def generate_content(**kwargs):
        calls.append(1)
        if len(calls) <= failures:
            raise errors.APIError(code, {"error": {"message": "busy", "status": "UNAVAILABLE"}})
        return SimpleNamespace(function_calls=None, text="Hello")
    llm = LLMService.__new__(LLMService)
    llm.client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    return llm, pauses


HISTORY = [{"role": "user", "content": "Hi"}]


def test_a_busy_model_is_tried_again(monkeypatch):
    llm, pauses = busy_llm(monkeypatch, failures=2)
    assert llm.get_reply(HISTORY, "prompt") == "Hello" and pauses == [1, 2]


def test_gives_up_in_the_end(monkeypatch):
    llm, pauses = busy_llm(monkeypatch, failures=10)
    with pytest.raises(errors.APIError):
        llm.get_reply(HISTORY, "prompt")
    assert pauses == [1, 2, 4]


def test_our_own_mistake_is_not_repeated(monkeypatch):
    llm, pauses = busy_llm(monkeypatch, failures=1, code=400)
    with pytest.raises(errors.APIError):
        llm.get_reply(HISTORY, "prompt")
    assert pauses == []
