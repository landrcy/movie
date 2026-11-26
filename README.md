# movie — Precision Next-Watch Movie & TV Recommender

Find your exact next movie or TV show to watch across **10,200+ verified titles (8,770+ feature films & 1,440+ TV shows and miniseries, 1920–2026)** — including **725+ 2024–2026 movie releases** and **225+ 2024–2026 TV series** — with live IMDb ratings, real posters & backdrops, directors, showrunners/creators, actors, writers, composers, cinematographers, studios & TV networks, exact season/episode counts, MPAA ratings, and 12-dimension Craft DNA.

Live at: **https://landrcy.github.io/movie/**

## Features
- **Movies + TV Shows Together (or Separately)**: Switch instantaneously between **All**, **Movies**, and **TV Shows** — cross-format taste learning lets movies you love recommend TV shows and vice versa, with dedicated **Series Length** (`1S / Mini`, `2–4S`, `5S+`), **Completed series only**, and **Episode Length** (`≤35m`, `36–55m`, `55m+`) controls when browsing TV.
- **Seen History + Aspect-Weighted Ratings**: Log movies and TV shows you've seen with half-star precision (`0.5★–5.0★`) and tag *what* you loved or disliked about them (*Story & Plot*, *Mind-Bending / Twists*, *Acting & Cast*, *Directing*, *Cinematography*, *Music & Score*, *Pacing & Tension*, *Humor & Wit*, *Emotional Depth*, *Worldbuilding*, *Atmosphere & Vibe*, *Sharp Dialogue*). Checking *Music & Score* boosts that title's composer; checking *Cinematography* boosts its cinematographer & visual matches. Ratings persist under stable IMDb IDs.
- **Multi-Signal Hybrid Engine (`js/recommender.js`)**: Combines TF-IDF semantic theme/synopsis cosine similarity, 12-dimension Craft DNA, a creative collaboration graph (directors, creators, writers, composers, cinematographers, cast, studios & TV networks), pairwise nearest-loved-title matching, Bayesian quality scoring, a continuous **Crowd-Pleasers ↔ Hidden Gems** Discovery Dial, and MMR diversity re-ranking — all computed locally in-browser with explainable match breakdowns.
- **Fine-Tuned Filters**:
  - **Format & TV Controls**: `All / Movies / TV Shows`, `Series Length`, and `Completed series only`
  - **"Looking for something like…"** reference seed movies or TV shows
  - **Directors, Creators, Actors, Composers, Studios & Networks** instant autocomplete (`39,900+` people & `1,370+` studios/networks like HBO, Netflix, Apple TV+, FX, AMC, A24)
  - **Tri-state Genres** (click once to include, twice to exclude)
  - **12 Mood & Vibe Chips** + **12 Craft Priority Chips**
  - **Minimum IMDb Rating**, **MPAA Content Rating (`G` / `PG` / `PG-13` / `R` / `NR`)**, **Release Era** (including a `2024–26` quick preset), **Runtime / Episode Length**, and **Language**
- **Watchlist Night-Picker**: Save movies and shows you want to watch and click **Pick Best From Watchlist Tonight** to rank your own Watchlist against your current mood & taste profile.
- **My Taste DNA & Portable Backup**: Inspect your learned genres, craft priorities, and favorite filmmakers/creators, and export/import your profile as JSON.

## Running Locally
Serve the repository over HTTP (`python3 -m http.server 8000`) and open `index.html`.
- Automated verification: `python3 tests/verify.py`
