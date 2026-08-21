from uuid import UUID

from fastapi.testclient import TestClient

from media_delivery import MediaIndex, create_service


class ClinicalVocabularyEmbedder:
    def embed(self, text: str) -> list[float]:
        lowered = text.lower()
        return [
            float(sum(term in lowered for term in ("insulin", "glucose", "diabetes"))),
            float(sum(term in lowered for term in ("sleep", "rest", "fatigue"))),
        ]


def test_search_delivers_only_the_creators_best_matching_segment() -> None:
    client = TestClient(create_service(MediaIndex(ClinicalVocabularyEmbedder().embed)))
    segments = [
        {
            "asset_id": "54c8d540-4964-4fed-8b36-9aba62ad15f2",
            "creator_id": "clinician-7",
            "title": "Glucose review",
            "transcript": "Diabetes education covers insulin and glucose trends.",
            "start_seconds": 42,
        },
        {
            "asset_id": "5f84fb66-a185-4d5c-bdaa-cda99a1c650b",
            "creator_id": "clinician-7",
            "title": "Sleep review",
            "transcript": "Sleep and rest can change reported fatigue.",
            "start_seconds": 95,
        },
        {
            "asset_id": "33ef351e-3672-4417-bde1-af88bca07da4",
            "creator_id": "clinician-9",
            "title": "Private glucose review",
            "transcript": "Insulin and glucose follow-up.",
            "start_seconds": 12,
        },
    ]
    for segment in segments:
        response = client.post("/assets", json=segment)
        assert response.status_code == 201
        assert response.json()["state"] == "ready"

    response = client.post(
        "/creator-search",
        json={"query": "insulin guidance for diabetes", "creator_id": "clinician-7", "limit": 1},
    )

    assert response.status_code == 200
    result = response.json()["references"]
    assert len(result) == 1
    assert UUID(result[0]["asset_id"]) == UUID(segments[0]["asset_id"])
    assert result[0]["start_seconds"] == 42
