import argparse
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import get_settings
from src.ingestion import extract_chunks

SEED = 20261121
TARGET = 400
TEST_DOC_COUNT = 4
VAL_DOC_COUNT = 2
DARIJA_COUNT = 40
RESERVED_IDS = {"mod_grille_priorisation", "mod_proc_traitement_signalements"}
COUNTS = {"train": 280, "validation": 50, "test": 70}

DARIJA_REPLACEMENTS = [
    ("Comment", "Kifach"),
    ("comment", "kifach"),
    ("Que documente", "Chmen chi fikra katbayen"),
    ("que documente", "chmen chi fikra katbayen"),
    ("Quels éléments", "Chmen 7aja"),
    ("quels éléments", "chmen 7aja"),
    ("Dans", "F"),
    ("dans", "f"),
    ("faut-il retenir", "khassna n3ref"),
    ("à propos de", "3la"),
    ("vendeur", "l-bayyi3"),
    ("vendeur à distance", "l-bayyi3 m3a l-b3d"),
    ("avant la visite", "9bel l-zyara"),
    ("avant toute visite", "9bel ay zyara"),
    ("la visite", "l-zyara"),
    ("visite", "zyara"),
    ("prix", "taman"),
    ("Prix", "Taman"),
    ("paiement", "l-khda"),
    ("lien", "lien"),
    ("logement", "l-manzil"),
    ("voiture", "l-karrossa"),
    ("téléphone", "l-tilifoun"),
    ("est-ce", "wach"),
    ("Est-ce", "Wach"),
    ("Une ", "Wa7d "),
    ("un ", "wa7d "),
    ("est décrit", "katwassaf"),
    ("sont décrits", "katwasfou"),
    ("que faut-il vérifier", "chmen chi khassna nchecki"),
    ("Quelles vérifications", "Chmen check"),
    ("vérifications", "check"),
    ("selon le corpus", "7sab l-wotha"),
]


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def clean_section(section: str) -> str:
    return re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", section).strip()


def build_question(chunk, variant: int) -> str:
    section = clean_section(chunk.section)
    section = section[:90]
    document = chunk.document_id
    scam_type = chunk.metadata.get("type_arnaque", "aucun")
    templates = [
        f"Que documente le passage « {section} » du document {document} ?",
        f"Dans {document}, que faut-il retenir de la section « {section} » ?",
        f"Quels éléments sont décrits dans {document} autour de « {section} » ?",
        f"Selon le document {document}, que dit précisément la partie « {section} » ?",
    ]
    if scam_type not in ("aucun", "", None):
        templates.append(
            f"Dans le document {document}, quels signaux de risque sont liés à {scam_type.replace('_', ' ')} dans « {section} » ?"
        )
    return templates[variant % len(templates)]


def to_darija(question: str) -> str:
    result = question
    for source, target in DARIJA_REPLACEMENTS:
        result = result.replace(source, target)
    if result == question:
        result = "Wach " + result[0].lower() + result[1:] if result else result
    return result


def negative_type(positive, negative) -> str:
    if negative.document_id == "fiche_contre_exemples_legitimes" or positive.document_id == "fiche_contre_exemples_legitimes":
        return "contre_exemple"
    if positive.metadata.get("type_arnaque") not in ("aucun", "", None) and (
        positive.metadata.get("type_arnaque") == negative.metadata.get("type_arnaque")
    ):
        return "meme_signal"
    if positive.metadata.get("categorie") == negative.metadata.get("categorie"):
        return "meme_categorie"
    return "top_bge"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data/reranker/dataset_v2b.json"))
    parser.add_argument("--sample-out", type=Path, default=Path("data/reranker/review_sample.md"))
    parser.add_argument("--splits-out", type=Path, default=Path("data/reranker/splits_v2b.json"))
    args = parser.parse_args()

    settings = get_settings()
    chunks, _ = extract_chunks(settings)
    chunks = [
        chunk for chunk in chunks
        if chunk.document_id not in RESERVED_IDS
        and chunk.section != "Preambule"
        and not chunk.text.startswith("Document pédagogique synthétique")
    ]
    documents = sorted({chunk.document_id for chunk in chunks})
    rng = random.Random(SEED)
    shuffled = list(documents)
    rng.shuffle(shuffled)
    test_docs = sorted(shuffled[:TEST_DOC_COUNT])
    val_docs = sorted(shuffled[TEST_DOC_COUNT : TEST_DOC_COUNT + VAL_DOC_COUNT])
    train_docs = sorted(shuffled[TEST_DOC_COUNT + VAL_DOC_COUNT :])
    doc_split = {
        **{document: "test" for document in test_docs},
        **{document: "validation" for document in val_docs},
        **{document: "train" for document in train_docs},
    }

    from sentence_transformers import SentenceTransformer

    try:
        model = SentenceTransformer(settings.embedding_model, local_files_only=True)
    except TypeError:
        model = SentenceTransformer(settings.embedding_model)
    chunk_vectors = model.encode([chunk.text for chunk in chunks], batch_size=32, convert_to_numpy=True, show_progress_bar=False)
    chunk_norms = chunk_vectors / np.linalg.norm(chunk_vectors, axis=1, keepdims=True)
    index_by_id = {chunk.element_id: index for index, chunk in enumerate(chunks)}

    by_split: dict[str, list] = defaultdict(list)
    for chunk in chunks:
        by_split[doc_split[chunk.document_id]].append(chunk)

    darija_ids = set(rng.sample(range(TARGET), DARIJA_COUNT))
    specs = []
    for split in ("train", "validation", "test"):
        pool = by_split[split]
        for offset in range(COUNTS[split]):
            positive = pool[offset % len(pool)]
            question = build_question(positive, offset)
            if len(specs) in darija_ids:
                question = to_darija(question)
                language = "darija_translittere"
            else:
                language = "francais"
            specs.append((split, positive, question, language))

    query_vectors = model.encode([spec[2] for spec in specs], batch_size=32, convert_to_numpy=True, show_progress_bar=False)
    query_norms = query_vectors / np.linalg.norm(query_vectors, axis=1, keepdims=True)
    allowed_cache: dict[tuple[str, str], list[int]] = {}
    items = []
    seen = set()
    for counter, ((split, positive, question, language), query_vector) in enumerate(zip(specs, query_norms)):
        cache_key = (split, positive.document_id)
        if cache_key not in allowed_cache:
            allowed_cache[cache_key] = [
                index for index, candidate in enumerate(chunks)
                if doc_split[candidate.document_id] == split and candidate.document_id != positive.document_id
            ]
        scores = chunk_norms @ query_vector
        ranked = sorted(allowed_cache[cache_key], key=lambda index: float(scores[index]), reverse=True)
        negative = chunks[ranked[0]]
        key = (question, positive.element_id, negative.element_id)
        if key in seen:
            negative = chunks[ranked[1]]
            key = (question, positive.element_id, negative.element_id)
        seen.add(key)
        items.append(
            {
                "id": f"rr_{counter + 1:04d}",
                "question": question,
                "passage_positif": positive.text,
                "passage_negatif": negative.text,
                "document_source": positive.document_id,
                "document_negatif": negative.document_id,
                "element_id_positif": positive.element_id,
                "element_id_negatif": negative.element_id,
                "type_arnaque": positive.metadata.get("type_arnaque", "aucun"),
                "type_negatif": negative_type(positive, negative),
                "langue": language,
                "split": split,
            }
        )

    if len(items) != TARGET:
        raise RuntimeError(f"jeu incomplet : {len(items)}/{TARGET}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    splits = {
        "seed": SEED,
        "train": train_docs,
        "validation": val_docs,
        "test": test_docs,
        "reserved_excluded": sorted(RESERVED_IDS),
    }
    args.splits_out.write_text(json.dumps(splits, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sample = rng.sample(items, 50)
    lines = [
        "# Revue humaine — échantillon reranker V2B",
        "",
        "- Cocher chaque exemple après vérification que le passage positif répond à la question et que le négatif est plausible mais incorrect.",
        "- Nombre d’exemples vérifiés : **0** tant que cette liste n’a pas été relue.",
        "",
    ]
    for item in sample:
        lines.extend(
            [
                f"## [ ] {item['id']} — {item['split']} — {item['langue']}",
                "",
                f"- Question : {item['question']}",
                f"- Document source : `{item['document_source']}`",
                f"- Passage positif : {item['passage_positif']}",
                f"- Passage négatif ({item['type_negatif']}, `{item['document_negatif']}`) : {item['passage_negatif']}",
                "",
            ]
        )
    args.sample_out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Jeu : {args.out} ({len(items)} triplets)")
    print(f"Splits : train={len(train_docs)}, validation={len(val_docs)}, test={len(test_docs)} documents")
    print(f"Revue : {args.sample_out} (50 exemples)")


if __name__ == "__main__":
    main()
