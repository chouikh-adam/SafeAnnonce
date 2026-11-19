import pytest
from fastapi.testclient import TestClient

from src import api
from src.auth import InvalidApiKey, resolve_role
from conftest import RESERVED, answer_json, evidence_json, first_public_passage, make_service


def test_resolve_role(settings):
    assert resolve_role(settings.api_key_user, settings) == "user"
    assert resolve_role(settings.api_key_moderator, settings) == "moderator"
    with pytest.raises(InvalidApiKey):
        resolve_role(None, settings)
    with pytest.raises(InvalidApiKey):
        resolve_role("mauvaise-cle", settings)


def test_api_rejects_missing_and_invalid_keys(indexed, monkeypatch):
    passage = first_public_passage(indexed)
    service = make_service(indexed, [answer_json("Un acompte avant visite mérite vérification.", passage.element_id), evidence_json()])
    monkeypatch.setattr(api, "_service", service)
    client = TestClient(api.app)

    assert client.post("/ask", json={"question": "Un acompte avant visite est-il un signal de risque ?"}).status_code == 401
    assert client.post(
        "/ask",
        json={"question": "Un acompte avant visite est-il un signal de risque ?"},
        headers={"X-API-Key": "mauvaise-cle"},
    ).status_code == 401
    response = client.post(
        "/ask",
        json={"question": "Un acompte avant visite est-il un signal de risque ?"},
        headers={"X-API-Key": indexed[0].api_key_user},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "answered"
