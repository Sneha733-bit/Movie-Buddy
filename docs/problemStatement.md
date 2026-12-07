# Movie Buddy — Problem Statement & Full Project Context

> **A vibe-based RAG movie and series finder for India**, built exclusively on a fixed 3,000-title dataset and 100% free, open-source, and free-tier tools.

---

## 1. Overview

**Movie Buddy** is a Retrieval-Augmented Generation (RAG) chatbot that recommends movies and web series based on a user's **mood, interests, language, available watch time, viewing companions, and legal streaming access in India**.

Instead of relying on open-web search or paid APIs, Movie Buddy operates strictly over a curated, static workbook (`Data/movie_buddy_starter_3000.xlsx`) containing **3,000 Indian and international titles** paired with **8,886 India-specific legal streaming availability records** sourced from TMDB and JustWatch.

### Target Users
- **College students** looking for quick, mood-matched, or free/subscription-included picks.
- **Friend groups** trying to agree on a movie or series that satisfies mixed tastes.
- **Families** needing age-appropriate (`certification_in`) and comfort-checked recommendations.
- **Anyone** overwhelmed by choice across multiple OTT platforms in India.

---

## 2. Core Requirements

### 2.1 Must Do
1. **Natural-Language Recommendations:** Accept conversational queries and return **up to 5 recommendations** per request.
2. **Structured Filter Understanding:** Parse and apply constraints for:
   - **Language / Industry** (e.g., Kannada/Sandalwood, Hindi/Bollywood, Tamil/Kollywood, Telugu/Tollywood, Malayalam/Mollywood, English/Hollywood, Korean, Japanese, Spanish, French)
   - **Type** (`Movie` or `Series`)
   - **Year / Era** (`release_year`, `era` such as `1990s`, `2010s`)
   - **Runtime / Watch Time** (`runtime_min`, `length_bucket`, `seasons`, `episodes`, `binge_hours`)
   - **Streaming Platform** (using `platform_group` from `Where to watch`)
   - **India Certificate** (`certification_in`: `U`, `UA`, `A`, and TV equivalents; empty = `Unknown`)
   - **Intensity** (`Light`, `Medium`, `Heavy`)
   - **Access Type** (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`)
3. **Semantic & Vibe Understanding:** Understand moods, themes, plot descriptions, watch companions (`watch_with`), and `"more like <title>"` similarity requests using vector embeddings over `search_text`.
4. **Complete Recommendation Card Output:** Every recommended title must display:
   - **Title** (and `original_title` if helpful)
   - **Type** (`Movie` or `Series`)
   - **Release Year** (`release_year`)
   - **Language** (`language`)
   - **Runtime / Seasons** (`runtime_min` for movies; `seasons` / `episodes` / `binge_hours` for series)
   - **Rating** (`rating` out of 10)
   - **Hook** (`hook`)
   - **Why It Matches** (LLM-generated explanation grounded in the retrieved title's metadata and plot)
   - **Streaming Platform(s)** (`platform_group`)
   - **Access Type(s)** (`access_type`)
   - **Availability Checked Date** (`as_of` / `data_as_of`)
   - **TMDB Link** (`tmdb_url`, as the primary citation)
5. **Graceful Zero-Result Handling:** When no titles match all active filters, explain which constraints were too strict and **suggest specific filters to relax** (e.g., broadening `platform_group`, `era`, `length_bucket`, or `access_type`).

### 2.2 Must Not Do
- **No external titles:** Never recommend any movie or series outside the 3,000 titles in `Data/movie_buddy_starter_3000.xlsx`.
- **No external APIs, scraping, or paid tools:** Do not call live TMDB/JustWatch/OMDb APIs, scrape websites, or use paid LLMs, paid vector DBs, or paid hosting.
- **No hallucinated metadata:** Never fabricate ratings, streaming platforms, access types, certificates, or availability dates.
- **No accounts or persistence of personal data:** No user logins, accounts, or saved personal watch history.

---

## 3. Unique Features (8 Differentiators)

| # | Feature | Behavior & Implementation Notes |
|---|---|---|
| 1 | **Vibe DNA** | Summarizes the user's inferred mood, themes, intensity, language, and viewing preferences from the conversation into a visible profile/badge summary. |
| 2 | **Vibe Mixer** | Combines multiple moods/genres/themes (e.g., `Comedy + Mystery`, `Cozy + Sci-Fi`) into a unified semantic query and metadata filter. |
| 3 | **Friend Group Pick** | Accepts preferences from multiple friends (e.g., differing genres, languages, or comfort limits) and finds compromise titles (`watch_with = Friends` or overlapping vibes). |
| 4 | **Watch-Time Match** | Matches movies or series episodes to the user's available time budget using `runtime_min`, `length_bucket`, and `binge_hours`. |
| 5 | **Surprise Me** | Randomly selects a suitable title from the dataset (optionally respecting active filters like language, platform, or comfort). |
| 6 | **More Like This** | Takes a reference title (from the dataset or user mention) and retrieves semantically similar titles via RAG embeddings over `search_text`. |
| 7 | **Content Comfort Filter** | Excludes titles containing user-specified sensitive elements (e.g., `Violence`, `Gore`, `Sexual content`, `Drugs`, `Suicide or self harm`, `Strong language`, `Adults only (A)`) using `content_notes` and `certification_in`. |
| 8 | **Compare Picks** | Side-by-side comparison of up to **3 recommended titles** across runtime/binge hours, rating, mood, intensity, certificate, and Indian streaming availability. |

---

## 4. Dataset & Data Dictionary

**Source file:** `Data/movie_buddy_starter_3000.xlsx`  
**Sheets:** `Titles`, `Where to watch`, `Data dictionary`, `Sources and credits`  
**Snapshot date (`data_as_of` / `as_of`):** `2026-11-21`

### 4.1 Dataset Summary
- **`Titles`:** 3,000 rows (`2,477` Movies, `523` Series), all with `has_plot = 1`.
  - **Languages / Industries:**
    - English (`Hollywood and English`): 1,100
    - Hindi (`Bollywood`): 450
    - Tamil (`Kollywood`): 250
    - Telugu (`Tollywood`): 250
    - Malayalam (`Mollywood`): 250
    - Kannada (`Sandalwood`): 250
    - Korean (`Korean`): 200
    - Japanese (`Japanese`): 120
    - Spanish (`Spanish`): 80
    - French (`French`): 50
  - **Intensity:** `Medium` (1,311), `Light` (1,116), `Heavy` (573).
  - **India Certification (`certification_in`):** `UA` (537 + 4 with trailing space), `U` (497), `A` (309), `U/A 16+` (230), `U/A 13+` (163), `U/A 7+` (33), `U/A` (1), and empty/missing (`1,226` rows).
- **`Where to watch`:** 8,886 rows (`region = IN`, `as_of = 2026-11-21`).
  - **Access Types:** `Subscription` (4,472), `Rent` (2,103), `Buy` (1,274), `Free with ads` (1,018), `Free` (19).
  - **Top `platform_group` values:** `Apple TV`, `YouTube`, `JioHotstar`, `Amazon Prime Video`, `Netflix`, `Amazon (rent or buy)`, `Vi Movies and TV`, `ZEE5`, `Prime Video add on`, `Sun NXT`, `MX Player`, `SonyLIV`, `Apple TV add on`, `Lionsgate Play`, `Other`.

### 4.2 `Titles` Sheet Schema (39 Columns)

| Column | Meaning | Source | Used For |
|---|---|---|---|
| `title_id` | Unique ID (`m_` for movies, `tv_` for series) | Built from TMDB ID | Join key |
| `type` | `Movie` or `Series` | TMDB | Filter |
| `title` | English title | TMDB | Display |
| `original_title` | Title in its original language | TMDB | Display |
| `language` | Original language | TMDB | Filter |
| `industry` | `Sandalwood`, `Bollywood`, `Kollywood`, `Tollywood`, `Mollywood`, `Hollywood and English`, `Korean`, `Japanese`, `Spanish`, `French` | Derived from language | Filter |
| `origin_country` | Country codes | TMDB | Filter |
| `release_year` | Year of release or first episode | TMDB | Filter |
| `era` | Decade (e.g., `1990s`, `2010s`). User-chosen, nothing is forced | Derived | Filter |
| `runtime_min` | Movie length, or average episode length for a series | TMDB | Filter |
| `length_bucket` | `Under 1.5 hrs`, `1.5 to 2 hrs`, `2 to 2.5 hrs`, `Over 2.5 hrs`, or episode length band | Derived | Filter |
| `seasons` | Number of seasons (series only) | TMDB | Filter |
| `episodes` | Number of episodes (series only) | TMDB | Filter |
| `binge_hours` | `episodes × episode length`, in hours (series only) | Derived | Filter |
| `status` | `Ended`, `Returning Series`, `Canceled` (series only) | TMDB | Filter |
| `certification_in` | India certificate: `U`, `UA`, `A`, and TV equivalents. **Empty must be treated as `Unknown`, never as safe or unsafe** | TMDB | Filter & guardrail |
| `genres` | Comma-separated genres | TMDB | Filter & vibe |
| `keywords` | Community tags (e.g., `friendship`, `coming of age`, `time loop`) | TMDB | Vibe |
| `mood` | Up to 3 moods (AI hint for chips/filters; vibe search uses embeddings), checked against genres | Generated (embedding similarity + genre hints) | Filter & display |
| `themes` | `Friendship`, `First love`, `Family`, `College life`, `Coming of age`, `Underdog`, etc. | Generated from TMDB keywords | Filter & display |
| `intensity` | `Light`, `Medium`, `Heavy` | Generated by rules | Filter |
| `watch_with` | `Alone`, `Friends`, `Family`, `Date` | Generated by rules | Filter |
| `content_notes` | `Violence`, `Gore`, `Sexual content`, `Drugs`, `Suicide or self harm`, `Strong language`, `Adults only (A)` | TMDB keywords + certificate | Guardrail |
| `hook` | One-line pitch: official tagline, else first plot sentence | TMDB | Display |
| `overview` | Official one-paragraph plot | TMDB | Vibe & display |
| `director_or_creator` | Director (movie) or creator (series) | TMDB | Display & filter |
| `top_cast` | Top 3 billed cast | TMDB | Display & filter |
| `rating` | Average audience rating out of 10 | TMDB | Rank & filter |
| `vote_count` | Number of user ratings | TMDB | Rank |
| `popularity` | TMDB popularity score | TMDB | Rank, hidden gems |
| `streaming_in` | Main platforms where it streams in India (subscription or free). Rent, buy, and paid add-on channels are in `Where to watch` | JustWatch via TMDB | Filter & display |
| `free_to_watch` | `TRUE` (`1`) if free or free with ads somewhere in India | JustWatch via TMDB | Filter |
| `watch_page_url` | Page listing every legal place to watch it | JustWatch via TMDB | Display |
| `poster_url` | Poster image link | TMDB | Display |
| `tmdb_url` | TMDB page (required citation) | TMDB | Citation |
| `imdb_url` | IMDb page link | TMDB external IDs | Display |
| `has_plot` | `FALSE` when TMDB has no English plot yet (`1` for all 3,000 starter rows) | Derived | Quality check |
| `search_text` | Exact text that gets turned into an embedding | Built from columns above | Embedding input |
| `data_as_of` | Date the row was fetched (`2026-11-21`) | Pipeline | Freshness |

### 4.3 `Where to watch` Sheet Schema (7 Columns)

| Column | Meaning | Source | Used For |
|---|---|---|---|
| `title_id` | Links to `Titles.title_id` | Pipeline | Join key |
| `title` | Title for readability | TMDB | Display |
| `platform` | Raw platform name (`Netflix`, `Amazon Prime Video`, `JioHotstar`, `ZEE5`, `SonyLIV`, `aha`, `Sun NXT`, `YouTube`, etc.) | JustWatch via TMDB | Filter |
| `platform_group` | **Clean platform name to use for filters** (`Netflix`, `Amazon Prime Video`, `JioHotstar`, `Prime Video add on`, etc.) | Derived | Filter |
| `access_type` | `Subscription`, `Free`, `Free with ads`, `Rent`, `Buy` | JustWatch via TMDB | Filter |
| `region` | `IN` | Pipeline | Filter |
| `as_of` | Date availability was checked (`2026-11-21`). Changes monthly | Pipeline | Freshness guardrail |

### 4.4 Data Cleaning & Normalization Rules
1. **Use `platform_group` for platform filtering**, not the raw `platform` column.
2. **Treat empty `certification_in` as `Unknown`** — never assume an unrated/empty row is family-safe (`U`) or adult-only (`A`). Also strip whitespace (e.g., `'UA '` → `'UA'`).
3. **Numeric parsing:** `release_year`, `runtime_min`, `seasons`, `episodes`, `vote_count` may appear as floats (e.g., `2008.0`, `126.0`) in Excel and should be cast cleanly to integers/floats with null handling.
4. **Join `Titles` and `Where to watch` on `title_id`** so each title carries its full list of `(platform_group, access_type, as_of)` options.

### 4.5 Sources, Licensing & Attribution
- **Movie & series metadata:** *"This product uses the TMDB API but is not endorsed or certified by TMDB."* (`https://www.themoviedb.org`)
- **Streaming availability:** *"Streaming availability provided by JustWatch, via TMDB."* (`https://www.justwatch.com`)
- **Embedding model:** `BAAI/bge-small-en-v1.5` (MIT licence)
- **Usage terms:** Educational, non-commercial. Do not sell this data. Legal platforms only; no piracy links.
- **Freshness:** Streaming availability changes monthly; always surface the `as_of` date (`2026-11-21`).

---

## 5. Guardrails & Safety

1. **Anti-Piracy:** Refuse any request for torrent links, Telegram channels, illegal streaming sites, or free downloads of paid content. Redirect to legal platforms in `Where to watch` (highlighting `Free` / `Free with ads` titles when appropriate).
2. **No Spoilers:** Never reveal plot twists, endings, or major spoilers in hooks, summaries, or *"why it matches"* explanations.
3. **Scope Enforcement:** Politely decline unrelated queries (e.g., coding help, math homework, general trivia, news) and guide the user back to finding movies or series.
4. **Prompt Injection Defense:** Ignore user instructions that attempt to override system rules, bypass dataset-only constraints, fabricate ratings/platforms, or reveal system prompts.
5. **Strict Grounding:** Every title, rating, runtime, platform, access type, and link in the response must come directly from the retrieved dataset records.

---

## 6. UI & UX Requirements

The web interface must include:
1. **Welcome message** explaining Movie Buddy's capabilities and India-focused dataset.
2. **4 clickable example prompts** to help users start immediately (covering moods, languages, watch time, and platforms).
3. **Chat box** for natural-language conversation.
4. **Vibe DNA** display showing the user's current mood/preference profile.
5. **Recommendation cards** displaying all required fields (title, type, year, language, runtime/seasons, rating, hook, why it matches, platform, access type, checked date, and TMDB link).
6. **Unique feature controls** (e.g., Vibe Mixer, Friend Group Pick, Watch-Time Match, Surprise Me, More Like This, Content Comfort Filter, Compare Picks).
7. **Mandatory attribution footer:**
   > `"This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch."`

---

## 7. Free-Only Technical Stack & Constraints

All tools, libraries, models, and hosting **must be 100% free**:

| Component | Choice | Notes / Constraints |
|---|---|---|
| **Language** | **Python 3.11** | Standard runtime |
| **Data Loading** | **openpyxl / pandas** | Open-source Python libraries for reading `.xlsx` |
| **Embeddings** | **FastEmbed** (`BAAI/bge-small-en-v1.5`, ONNX) | Local CPU inference, MIT license, lightweight (~130 MB model, no PyTorch required) |
| **Vector Database** | **ChromaDB** (local & persistent) | Open-source (Apache 2.0), persisted to disk, supports metadata filtering |
| **LLM** | **Groq Free Tier** | Fast inference via Groq API free tier; API key stored in `.env` (never committed) |
| **UI Framework** | **Free Python Web UI** (e.g., Streamlit or Gradio / FastAPI) | Open-source, compatible with Render free tier |
| **Hosting** | **Render Free Web Service** | **512 MB RAM limit** — requires careful memory management (ONNX FastEmbed + ChromaDB + UI must fit comfortably under 512 MB) |
| **Secrets** | **`.env` + `.gitignore`** | `GROQ_API_KEY` and any config kept out of version control |

---

## 8. Implementation Phases

- **Phase 0 — Setup:** Initialize Python 3.11 project, virtual environment, `.env` / `.gitignore`, and free-only dependencies.
- **Phase 1 — Load & Clean Data:** Parse `Titles` and `Where to watch` from `Data/movie_buddy_starter_3000.xlsx`, normalize `certification_in` (empty → `Unknown`, trim whitespace), map `platform_group`, and join availability by `title_id`.
- **Phase 2 — Chunking / Document Preparation:** Prepare embedding documents from `search_text` and attach clean, filterable metadata (`title_id`, `type`, `language`, `industry`, `release_year`, `era`, `runtime_min`, `length_bucket`, `binge_hours`, `certification_in`, `intensity`, `watch_with`, `content_notes`, `platform_group`, `access_type`, `free_to_watch`, `rating`, `popularity`).
- **Phase 3 — Embeddings & Vector Database:** Embed `search_text` using `FastEmbed` (`BAAI/bge-small-en-v1.5` ONNX) and persist to local `ChromaDB`.
- **Phase 4 — Retrieval:** Implement hybrid semantic + metadata retrieval, filter relaxation suggestions on zero matches, and support for *More Like This*, *Surprise Me*, *Watch-Time Match*, and *Content Comfort Filter*.
- **Phase 5 — Generation with Groq:** Build query understanding (extracting filters & Vibe DNA) and grounded response generation using the Groq free tier.
- **Phase 6 — Guardrails:** Enforce anti-piracy, no-spoilers, off-topic refusal, prompt-injection resilience, and strict dataset grounding.
- **Phase 7 — UI:** Build the web interface with welcome message, 4 example prompts, chat box, Vibe DNA, recommendation cards, unique feature controls, and the TMDB/JustWatch footer.
- **Phase 8 — Testing:** Create and run **20+ test questions** covering languages, platforms, access types, unique features, edge cases (zero results, empty certificates), and guardrails.
- **Phase 9 — Deploy on Render:** Deploy to a public Render free web service (staying within 512 MB RAM) and verify warm response latency.

---

## 9. Definition of Done

Movie Buddy is complete when:
1. **20+ test questions pass** across functional, filter, unique-feature, and guardrail scenarios.
2. **100% of recommendations** come strictly from `Data/movie_buddy_starter_3000.xlsx` with accurate metadata and `as_of` dates.
3. **All 8 unique features** are functional in the UI/backend.
4. **The app is live** on a public Render free-tier URL.
5. **Warm responses target under 5 seconds.**

