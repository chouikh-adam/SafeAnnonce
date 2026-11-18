"""Client Streamlit minimal pour la V1 (texte uniquement)."""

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

st.set_page_config(page_title="SafeAnnonce V1", page_icon="🛡", layout="centered")
st.title("SafeAnnonce — V1 textuelle")
st.caption("Assistant documentaire : signaux de risque uniquement, jamais de verdict sur une personne.")

question = st.text_area("Votre question", height=100, placeholder="Le vendeur veut un acompte avant de me montrer la voiture, est-ce normal ?")
role_choice = st.radio("Clé de démonstration", ["user", "moderator"], horizontal=True)

if st.button("Poser la question", type="primary"):
    if not question.strip():
        st.warning("Saisissez une question.")
    elif not KEYS[role_choice]:
        st.error("Clé de démonstration absente du .env.")
    else:
        with st.spinner("Recherche et vérification des sources…"):
            try:
                response = requests.post(
                    f"{API_URL}/ask",
                    json={"question": question},
                    headers={"X-API-Key": KEYS[role_choice]},
                    timeout=90,
                )
            except requests.RequestException as exc:
                st.error(f"API inaccessible : {exc}")
            else:
                if response.status_code != 200:
                    st.error(f"Erreur {response.status_code} : {response.text}")
                else:
                    data = response.json()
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
                            st.markdown(
                                f"- `{citation['document_id']}` — page {citation['page']} — {citation['excerpt']}"
                            )
                    if data.get("uncertainties"):
                        st.subheader("Limites")
                        for item in data["uncertainties"]:
                            st.markdown(f"- {item}")
