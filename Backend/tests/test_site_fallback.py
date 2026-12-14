import urllib.error
import pytest
from services import site_reader


class FakeLLM:
    """Gemini's read_pages: the home page with its links, then the linked pages."""

    def __init__(self, opens=True):
        self.opens = opens
        self.calls = []

    def read_pages(self, urls, find_links=False):
        self.calls.append(urls)
        if not self.opens:
            return {"pages": [], "links": []}
        pages = [{"url": u, "title": "Bella", "text": f"Haircut 90 NIS at {u}. " * 10} for u in urls]
        links = ["https://bella.co.il/prices#top", "https://bella.co.il/", "https://other.com/x",
                 "https://bella.co.il/contact"] if find_links else []
        return {"pages": pages, "links": links}


@pytest.fixture
def blocked(monkeypatch):
    def fetch(url, *args, **kwargs):
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
    monkeypatch.setattr(site_reader, "fetch", fetch)


def test_a_blocked_site_is_read_by_gemini(blocked):
    llm = FakeLLM()
    site = site_reader.read_site_or_ask_gemini("bella.co.il", llm)
    # Only the site's own other pages, without anchors, the home page or other sites
    assert llm.calls == [["https://bella.co.il/"], ["https://bella.co.il/prices", "https://bella.co.il/contact"]]
    assert site["host"] == "bella.co.il" and len(site["pages"]) == 3


def test_the_quick_look_reads_the_home_page_only(blocked):
    llm = FakeLLM()
    site_reader.read_site_or_ask_gemini("bella.co.il", llm, max_pages=1)
    assert llm.calls == [["https://bella.co.il/"]]


def test_when_gemini_cannot_open_it_either(blocked):
    with pytest.raises(site_reader.SiteReadError, match="does not let outside services"):
        site_reader.read_site_or_ask_gemini("bella.co.il", FakeLLM(opens=False))


def test_a_bad_address_does_not_ask_gemini():
    llm = FakeLLM()
    with pytest.raises(site_reader.SiteReadError):
        site_reader.read_site_or_ask_gemini("not an address", llm)
    assert llm.calls == []
