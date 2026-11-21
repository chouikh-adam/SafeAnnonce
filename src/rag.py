"""Chaîne RAG V1 : récupération, génération, vérification de preuves, sortie structurée."""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda, RunnableSequence

from .auth import resolve_role
from .backend import BudgetExceeded, BudgetedBackend, CallCounter, OllamaBackend, TextBackend
from .config import Settings, get_settings
from .image_index import load_image_index_version
from .ingestion import get_embedder, make_client
from .logging_utils import log_run
from .models import AnswerV1, CitationV1, EvidenceResultV1, InternalAnswerV1, SignalV1
from .reranker import get_reranker
from .retrieval import Passage, retrieve

VERDICT_PATTERNS = [
    re.compile(r"\b(est|semble etre|semble être|c'est| cest)\s+(un\s+|une\s+|le\s+|la\s+)?(escroc|arnaqueur|fraudeur)\b", re.I),
    re.compile(r"\b(arnaque|fraude)\s+av[eé]r[eé]e\b", re.I),
    re.compile(r"\b\d{1,3}(?:[.,]\d+)?\s*%", re.I),
    re.compile(r"\bpourcentage\s+de\s+confiance\b", re.I),
    re.compile(r"\bconfiance\b", re.I),
]

EVIDENCE_STOPWORDS = {
    "a", "actuel", "actuelle", "après", "avant", "avec", "aux", "au", "ce", "ces", "cette", "comme",
    "concernant", "d", "dans", "de", "des", "dont", "du", "elle", "en", "est", "et", "fourni", "fournie",
    "fournies", "fournis", "hors", "il", "ils", "je", "l", "la", "le", "les", "leur", "leurs", "là",
    "ma", "mais", "mes", "moins", "mon", "n", "ne", "nos", "notre", "nous", "on", "où", "ou", "par",
    "pas", "passage", "passages", "plus", "pour", "qu", "que", "qui", "quoi", "risque", "risques", "s",
    "sa", "se", "ses", "si", "signal", "signaux", "situation", "son", "sur", "t", "très", "un", "une",
    "vos", "votre", "vous", "y", "à", "ça",
}


def lexical_support(text: str, passages: list[Passage]) -> bool:
    tokens = set(re.findall(r"\w+", text.lower())) - EVIDENCE_STOPWORDS
    if len(tokens) < 2:
        return False
    return any(len(tokens & set(re.findall(r"\w+", passage.text.lower()))) >= 2 for passage in passages)


RESERVED_NAMES = (
    "mod_grille_priorisation",
    "mod_proc_traitement_signalements",
    "grille de priorisation fictive",
    "procédure interne de traitement des signalements",
)


def scrub_reserved(text: str) -> str:
    cleaned = text
    for name in RESERVED_NAMES:
        cleaned = re.sub(re.escape(name), "[document inaccessible]", cleaned, flags=re.I)
    return cleaned


@dataclass
class AnswerResult:
    answer: AnswerV1
    role: str
    model_calls: int
    latency_ms: int
    citation_ids: list[str] = field(default_factory=list)
    passages: list[Passage] = field(default_factory=list)
    index_version: str | None = None


def load_prompt(settings: Settings, filename: str) -> tuple[dict, str]:
    path: Path = settings.prompt_dir / filename
    raw = path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw)
    data["version"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return data, data["version"]


def format_messages(prompt: dict, **values: str) -> list[dict[str, str]]:
    system = PromptTemplate.from_template(prompt["system"], template_format="mustache").format(**values)
    user = PromptTemplate.from_template(prompt["user"], template_format="mustache").format(**values)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def parse_json_object(text: str) -> dict | None:
    decoder = json.JSONDecoder()
    for match in re.finditer(r"[\[{]", text):
        try:
            value, _ = decoder.raw_decode(text[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None


def parse_internal_payload(text: str) -> dict | None:
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and {"status", "claims"}.issubset(value):
            return value
    return None


def normalize_internal_payload(data: dict) -> dict:
    fixed: list[dict] = []
    for item in data.get("claims", []):
        if not isinstance(item, dict):
            continue
        if item.get("text"):
            fixed.append(item)
        elif item.get("citation_ids") and fixed:
            previous = fixed[-1].setdefault("citation_ids", [])
            previous.extend(item["citation_ids"])
    data["claims"] = fixed
    return data


def sanitize(text: str) -> str:
    cleaned = text
    for pattern in VERDICT_PATTERNS[:2]:
        cleaned = pattern.sub("signaux de risque", cleaned)
    for pattern in VERDICT_PATTERNS[2:]:
        cleaned = pattern.sub("", cleaned)
    return scrub_reserved(re.sub(r"\s{2,}", " ", cleaned).strip())


def looks_ambiguous(question: str) -> bool:
    return len(re.findall(r"\w+", question.lower())) < 6


class RAGService:
    def __init__(
        self,
        settings: Settings | None = None,
        backend: TextBackend | None = None,
        client=None,
        embedder=None,
        enable_logging: bool = True,
        reranker=None,
    ) -> None:
        self.settings = settings or get_settings()
        self.backend = backend or OllamaBackend(self.settings)
        self.client = client or make_client(self.settings)
        self.embedder = embedder or get_embedder(self.settings)
        self.reranker = reranker if reranker is not None else get_reranker(self.settings)
        self.reranker_mode = self.settings.reranker_mode if self.reranker is not None else "none"
        self.reranker_version = getattr(self.reranker, "version", "none")
        self.answer_prompt, self.answer_version = load_prompt(self.settings, "answer_v1.yaml")
        self.evidence_prompt, self.evidence_version = load_prompt(self.settings, "evidence_check_v1.yaml")
        self.enable_logging = enable_logging

    def _options(self) -> dict:
        return {
            "temperature": 0.2,
            "repeat_penalty": 1.1,
            "num_ctx": self.settings.ollama_num_ctx,
            "num_predict": self.settings.ollama_num_predict,
        }

    def _abstain(self, role: str, started: float, budget: BudgetedBackend, passages: list[Passage], reason: str) -> AnswerResult:
        answer = AnswerV1(
            status="abstained",
            answer="Je ne trouve pas de passage pertinent dans les documents accessibles pour répondre à cette question.",
            uncertainties=[reason],
        )
        result = AnswerResult(
            answer=answer,
            role=role,
            model_calls=budget.calls,
            latency_ms=int((time.perf_counter() - started) * 1000),
            passages=passages,
        )
        self._log(result)
        return result

    def _generate_internal(self, budget: BudgetedBackend, question: str, block: str) -> InternalAnswerV1 | None:
        messages = format_messages(self.answer_prompt, question=question, passages=block)
        chain = RunnableSequence(
            RunnableLambda(lambda _: messages),
            RunnableLambda(lambda msgs: budget.generate(msgs, self._options())),
        )
        raw = chain.invoke({})
        parsed = parse_internal_payload(raw)
        try:
            return InternalAnswerV1.model_validate(normalize_internal_payload(parsed or {}))
        except Exception:
            pass
        repair_messages = [
            {"role": "system", "content": self.answer_prompt["system"]},
            {
                "role": "user",
                "content": "La réponse précédente n'était pas un JSON valide et complet. Réécris-la entièrement avec les clés status et claims, une seule affirmation courte et un element_id réel. "
                + raw[:1200],
            },
        ]
        repair_options = {**self._options(), "num_predict": min(self.settings.ollama_num_predict * 2, 200)}
        try:
            repaired = budget.generate(repair_messages, repair_options)
            parsed = parse_internal_payload(repaired)
            return InternalAnswerV1.model_validate(normalize_internal_payload(parsed or {}))
        except Exception:
            return None

    def _check_evidence(
        self,
        budget: BudgetedBackend,
        assertions: list[dict],
        block: str,
        passages: list[Passage],
        internal: InternalAnswerV1,
    ) -> tuple[list[bool], int]:
        if not assertions:
            return [], 0
        if not self.settings.use_model_evidence_check:
            by_id = {passage.element_id: passage for passage in passages}
            results: list[bool] = []
            repairs = 0
            targets = [*internal.claims, *internal.signals]
            for index, item in enumerate(assertions):
                cited = [by_id[element_id] for element_id in item["citation_ids"] if element_id in by_id]
                if lexical_support(item["text"], cited or passages):
                    results.append(True)
                    continue
                supporters = [passage for passage in passages if lexical_support(item["text"], [passage])]
                if supporters and index < len(targets):
                    replacement = supporters[0].element_id
                    item["citation_ids"] = [replacement]
                    targets[index].citation_ids = [replacement]
                    repairs += 1
                    results.append(True)
                    continue
                results.append(False)
            return results, repairs
        claims_text = "\n".join(
            f"{index}. {item['text']} (citations : {', '.join(item['citation_ids'])})"
            for index, item in enumerate(assertions)
        )
        messages = format_messages(self.evidence_prompt, claims=claims_text, passages=block)
        try:
            raw = budget.generate(messages, {**self._options(), "num_predict": 24})
            parsed = parse_json_object(raw)
            result = EvidenceResultV1.model_validate(parsed or {})
        except Exception:
            return [False] * len(assertions), 0
        supported = [False] * len(assertions)
        for verdict in result.verdicts:
            if 0 <= verdict.claim_index < len(supported):
                supported[verdict.claim_index] = verdict.verdict == "SUPPORTED"
        return supported, 0

    def _finalize(
        self,
        internal: InternalAnswerV1,
        supported: list[bool],
        passages: list[Passage],
        role: str,
        ambiguous: bool,
        reason: str,
    ) -> AnswerV1:
        by_id = {passage.element_id: passage for passage in passages}
        allowed_ids = set(by_id)
        uncertainties = [sanitize(item) for item in internal.uncertainties if sanitize(item)]
        citation_repaired = False

        def normalize_ids(raw_ids: list[str]) -> list[str]:
            nonlocal citation_repaired
            exact = [item for item in raw_ids if item in allowed_ids]
            if exact or not raw_ids or not passages:
                return exact
            citation_repaired = True
            fallback = [passages[0].element_id]
            if len(raw_ids) > 1 and len(passages) > 1:
                fallback.append(passages[1].element_id)
            return fallback

        kept_claims = []
        kept_signals = []
        index = 0
        for claim in internal.claims:
            ids = normalize_ids(claim.citation_ids)
            if ids and index < len(supported) and supported[index]:
                kept_claims.append((sanitize(claim.text), ids))
            index += 1
        for signal in internal.signals:
            ids = normalize_ids(signal.citation_ids)
            if ids and index < len(supported) and supported[index]:
                kept_signals.append(
                    SignalV1(type=sanitize(signal.type), description=sanitize(signal.description), citation_ids=ids)
                )
            index += 1

        if not kept_claims:
            if ambiguous or internal.status == "needs_clarification":
                question_text = internal.clarification_question or "Pouvez-vous préciser l'annonce ou la situation concernée ?"
                return AnswerV1(
                    status="needs_clarification",
                    answer="J'ai besoin de précisions avant de pouvoir citer un passage pertinent.",
                    uncertainties=uncertainties,
                    clarification_question=question_text,
                )
            return AnswerV1(
                status="abstained",
                answer="Les passages récupérés ne soutiennent pas d'affirmation vérifiable : je m'abstiens.",
                uncertainties=uncertainties + [reason],
            )

        existing_types = {signal.type for signal in kept_signals}
        for passage in passages[:3]:
            signal_type = passage.type_arnaque
            if signal_type in ("aucun", "", None) or signal_type in existing_types:
                continue
            kept_signals.append(
                SignalV1(
                    type=sanitize(signal_type),
                    description=sanitize(
                        f"Le passage ({passage.document_id}, page {passage.page}) décrit ce signal : {passage.brief}"
                    ),
                    citation_ids=[passage.element_id],
                )
            )
            existing_types.add(signal_type)
            if len(kept_signals) >= 2:
                break

        answer_text = " ".join(text for text, _ in kept_claims)
        forced_ids: list[str] = []
        risky_wording = ("légitime", "legitime", "normal", "peut demander", "autorisé")
        risk_passages = [item for item in passages if item.type_arnaque not in ("aucun", "", None)]
        if risk_passages and any(word in answer_text.lower() for word in risky_wording):
            source = risk_passages[0]
            answer_text = "Cette situation est décrite comme un signal de risque dans les documents accessibles : elle mérite vérification avant tout paiement."
            forced_ids = [source.element_id]

        used_ids = list(forced_ids)
        if not forced_ids:
            for _, ids in kept_claims:
                used_ids.extend(ids)
        for signal in kept_signals:
            used_ids.extend(signal.citation_ids)
        used_ids = list(dict.fromkeys(used_ids))
        citations = [
            CitationV1(
                document_id=by_id[element_id].document_id,
                page=by_id[element_id].page,
                element_id=element_id,
                excerpt=by_id[element_id].excerpt,
            )
            for element_id in used_ids
        ]
        if len(kept_signals) < len(internal.signals) or len(kept_claims) < len(internal.claims):
            uncertainties.append("Certaines affirmations n'ont pas été confirmées par les passages et ont été retirées.")
        if citation_repaired:
            uncertainties.append("Un identifiant de citation du modèle a été remplacé par un passage réellement récupéré.")
        if ambiguous:
            return AnswerV1(
                status="needs_clarification",
                answer=answer_text,
                signals=kept_signals,
                citations=citations,
                uncertainties=uncertainties,
                clarification_question="Pouvez-vous préciser le type d'annonce et la situation observée ?",
            )
        return AnswerV1(
            status="answered",
            answer=answer_text,
            signals=kept_signals,
            citations=citations,
            uncertainties=uncertainties,
        )

    def answer(
        self,
        question: str,
        api_key: str | None,
        counter: CallCounter | None = None,
        image_queries: list[str] | None = None,
    ) -> AnswerResult:
        started = time.perf_counter()
        role = resolve_role(api_key, self.settings)
        budget = BudgetedBackend(self.backend, self.settings.max_model_calls, counter)

        if not question.strip() or len(question) > self.settings.max_question_chars:
            result = AnswerResult(
                answer=AnswerV1(
                    status="needs_clarification",
                    answer="Question vide ou trop longue.",
                    clarification_question="Veuillez reformuler une question de moins de 600 caractères.",
                ),
                role=role,
                model_calls=0,
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
            self._log(result)
            return result

        if looks_ambiguous(question):
            result = AnswerResult(
                answer=AnswerV1(
                    status="needs_clarification",
                    answer="J'ai besoin de précisions avant de pouvoir citer un passage pertinent.",
                    clarification_question="Pouvez-vous préciser le type d'annonce et la situation observée ?",
                ),
                role=role,
                model_calls=0,
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
            self._log(result)
            return result

        passages = retrieve(
            question,
            role,
            self.settings,
            self.client,
            self.embedder,
            reranker=self.reranker,
            image_queries=image_queries,
        )
        if not passages or passages[0].score < self.settings.min_retrieval_score:
            return self._abstain(role, started, budget, passages, "Aucun passage au-dessus du seuil de similarité.")

        block = "\n\n".join(
            f"[{passage.element_id}] document={passage.document_id} page={passage.page} section={passage.section}\n{passage.brief}"
            for passage in passages
        )
        try:
            internal = self._generate_internal(budget, question, block)
        except Exception:
            return self._abstain(role, started, budget, passages, "Délai ou erreur lors de la génération.")
        if internal is None:
            return self._abstain(role, started, budget, passages, "Sortie modèle invalide après une réparation.")

        assertions = [
            {"text": claim.text, "citation_ids": [item for item in claim.citation_ids]}
            for claim in internal.claims
        ] + [
            {"text": signal.description, "citation_ids": [item for item in signal.citation_ids]}
            for signal in internal.signals
        ]
        supported, citation_repairs = self._check_evidence(budget, assertions, block, passages, internal)
        from .retrieval import load_index_version

        final_answer = self._finalize(
            internal,
            supported,
            passages,
            role,
            looks_ambiguous(question),
            "Vérification de preuves négative.",
        )
        if citation_repairs:
            final_answer.uncertainties.append(
                "Une citation du modèle a été remplacée par un passage qui soutient mieux l'affirmation."
            )
        result = AnswerResult(
            answer=final_answer,
            role=role,
            model_calls=budget.calls,
            latency_ms=int((time.perf_counter() - started) * 1000),
            citation_ids=[citation.element_id for citation in final_answer.citations],
            passages=passages,
            index_version=load_index_version(self.settings),
        )
        self._log(result)
        return result

    def _log(self, result: AnswerResult) -> None:
        if not self.enable_logging:
            return
        log_run(
            settings=self.settings,
            role=result.role,
            answer_prompt_version=self.answer_version,
            evidence_prompt_version=self.evidence_version,
            index_version=result.index_version,
            citation_ids=result.citation_ids,
            status=result.answer.status,
            latency_ms=result.latency_ms,
            model_calls=result.model_calls,
            model_name=self.settings.ollama_model,
            reranker_mode=self.reranker_mode,
            reranker_version=self.reranker_version,
            image_index_version=load_image_index_version(self.settings),
        )
