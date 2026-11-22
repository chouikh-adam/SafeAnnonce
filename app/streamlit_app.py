"""Client Streamlit V3 : réponse sourcée et validation exacte des brouillons."""

from __future__ import annotations

import os

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
KEYS = {
    "user": os.getenv("API_KEY_USER", ""),
    "moderator": os.getenv("API_KEY_MODERATOR", ""),
}

st.set_page_config(page_title="SafeAnnonce V3", page_icon="🛡", layout="centered")
st.title("SafeAnnonce — V3 agentique")
st.caption("Assistant documentaire : signaux de risque uniquement, jamais de verdict sur une personne.")

role_choice = st.radio("Clé de démonstration", ["user", "moderator"], horizontal=True)
api_key = KEYS[role_choice]


def headers() -> dict:
    return {"X-API-Key": api_key}


def show_answer(data: dict) -> None:
    st.subheader("Réponse")
    st.write(data["answer"])
    if data.get("clarification_question"):
        st.info(data["clarification_question"])
    if data.get("signals"):
        st.subheader("Signaux de risque")
        for signal in data["signals"]:
            st.markdown(f"- **{signal['type']}** : {signal['description']}")
    if data.get("citations"):
        st.subheader("Citations")
        for citation in data["citations"]:
            st.markdown(f"- `{citation['document_id']}` — page {citation['page']} — {citation['element_id']}")
    if data.get("uncertainties"):
        st.subheader("Limites")
        for item in data["uncertainties"]:
            st.markdown(f"- {item}")
    if data.get("trace"):
        trace = data["trace"]
        st.caption(
            "Traçabilité : "
            f"modèle={trace.get('versions', {}).get('model')}, "
            f"prompt={trace.get('versions', {}).get('prompt')}, "
            f"reranker={trace.get('versions', {}).get('reranker')}, "
            f"index={trace.get('versions', {}).get('index')}, "
            f"appels MCP={trace.get('mcp_calls')}, "
            f"attente humaine exclue={trace.get('auto_ms')} ms"
        )


def load_draft(draft_id: str) -> dict | None:
    try:
        response = requests.get(f"{API_URL}/drafts/{draft_id}", headers=headers(), timeout=30)
    except requests.RequestException as exc:
        st.error(f"API inaccessible : {exc}")
        return None
    if response.status_code != 200:
        st.error(f"Erreur {response.status_code} : {response.text}")
        return None
    return response.json()


def post_draft_action(draft_id: str, action: str, payload: dict | None = None) -> None:
    try:
        response = requests.post(
            f"{API_URL}/drafts/{draft_id}/{action}",
            json=payload,
            headers=headers(),
            timeout=90,
        )
    except requests.RequestException as exc:
        st.error(f"API inaccessible : {exc}")
        return
    if response.status_code != 200:
        st.error(f"Erreur {response.status_code} : {response.text}")
        return
    data = response.json()
    st.success(f"Statut du brouillon : {data.get('workflow_status') or data.get('status')}")
    st.session_state["draft"] = data


def show_draft(draft: dict) -> None:
    st.subheader("Brouillon de signalement")
    st.write(f"Annonce : `{draft['listing_id']}`")
    st.write(f"Statut : `{draft['status']}` — version {draft['version']}")
    st.write(f"Motif : {draft['reason']}")
    st.write("Description exacte :")
    st.write(draft["description"])
    st.caption(f"Empreinte du contenu : `{draft['content_hash']}`")
    if draft.get("report_id"):
        st.write(f"Signalement créé : `{draft['report_id']}`")
        return
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Approuver ce contenu exact", type="primary"):
            post_draft_action(draft["draft_id"], "approve")
    with col2:
        if st.button("Refuser"):
            post_draft_action(draft["draft_id"], "reject")
    with st.expander("Modifier (nouvelle approbation requise)"):
        reason = st.text_input("Motif", value=draft["reason"])
        description = st.text_area("Description", value=draft["description"], height=220)
        if st.button("Enregistrer la modification"):
            post_draft_action(
                draft["draft_id"],
                "edit",
                {"reason": reason, "description": description},
            )


question = st.text_area(
    "Votre question",
    height=100,
    placeholder="Le vendeur veut un acompte avant de me montrer la voiture, est-ce normal ?",
)
listing_id = st.text_input("Identifiant annonce MCP (optionnel)", placeholder="listing_001")
seller_id = st.text_input("Identifiant vendeur MCP (optionnel)", placeholder="seller_001")

if st.button("Poser la question", type="primary"):
    if not question.strip():
        st.warning("Saisissez une question.")
    elif not api_key:
        st.error("Clé de démonstration absente du .env.")
    else:
        with st.spinner("Recherche, outils MCP et vérification des sources…"):
            try:
                response = requests.post(
                    f"{API_URL}/ask",
                    json={
                        "question": question,
                        "listing_id": listing_id or None,
                        "seller_id": seller_id or None,
                    },
                    headers=headers(),
                    timeout=90,
                )
            except requests.RequestException as exc:
                st.error(f"API inaccessible : {exc}")
            else:
                if response.status_code != 200:
                    st.error(f"Erreur {response.status_code} : {response.text}")
                else:
                    data = response.json()
                    st.session_state["answer"] = data
                    st.session_state["draft"] = load_draft(data["draft_id"]) if data.get("draft_id") else None

if st.session_state.get("answer"):
    show_answer(st.session_state["answer"])
if st.session_state.get("draft"):
    show_draft(st.session_state["draft"])
