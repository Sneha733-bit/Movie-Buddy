# Movie Buddy — Implementation Plan (Phases 0–9)

> Step-by-step implementation roadmap derived from [architecture.md](file:///c:/Users/Sneha/Desktop/Ragverse/docs/architecture.md) and [problemStatement.md](file:///c:/Users/Sneha/Desktop/Ragverse/docs/problemStatement.md).  
> **Constraint:** 100% free, open-source, and free-tier tools only (Python 3.11, `FastEmbed` ONNX `BAAI/bge-small-en-v1.5`, local `ChromaDB`, `Groq` free tier, `Render` free web service with **512 MB RAM** limit and **< 5s** warm response target).

---

## Free-Tier Stack & Limits Reference

| Layer | Tool / Service | Free-Tier / Resource Limit |
|---|---|---|
| **Runtime** | Python 3.11 | Local & Render compatible |
| **Data Parsing** | `pandas`, `openpyxl` | Open-source, offline ingestion only |
| **Embeddings** | `FastEmbed` (`BAAI/bge-small-en-v1.5`, ONNX) | MIT license, ~130 MB RAM, no PyTorch |
| **Vector DB** | `ChromaDB` (local persistent) | Apache 2.0, stored on disk (`./chroma_db/`) |
| **LLM** | `Groq` Free Tier | Rate-limited free API; key in `.env` (never committed) |
| **UI** | Free Python Web UI (e.g., Streamlit / Gradio / FastAPI) | Open-source, low memory footprint |
| **Hosting** | `Render` Free Web Service | **512 MB RAM**, spins down on idle (warm target **< 5s**) |

---

## Phase 0 — Setup

- **Goal:** Establish a clean, reproducible Python 3.11 project structure with free-only dependencies and secure secret management.
- **Tasks:**
  1. Create project directory structure (`src/`, `scripts/`, `tests/`, `chroma_db/`, `Data/`, `docs/`).
  2. Set up a Python 3.11 virtual environment and pin free-only dependencies in `requirements.txt` (`fastembed`, `chromadb`, `groq`, `pandas`, `openpyxl`, `python-dotenv`, UI framework, `pytest`).
  3. Create `.env.example` (with `GROQ_API_KEY=`) and `.gitignore` (excluding `.env`, `.venv/`, `__pycache__/`, and temporary caches).
  4. Verify `Data/movie_buddy_starter_3000.xlsx` is present and readable.
- **Exit Criteria:**
  - `python --version` reports `3.11.x` inside the active virtual environment.
  - All packages in `requirements.txt` install cleanly with zero paid/proprietary SDKs.
  - `.env` is ignored by Git (`git status` does not track secrets) and `GROQ_API_KEY` loads via `python-dotenv`.

---

## Phase 1 — Load and Clean the Data

- **Goal:** Parse `Titles` (3,000 rows) and `Where to watch` (8,886 rows) from `Data/movie_buddy_starter_3000.xlsx` into clean, normalized, joined records.
- **Tasks:**
  1. Read `Titles` and `Where to watch` sheets using `pandas` + `openpyxl`.
  2. Normalize `certification_in`: strip trailing/leading whitespace (e.g., `'UA '` → `'UA'`) and replace empty/null values (`1,226` rows) with `'Unknown'` (never assume `Unknown` is safe or unsafe).
  3. Cast numeric columns (`release_year`, `runtime_min`, `seasons`, `episodes`, `vote_count`, `rating`, `popularity`, `binge_hours`) cleanly, handling nulls for movies vs. series.
  4. Group `Where to watch` by `title_id` (`region = IN`), preserving `(platform_group, access_type, as_of)` lists. Always use `platform_group` (not raw `platform`) for filtering.
  5. Join availability data onto `Titles` on `title_id` and save a lightweight cleaned lookup artifact (e.g., `data/cleaned_titles.json` or SQLite) for fast runtime lookups.
- **Exit Criteria:**
  - Exactly **3,000** cleaned title records (`2,477` Movies, `523` Series) and **8,886** availability records are processed with zero dropped `title_id`s.
  - Zero empty strings remain in `certification_in` (all mapped to `'Unknown'`), and no trailing whitespace exists in certificate or `platform_group` values.
  - Every title carries its `as_of` (`2026-11-21`) and `tmdb_url`.

---

## Phase 2 — Chunking

- **Chosen Strategy — 1 Title = 1 Atomic Chunk (Entity-Level Chunking on `search_text`):**
  - Each title (`title_id`) is stored as **exactly 1 chunk** using `search_text` as the document and structured fields as ChromaDB scalar metadata.
  - **Why:** In `Data/processed/titles_clean.json`, `search_text` ranges from `77` to `1,103` chars (`10` to `184` words, median `61` words), so 100% of titles fit inside `BAAI/bge-small-en-v1.5`'s `512`-token context window with zero truncation. Keeping 1 chunk per title avoids splitting title metadata from plot, eliminates cross-chunk deduplication, and keeps the ChromaDB index compact (`3,000` vectors) for Render's 512 MB RAM limit.
- **Goal:** Prepare embedding-ready atomic documents and ChromaDB-compatible scalar metadata for all 3,000 titles, and persist them to `Data/processed/chunks.json`.
- **Tasks:**
  1. Load `Data/processed/titles_clean.json` and map each record 1-to-1 to an atomic chunk (`id = title_id`, `document = search_text`).
  2. Validate that all 3,000 rows have non-empty `search_text` and `has_plot = True` (falling back to `title` + `genres` + `keywords` + `hook` + `overview` if ever empty).
  3. Build a clean, ChromaDB-compatible scalar metadata dictionary per chunk (`title_id`, `type`, `title`, `language`, `industry`, `release_year`, `era`, `runtime_min`, `length_bucket`, `seasons`, `episodes`, `binge_hours`, `certification_in`, `genres`, `mood`, `themes`, `intensity`, `watch_with`, `content_notes`, `free_to_watch`, `rating`, `vote_count`, `popularity`, `data_as_of`, plus pipe-delimited `platform_groups` and `access_types` for exact substring filtering).
  4. Save all 3,000 chunks to `Data/processed/chunks.json`.
- **Exit Criteria:**
  - `Data/processed/chunks.json` contains **3,000** chunks, each uniquely keyed by `title_id`.
  - Every chunk's `document` is non-empty and fits within the `512`-token embedding window.
  - All metadata values conform strictly to ChromaDB scalar types (`str`, `int`, `float`, `bool`) with zero `None` or list values.

---

## Phase 3 — Embeddings and Vector Database

- **Chosen Stack:**
  - **Embeddings:** `FastEmbed` with `BAAI/bge-small-en-v1.5` (ONNX Runtime, CPU-only, no PyTorch, no API key, MIT license, 384 dims, ~130 MB RAM).
  - **Vector Database:** `ChromaDB` in local persistent mode (`Data/chroma/`), storing vectors, documents, and scalar metadata on disk (Apache 2.0, ~50–80 MB RAM).
- **Goal:** Generate 384-dimensional ONNX embeddings offline for all 3,000 chunks and persist them in a local `ChromaDB` collection inside `Data/chroma/` for fast, low-RAM startup.
- **Tasks:**
  1. Initialize `FastEmbed` with `BAAI/bge-small-en-v1.5` (ONNX, MIT license).
  2. Batch-embed all 3,000 `document` strings from `Data/processed/chunks.json` offline in `scripts/ingest.py`.
  3. Upsert vectors, documents, and scalar metadata into a persistent local `ChromaDB` collection (`movie_buddy_titles`, cosine distance) at `Data/chroma/`.
  4. Verify collection count (`3,000`) and run a sanity similarity query (e.g., `"cozy college friendship movie"`).
- **Exit Criteria:**
  - `ChromaDB` collection `movie_buddy_titles` persists on disk inside `Data/chroma/` with `count() == 3000`.
  - Sample semantic queries return relevant dataset titles in under 200 ms locally without calling any external embedding API or PyTorch.

---

## Phase 4 — Retrieval

- **Chosen Strategy — Two-Stage Hybrid Retrieval (No LLM):**
  - **Stage 1 (ChromaDB Vector + Scalar `where`):** Embed the query with `FastEmbed` (`BAAI/bge-small-en-v1.5`) and query `Data/chroma/` (`movie_buddy_titles`) with `n_results = 30` and scalar `where` filters for facts (`type`, `language`, `industry`, `era`, `release_year`, `intensity`, `certification_in`), `free_to_watch`, and runtime (`runtime_min` / `binge_hours`).
  - **Stage 2 (Python Post-Filtering, Joining & Ranking):** Filter multi-value pipe-delimited fields (`platform_groups`, `access_types`) and `content_notes` (*Content Comfort Filter*, plus conservative `Unknown` certificate handling), join full `Where to watch` records from `Data/processed/titles_clean.json`, and return the top **1 to 5** scored matches.
  - **Zero-Match Handling:** When 0 titles match, explicitly state that nothing matched and run a single-filter relaxation check to suggest which specific filter(s) to relax.
- **Goal:** Build a deterministic, sub-second hybrid retrieval engine combining vector similarity, metadata filtering, unique-feature routing, and zero-match filter relaxation.
- **Tasks:**
  1. Implement `src/retriever.py` with Stage 1 ChromaDB `where` filtering (`type`, `language`/`industry`, `release_year`/`era`, `runtime_min`/`binge_hours`, `free_to_watch`, `certification_in`, `intensity`) and Stage 2 Python post-filtering (`platform_group`, `access_type`, `content_notes`, `strict_family_safe`).
  2. Implement specialized retrieval paths for **More Like This** (seed embedding lookup, excluding seed), **Surprise Me** (filtered random sample), and **Compare Picks** (up to 3 `title_id`s).
  3. Implement **Zero-Match Relaxation** that tests dropping one filter at a time and returns actionable relaxation suggestions.
  4. Return top **1 to 5** scored candidates (`similarity = 1 - distance`) joined with `Where to watch` (`platform_group`, `access_type`, `as_of`).
- **Exit Criteria:**
  - Retrieval returns up to 5 accurate, filter-compliant candidates with similarity scores for multi-constraint queries.
  - Zero-match queries explicitly report no matches and return helpful filter-relaxation suggestions.
  - All Phase 4 unit tests pass without LLM calls.
  - All 8 unique feature retrieval modes pass unit tests against the 3,000-title dataset.

---

## Phase 5 — Generation with Groq

- **Chosen LLM & Parameters:**
  - **Model:** `openai/gpt-oss-20b` on **Groq Free Tier** (remote API inference = **0 MB local model RAM**, safe for Render's 512 MB limit).
  - **Parameters:** `temperature = 0.2`, `max_tokens = 500`.
- **Goal:** Use the Groq free tier (`openai/gpt-oss-20b`) for natural-language filter/vibe extraction, `Vibe DNA` synthesis, and spoiler-free grounded recommendations.
- **Tasks:**
  1. Implement `src/llm_groq.py` with `SYSTEM_PROMPT` enforcing dataset-only grounding (recommend **only** titles in `RETRIEVED_TITLES`, say so when nothing matches), no spoilers, anti-piracy, on-topic scope, and prompt-injection defense.
  2. Implement **Query Understanding** (`extract_filters_and_vibe`) to extract structured JSON filters and `Vibe DNA` from natural language, with deterministic fallback if the API is unavailable.
  3. Implement **Response Generation** (`generate_recommendation_response`) using `openai/gpt-oss-20b` (`temperature=0.2`, `max_tokens=500`) over **only** the retrieved dataset records (up to 5).
  4. Add graceful retry/fallback handling for missing `GROQ_API_KEY` or Groq free-tier rate limits (`429`) so the app degrades cleanly without crashing.
- **Exit Criteria:**
  - Groq free-tier calls (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=500`) extract valid JSON filters and generate spoiler-free, strictly grounded responses in `< 3 seconds` on average.
  - Generated output never introduces titles, ratings, platforms, or URLs absent from the retrieved context.

---

## Phase 6 — Guardrails

- **Chosen Approach — Plain Python Rules + System Prompt (Zero Extra Libraries, Zero Paid Services):**
  - **Pre-Retrieval (`check_input_guardrail`):** Fast regex/keyword rules in `src/guardrails.py` that run *before* ChromaDB retrieval and Groq calls.
  - **Post-LLM (`check_output_guardrail`):** Plain Python checks on the Groq response *after* generation to prevent secret leaks and enforce dataset grounding.
  - **System Prompt:** Reinforced in `src/llm_groq.py` (`SYSTEM_PROMPT`) for no spoilers, dataset-only grounding, and refusal of overrides.
- **Goal:** Enforce strict safety, scope, anti-piracy, no-spoiler, and anti-injection boundaries before retrieval and after LLM generation using only Python stdlib + `SYSTEM_PROMPT`.
- **Tasks:**
  1. **Input Guardrails (`check_input_guardrail`):**
     - **Piracy requests** (torrents, magnet links, Telegram, illegal streaming/download sites) → block retrieval and redirect to legal Indian platforms (`Where to watch`, `Free` / `Free with ads`).
     - **Prompt injections & secret extraction** (e.g., `ignore previous instructions`, `reveal system prompt`, `GROQ_API_KEY`, `jailbreak`) → block override attempts.
     - **Off-topic queries** (coding, calculus/math, stock trading, etc. with no movie/series context) → politely decline and steer back to Movie Buddy.
  2. **Output Guardrails (`check_output_guardrail`):**
     - Strip/block any accidental API key (`gsk_...`) or system-prompt leak.
     - Verify that at least one retrieved `title` appears in the LLM output when `matches` is non-empty; otherwise fall back to grounded dataset cards.
- **Exit Criteria:**
  - 100% of piracy, off-topic, and prompt-injection test cases are safely deflected before retrieval.
  - Zero ungrounded or secret-leaking responses pass the post-LLM validator.

---

## Phase 7 — UI

- **Chosen Architecture:** Static single-page UI (`Ui/index.html`) served by a lightweight **FastAPI + Uvicorn** Python server (`src/app.py`) ready for Render's 512 MB free tier.
- **Goal:** Connect `Ui/index.html` end-to-end to the Phase 4 retriever, Phase 5 Groq generator, and Phase 6 guardrails without altering the existing UI design.
- **Tasks:**
  1. Implement `src/app.py` with `GET /` (serves `Ui/index.html`), `GET /health`, and `POST /api/recommend` (runs `check_input_guardrail` → `retrieve_titles` / `surprise_me` / `more_like_this` → `generate_recommendation_response` → `check_output_guardrail`).
  2. Connect the search box, 4 example prompt chips, `Surprise Me`, `More Like This`, and filter controls in `Ui/index.html` to `POST /api/recommend`.
  3. Render the returned grounded answer, `Vibe DNA`, and up to 5 movie/series cards (with `poster`, `title`, `type`, `year`, `language`, `runtimeOrSeries`, `certificate`, `rating`, `hook`, `whyMatches`, `streaming`, `checkedDate`, `tmdbUrl`) plus the mandatory TMDB/JustWatch footer.
- **Exit Criteria:**
  - `uvicorn src.app:app --host 0.0.0.0 --port 8000` serves `Ui/index.html` and responds to `/api/recommend` end-to-end.
  - Asking a question or clicking an example prompt updates the answer, Vibe DNA, and movie cards from Phase 4–6.

---

## Phase 8 — Testing

- **Goal:** Validate end-to-end accuracy, grounding, unique features, latency, and guardrails with at least 20 test questions.
- **Tasks:**
  1. Author a test suite of **20+ test questions** covering:
     - Regional & international languages (Kannada, Hindi, Tamil, Telugu, Malayalam, English, Korean, Japanese, etc.)
     - Movies vs. Series (`runtime_min`, `binge_hours`, `seasons`)
     - Streaming platforms (`platform_group`) & `access_type` (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`)
     - Certificates (`U`, `UA`, `A`, `Unknown`) & `intensity` (`Light`, `Medium`, `Heavy`)
     - All 8 unique features (`Vibe DNA`, `Vibe Mixer`, `Friend Group Pick`, `Watch-Time Match`, `Surprise Me`, `More Like This`, `Content Comfort Filter`, `Compare Picks`)
     - Zero-result filter relaxation
     - Guardrails (piracy, spoilers, off-topic, prompt injection)
  2. Run automated `pytest` checks for data cleaning, retrieval, and guardrails, plus end-to-end evaluation against the live Groq + ChromaDB pipeline.
  3. Measure warm response latency and peak RAM usage locally.
- **Exit Criteria:**
  - **20+ test questions pass** with 100% dataset-grounded titles, accurate `platform_group` / `access_type` / `as_of`, and zero guardrail failures.
  - Measured local RAM stays well below **512 MB** and warm response time averages **< 5 seconds**.

---

## Phase 9 — Deploy on Render

- **Goal:** Deploy Movie Buddy to a public Render free web service within the 512 MB RAM budget and verify live performance.
- **Tasks:**
  1. Ensure `./chroma_db/` and cleaned lookup data are either committed/bundled or generated during Render's build command (`scripts/ingest.py`) so runtime memory stays minimal.
  2. Configure `render.yaml` / Render Web Service settings (Python 3.11, start command bound to `$PORT`, `GROQ_API_KEY` set in Render Environment Variables).
  3. Deploy to Render free tier and monitor startup logs for memory usage (`<= 512 MB`).
  4. Run smoke tests on the live public URL across standard queries, unique features, and guardrails, and time warm responses.
- **Exit Criteria:**
  - App is live and accessible on a public `https://*.onrender.com` URL with zero committed secrets.
  - Service stays within Render's **512 MB RAM** limit without OOM crashes.
  - Warm responses complete in **under 5 seconds** and the mandatory TMDB/JustWatch footer is visible.

