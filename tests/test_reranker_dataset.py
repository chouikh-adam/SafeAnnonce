import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/reranker/dataset_v2b.json"
SPLITS = ROOT / "data/reranker/splits_v2b.json"
SAMPLE = ROOT / "data/reranker/review_sample.md"
RESERVED = {"mod_grille_priorisation", "mod_proc_traitement_signalements"}
FIELDS = {
    "id",
    "question",
    "passage_positif",
    "passage_negatif",
    "document_source",
    "element_id_positif",
    "element_id_negatif",
    "type_arnaque",
    "type_negatif",
    "langue",
    "split",
}


def load_dataset():
    return json.loads(DATASET.read_text(encoding="utf-8"))


def test_dataset_size_and_fields():
    items = load_dataset()
    assert 400 <= len(items) <= 500
    assert all(FIELDS.issubset(item) for item in items)
    assert len({item["id"] for item in items}) == len(items)


def test_splits_are_disjoint_by_document():
    items = load_dataset()
    splits = json.loads(SPLITS.read_text(encoding="utf-8"))
    source_docs = {split: {item["document_source"] for item in items if item["split"] == split} for split in splits}
    negative_docs = {split: {item["document_negatif"] for item in items if item["split"] == split} for split in splits}
    assert len(source_docs["test"]) >= 4
    assert len(source_docs["validation"]) == 2
    for left in splits:
        for right in splits:
            if left == right:
                continue
            assert not (source_docs[left] & source_docs[right])
            assert not (negative_docs[left] & source_docs[right])
    assert not RESERVED & set(splits["train"] + splits["validation"] + splits["test"])


def test_no_passage_leak_between_splits():
    items = load_dataset()
    by_split = {}
    for item in items:
        ids = {item["element_id_positif"], item["element_id_negatif"]}
        by_split.setdefault(item["split"], set()).update(ids)
    assert not by_split["train"] & by_split["validation"]
    assert not by_split["train"] & by_split["test"]
    assert not by_split["validation"] & by_split["test"]


def test_language_and_negative_mix():
    items = load_dataset()
    darija = [item for item in items if item["langue"] == "darija_translittere"]
    assert 38 <= len(darija) <= 42
    negative_types = {item["type_negatif"] for item in items}
    assert "contre_exemple" in negative_types
    assert "meme_categorie" in negative_types
    assert all(item["document_source"] != item["document_negatif"] for item in items)


def test_review_sample_has_unchecked_examples():
    text = SAMPLE.read_text(encoding="utf-8")
    assert text.count("## [ ] rr_") == 50
    assert "**0**" in text
