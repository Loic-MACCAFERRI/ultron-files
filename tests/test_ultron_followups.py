"""Follow-ups keep their meaning; PC tasks still get the strict "only this" note."""

from __future__ import annotations

import pytest

from ultron.server import ultron_brain as brain


@pytest.fixture
def ask(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENJARVIS_HOME", str(tmp_path))
    monkeypatch.setattr(brain, "desktop_control_enabled", lambda: True)
    monkeypatch.setattr(brain, "_run_tool", lambda *a, **k: '{"error": "off"}')

    def run(*said: str) -> str:
        sent: list[list[dict]] = []

        def model(messages, *a, **k):
            sent.append([dict(m) for m in messages])
            raise RuntimeError("stop here")

        monkeypatch.setattr(brain, "_chat_stream", model)
        monkeypatch.setattr(brain, "_chat", model)
        messages = []
        for s in said:
            messages += [
                {"role": "user", "content": s},
                {"role": "assistant", "content": "ok"},
            ]
        try:
            list(brain.reply_events("t", messages[:-1]))
        except RuntimeError:
            pass
        return sent[0][-1]["content"]

    return run


def test_a_follow_up_is_read_with_the_conversation(ask):
    note = ask("who is better, ronaldo or messi", "If you had to choose, give a name")
    assert "may follow up" in note and "Earlier turns are finished" not in note


def test_a_correction_quotes_what_was_misunderstood(ask):
    note = ask(
        "ronaldo or messi", "Give a name", "I was talking about my earlier question"
    )
    assert "\u201cGive a name\u201d: it was about \u201cronaldo or messi\u201d" in note


@pytest.mark.parametrize(
    "said", [("click on Reels",), ("tell me a joke", "click on Reels")]
)
def test_pc_tasks_keep_the_strict_note(ask, said):
    assert "Do only this" in ask(*said)


def test_search_includes_the_question_a_follow_up_refers_to(monkeypatch):
    seen = []
    monkeypatch.setattr(brain, "desktop_control_enabled", lambda: False)
    monkeypatch.setattr(brain, "_run_tool", lambda c, n, a, s="": seen.append(a) or "x")
    brain._prefetch("t", "and how many people live there?", "", "capital of Japan?")
    brain._prefetch("t", "who won the world cup in 2018", "", "capital of Japan?")
    assert [a["query"] for a in seen] == [
        "capital of Japan? and how many people live there?",
        "who won the world cup in 2018",
    ]


def test_a_first_question_must_be_answered_itself(ask):
    note = ask("who's better between ronaldo and messi ? Give a name.")
    assert "start with the name" in note and "may follow up" not in note


def test_a_repeated_answer_is_sent_to_the_model_once():
    long = "Messi has more goals, more assists and more Ballon d'Or awards."
    said = [
        ("user", "who?"),
        ("assistant", long),
        ("user", "name"),
        ("assistant", long),
    ]
    said += [("assistant", "Done."), ("assistant", "Done."), ("user", "who?")]
    out = brain._without_repeats([{"role": r, "content": c} for r, c in said])
    assert [m["content"] for m in out] == [
        "who?",
        long,
        "name",
        "Done.",
        "Done.",
        "who?",
    ]
