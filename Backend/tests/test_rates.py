from services import rates_service
from services.assistant_service import AssistantService


def _fake_rates(monkeypatch, rates):
    calls = []

    def download(base):
        calls.append(base)
        if rates is None:
            raise OSError("offline")
        return rates
    monkeypatch.setattr(rates_service, "_download", download)
    monkeypatch.setattr(rates_service, "_cache", {})
    return calls


def test_converts_into_the_chosen_currency(monkeypatch):
    _fake_rates(monkeypatch, {"ILS": 3.3, "EUR": 0.9})
    assert rates_service.price_display({"currency": "USD", "display_currency": "ILS"}) == {"currency": "ILS", "rate": 3.3}


def test_no_conversion_when_not_chosen_or_same(monkeypatch):
    calls = _fake_rates(monkeypatch, {"ILS": 3.3})
    assert rates_service.price_display({"currency": "USD", "display_currency": ""}) is None
    assert rates_service.price_display({"currency": "ILS", "display_currency": "ILS"}) is None
    assert calls == []


def test_rates_are_downloaded_once(monkeypatch):
    calls = _fake_rates(monkeypatch, {"ILS": 3.3})
    for _ in range(3):
        rates_service.get_rate("USD", "ILS")
    assert calls == ["USD"]


def test_offline_shows_the_store_price(monkeypatch):
    _fake_rates(monkeypatch, None)
    assert rates_service.price_display({"currency": "USD", "display_currency": "ILS"}) is None
    assert AssistantService._prices_rule({"currency": "USD", "display_currency": "ILS"}) == ""


def test_bot_is_told_the_rate(monkeypatch):
    _fake_rates(monkeypatch, {"ILS": 3.3})
    rule = AssistantService._prices_rule({"currency": "USD", "display_currency": "ILS"})
    assert "1 USD = 3.3 ILS" in rule and "store charges in USD" in rule
