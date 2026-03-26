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

### Extension

```bash
cd veridict-extension
npm install
npm run dev
```

Then open `chrome://extensions`, enable **Developer mode**, click **Load unpacked**, and select the `dist/` directory.

### Backend

```bash
cd veridict-backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API keys and database credentials
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:52419`. Interactive docs at `http://localhost:52419/docs`.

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
├── veridict-extension/         # Chrome extension
│   ├── src/
│   │   ├── background/         # Service worker entry point
│   │   ├── content/            # Content script entry point
│   │   ├── sidepanel/          # Side panel React app entry point
│   │   ├── components/         # Shared React components
│   │   ├── store/              # Zustand state slices
│   │   └── types/              # Shared TypeScript types
│   ├── public/                 # Static assets, manifest.json
│   ├── vite.config.ts          # Multi-entry Vite config
│   └── package.json
│
└── veridict-backend/           # Python API server
    ├── app/
    │   ├── main.py             # FastAPI application factory
    │   ├── routers/            # Route handlers
    │   ├── services/           # Business logic
    │   ├── providers/          # LLM + search provider implementations
    │   ├── schemas/            # Pydantic request/response models
    │   ├── models/             # SQLAlchemy ORM models
    │   └── core/               # Config, database, dependencies
    ├── tests/
    ├── requirements.txt
    └── .env.example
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

1. Start the backend: `uvicorn app.main:app --reload` (auto-reloads on Python file changes).
2. Start the extension build watcher: `npm run dev` in `veridict-extension/`.
3. After any change to background or content scripts, click **Update** on the extension card in `chrome://extensions` to reload the service worker.
4. Side panel changes hot-reload automatically via Vite's dev server (the side panel is served as a regular web page in dev mode).
5. Run backend tests: `pytest` from `veridict-backend/`.
6. Lint the extension: `npm run lint` (ESLint + TypeScript compiler check).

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
