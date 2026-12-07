# Movie Buddy — System Architecture

> Architecture derived from [problemStatement.md](file:///c:/Users/Sneha/Desktop/Ragverse/docs/problemStatement.md), split into **Offline Ingestion** and **Online Retrieval**, using **100% free, open-source, and free-tier tools** within Render's **512 MB RAM** budget.

---

## 1. High-Level Overview

Movie Buddy separates heavy data parsing and embedding generation (**Offline Ingestion**) from low-latency user query handling (**Online Retrieval**). This keeps the deployed Render free-tier web service lightweight, fast (target **< 5 seconds** warm response), and strictly grounded in `Data/movie_buddy_starter_3000.xlsx`.

```mermaid
flowchart LR
    subgraph OFFLINE["Offline Ingestion (Build / Local)"]
        XLSX["Excel Workbook<br/>movie_buddy_starter_3000.xlsx"] --> CLEAN["Load, Clean & Join<br/>pandas + openpyxl"]
        CLEAN --> EMBED_OFF["Embed search_text<br/>FastEmbed ONNX<br/>BAAI/bge-small-en-v1.5"]
        EMBED_OFF --> CHROMA_STORE[("ChromaDB<br/>Persistent Vector Store")]
        CLEAN --> META_STORE[("Title & Availability Store<br/>JSON / SQLite / Chroma Metadata")]
    end

    subgraph ONLINE["Online Retrieval (Render Free Web Service - 512 MB RAM)"]
        UI["Web UI<br/>Chat + Vibe DNA + Cards<br/>+ Unique Feature Controls"] --> GUARD_IN["Input Guardrails<br/>Piracy / Off-Topic / Injection"]
        GUARD_IN --> PARSER["Query Understanding<br/>Groq Free Tier"]
        PARSER --> EMBED_ON["Query Embedding<br/>FastEmbed ONNX"]
        EMBED_ON --> RETRIEVE["Hybrid Retrieval<br/>ChromaDB + Metadata Filters<br/>+ Comfort Filter"]
        CHROMA_STORE --> RETRIEVE
        META_STORE --> RETRIEVE
        RETRIEVE --> GEN["Grounded Response &<br/>Vibe DNA Generator<br/>Groq Free Tier"]
        GEN --> UI
    end
```

---

## 2. Part 1: Offline Ingestion Pipeline

Offline ingestion runs once (locally or during the build step) whenever the dataset snapshot updates (`data_as_of = 2026-11-21`). It transforms the raw Excel sheets into a clean, query-ready persistent vector database and metadata store.

### 2.1 Offline Ingestion Flow

```mermaid
flowchart TD
    SRC["Data/movie_buddy_starter_3000.xlsx<br/>4 Sheets"] --> S1["Read Titles Sheet<br/>3,000 rows: 2,477 Movies, 523 Series"]
    SRC --> S2["Read Where to watch Sheet<br/>8,886 rows: region = IN"]

    S1 --> N1["Normalize Titles<br/>Trim certification_in: 'UA ' to 'UA'<br/>Empty certification_in to 'Unknown'<br/>Cast numeric year, runtime, seasons, rating"]
    S2 --> N2["Normalize Availability<br/>Use platform_group for filters<br/>Group by title_id with<br/>platform_group, access_type, as_of"]

    N1 --> JOIN["Join on title_id<br/>Attach India Streaming Options"]
    N2 --> JOIN

    JOIN --> DOC["Prepare Index Records<br/>Document = search_text<br/>Metadata = filterable fields<br/>Payload = full display fields"]

    DOC --> FE["FastEmbed ONNX<br/>BAAI/bge-small-en-v1.5<br/>384-dim embeddings"]
    FE --> DB[("Persistent ChromaDB<br/>Collection: movie_buddy_titles")]
    JOIN --> LOOKUP[("Fast Lookup Index<br/>title_id map for Compare,<br/>Surprise Me & More Like This")]
```

### 2.2 Offline Components & Responsibilities

| Stage | Tool (Free) | Input | Output / Rules |
|---|---|---|---|
| **1. Sheet Extraction** | `openpyxl` / `pandas` | `Titles`, `Where to watch` | DataFrames for 3,000 titles and 8,886 availability rows. |
| **2. Normalization** | Python 3.11 | Raw columns | Strip whitespace (`'UA '` → `'UA'`); map empty `certification_in` (1,226 rows) to `'Unknown'`; cast `release_year`, `runtime_min`, `seasons`, `episodes`, `vote_count` cleanly. |
| **3. Availability Join** | `pandas` | `Where to watch` grouped by `title_id` | Each title receives structured `(platform_group, access_type, as_of)` records. **Always use `platform_group`** (not raw `platform`) for filtering. |
| **4. Document Prep** | Python 3.11 | Joined records | Embedding input is `search_text`. Attach filterable metadata (`type`, `language`, `industry`, `release_year`, `era`, `runtime_min`, `length_bucket`, `binge_hours`, `certification_in`, `intensity`, `watch_with`, `content_notes`, `free_to_watch`, `rating`, `popularity`). |
| **5. Embedding** | `FastEmbed` (`BAAI/bge-small-en-v1.5`, ONNX) | `search_text` | 384-dimensional normalized vectors computed on CPU with no PyTorch dependency. |
| **6. Persistence** | `ChromaDB` (local persistent) | Vectors + metadata + documents | Saved to disk (e.g., `./chroma_db/`) so the web server loads it directly at startup. |

---

## 3. Part 2: Online Retrieval & Generation Pipeline

Online retrieval handles live user messages, unique feature controls, guardrails, hybrid search, zero-match relaxation, and grounded response generation.

### 3.1 Online Retrieval & Guardrail Flow

```mermaid
flowchart TD
    REQ["User Message / UI Action"] --> G1{"Input Guardrail Check<br/>Piracy, Off-Topic,<br/>or Prompt Injection?"}
    G1 -- "Piracy Request" --> R_PIR["Refuse Piracy<br/>Suggest Legal Platforms<br/>in India"]
    G1 -- "Off-Topic" --> R_OFF["Polite Decline<br/>Redirect to Movie/Series<br/>Discovery"]
    G1 -- "Prompt Injection" --> R_INJ["Ignore Override<br/>Enforce Dataset-Only Rules"]

    G1 -- "Valid Query" --> ROUTE{"Feature / Intent Router"}

    ROUTE -- "Surprise Me" --> SURP["Random Sample from<br/>Filtered Dataset"]
    ROUTE -- "Compare Picks" --> COMP["Fetch up to 3 title_ids<br/>Build Side-by-Side Table"]
    ROUTE -- "More Like This" --> MLT["Lookup Seed Title Embedding<br/>Query ChromaDB Neighbors"]
    ROUTE -- "Standard / Vibe Mixer /<br/>Friend Group / Watch-Time" --> PARSE["Extract Filters & Vibe<br/>Groq Free Tier"]

    PARSE --> Q_EMB["Embed Vibe Query<br/>FastEmbed ONNX"]
    Q_EMB --> HYBRID["ChromaDB Semantic Search<br/>+ Metadata Filters"]
    MLT --> HYBRID

    HYBRID --> COMFORT["Apply Content Comfort Filter<br/>Exclude content_notes<br/>Treat Unknown cert cautiously"]
    COMFORT --> CHECK{"Results >= 1?"}

    CHECK -- "No (0 matches)" --> RELAX["Analyze Strict Constraints<br/>Suggest Filters to Relax"]
    CHECK -- "Yes (1 to 5)" --> GEN["Groq Free Tier Generation<br/>Vibe DNA + Spoiler-Free<br/>Why It Matches"]

    SURP --> GEN
    GEN --> OUT_GUARD["Output Grounding Check<br/>Verify title_id, rating, platform,<br/>as_of, and tmdb_url"]
    OUT_GUARD --> RESP["Render Cards + Vibe DNA<br/>+ TMDB/JustWatch Footer"]
    RELAX --> RESP
    COMP --> RESP
```

### 3.2 Request Sequence Diagram

```mermaid
sequenceDiagram
    participant U as "User (Browser)"
    participant UI as "Web UI (Render)"
    participant G as "Guardrails"
    participant LLM as "Groq Free Tier"
    participant FE as "FastEmbed (ONNX)"
    participant DB as "ChromaDB + Lookup"

    U->>UI: "Send query or click feature control"
    UI->>G: "Check piracy, off-topic, prompt injection"
    alt "Blocked by Guardrail"
        G-->>UI: "Safe refusal / legal platform redirect"
        UI-->>U: "Display guardrail response"
    else "Allowed"
        G->>LLM: "Extract structured filters + vibe summary"
        LLM-->>G: "JSON filters + vibe query + Vibe DNA"
        G->>FE: "Encode vibe query (384-dim)"
        FE-->>G: "Query vector"
        G->>DB: "Vector search + metadata & comfort filters"
        DB-->>G: "Top matching titles (up to 5) + Where to watch"
        alt "0 Matches"
            G-->>UI: "Suggest specific filters to relax"
        else "1 to 5 Matches"
            G->>LLM: "Generate spoiler-free Why It Matches + Vibe DNA"
            LLM-->>G: "Grounded explanations (dataset-only)"
            G-->>UI: "Cards with tmdb_url & as_of = 2026-11-21"
        end
        UI-->>U: "Render Recommendation Cards + Footer"
    end
```

### 3.3 How Each Unique Feature Maps to Online Retrieval

1. **Vibe DNA:** Maintained in session state (no login/DB persistence) by combining extracted moods, themes, intensity, language, and watch-with preferences into a concise user profile badge.
2. **Vibe Mixer:** Merges 2+ selected moods/genres into a combined semantic query string (e.g., `"Comedy and Mystery, witty whodunit"`) and optional genre/mood metadata filters.
3. **Friend Group Pick:** Accepts multiple preference sets, intersects hard constraints (e.g., shared `platform_group`, `certification_in` ceiling, `language`), and averages/combines semantic vibe terms to rank compromise picks (`watch_with = Friends` boosted).
4. **Watch-Time Match:** Translates available minutes/hours into `runtime_min <= budget` (for movies) or `binge_hours <= budget` / episode length filters (for series).
5. **Surprise Me:** Bypasses semantic ranking and samples randomly from the filtered candidate pool (respecting any active language, platform, or comfort filters).
6. **More Like This:** Resolves the referenced title in the dataset and queries `ChromaDB` using that title's stored embedding/metadata (excluding the seed title itself).
7. **Content Comfort Filter:** Filters out any candidate whose `content_notes` contain user-excluded tags (`Violence`, `Gore`, `Sexual content`, `Drugs`, `Suicide or self harm`, `Strong language`, `Adults only (A)`). When strict family-safe (`U`) is requested, titles with `certification_in = Unknown` are excluded or flagged rather than assumed safe.
8. **Compare Picks:** Looks up up to 3 selected `title_id` records directly from the local lookup store and renders a side-by-side comparison table (runtime/binge hours, rating, mood, intensity, certificate, platforms, access types).

---

## 4. Resource Budget & Deployment Constraints (Render Free Tier)

| Constraint | Target | Architectural Mitigation |
|---|---|---|
| **RAM Limit** | **<= 512 MB** | Pre-compute embeddings offline; load `FastEmbed` ONNX (`BAAI/bge-small-en-v1.5`, ~130 MB) and `ChromaDB` once as app-level singletons; avoid PyTorch/TensorFlow. |
| **Warm Latency** | **< 5 seconds** | Keep `ChromaDB` local on disk, use small `top_k` (e.g., 15 candidates narrowed to top 5), and use `Groq` free tier for fast LLM inference. |
| **Zero Cost** | **\$0 / month** | Python 3.11, `FastEmbed` (MIT), `ChromaDB` (Apache 2.0), `Groq` free tier, `Render` free web service. |
| **Secrets** | **No leaks** | Store `GROQ_API_KEY` in `.env` locally (`.gitignore`d) and in Render environment variables. |
| **Attribution** | **Mandatory** | Always render the TMDB + JustWatch footer and `tmdb_url` + `as_of` (`2026-11-21`) on every card. |

