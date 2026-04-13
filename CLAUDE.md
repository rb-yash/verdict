# Veridict — Claude Code Rules

## Auto-edit permissions
All files under `/Users/yashgoel/Workspace/personal/verdict/` may be edited freely without asking for approval.

---

## Phase Completion Gate — MANDATORY

**No phase is done until all three gates pass.** This is non-negotiable:

### Gate 1 — Backend tests
```bash
cd veridict-backend
.venv/bin/pytest tests/ -v
```
- Every existing test must still pass (no regressions).
- New tests for the phase just completed must exist under `tests/phase_<N>/`.
- Coverage target: **90% on new code added in the phase**.
- Gate passes only when output is `N passed, 0 failed`.

### Gate 2 — Extension build
```bash
cd veridict-extension
npm run build
```
- Must exit 0.
- `dist/` structure must match the TECH_SPEC Section 14 expected output.
- `dist/manifest.json` must be present and contain no `host_permissions`.

### Gate 3 — Live API test (where applicable)
For any phase that touches an API endpoint or SSE stream:
- Start the server: `uvicorn app.main:app --reload --port 52419`
- Hit the endpoint with a real `curl` or `httpx` call.
- Confirm the response shape matches the TECH_SPEC schema.
- **Compile success alone is not sufficient.**

---

## Test File Conventions

| Location | Purpose |
|----------|---------|
| `veridict-backend/tests/phase_<N>/test_<topic>.py` | Phase-specific tests — created before marking phase done |
| `veridict-backend/tests/conftest.py` | Shared fixtures (client, settings override, mock LLM) |

Every `tests/phase_<N>/` directory must have an `__init__.py`.

### Required test classes per phase (minimum)
Every phase test file must cover:
1. **Happy path** — expected input → expected output
2. **Validation / rejection** — bad input raises or returns error response
3. **Edge cases** — empty inputs, boundary values, missing optional fields
4. **Regression** — at least one test that would catch the most likely breakage of the phase's feature

---

## What "90% coverage" means here
- Run with `--cov=app --cov-report=term-missing` when writing new modules.
- Aim for 90% line coverage on the files added/changed in that phase.
- Do not pad with trivial tests — cover real behaviour.

---

## Build Plan Reference
Phases and slices are defined in `BUILD_PLAN.md`. Each phase has explicit "Done when" criteria — those criteria are the source of truth for what tests to write.

---

## Safety Constraints (inherited from workspace rules)
- Only local MySQL / local Redis / local PostgreSQL may be touched.
- Never commit `config.py`, `.env`, or any file containing API keys.
- `spike/config.py` is gitignored — never commit it.
