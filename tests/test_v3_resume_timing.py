"""Régression : l'attente humaine ne doit pas compter dans le budget de temps automatique,
et un état interrompu par une garde ne doit jamais reboucler indéfiniment."""
import pytest

import src.agent.workflow as wf
from src.agent import validate_answer

from test_v3_workflow import make_workflow


class Clock:
    def __init__(self):
        self.now = 1000.0

    def perf_counter(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    fake = Clock()
    monkeypatch.setattr(wf, "time", fake)
    return fake


def propose(tmp_path, clock):
    workflow, store, report_calls, logs = make_workflow(tmp_path)
    clock.advance(1)
    state = workflow.invoke(
        {
            "question": "Je veux signaler listing_001 : un acompte est demandé avant visite.",
            "images": [],
            "uncertainties": [],
            "signals": [],
            "citations": [],
        },
        "thread_1",
    )
    assert state["status"] == "report_proposed"
    return workflow, store, report_calls, state


def test_long_human_wait_before_approval_still_creates_report(tmp_path, clock):
    workflow, store, report_calls, state = propose(tmp_path, clock)
    clock.advance(180)  # l'utilisateur relit le brouillon pendant 3 minutes
    result = workflow.resume("thread_1", "approve")
    assert result["status"] == "report_created"
    assert len(report_calls) == 1


def test_long_waits_around_two_edits_then_approval(tmp_path, clock):
    workflow, store, report_calls, state = propose(tmp_path, clock)
    draft_id = state["draft_id"]
    for index in range(2):
        clock.advance(90)
        store.edit_draft(draft_id, "user_1", f"motif {index} valide", "description modifiée assez longue")
        result = workflow.resume("thread_1", "edit")
        assert result["status"] == "report_proposed"
    clock.advance(120)
    result = workflow.resume("thread_1", "approve")
    assert result["status"] == "report_created"
    assert len(report_calls) == 1


def test_aborted_state_never_loops_on_edit_decision():
    for status in ("abstained", "report_created", "report_rejected"):
        assert wf._after_resume({"status": status, "decision": "edit"}) == "finalize"
    assert wf._after_resume({"status": "report_proposed", "decision": "edit"}) == "approval_gate"
    assert wf._after_resume({"status": "report_proposed", "decision": "approve"}) == "call_create_report"
