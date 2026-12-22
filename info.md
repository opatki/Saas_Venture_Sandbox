# SCRUM-52 plan: RAG-grounded deduction suggestion

Status: subtasks created in Jira on 2026-12-18 (SCRUM-215 to SCRUM-219), assigned to Om, SPRINT 4.

## Goal (from the Jira AC)

1. `POST /v1/qa` takes a transaction and retrieves the top 8 chunks by pgvector cosine distance over IRS guides and the caller's past categorizations.
2. Strict system prompt ("Only answer from CONTEXT. If insufficient, say so.") and structured output with `citations: list[chunk_id]`.
3. The suggestion is rendered with a citations strip linking to each cited IRS guide or past transaction.
4. A HyDE query rewriter for short questions.
5. RAGAS `answer_relevancy` ≥ 0.75 against the baseline, after a re-ranker is added.
6. Guardrail: if `citations == []`, the answer is exactly "I can't justify this deduction from your history or IRS guidance."

No AWS this sprint: everything runs and is verified locally with compose (`docs/ai-sidecar/CLAUDE.md`).

## What already exists

| Piece | Where | State |
| --- | --- | --- |
| `expense-ai` service, `/v1` routers, `Principal.owner()` auth, `LlmProvider` (stub, anthropic, grok), readiness hook `register_readiness_check` | `expense-ai/`, branches `feature/SCRUM-201` to `211` | In Review, not merged |
| Java `AiSidecarClient` with retry, circuit breaker and `AiSidecarException` | `feature/SCRUM-209` | In Review |
| `transaction_chunks` (V34): `id` UUID (this is the `chunk_id`), `owner_id` (NULL for IRS), `source_type` (`IRS_GUIDE` or `CLASSIFICATION`), `source_ref`, `chunk_index`, `content`, `transaction_id`, `category_id`, `embedding vector(384)`, HNSW `vector_cosine_ops` | `feature/SCRUM-51` (SCRUM-212) | Branch, not merged |
| `POST /embed` (MiniLM-L6, 384-dim, L2-normalised) | `sidecar/` on `feature/SCRUM-51` | Branch, not merged |
| Loader and retriever (SCRUM-213); Great Expectations and RAGAS baseline (SCRUM-214) | not started | To Do |
| Ask UI: `AskSection` and `CitationChips` (`{label, url}`) | `frontend/src/components/deduction-review/` | Done |
| GraphQL `askDeduction(transactionId, question): DeductionAnswer` | `graphql/DeductionDecisionGraphQlController` | **Placeholder**: answers from the saved explanation and always returns `citations: []` |
| Prompt redaction rule to mirror (decision 3.4) | `explain/PromptRedactor.java` | Done (Java) |

AC3 therefore needs no new UI. It needs the resolver to call the sidecar and fill `citations`.

## Request flow (target)

```
AskSection -> askDeduction (GraphQL, owner from JWT)
  -> AiSidecarClient.qa (forwards the user JWT)
    -> expense-ai POST /v1/qa
         HyDE rewrite (short questions only)
         -> Retriever.search(query, owner, k)   owner_id = :owner OR owner_id IS NULL
         -> re-ranker -> top 8
         -> LLM (strict prompt, redacted context) -> {answer, citations: [chunk_id]}
         -> guardrail: keep only retrieved ids; [] -> fixed refusal text
  <- {answer, citations: [{chunk_id, source_type, label, url, transaction_id}]}
  -> map to GraphQL Citation {label, url}; on AiSidecarException fall back to today's placeholder answer
```

## Subtasks

Five PRs, ordered by when each can start. Similar work is merged only when it has the same dependency gate, so merging never blocks a PR that could otherwise start. Each one has an implementation estimate (tests not counted) that stays under the team's 400-line soft limit (`docs/code_conventions/gitflow.md`). If one runs over, split it at the "split point" given.

Phase A needs only SCRUM-50 code, so you can start today. Stack the branches on the SCRUM-50 branches you need until they merge, and rebase once they do. Each PR updates its own part of `docs/api/ai-sidecar.md` and `docs/ai-sidecar/README.md`, so there is no separate docs subtask.

| Subtask | Covers | Gate | Estimate (implementation) |
| --- | --- | --- | --- |
| SCRUM-215 Contract and `/v1/qa` endpoint with a fake retriever | AC1 (shape) | SCRUM-201, 202, 205 | ~230 (about 80 of them docs) |
| SCRUM-216 Grounded answer: prompt, citations, guardrail, redaction, HyDE | AC2, AC4, AC6 | SCRUM-206, SCRUM-215 | ~250 |
| SCRUM-217 Java wiring and citations strip | AC3 | SCRUM-209, SCRUM-215 | ~200 |
| SCRUM-218 Real pgvector retriever | AC1 | SCRUM-212 | ~150 |
| SCRUM-219 Re-ranker, tracing and RAGAS evaluation | AC5 | SCRUM-213, SCRUM-214, SCRUM-218 | ~320 |

### Phase A: unblocked now

**SCRUM-215 Contract and `/v1/qa` endpoint with a fake retriever** (merges the contract and the endpoint skeleton; needs SCRUM-201, 202, 205)
- Write the contract first and get it agreed before writing code:
  - Add `POST /v1/qa` to `docs/api/ai-sidecar.md`. Request: `{transaction: {id, merchant, amount, description, category}, question?, owner?}`, where `owner` is accepted only on service tokens. Response: `{answer, grounded: bool, citations: [{chunk_id, source_type, label, url, transaction_id}], model}`.
  - Agree with Aarush: `chunk_id` is `transaction_chunks.id`; the IRS `source_ref` names the publication and section (for example `p463#meals`) so a URL can be built; which service runs retrieval (see "Open items").
  - Agree with Sameer: SCRUM-54 calls the pipeline in-process through `ground(transaction, owner) -> GroundedAnswer` rather than over HTTP.
- Then build:
  - `api/v1/qa.py`, the pydantic models, and a `Retriever` protocol: `search(query, owner_id, k) -> list[Chunk]`.
  - `FakeRetriever` serves a small, synthetic, in-memory fixture of IRS and past-classification chunks, filtered by owner exactly as the real one will be.
  - The owner comes from `Principal.owner(body.owner)`, never trusted from the body on a user token.
  - Until SCRUM-216 lands, the endpoint returns the retrieved chunks with a placeholder answer.
- Tests: 401, 403 and 422 paths; another owner's chunks are never returned; k is respected.
- Split point: the contract doc as its own PR.

**SCRUM-216 Grounded answer: prompt, citations, guardrail, redaction, HyDE** (merges the answer step and the query rewriter; needs SCRUM-206 and SCRUM-215; covers AC2, AC4, AC6)
- Add `answer_grounded(context, question)` and `hypothetical_passage(question)` to `LlmProvider`. Both stay deterministic on the stub: it cites the top chunk when its words overlap the question, otherwise it cites nothing, and it returns a fixed template passage.
- Use the strict system prompt with chunks labelled by id, and parse JSON `{answer, citations}`.
- Validation: drop any cited id that was not retrieved. Unparseable output or `citations == []` gives exactly the refusal text with `grounded: false`.
- Port `PromptRedactor`'s rule to Python and apply it to the question, the transaction and the chunk text before any provider call.
- HyDE: if the question is shorter than a configured threshold (for example under 8 words, which includes the default "Why is this deductible?"), retrieve with the hypothetical passage. Otherwise use the question plus the transaction text. HyDE can be switched off by config.
- Expose `ground(...)` for SCRUM-54 and tell Sameer as soon as this merges: it is what unblocks his Validate agent.
- Tests: the guardrail (empty, invented ids, unparseable), redaction, the stub's determinism, and a spy retriever that checks which query was used for short and long questions.
- Split point: HyDE as its own PR.

**SCRUM-217 Java wiring and citations strip** (needs SCRUM-209 and the SCRUM-215 contract; works with the fake retriever; covers AC3)
- Add `AiSidecarClient.qa(...)` and replace the placeholder in `askDeduction`. Look up the transaction for the owner, call the sidecar with the user's JWT, and map citations to `Citation{label, url}`. IRS chunks take the URL from the sidecar. Past transactions link to the app's transaction route (check `FRONTEND.md`).
- On `AiSidecarException`, keep today's answer with `citations: []` (decision 4.2).
- Consider reusing the explain endpoint's per-subject rate limiter (Bucket4j) and cost log, because this is a user-triggered LLM call.
- Update the `DeductionAnswer.citations` description in `schema.graphqls`. In the frontend, only check that `AskSection` renders the chips; add a test with mixed IRS and past-transaction citations.
- Tests: resolver tests against a stubbed sidecar for success, fallback and another owner's transaction (404).
- Kept separate from SCRUM-215 and SCRUM-216: it is in a different language, has a different gate and needs a different reviewer.

### Phase B: after SCRUM-212 merges (table, pgvector image, `/embed`)

**SCRUM-218 Real pgvector retriever** (covers AC1)
- `PgVectorRetriever`: embed the query through `/embed` (this keeps torch out of `expense-ai`, decision 1.5), then `ORDER BY embedding <=> :q LIMIT :k` with `WHERE owner_id = :owner OR owner_id IS NULL`.
- Set `hnsw.iterative_scan` (pgvector 0.8) so the owner filter does not return fewer than k rows.
- Add DB settings (`POSTGRES_*`, secret password) through pydantic-settings and register a readiness check through `register_readiness_check`.
- Test against the `pgvector/pgvector` image with seeded synthetic chunks, including owner isolation.
- You can write it against the V34 schema on the `feature/SCRUM-51` branch before 212 merges.
- Kept separate from SCRUM-219: merging them would hold this PR back until SCRUM-213 and SCRUM-214 are done.

### Phase C: after SCRUM-213 and SCRUM-214

**SCRUM-219 Re-ranker, tracing and RAGAS evaluation** (merges adopting SCRUM-213's retriever and tracing with the re-ranker and evaluation; covers AC5)
- If SCRUM-213's `@traceable("retriever")` function owns retrieval, wrap it behind the same `Retriever` protocol, replacing or delegating from SCRUM-218.
- Trace the qa chain the same way, off by default when no LangSmith key is set.
- Retrieve a wider candidate set (for example 24), re-rank with a cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`), and keep the top 8 for context.
- The cross-encoder needs torch, so it goes wherever the embedder lives (`sidecar/`, or an `expense-ai` extra), behind an HTTP `/rerank` or the same extra.
- Run RAGAS on SCRUM-214's golden set: baseline without the re-ranker, then with it. Target `answer_relevancy` ≥ 0.75. This needs a real provider key; use synthetic data only (decision 3.4).
- Record the numbers in a doc. Report the result rather than gating CI on it, matching decision 5.3.
- Add the root `CLAUDE.md` entry and a `/change-walkthrough` for the PR.
- Split point: the RAGAS evaluation script and results doc as their own PR, if the re-ranker plus tracing runs over.

## Dependency map

```
SCRUM-201,202,205 -> SCRUM-215 -> SCRUM-216 (+ SCRUM-206) -> unblocks SCRUM-54's Validate agent
                       \--> SCRUM-217 (+ SCRUM-209)
SCRUM-212 ------------> SCRUM-218 --\
SCRUM-213, SCRUM-214 ----------> SCRUM-219
```

## Open items (not yours to settle alone)

1. **Two Python services.** SCRUM-50 builds `expense-ai/` on port 8000. SCRUM-51's branch builds a separate `sidecar/`, also published on port 8000, with its own `CLAUDE.md` entry. Decision 1.5 assumed MiniLM would be an extra inside `expense-ai`. Richie and Aarush need to pick one layout, or move one of the ports, before both merge. SCRUM-218 works either way because it calls `/embed` over HTTP.
2. **Two pgvector swaps.** SCRUM-210 (`pgvector/pgvector:pg16`, `CREATE EXTENSION` migration) and SCRUM-212 (`0.8.0-pg16`, `support/PgImage`, extension inside V34) overlap and will conflict. Agree which one merges. `hnsw.iterative_scan` needs pgvector ≥ 0.8.
3. **Observability (decision 4.3, OPEN).** SCRUM-52 is the first request-path caller, so the decision record flags it for discussion now. Ask before adding OTel.
4. **LangSmith and RAGAS send prompts to external services.** Check that this is allowed, and keep it to synthetic data with keys only in `.env`.
