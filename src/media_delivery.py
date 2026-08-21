"""Ingest media segments, embed them, and deliver ranked creator references."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel, Field


class MediaSegment(BaseModel):
    asset_id: UUID
    creator_id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=160)
    transcript: str = Field(min_length=1, max_length=12_000)
    start_seconds: int = Field(ge=0)


class ProcessingReceipt(BaseModel):
    job_id: UUID
    asset_id: UUID
    state: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    creator_id: str = Field(min_length=1, max_length=80)
    limit: int = Field(default=3, ge=1, le=20)


class CreatorReference(BaseModel):
    asset_id: UUID
    title: str
    start_seconds: int
    relevance: float


class SearchDelivery(BaseModel):
    references: list[CreatorReference]


class InfraiEmbedder:
    def __init__(self) -> None:
        self._client = OpenAI(
            api_key=os.environ["INFRAI_API_KEY"],
            base_url="https://api.infrai.cc/v1",
            max_retries=3,
        )

    def embed(self, text: str) -> list[float]:
        response = self._client.embeddings.create(model="auto", input=text)
        return response.data[0].embedding


@dataclass(frozen=True)
class IndexedSegment:
    asset_id: UUID
    creator_id: str
    title: str
    start_seconds: int
    embedding: list[float]
    processed_at: datetime


class MediaIndex:
    """Process-local index. Raw transcript text is discarded after embedding."""

    def __init__(self, embed: Callable[[str], list[float]]) -> None:
        self._embed = embed
        self._segments: list[IndexedSegment] = []

    def ingest(self, segment: MediaSegment) -> ProcessingReceipt:
        vector = self._embed(segment.transcript)
        self._segments.append(
            IndexedSegment(
                asset_id=segment.asset_id,
                creator_id=segment.creator_id,
                title=segment.title,
                start_seconds=segment.start_seconds,
                embedding=vector,
                processed_at=datetime.now(timezone.utc),
            )
        )
        return ProcessingReceipt(job_id=uuid4(), asset_id=segment.asset_id, state="ready")

    def search(self, request: SearchRequest) -> SearchDelivery:
        query_vector = self._embed(request.query)
        candidates = (
            CreatorReference(
                asset_id=item.asset_id,
                title=item.title,
                start_seconds=item.start_seconds,
                relevance=round(_cosine(query_vector, item.embedding), 6),
            )
            for item in self._segments
            if item.creator_id == request.creator_id
        )
        ranked = sorted(candidates, key=lambda item: item.relevance, reverse=True)
        return SearchDelivery(references=ranked[: request.limit])


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        raise ValueError("Embedding dimensions must match")
    denominator = math.sqrt(sum(x * x for x in left)) * math.sqrt(
        sum(x * x for x in right)
    )
    return sum(x * y for x, y in zip(left, right)) / denominator if denominator else 0.0


def create_service(index: MediaIndex | None = None) -> FastAPI:
    media_index = index or MediaIndex(InfraiEmbedder().embed)
    service = FastAPI(title="Private media embedding search")

    @service.post("/assets", response_model=ProcessingReceipt, status_code=201)
    def ingest_asset(segment: MediaSegment) -> ProcessingReceipt:
        try:
            return media_index.ingest(segment)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @service.post("/creator-search", response_model=SearchDelivery)
    def creator_search(request: SearchRequest) -> SearchDelivery:
        try:
            return media_index.search(request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return service
