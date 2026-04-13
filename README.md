# Veridict

**AI-powered fact-checking for the articles you read**

Veridict is a Chrome extension that surfaces real-time fact-checks as you browse. Select any claim, open the side panel, and get structured verdicts backed by live web evidence — powered by a FastAPI backend with pluggable LLM and search providers.

---

## Architecture

```
Browser
├── Content Script          (DOM interaction, text selection)
│   └── ──────────────────> Background Service Worker
│                           (orchestration, API calls, state)
│                           │
│                           ├──> Side Panel (React UI, results)
│                           │
│                           └──> FastAPI Backend
│                                ├── LLM Providers
│                                │   ├── OpenAI
│                                │   └── Anthropic
│                                └── Search Providers
│                                    ├── Serper
│                                    ├── Brave
│                                    └── Bing
```

---

## Quick Start

### One-command install

```bash
git clone git@github.com:rb-yash/verdict.git
cd verdict
bash install.sh
```

This installs the backend (Python), builds the extension, registers an auto-start service (port 52419), and opens Chrome's extensions page.

Then:
1. In Chrome: **Developer mode** ON → **Load unpacked** → select the `dist/` folder shown in the terminal
2. Click the Veridict icon → right-click → **Options** → paste your OpenAI API key → **Save**
3. Open any news article → the side panel fact-checks it automatically

The backend auto-starts on every login. No manual terminal commands needed after install.

### Manual setup (advanced)

```bash
# Backend
cd veridict-backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # edit with API_KEY=veridict-local
uvicorn app.main:app --port 52419

# Extension
cd veridict-extension
npm install && npm run build
# Load dist/ in chrome://extensions
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Extension framework | Manifest V3, manual Vite multi-entry build |
| Extension UI | React 19, TypeScript 5.7 |
| Extension build | Vite 6 |
| Extension state | Zustand 5 |
| Backend runtime | Python 3.12+ |
| Backend framework | FastAPI 0.135+ |
| Schema validation | Pydantic v2.12+ |
| Database | PostgreSQL |
| Cache / queue | Redis |
| LLM providers | OpenAI, Anthropic (Protocol-abstracted) |
| Search providers | Serper, Brave, Bing (Protocol-abstracted) |

---

## Project Structure

```
verdict/
├── install.sh                  # One-command installer
├── veridict-extension/         # Chrome extension (MV3)
│   ├── src/
│   │   ├── background/         # Service worker (SSE client, message routing)
│   │   ├── content/            # Content script (article extraction)
│   │   ├── sidepanel/          # Side panel React app (Zustand store, UI)
│   │   ├── popup/              # Popup (toggle, settings link)
│   │   ├── options/            # Settings page (OpenAI key)
│   │   ├── shared/             # Constants, utils, cache
│   │   └── types/              # Shared TypeScript types
│   ├── public/                 # Manifest, icons
│   └── vite.config.ts
│
└── veridict-backend/           # FastAPI server (port 52419)
    ├── app/
    │   ├── main.py             # App factory, CORS, middleware
    │   ├── api/routes/         # /analyze (SSE), /claims/*, /summarize
    │   ├── pipeline/           # 8-stage analysis pipeline
    │   ├── llm/                # OpenAI + Anthropic providers, router
    │   ├── retrieval/          # Search, trust, diversity, fetcher
    │   ├── schemas/            # Pydantic models (CamelCase serialization)
    │   └── storage/cache/      # Redis analysis + claim caches
    ├── evals/                  # Eval harness, datasets, metrics
    └── tests/                  # 201 tests across 12 phases + QA fixes
```

---

## Key Architecture Decisions

**Manual Vite multi-entry build (no CRXJS/WXT)**
The extension uses a hand-rolled Vite config with explicit entry points for the background service worker, content script, and side panel. This avoids framework magic that can break on Manifest V3 restrictions and keeps the build output fully predictable. Hot-reload during development targets the side panel only; the service worker and content script are rebuilt and reloaded manually via `chrome://extensions`.

**FastAPI native SSE (no sse-starlette)**
Streaming verdict results use FastAPI's built-in `StreamingResponse` with `text/event-stream`. Avoiding `sse-starlette` removes a dependency and keeps the streaming path transparent — each chunk is a plain JSON line prefixed with `data:`.

**Protocol-based LLM and search abstractions**
Both LLM clients and search clients are typed against Python `Protocol` interfaces rather than concrete base classes. Swapping providers (e.g. OpenAI -> Anthropic, Serper -> Brave) requires only a config change, and new providers can be added without touching call sites.

**Pydantic schemas as single source of truth**
All request validation, response serialization, and inter-service data contracts use Pydantic v2 models. There are no parallel dataclass or TypedDict definitions. The extension's TypeScript types are kept in sync manually from the same schema definitions.

**Toggle default OFF**
The extension is disabled by default on every new tab. Users opt in per-session or per-domain. This avoids unintended processing of sensitive pages (banking, health portals, internal tools) and keeps the content script footprint minimal until activated.

**Evidence strength labels instead of numeric confidence**
Verdicts surface a qualitative evidence strength label (`Strong`, `Moderate`, `Weak`, `Conflicting`) rather than a numeric percentage. Raw probabilities from LLMs are not calibrated enough for user-facing precision, and labels communicate actionable signal more clearly.

---

## Development Workflow

1. Start the backend: `cd veridict-backend && .venv/bin/uvicorn app.main:app --reload --port 52419`
2. Start the extension build watcher: `cd veridict-extension && npm run dev`
3. After any change to background or content scripts, click **Reload** on the extension card in `chrome://extensions`
4. Run backend tests: `cd veridict-backend && .venv/bin/pytest tests/ -v` (201 tests)
5. Run extension tests: `cd veridict-extension && npm run test` (156 tests)
6. Build extension: `cd veridict-extension && npm run build`

> **First time?** See [INSTALL_GUIDE.md](INSTALL_GUIDE.md) for step-by-step setup instructions written for non-technical users.

---

## Verdict Taxonomy

| Verdict | Meaning |
|---|---|
| **Supported** | The claim is directly corroborated by multiple reliable sources. |
| **Partially Supported** | Some aspects of the claim are accurate; others are missing, exaggerated, or unverified. |
| **Questionable** | Evidence is weak, conflicting, or sourced only from low-credibility outlets. |
| **Likely False** | Reliable sources directly contradict the claim. |
| **Not Fact-Checkable** | The claim is an opinion, prediction, or too vague to verify against evidence. |
| **Outdated** | The claim was accurate at some point but is contradicted by more recent information. |

---

## License

MIT
