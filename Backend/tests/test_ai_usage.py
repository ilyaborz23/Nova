from decimal import Decimal
from types import SimpleNamespace as Obj

from services import ai_usage
from services.ai_usage import estimate_usd, record_usage, track_usage, usage_report
from services.llm_service import LLMService
from utils.app_config import AppConfig

MODEL = "gemini-3.5-flash-lite"


def test_rates():
    assert estimate_usd(MODEL, 1000, 200, 100, 20) == Decimal("0.000546")
    assert estimate_usd("unknown", 10, 0, 0, 0) is None
    assert estimate_usd(MODEL, None, 0, 0, 0) is None


def test_tracking(dal, business, monkeypatch):
    monkeypatch.setattr(ai_usage, "get_rate", lambda *_: 3.5)
    monkeypatch.setattr(AppConfig, "gemini_model", MODEL)
    meta = Obj(prompt_token_count=990, cached_content_token_count=200, tool_use_prompt_token_count=10,
               candidates_token_count=100, thoughts_token_count=20)
    response = Obj(text="ok", function_calls=[], usage_metadata=meta)
    service = LLMService.__new__(LLMService)
    service.client = Obj(models=Obj(generate_content=lambda **kw: response))
    bid = business["id"]
    with track_usage(dal, bid, "chat"):
        with track_usage(dal, bid, "knowledge_search"):
            record_usage(Obj(embeddings=[Obj(statistics=Obj(token_count=100))]), "gemini-embedding-001")
        assert service.get_reply([{"role": "user", "content": "hello"}], "test") == "ok"
    record_usage(response, MODEL)  # scope has been reset
    with track_usage(dal, bid, "document"):
        record_usage(Obj(), MODEL)
    report = usage_report(dal, 1)
    answer = next(a for a in report["answers"] if a["business_id"] == bid)
    assert answer["calls"] == 2 and answer["usd"] == Decimal("0.000561")
    assert answer["inputs"] == 1100 and answer["cached"] == 200
    rows = [r for r in report["rows"] if r["business_id"] == bid]
    assert sum(r["calls"] for r in rows) == 3
    assert sum(r["unpriced"] for r in rows) == 1
    assert report["rate"] == 3.5
    dal.execute("UPDATE ai_usage SET recorded_at = UTC_DATE() - INTERVAL 2 DAY WHERE business_id = %s", (bid,))
    assert not any(r["business_id"] == bid for r in usage_report(dal, 1)["rows"])
    assert any(r["business_id"] == bid for r in usage_report(dal, 30)["rows"])


def test_accounting_failure_does_not_break_chat():
    def fail(*args):
        raise RuntimeError("storage unavailable")
    with track_usage(Obj(execute=fail), 1, "chat"):
        record_usage(Obj(), MODEL)
