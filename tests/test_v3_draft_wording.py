"""Le brouillon de signalement ne doit jamais reprendre un verdict sur une personne."""
from src.agent.workflow import NEUTRAL_DRAFT_SUMMARY, PERSON_VERDICT_RE

from test_v3_workflow import make_answer, make_workflow


def draft_for(tmp_path, text):
    def rag_answer(question):
        result = make_answer()
        result.answer.answer = text
        return result

    workflow, _, _, _ = make_workflow(tmp_path, rag_answer=rag_answer)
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
    return state["proposed_action"]["description"]


def test_person_verdict_is_replaced_in_draft(tmp_path):
    description = draft_for(tmp_path, "Le vendeur est suspect car il multiplie les prétextes.")
    assert "vendeur est suspect" not in description
    assert NEUTRAL_DRAFT_SUMMARY in description


def test_neutral_answer_is_kept_in_draft(tmp_path):
    text = "Un acompte demandé avant la visite est un signal à vérifier."
    assert PERSON_VERDICT_RE.search(text) is None
    assert text in draft_for(tmp_path, text)
