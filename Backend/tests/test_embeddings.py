import numpy as np
import pytest
from google.genai import errors
from logic.product_logic import ProductLogic, parse_csv
from services import llm_service
from services.llm_service import LLMService

LIMIT = errors.ClientError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})


class FakeModels:
    """Gemini's embed_content: fails `failures` times over the limit, then answers."""

    def __init__(self, failures):
        self.failures = failures
        self.calls = []

    def embed_content(self, model, contents, config):
        self.calls.append(len(contents))
        if self.failures:
            self.failures -= 1
            raise LIMIT
        return type("R", (), {"embeddings": [type("E", (), {"values": [1.0, 0.0]}) for _ in contents]})


def fake_llm(monkeypatch, failures):
    llm = LLMService.__new__(LLMService)
    llm.client = type("C", (), {"models": FakeModels(failures)})()
    monkeypatch.setattr(llm_service.time, "sleep", lambda s: None)
    return llm


def test_over_the_limit_is_retried(monkeypatch):
    llm = fake_llm(monkeypatch, failures=2)
    assert llm.embed(["a"], "RETRIEVAL_QUERY").shape == (1, 2)
    assert llm.client.models.calls == [1, 1, 1]


def test_gives_up_after_retries(monkeypatch):
    llm = fake_llm(monkeypatch, failures=10)
    with pytest.raises(errors.APIError):
        llm.embed(["a"], "RETRIEVAL_QUERY")


def test_batches_and_pauses(monkeypatch):
    llm = fake_llm(monkeypatch, failures=0)
    pauses = []
    monkeypatch.setattr(llm_service.time, "sleep", pauses.append)
    llm.embed(["t"] * 120, "RETRIEVAL_DOCUMENT", batch=50, pause=60)
    assert llm.client.models.calls == [50, 50, 20] and pauses == [60, 60]


def test_search_falls_back_to_words_when_gemini_is_busy(dal, business, monkeypatch):
    csv = b"id,title,price,category,description\nJ1,Rain jacket,399,Jackets,Light shell\nB1,Boots,650,Shoes,Hiking\n"
    llm = fake_llm(monkeypatch, failures=0)
    logic = ProductLogic(dal, llm)
    logic.replace(business["id"], parse_csv(csv), "csv")
    logic.embed_missing(business["id"], pause=0)
    llm.client.models.failures = 10  # Gemini over the limit from now on
    found = logic.search(business["id"], "boots")
    assert found[0]["title"] == "Boots"
