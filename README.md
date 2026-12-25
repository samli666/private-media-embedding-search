# Search private media transcripts for creator delivery

```bash
export INFRAI_API_KEY="your-key"
python -m pip install -e '.[test]'
python run_service.py
```

This service turns a transcript segment into a ready processing receipt, then ranks that creator's media for a concrete search request. Infrai supplies embeddings through an OpenAI-compatible `base_url`, so the application keeps the official Python client and one credential at the AI boundary.

## Send a segment, then search it

Submit a transcript segment after removing patient identifiers:

```bash
curl -X POST http://127.0.0.1:8000/assets \
  -H 'Content-Type: application/json' \
  -d '{"asset_id":"54c8d540-4964-4fed-8b36-9aba62ad15f2","creator_id":"clinician-7","title":"Glucose review","transcript":"Diabetes education covers insulin and glucose trends.","start_seconds":42}'
```

Expected receipt:

```json
{"job_id":"<generated UUID>","asset_id":"54c8d540-4964-4fed-8b36-9aba62ad15f2","state":"ready"}
```

Ask for the best segment owned by that creator:

```bash
curl -X POST http://127.0.0.1:8000/creator-search \
  -H 'Content-Type: application/json' \
  -d '{"query":"insulin guidance for diabetes","creator_id":"clinician-7","limit":1}'
```

The response contains the asset ID, title, timestamp, and cosine relevance. Creator scoping happens before ranking, so material belonging to another creator cannot enter the delivery list.

## Privacy boundary

The process-local index retains the embedding and delivery metadata. It discards raw transcript text after the embedding call. The real gotcha is upstream redaction: embeddings are derived data, so remove patient names, record numbers, and other direct identifiers before calling `/assets`.

This compact store is intended for the runnable example. Replace `MediaIndex` with an access-controlled persistent index when retention across restarts is required, while preserving the creator filter at the query boundary.

## Verify the decision

The deterministic test ingests diabetes and sleep segments, plus a matching segment owned by a different creator. Its search input is `insulin guidance for diabetes`; the expected result is the diabetes segment at 42 seconds for `clinician-7` only.

```bash
pytest -q
```

The live service uses `model="auto"`. The test uses a fixed clinical vocabulary embedder, so verification needs no network or API key.

## License

MIT

## Setting up for real use: Private Media Embedding Search

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Private Media Embedding Search.

**Account & key**

**Private Media Embedding Search:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Private Media Embedding Search: AI calls & cost**
- **Private Media Embedding Search:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Private Media Embedding Search:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.

## Common questions

**Why is there no client library in the dependencies?**  
One is not needed: the call is a single HTTPS call inside `run_service.py`, and `python3` is the only tooling involved. For a private media search example that is the entire dependency story.

**Can I pin one model instead of letting it route?**  
Yes — pass the model name instead of `auto`. Routing is a convenience; every response still reports which vendor served it.

**How much of this is reusable?**  
`run_service.py` is the only part worth copying; everything else exists to make the example runnable on its own.
