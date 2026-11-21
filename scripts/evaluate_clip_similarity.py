import sys
import time
from pathlib import Path

import numpy as np
import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import get_settings
from src.image_index import (
    DUPLICATE_MAX_DISTANCE,
    build_image_index,
    find_duplicate_pairs,
    get_clip_image_encoder,
    get_clip_text_encoder,
    hamming_distance,
    load_image_records,
    load_image_index_version,
    phash,
)


def pair_key(left: str, right: str) -> frozenset[str]:
    return frozenset((left, right))


def ground_truth(records) -> set[frozenset[str]]:
    groups: dict[str, list[str]] = {}
    for record in records:
        if record.duplicate_group:
            groups.setdefault(record.duplicate_group, []).append(record.image_id)
    pairs = set()
    for members in groups.values():
        for index, left in enumerate(members):
            for right in members[index + 1 :]:
                pairs.add(pair_key(left, right))
    return pairs


def metrics(predicted: set[frozenset[str]], truth: set[frozenset[str]]) -> tuple[float, float, int, int, int]:
    tp = len(predicted & truth)
    fp = len(predicted - truth)
    fn = len(truth - predicted)
    precision = tp / (tp + fp) if predicted else 0.0
    recall = tp / (tp + fn) if truth else 0.0
    return precision, recall, tp, fp, fn


def memory_gib() -> float:
    return psutil.Process().memory_info().rss / (1024**3)


def main() -> None:
    settings = get_settings()
    records = load_image_records(settings)
    truth = ground_truth(records)
    phash_by_id = {record.image_id: record.phash for record in records}
    phash_pairs = set()
    for index, left in enumerate(records):
        for right in records[index + 1 :]:
            if hamming_distance(left.phash, right.phash) <= DUPLICATE_MAX_DISTANCE:
                phash_pairs.add(pair_key(left.image_id, right.image_id))
    phash_metrics = metrics(phash_pairs, truth)

    rss_checkpoints = [memory_gib()]
    image_started = time.perf_counter()
    image_encoder = get_clip_image_encoder(settings)
    rss_checkpoints.append(memory_gib())
    images = []
    for record in records:
        from PIL import Image

        with Image.open(record.path) as image:
            images.append(image.convert("RGB"))
    vectors = image_encoder.encode(images, batch_size=16, convert_to_numpy=True, show_progress_bar=False)
    image_ms = int((time.perf_counter() - image_started) * 1000)
    normalized = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    similarities = normalized @ normalized.T
    rss_checkpoints.append(memory_gib())

    text_started = time.perf_counter()
    text_encoder = get_clip_text_encoder(settings)
    text_ms = int((time.perf_counter() - text_started) * 1000)
    rss_checkpoints.append(memory_gib())

    meta = build_image_index(settings, encoder=image_encoder)
    rss_checkpoints.append(memory_gib())

    all_pairs = []
    for left_index in range(len(records)):
        for right_index in range(left_index + 1, len(records)):
            all_pairs.append(
                (
                    pair_key(records[left_index].image_id, records[right_index].image_id),
                    float(similarities[left_index, right_index]),
                )
            )

    def tune(mode: str):
        best = None
        for step in range(700, 1000, 5):
            threshold = step / 1000
            clip_pairs = {key for key, score in all_pairs if score >= threshold}
            if mode == "clip":
                predicted = clip_pairs
            elif mode == "or":
                predicted = phash_pairs | clip_pairs
            else:
                predicted = phash_pairs & clip_pairs
            precision, recall, tp, fp, fn = metrics(predicted, truth)
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            candidate = (f1, precision, recall, threshold, tp, fp, fn)
            if best is None or candidate > best:
                best = candidate
        return best

    clip_best = tune("clip")
    combined_best = tune("or")
    combined_and = tune("and")
    if combined_and[0] > combined_best[0]:
        combined_best = combined_and
        combined_mode = "ET"
    else:
        combined_mode = "OU"

    queries = ["voiture", "voiture rouge", "location appartement", "téléphone"]
    text_vectors = text_encoder.encode(queries, convert_to_numpy=True, show_progress_bar=False)
    text_normalized = text_vectors / np.linalg.norm(text_vectors, axis=1, keepdims=True)
    text_similarities = text_normalized @ normalized.T
    top_results = []
    for query_index, query in enumerate(queries):
        order = np.argsort(-text_similarities[query_index])[:5]
        labels = ", ".join(
            f"{records[int(index)].image_id} ({text_similarities[query_index, int(index)]:.3f})"
            for index in order
        )
        top_results.append((query, labels))

    output = Path("docs/image_similarity.md")
    lines = [
        "# Similarité d’images V2B",
        "",
        f"- Jeu : {len(records)} images synthétiques, {len(truth)} paires doublons annotées.",
        f"- Index CLIP : collection `{meta['collection']}`, version `{meta['index_version']}`, {meta['image_count']} images.",
        f"- Modèles : images `{settings.clip_image_model}`, texte `{settings.clip_text_model}`.",
        f"- Mémoire RSS observée aux points de contrôle : {max(rss_checkpoints):.2f} GiB (valeur ponctuelle, pas un pic continu).",
        f"- Encodage image : {image_ms} ms ; chargement encodeur texte : {text_ms} ms.",
        "",
        "## Comparaison",
        "",
        "| Méthode | Seuil / règle | Précision | Rappel | TP | FP | FN |",
        "|---|---|---:|---:|---:|---:|---:|",
        f"| pHash seul | Hamming ≤ {DUPLICATE_MAX_DISTANCE} | {phash_metrics[0]:.0%} | {phash_metrics[1]:.0%} | {phash_metrics[2]} | {phash_metrics[3]} | {phash_metrics[4]} |",
        f"| CLIP seul | cosinus ≥ {clip_best[3]:.2f} | {clip_best[1]:.0%} | {clip_best[2]:.0%} | {clip_best[4]} | {clip_best[5]} | {clip_best[6]} |",
        f"| pHash + CLIP | pHash {combined_mode} cosinus ≥ {combined_best[3]:.2f} | {combined_best[1]:.0%} | {combined_best[2]:.0%} | {combined_best[4]} | {combined_best[5]} | {combined_best[6]} |",
        "",
        "## Recherche texte → image",
        "",
        "| Requête | Top 5 |",
        "|---|---|",
    ]
    for query, labels in top_results:
        lines.append(f"| {query} | {labels} |")
    lines.extend(
        [
            "",
            "## Limites",
            "",
            "- Les seuils CLIP et combinés sont choisis sur ces 43 images synthétiques par F1 maximum, départage par précision : ce n’est pas une garantie hors distribution.",
            "- Les faux positifs pHash proviennent surtout de fonds et formes synthétiques proches.",
            "- La requête `voiture rouge` sert de test négatif : les voitures générées ne sont pas rouges.",
            "- `voiture` permet de vérifier que l’alignement texte→image reste plausible sur le jeu synthétique.",
            "- Aucun réglage n’a été effectué sur `eval/heldout_questions.yaml`.",
            "",
        ]
    )
    output.write_text("\n".join(lines), encoding="utf-8")
    print(f"Rapport écrit : {output}")


if __name__ == "__main__":
    main()
