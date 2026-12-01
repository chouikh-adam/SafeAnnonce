import hashlib
from dataclasses import replace

from fastapi.testclient import TestClient

from mcp_server.config import get_settings as get_mcp_settings

from src import api
from src.config import get_settings
from src.drafts import DraftStore


def user_id_for(api_key: str) -> str:
    return "api-" + hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12]


class FakeWorkflow:
    def __init__(self):
        self.resumed = []
        self.invoked = 0
        self.payloads = []

    def invoke(self, payload, thread_id):
        self.invoked += 1
        self.payloads.append(payload)
        return {
            "status": "answered",
            "answer": {"answer": "Réponse de test."},
            "proposed_action": None,
            "counters": {"model_calls": 0, "mcp_calls": 0, "steps": 0},
            "trace": {},
        }

    def resume(self, thread_id, decision):
        self.resumed.append(decision)
        status = {"approve": "report_created", "reject": "report_rejected", "edit": "report_proposed"}[decision]
        return {"status": status}


def setup_api(tmp_path, monkeypatch):
    settings = replace(
        get_settings(),
        qdrant_path=tmp_path / "qdrant",
        index_meta_path=tmp_path / "index_meta.json",
        log_path=tmp_path / "runs.jsonl",
        drafts_db_path=tmp_path / "drafts.db",
        checkpoint_db_path=tmp_path / "checkpoints.db",
        image_dir=tmp_path / "images",
    )
    mcp_settings = replace(
        get_mcp_settings(),
        db_path=tmp_path / "mcp.db",
        audit_path=tmp_path / "audit.jsonl",
    )
    workflows = []

    def build_workflow(api_key, user_id, role, identity_token, thread_id):
        workflow = FakeWorkflow()
        workflows.append((workflow, user_id, identity_token))
        return workflow

    monkeypatch.setattr(api, "get_settings", lambda: settings)
    monkeypatch.setattr(api, "get_mcp_settings", lambda: mcp_settings)
    monkeypatch.setattr(api, "build_workflow", build_workflow)
    return settings, mcp_settings, DraftStore(settings), workflows, TestClient(api.app)


def create_draft(store, owner, description="Description exacte du brouillon à approuver."):
    return store.create_draft(
        owner,
        "user",
        "thread_1",
        "listing_001",
        "signaux documentaires à vérifier",
        description,
    )


def test_draft_is_private_to_its_owner(tmp_path, monkeypatch):
    settings, _, store, _, client = setup_api(tmp_path, monkeypatch)
    owner = user_id_for(settings.api_key_moderator)
    draft = create_draft(store, owner)

    response = client.get(
        f"/drafts/{draft['draft_id']}",
        headers={"X-API-Key": settings.api_key_user},
    )

    assert response.status_code == 403
    assert "approval_token" not in response.text


def test_approve_binds_token_to_exact_content_and_hides_it(tmp_path, monkeypatch):
    settings, _, store, workflows, client = setup_api(tmp_path, monkeypatch)
    owner = user_id_for(settings.api_key_user)
    draft = create_draft(store, owner)
    captured = {}
    real_issue = api.issue_approval_token

    def spy_issue(user_id, listing_id, digest, mcp_settings):
        token = real_issue(user_id, listing_id, digest, mcp_settings)
        captured["token"] = token
        return token

    def spy_register(mcp_settings, user_id, listing_id, digest, claims):
        captured.update(
            {
                "user_id": user_id,
                "listing_id": listing_id,
                "digest": digest,
                "claims": claims,
            }
        )

    monkeypatch.setattr(api, "issue_approval_token", spy_issue)
    monkeypatch.setattr(api, "register_approval_token", spy_register)

    response = client.post(
        f"/drafts/{draft['draft_id']}/approve",
        headers={"X-API-Key": settings.api_key_user},
    )

    assert response.status_code == 200
    assert response.json()["workflow_status"] == "report_created"
    assert captured["token"] not in response.text
    assert captured["user_id"] == owner
    assert captured["listing_id"] == "listing_001"
    assert captured["digest"] == draft["content_hash"]
    assert captured["claims"].content_hash == draft["content_hash"]
    assert store.get_draft(draft["draft_id"], owner)["status"] == "approved"
    assert workflows[0][1] == owner
    assert workflows[0][2]


def test_reject_does_not_generate_approval_token(tmp_path, monkeypatch):
    settings, _, store, workflows, client = setup_api(tmp_path, monkeypatch)
    owner = user_id_for(settings.api_key_user)
    draft = create_draft(store, owner)
    called = []
    monkeypatch.setattr(api, "issue_approval_token", lambda *args: called.append(args))

    response = client.post(
        f"/drafts/{draft['draft_id']}/reject",
        headers={"X-API-Key": settings.api_key_user},
    )

    assert response.status_code == 200
    assert response.json()["workflow_status"] == "report_rejected"
    assert called == []
    assert workflows[0][0].resumed == ["reject"]
    assert store.get_draft(draft["draft_id"], owner)["status"] == "rejected"


def test_edit_changes_hash_and_requires_new_approval(tmp_path, monkeypatch):
    settings, _, store, workflows, client = setup_api(tmp_path, monkeypatch)
    owner = user_id_for(settings.api_key_user)
    draft = create_draft(store, owner)
    first_hash = draft["content_hash"]
    revoked = []
    monkeypatch.setattr(api, "revoke_approval_tokens", lambda *args: revoked.append(args) or 0)

    response = client.post(
        f"/drafts/{draft['draft_id']}/edit",
        json={
            "reason": "signaux documentaires à vérifier",
            "description": "Description modifiée après lecture du vendeur.",
        },
        headers={"X-API-Key": settings.api_key_user},
    )

    assert response.status_code == 200
    assert response.json()["content_hash"] != first_hash
    assert response.json()["version"] == 2
    assert workflows[0][0].resumed == ["edit"]
    updated = store.get_draft(draft["draft_id"], owner)
    assert updated["status"] == "proposed"
    assert "approval_token" not in updated
    assert revoked[0][3] == first_hash


def test_ask_passes_validated_images_to_workflow(tmp_path, monkeypatch):
    settings, _, _, workflows, client = setup_api(tmp_path, monkeypatch)
    settings.image_dir.mkdir(parents=True)
    image = settings.image_dir / "capture.jpg"
    image.write_bytes(b"not decoded by the fake workflow")

    response = client.post(
        "/ask",
        json={"question": "Que montre cette capture ?", "images": ["capture.jpg"]},
        headers={"X-API-Key": settings.api_key_user},
    )

    assert response.status_code == 200
    assert workflows[0][0].payloads[0]["images"] == [str(image.resolve())]


def test_ask_rejects_image_outside_allowed_directory(tmp_path, monkeypatch):
    settings, _, _, _, client = setup_api(tmp_path, monkeypatch)
    settings.image_dir.mkdir(parents=True)
    outside = tmp_path / "capture.jpg"
    outside.write_bytes(b"x")

    response = client.post(
        "/ask",
        json={"question": "Que montre cette capture ?", "images": [str(outside)]},
        headers={"X-API-Key": settings.api_key_user},
    )

    assert response.status_code == 400
