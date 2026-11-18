import pytest
from pydantic import ValidationError

from src.models import AnswerV1, CitationV1, SignalV1


def test_valid_answer():
    answer = AnswerV1(
        status="answered",
        answer="Un acompte avant visite mérite vérification.",
        signals=[SignalV1(type="acompte_avant_visite", description="Signal observé.", citation_ids=["ev_1"])],
        citations=[CitationV1(document_id="fiche_acompte_avant_visite", page=1, element_id="ev_1", excerpt="extrait")],
    )
    assert answer.status == "answered"
    assert answer.proposed_action is None


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "answered", "answer": "x", "proposed_action": {"type": "report"}},
        {"status": "abstained", "answer": "x", "citations": [{"document_id": "d", "page": 1, "element_id": "e"}]},
        {"status": "needs_clarification", "answer": "x"},
    ],
)
def test_invalid_answers_rejected(payload):
    with pytest.raises(ValidationError):
        AnswerV1.model_validate(payload)
