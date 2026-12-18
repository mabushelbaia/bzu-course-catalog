import pytest

from bzu_catalog import fetch as fetching


class Reply:
    def __init__(self, body):
        self.body = body

    def json(self):
        return {"status": "ok", "message": "Challenge not detected!", "solution": {"status": 200, "response": self.body}}


def fake_post(bodies):
    it = iter(bodies)
    return lambda *a, **k: Reply(next(it))


def test_fetch_retries_a_page_without_the_marker(monkeypatch):
    monkeypatch.setattr(fetching.time, "sleep", lambda s: None)
    monkeypatch.setattr(fetching.httpx, "post", fake_post(["<title>Service Unavailable</title>", "<title>Course Browser</title>"]))
    assert "Course Browser" in fetching.fetch("https://example.test")


def test_fetch_error_names_the_page_it_got(monkeypatch):
    monkeypatch.setattr(fetching.time, "sleep", lambda s: None)
    monkeypatch.setattr(fetching.httpx, "post", fake_post(["<title> Maintenance </title>"] * 10))
    with pytest.raises(fetching.FetchError, match="title='Maintenance'"):
        fetching.fetch("https://example.test", attempts=2)


def test_fetch_error_shows_a_short_stub(monkeypatch):
    monkeypatch.setattr(fetching.time, "sleep", lambda s: None)
    monkeypatch.setattr(fetching.httpx, "post", fake_post(["<html><body>Term not open</body></html>"] * 10))
    with pytest.raises(fetching.FetchError, match="Term not open"):
        fetching.fetch("https://example.test", attempts=1)
