import pytest
from fastapi import HTTPException
from services import site_preview_service as sp
from routes import auth_routes


class FakeLLM:
    def __init__(self):
        self.calls = 0

    def extract_json(self, instructions, text):
        self.calls += 1
        return {"name": "Bella", "summary": "A salon in Haifa", "offers": ["Haircut", "Color", " "],
                "offers_total": 12, "kind": "services", "bookings": True, "sells_online": False}


@pytest.fixture
def site(monkeypatch):
    monkeypatch.setattr(sp, "_cache", {})
    monkeypatch.setattr(sp, "read_site_or_ask_gemini", lambda url, llm, **kw: {
        "host": "bella.co.il", "pages": [{"url": url, "title": "Bella", "text": "Haircut 90 NIS"}]})


def test_preview_says_what_the_site_is(site):
    result = sp.preview("bella.co.il", "en", llm=FakeLLM())
    assert result == {"host": "bella.co.il", "name": "Bella", "summary": "A salon in Haifa",
                      "offers": ["Haircut", "Color"], "offers_total": 12, "kind": "services",
                      "bookings": True, "sells_online": False}


def test_same_site_is_read_once(site):
    llm = FakeLLM()
    sp.preview("bella.co.il", "he", llm=llm)
    sp.preview("https://bella.co.il/", "he", llm=llm)
    assert llm.calls == 1 and sp.cached("bella.co.il", "he")


def test_stray_letters_are_removed():
    assert sp._clean({"summary": "חנות א\u0CA8\u0CCD\u200cליין"})["summary"] == "חנות אליין"


def test_new_sites_are_limited_per_visitor(site, monkeypatch):
    monkeypatch.setattr(auth_routes, "preview_limiter", auth_routes.RateLimiter(1, window=3600))
    monkeypatch.setattr(auth_routes, "preview", lambda url, language: sp.preview(url, language, llm=FakeLLM()))
    request = type("R", (), {"headers": {}, "client": type("C", (), {"host": "1.2.3.4"})()})()
    body = auth_routes.SitePreviewModel(url="bella.co.il")
    auth_routes.site_preview(body, request)
    auth_routes.site_preview(body, request)          # the same site again: from the cache, not counted
    with pytest.raises(HTTPException) as err:
        auth_routes.site_preview(auth_routes.SitePreviewModel(url="other.co.il"), request)
    assert err.value.status_code == 429
