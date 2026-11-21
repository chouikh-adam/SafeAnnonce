import math

from qdrant_client import QdrantClient

from src.image_index import (
    IMAGE_COLLECTION,
    build_image_index,
    find_duplicate_pairs,
    hamming_distance,
    load_image_records,
)
from src.ingestion import make_client


class FakeClipEncoder:
    def encode(self, items, **kwargs):
        vectors = []
        for item in items:
            label = str(getattr(item, "filename", item))
            vector = [0.0] * 512
            seed = sum(ord(char) for char in label)
            vector[seed % 512] = 1.0
            vector[(seed * 7) % 512] = 0.5
            norm = math.sqrt(sum(value * value for value in vector))
            vectors.append([value / norm for value in vector])
        return vectors


def test_phash_detects_expected_duplicates(settings):
    records = load_image_records(settings)
    pairs = find_duplicate_pairs(records)
    matched = {(pair["left"], pair["right"]) for pair in pairs}
    assert ("capture_voiture_prix", "duplicate_capture_voiture") in matched or (
        "duplicate_capture_voiture",
        "capture_voiture_prix",
    ) in matched
    assert ("photo_voiture", "duplicate_photo_voiture") in matched or (
        "duplicate_photo_voiture",
        "photo_voiture",
    ) in matched
    assert any(pair["same_group"] for pair in pairs)


def test_hamming_distance_counts_bits():
    assert hamming_distance("00", "00") == 0
    assert hamming_distance("0f", "f0") == 8


def test_build_image_index_with_fake_encoder(settings):
    client = QdrantClient(":memory:")
    meta = build_image_index(settings, encoder=FakeClipEncoder(), client=client)
    assert meta["image_count"] >= 11
    assert client.collection_exists(IMAGE_COLLECTION)
    assert meta["index_version"]
