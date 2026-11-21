import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import get_settings
from src.image_index import DUPLICATE_MAX_DISTANCE, find_duplicate_pairs, load_image_records


def as_pair(left: str, right: str) -> frozenset[str]:
    return frozenset((left, right))


def ground_truth_pairs(records) -> set[frozenset[str]]:
    groups: dict[str, list[str]] = {}
    for record in records:
        if record.duplicate_group:
            groups.setdefault(record.duplicate_group, []).append(record.image_id)
    pairs = set()
    for members in groups.values():
        for index, left in enumerate(members):
            for right in members[index + 1 :]:
                pairs.add(as_pair(left, right))
    return pairs


def scores(predicted: set[frozenset[str]], truth: set[frozenset[str]]) -> dict:
    true_positive = len(predicted & truth)
    false_positive = len(predicted - truth)
    false_negative = len(truth - predicted)
    precision = true_positive / (true_positive + false_positive) if predicted else 0.0
    recall = true_positive / (true_positive + false_negative) if truth else 0.0
    return {
        "tp": true_positive,
        "fp": false_positive,
        "fn": false_negative,
        "precision": precision,
        "recall": recall,
    }


def main() -> None:
    settings = get_settings()
    records = load_image_records(settings)
    truth = ground_truth_pairs(records)
    details = find_duplicate_pairs(records)
    predicted = {as_pair(item["left"], item["right"]) for item in details}
    result = scores(predicted, truth)
    lines = [
        "# Similarité d’images V2A",
        "",
        f"- Jeu : {len(records)} images synthétiques, {len(truth)} paires doublons annotées.",
        f"- pHash : 16×16 bits, seuil Hamming ≤ {DUPLICATE_MAX_DISTANCE} (réglé sur ce jeu).",
        f"- pHash seul : précision **{result['precision']:.0%}** ({result['tp']} TP, {result['fp']} FP), rappel **{result['recall']:.0%}** ({result['fn']} FN).",
        "",
        "## Paires détectées",
        "",
        "| Image A | Image B | Distance | Groupe attendu |",
        "|---|---|---:|---|",
    ]
    for item in details:
        lines.append(
            f"| {item['left']} | {item['right']} | {item['distance']} | {'oui' if item['same_group'] else 'non'} |"
        )
    lines.extend(
        [
            "",
            "## Limites mesurées",
            "",
            "- CLIP seul : **non mesuré**. Le téléchargement des deux modèles a dépassé la limite de 15 minutes fixée par l’utilisateur ; le repli pHash seul a été appliqué.",
            "- pHash + CLIP combinés : **non mesuré**, pour la même raison.",
            "- Recherche texte → image (`voiture rouge`) : **non testée** sans encodeur texte CLIP multilingue.",
            "- Mémoire CLIP : **non mesurée**. La mémoire du chemin OCR a été mesurée séparément dans `docs/vlm_latency.md`.",
            "- Le seuil pHash est calibré sur 11 images synthétiques : ce n’est pas une garantie sur des captures réelles.",
            "",
        ]
    )
    output = Path("docs/image_similarity.md")
    output.write_text("\n".join(lines), encoding="utf-8")
    print(f"Rapport écrit : {output}")


if __name__ == "__main__":
    main()
