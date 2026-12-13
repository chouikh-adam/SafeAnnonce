"""Client Streamlit : assistant documentaire, multimodal et validation humaine."""

from __future__ import annotations

import html
import os
import uuid
from pathlib import Path
from typing import Any

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_URL = (os.getenv("API_URL") or "http://127.0.0.1:8000").rstrip("/")
IMAGE_DIR = Path(os.getenv("IMAGE_DIR", "./data/images")).expanduser()
if not IMAGE_DIR.is_absolute():
    IMAGE_DIR = (Path.cwd() / IMAGE_DIR).resolve()
UPLOAD_DIR = IMAGE_DIR / "uploads"

KEYS = {
    "user": os.getenv("API_KEY_USER", ""),
    "moderator": os.getenv("API_KEY_MODERATOR", ""),
}

CATEGORIES = [
    "Toutes",
    "voitures d'occasion",
    "téléphones / électronique",
    "location immobilière",
]
PLACEHOLDERS = {
    "Toutes": "Ex. Le vendeur exige un acompte avant la visite, est-ce normal ?",
    "voitures d'occasion": "Ex. Le vendeur exige un acompte avant la visite, est-ce normal ?",
    "téléphones / électronique": "Ex. Le vendeur propose un téléphone très bas prix et refuse la rencontre.",
    "location immobilière": "Ex. Le propriétaire demande un virement avant la visite du logement.",
}
STATUS_LABELS = {
    "answered": "Réponse sourcée",
    "needs_clarification": "Précision nécessaire",
    "abstained": "Abstention",
    "report_proposed": "Brouillon proposé",
    "report_created": "Signalement créé",
    "report_rejected": "Brouillon refusé",
}
DRAFT_STATUSES = {
    "proposed": "report_proposed",
    "created": "report_created",
    "rejected": "report_rejected",
}
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGES = 4
MAX_IMAGE_BYTES = 5 * 1024 * 1024
ASK_TIMEOUT = 180
DRAFT_TIMEOUT = 120

CUSTOM_CSS = """
<style>
  .block-container { padding-top: 1.2rem; padding-bottom: 7rem; max-width: 1080px; }
  .sa-hero {
    padding: 1.35rem 1.45rem; border-radius: 1.1rem;
    background: linear-gradient(135deg, rgba(15,118,110,.13), rgba(15,118,110,.03));
    border: 1px solid rgba(15,118,110,.18); margin-bottom: .9rem;
  }
  .sa-kicker {
    font-size: .72rem; font-weight: 700; letter-spacing: .14em;
    color: var(--primary-color, #0f766e); text-transform: uppercase; margin-bottom: .25rem;
  }
  .sa-hero h1 { font-size: clamp(1.9rem, 4vw, 2.8rem); margin: 0; line-height: 1.05; }
  .sa-hero p { margin: .5rem 0 0; opacity: .82; max-width: 72ch; }
  .sa-banner {
    padding: .72rem .9rem; border-radius: .7rem;
    background: rgba(180,83,9,.10); border-left: 4px solid #b45309;
    font-size: .9rem; margin-bottom: 1.1rem;
  }
  .sa-badge {
    display: inline-block; padding: .12rem .52rem; border-radius: 999px;
    background: rgba(15,118,110,.13); color: var(--primary-color, #0f766e);
    font-size: .76rem; font-weight: 700; letter-spacing: .02em; text-transform: uppercase;
  }
  .sa-small { font-size: .82rem; opacity: .75; }
  @media (max-width: 700px) {
    .block-container { padding-left: .8rem; padding-right: .8rem; }
    .sa-hero { padding: 1rem; }
    .sa-hero h1 { font-size: 1.9rem; }
  }
</style>
"""

st.set_page_config(
    page_title="SafeAnnonce — assistant documentaire",
    page_icon=":material/security:",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
st.markdown(
    """
    <div class="sa-hero">
      <div class="sa-kicker">Aide documentaire</div>
      <h1>SafeAnnonce</h1>
      <p>Repérez les signaux de risque dans une annonce ou une conversation,
      avec des sources vérifiables et sans verdict sur une personne.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="sa-banner">Aide documentaire : aucun verdict sur une personne. '
    "Aucun signalement réel n'est envoyé.</div>",
    unsafe_allow_html=True,
)

if "messages" not in st.session_state:
    st.session_state.messages = []


def headers(api_key: str) -> dict[str, str]:
    return {"X-API-Key": api_key}


def response_detail(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return response.text.strip()[:600]
    detail = payload.get("detail", payload) if isinstance(payload, dict) else payload
    if isinstance(detail, dict):
        detail = detail.get("message") or detail.get("code") or str(detail)
    return str(detail).strip()[:600]


def friendly_http_error(response: requests.Response) -> str:
    detail = response_detail(response)
    lowered = detail.lower()
    if response.status_code == 401:
        return "Clé API refusée. Vérifiez API_KEY_USER ou API_KEY_MODERATOR dans le .env."
    if response.status_code == 403:
        return "Accès refusé : ce brouillon n'appartient pas à ce rôle."
    if response.status_code == 404:
        return "Brouillon introuvable ou supprimé."
    if response.status_code == 409:
        return "Ce brouillon a déjà été traité ou ne peut plus être modifié."
    if response.status_code == 503:
        return "Service MCP indisponible ou configuration incomplète."
    if response.status_code == 504 or "budget" in lowered:
        return "Budget de traitement dépassé (3 appels MCP / 6 appels modèle / 60 s)."
    if "expir" in lowered or "approval" in lowered:
        return "Approbation expirée ou invalide (identité MCP valable 300 s). Relancez la proposition."
    if response.status_code == 400 and "image" in lowered:
        return f"Image refusée : {detail}"
    if response.status_code == 422:
        return "Demande invalide : vérifiez la question et le contenu du brouillon."
    return f"Erreur {response.status_code} : {detail or 'réponse inconnue'}"


def api_call(
    method: str,
    path: str,
    api_key: str,
    payload: dict[str, Any] | None = None,
    timeout: int = DRAFT_TIMEOUT,
) -> tuple[dict[str, Any] | None, str | None]:
    try:
        response = requests.request(
            method,
            f"{API_URL}{path}",
            json=payload,
            headers=headers(api_key),
            timeout=timeout,
        )
    except requests.Timeout:
        return None, "Délai dépassé : l'analyse peut prendre environ 2 minutes avec une image."
    except requests.ConnectionError:
        return None, "API arrêtée ou inaccessible. Lancez scripts/run_phase4_local.ps1."
    except requests.RequestException as exc:
        return None, f"Erreur réseau : {type(exc).__name__}."
    if response.status_code != 200:
        return None, friendly_http_error(response)
    try:
        return response.json(), None
    except ValueError:
        return None, "Réponse API illisible."


def save_uploads(files: list[Any]) -> tuple[list[str], str | None]:
    if not files:
        return [], None
    if len(files) > MAX_IMAGES:
        return [], f"Au plus {MAX_IMAGES} images par message."
    validated: list[tuple[str, bytes]] = []
    for file in files:
        name = getattr(file, "name", "image")
        suffix = Path(name).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            return [], "Formats acceptés : png, jpg, jpeg, webp."
        data = file.getvalue()
        if len(data) > MAX_IMAGE_BYTES:
            return [], "Chaque image doit faire 5 Mo maximum."
        validated.append((suffix, data))
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    for suffix, data in validated:
        target = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
        target.write_bytes(data)
        paths.append(str(target.resolve()))
    return paths, None


def draft_status(draft: dict[str, Any]) -> str:
    return draft.get("workflow_status") or DRAFT_STATUSES.get(
        str(draft.get("status", "")), "report_proposed"
    )


def update_message_from_draft(message: dict[str, Any], draft: dict[str, Any]) -> None:
    message["draft"] = draft
    message.pop("draft_error", None)
    result = message.setdefault("result", {})
    result["status"] = draft_status(draft)
    trace = result.setdefault("trace", {})
    trace["report_id"] = draft.get("report_id")


def run_draft_action(
    message: dict[str, Any],
    action: str,
    payload: dict[str, Any] | None = None,
) -> None:
    draft = message.get("draft") or {}
    draft_id = draft.get("draft_id")
    if not draft_id:
        st.error("Brouillon introuvable dans cette conversation.")
        return
    api_key = KEYS[role_choice]
    if not api_key:
        st.error("Clé de démonstration absente du .env.")
        return
    label = {
        "approve": "Création du signalement de démonstration…",
        "reject": "Refus du brouillon…",
        "edit": "Enregistrement de la modification…",
    }.get(action, "Mise à jour du brouillon…")
    with st.spinner(label):
        data, error = api_call(
            "POST",
            f"/drafts/{draft_id}/{action}",
            api_key,
            payload,
            timeout=DRAFT_TIMEOUT,
        )
    if error:
        message["draft_error"] = error
        st.error(error)
        return
    update_message_from_draft(message, data or {})
    st.rerun()


def render_user_message(message: dict[str, Any]) -> None:
    st.markdown(message.get("content", ""))
    category = message.get("category")
    if category:
        st.caption(f"Catégorie : {category}")
    paths = message.get("image_paths") or []
    if paths:
        columns = st.columns(min(2, len(paths)))
        for index, path in enumerate(paths):
            with columns[index % len(columns)]:
                st.image(path, width="stretch")


def render_signals(signals: list[dict[str, Any]]) -> None:
    if not signals:
        return
    st.markdown("#### Signaux de risque")
    for signal in signals:
        with st.container(border=True):
            label = html.escape(str(signal.get("type", "signal")).replace("_", " "))
            st.markdown(f'<span class="sa-badge">{label}</span>', unsafe_allow_html=True)
            st.write(signal.get("description", ""))
            citation_ids = signal.get("citation_ids") or []
            if citation_ids:
                st.caption("Sources : " + ", ".join(str(item) for item in citation_ids))


def render_citations(citations: list[dict[str, Any]]) -> None:
    if not citations:
        return
    st.markdown("#### Citations")
    for citation in citations:
        with st.container(border=True):
            st.caption(
                f"{citation.get('document_id', 'document')} · page {citation.get('page', '?')} "
                f"· {citation.get('element_id', '')}"
            )
            excerpt = str(citation.get("excerpt") or "").strip()
            if excerpt:
                st.write(excerpt)


def render_image_analysis(result: dict[str, Any]) -> None:
    extractions = result.get("image_extractions") or []
    duplicates = result.get("duplicate_candidates") or []
    if not extractions and not duplicates:
        return
    with st.expander("Analyse des images", expanded=False):
        for extraction in extractions:
            st.caption(
                f"{extraction.get('image_id', 'image')} · "
                f"{extraction.get('source', 'source')} · "
                f"{extraction.get('quality', 'quality')}"
            )
            text = str(extraction.get("text") or "").strip()
            st.write(text or "Aucun texte exploitable détecté.")
        if duplicates:
            st.caption("Similarités visuelles détectées")
            for item in duplicates:
                st.write(
                    f"Image {item.get('image_id', '?')} proche de "
                    f"{item.get('matched_image_id', '?')} "
                    f"(distance {item.get('distance', '?')})."
                )


def render_draft(message: dict[str, Any]) -> None:
    draft = message.get("draft")
    if not draft:
        return
    with st.container(border=True):
        st.markdown("#### Brouillon de signalement")
        st.caption(
            f"Annonce {draft.get('listing_id', '?')} · version {draft.get('version', '?')} "
            f"· statut {draft.get('status', '?')}"
        )
        st.markdown(f"**Motif :** {draft.get('reason', '')}")
        st.markdown("**Description :**")
        st.write(draft.get("description", ""))
        st.caption(f"Empreinte du contenu : {draft.get('content_hash', '')}")

        if draft.get("report_id"):
            st.success(f"Signalement de démonstration créé : {draft['report_id']}")
        if draft.get("status") == "rejected":
            st.warning("Brouillon refusé. Aucun signalement réel n'a été envoyé.")
            return
        if draft.get("status") != "proposed":
            return

        st.caption(
            "L'approbation porte sur le contenu exact ci-dessus. "
            "Toute modification exige une nouvelle approbation."
        )
        draft_id = str(draft.get("draft_id", ""))
        version = str(draft.get("version", ""))
        approve_col, reject_col = st.columns(2)
        if approve_col.button(
            "Approuver ce contenu exact",
            type="primary",
            key=f"approve_{draft_id}_{version}",
            width="stretch",
        ):
            run_draft_action(message, "approve")
        if reject_col.button(
            "Refuser",
            key=f"reject_{draft_id}_{version}",
            width="stretch",
        ):
            run_draft_action(message, "reject")

        with st.expander("Modifier le brouillon"):
            with st.form(key=f"edit_{draft_id}_{version}"):
                reason = st.text_input(
                    "Motif",
                    value=str(draft.get("reason", "")),
                    max_chars=200,
                    key=f"reason_{draft_id}_{version}",
                )
                description = st.text_area(
                    "Description",
                    value=str(draft.get("description", "")),
                    height=180,
                    max_chars=2000,
                    key=f"description_{draft_id}_{version}",
                )
                submitted = st.form_submit_button("Enregistrer la modification")
                if submitted:
                    if len(reason.strip()) < 5 or len(description.strip()) < 10:
                        st.warning("Le motif et la description sont trop courts.")
                    else:
                        run_draft_action(
                            message,
                            "edit",
                            {"reason": reason.strip(), "description": description.strip()},
                        )


def _technical_value(value: Any) -> str:
    return "non disponible" if value is None else str(value)


def render_technical_details(message: dict[str, Any]) -> None:
    result = message.get("result") or {}
    trace = result.get("trace")
    if not isinstance(trace, dict):
        trace = {}
    status = result.get("status")
    auto_ms = trace.get("auto_ms")
    waiting_ms = trace.get("waiting_ms")
    duration = f"{auto_ms} ms" if auto_ms is not None else "non disponible"
    waiting = f"{waiting_ms} ms" if waiting_ms is not None else "non disponible"
    with st.expander("Détails techniques", expanded=True):
        st.write(f"**Statut** : {_technical_value(status)}")
        st.write(f"**Durée automatique** : {duration}")
        st.write(f"**Attente humaine** : {waiting}")
        st.write(f"**Appels MCP** : {_technical_value(trace.get('mcp_calls'))}")
        st.write(f"**Appels modèle** : {_technical_value(trace.get('model_calls'))}")


def render_assistant_message(message: dict[str, Any]) -> None:
    error = message.get("error")
    if error:
        st.error(error)
        render_technical_details(message)
        return
    result = message.get("result") or {}
    status = str(result.get("status", "answered"))
    label = STATUS_LABELS.get(status, status)
    st.caption(f"Statut : {label}")

    agent_error = result.get("error")
    if agent_error:
        st.error(agent_error.get("message") or "Erreur de traitement.")

    answer = str(result.get("answer") or "").strip()
    if answer:
        st.markdown(answer)

    if status == "needs_clarification":
        question = result.get("clarification_question") or "Pouvez-vous préciser votre situation ?"
        st.info(question)
    elif status == "abstained" and "aucune source pertinente" not in answer.lower():
        st.warning("Aucune source pertinente n'a été trouvée pour répondre sans inventer.")
    elif status == "report_proposed":
        st.info("Un brouillon de signalement est proposé. Vérifiez-le avant toute approbation.")
    elif status == "report_created":
        st.success("Signalement de démonstration créé après approbation humaine.")
    elif status == "report_rejected":
        st.warning("Brouillon refusé. Aucun signalement réel n'a été envoyé.")

    render_signals(result.get("signals") or [])
    render_citations(result.get("citations") or [])
    render_image_analysis(result)

    uncertainties = result.get("uncertainties") or []
    if uncertainties:
        with st.expander("Limites et incertitudes"):
            for item in uncertainties:
                st.markdown(f"- {item}")

    draft_error = message.get("draft_error")
    if draft_error:
        st.warning(draft_error)
    render_draft(message)

    render_technical_details(message)


with st.sidebar:
    st.header("Paramètres")
    role_choice = st.radio(
        "Clé de démonstration",
        ["user", "moderator"],
        horizontal=True,
    )
    api_key = KEYS[role_choice]
    if api_key:
        st.caption("Clé locale chargée pour ce rôle.")
    else:
        st.warning("Clé absente pour ce rôle dans le .env.")

    st.divider()
    category = st.selectbox("Catégorie d'annonce", CATEGORIES)
    listing_id = st.text_input(
        "Identifiant annonce MCP (optionnel)",
        placeholder="listing_001",
    )
    seller_id = st.text_input(
        "Identifiant vendeur MCP (optionnel)",
        placeholder="seller_001",
    )

    st.divider()
    if st.button("Nouvelle conversation", width="stretch"):
        st.session_state.messages = []
        st.rerun()
    st.caption("4 images maximum par message, 5 Mo par image, formats png/jpg/webp.")
    st.caption("Budget : 3 appels MCP et 6 appels modèle par demande.")

if not st.session_state.messages:
    st.info(
        "Posez une question ou joignez une capture d'écran. "
        "L'assistant cite les documents utilisés et demande une approbation avant tout signalement."
    )
    st.caption(
        "Exemples : acompte avant visite, prix anormalement bas, faux lien de paiement, "
        "fausse preuve de virement, annonce copiée."
    )

for message in st.session_state.messages:
    role = message.get("role", "assistant")
    with st.chat_message(role):
        if role == "user":
            render_user_message(message)
        else:
            render_assistant_message(message)

category_prefix = "" if category == "Toutes" else f"Catégorie d'annonce : {category}.\n"
prompt = st.chat_input(
    PLACEHOLDERS[category],
    accept_file="multiple",
    file_type=["png", "jpg", "jpeg", "webp"],
    max_upload_size=5,
    max_chars=max(100, 600 - len(category_prefix)),
)
if prompt:
    text = str(prompt.text or "").strip()
    files = list(prompt.files or [])
    if not text and not files:
        st.warning("Saisissez une question ou joignez une image.")
    elif not api_key:
        st.error("Clé de démonstration absente du .env.")
    else:
        paths, file_error = save_uploads(files)
        if file_error:
            st.error(file_error)
        else:
            question = text or "Analyse cette capture d'écran."
            user_message = {
                "role": "user",
                "content": question,
                "category": category,
                "image_paths": paths,
            }
            st.session_state.messages.append(user_message)
            with st.chat_message("user"):
                render_user_message(user_message)

            api_question = f"{category_prefix}{question}"[:600]
            spinner_text = (
                "analyse de l'image en cours, cela peut prendre environ 2 minutes"
                if paths
                else "Recherche documentaire, contrôle des sources et appels MCP…"
            )
            with st.chat_message("assistant"):
                with st.spinner(spinner_text):
                    data, error = api_call(
                        "POST",
                        "/ask",
                        api_key,
                        {
                            "question": api_question,
                            "listing_id": listing_id or None,
                            "seller_id": seller_id or None,
                            "images": paths,
                        },
                        timeout=ASK_TIMEOUT,
                    )
                    draft = None
                    draft_error = None
                    if data and data.get("draft_id"):
                        draft, draft_error = api_call(
                            "GET",
                            f"/drafts/{data['draft_id']}",
                            api_key,
                            timeout=30,
                        )
                assistant_message: dict[str, Any]
                if error:
                    assistant_message = {"role": "assistant", "error": error}
                else:
                    assistant_message = {
                        "role": "assistant",
                        "result": data or {},
                        "draft": draft,
                        "draft_error": draft_error,
                    }
                render_assistant_message(assistant_message)
            st.session_state.messages.append(assistant_message)
            st.rerun()
