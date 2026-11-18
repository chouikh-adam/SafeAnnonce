from src.ingestion import COLLECTION, build_index


def test_metadata_complete(indexed):
    settings, client, _ = indexed
    points, _ = client.scroll(COLLECTION, limit=200, with_payload=True)
    assert len(points) == 113
    for point in points:
        payload = point.payload
        for key in (
            "element_id",
            "document_id",
            "title",
            "version",
            "page",
            "section",
            "categorie",
            "type_arnaque",
            "groupes_acces_autorises",
            "text",
        ):
            assert key in payload, key
        assert payload["page"] >= 1
        assert payload["groupes_acces_autorises"]


def test_idempotent(indexed):
    settings, client, embedder = indexed
    before, _ = client.scroll(COLLECTION, limit=200, with_payload=False)
    build_index(settings, embedder=embedder, client=client)
    after, _ = client.scroll(COLLECTION, limit=200, with_payload=True)
    assert len(before) == len(after) == 113
    assert {point.id for point in before} == {point.id for point in after}
    assert len({point.payload["element_id"] for point in after if point.payload}) == 113
