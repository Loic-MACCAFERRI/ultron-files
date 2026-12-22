""" "Any new emails?" means recent mail, not every unread message ever."""

from __future__ import annotations

import pytest

from ultron.server import ultron_brain as b

MAIL = b"From: Ana <ana@example.com>\r\nSubject: Lunch\r\n\r\nFriday at noon?"


class FakeImap:
    queries: list[str] = []

    def __init__(self, *a, **k):
        type(self).queries = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, *a):
        pass

    def select(self, box, readonly=False):
        assert box == "INBOX" and readonly

    def search(self, charset, key, query):
        assert key == "X-GM-RAW"
        self.queries.append(query)
        if "newer_than" not in query:
            return "OK", [b" ".join(str(i).encode() for i in range(1, 1341))]
        return "OK", [b"8 9" if " -{" in query else b"5 6 7"]

    def fetch(self, mid, what):
        assert "PEEK" in what  # never marks mail as read
        return "OK", [(b"", MAIL)]


@pytest.fixture(autouse=True)
def imap(monkeypatch):
    monkeypatch.setenv("GMAIL_ADDRESS", "me@example.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "x")
    monkeypatch.setattr(b.imaplib, "IMAP4_SSL", FakeImap)


def test_new_means_recent_without_promotions():
    got = b.check_email()
    assert got["new_unread"] == 2 and got["left_out_promotions_and_social"] == 3
    assert got["period"] == "last 3 days" and "unread_total_any_age" not in got
    assert got["messages"][0]["subject"] == "Lunch"


def test_the_total_only_when_asked():
    got = b.check_email(all_unread=True)
    assert got["unread_total_any_age"] == 1340 and len(got["messages"]) == 5


def test_odd_numbers_from_the_model_never_reach_the_search():
    b.check_email(limit="many", days='1d" x')
    assert all("newer_than:3d" in q for q in FakeImap.queries)
    b.check_email(days=9999)
    assert all("newer_than:365d" in q for q in FakeImap.queries)
