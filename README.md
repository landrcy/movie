# movie — Precision Next-Watch Recommendation Engine

Find your exact next movie to watch across **5,300+ verified feature films (1920–2026)** with live IMDb ratings, real TMDB posters & backdrops, directors, actors, writers, composers, cinematographers, studios, MPAA ratings, and 12-dimension craft DNA.

Live at: **https://landrcy.github.io/movie/**

## Features
- **Seen History + Aspect-Weighted Ratings**: Log movies you've seen with half-star precision (`0.5★–5.0★`) and tag *what* you loved or disliked about them (*Story & Plot*, *Mind-Bending / Twists*, *Acting & Cast*, *Directing*, *Cinematography*, *Music & Score*, *Pacing & Tension*, *Humor & Wit*, *Emotional Depth*, *Worldbuilding*, *Atmosphere & Vibe*, *Sharp Dialogue*). Checking *Music & Score* boosts that film's composer; checking *Cinematography* boosts its cinematographer & visual matches.
- **Multi-Signal Hybrid Engine (`js/recommender.js`)**: Combines TF-IDF semantic theme/synopsis cosine similarity, 12-dimension craft DNA, a creative collaboration graph (directors, writers, composers, cinematographers, cast, studios), pairwise nearest-loved-film matching, Bayesian quality scoring, a continuous **Crowd-Pleasers ↔ Hidden Gems** Discovery Dial, and MMR diversity re-ranking — all computed locally in `< 20ms` with explainable match breakdowns.
- **Fine-Tuned Filters**:
  - **"Looking for something like…"** reference seed movies
  - **Directors, Actors, Composers, Writers & Studios** instant autocomplete (`24,000+` people & `850+` studios)
  - **Tri-state Genres** (click once to include, twice to exclude)
  - **12 Mood & Vibe Chips** + **12 Craft Priority Chips**
  - **Minimum IMDb Rating**, **MPAA Content Rating (`G` / `PG` / `PG-13` / `R` / `NR`)**, **Release Era**, **Runtime**, and **Language**
- **Watchlist Night-Picker**: Save movies you want to see and click **Pick Best From Watchlist Tonight** to rank your own Watchlist against your current mood & taste profile.
- **My Cinema DNA & Portable Backup**: Inspect your learned genres, craft priorities, and favorite filmmakers, and export/import your profile as JSON.

## Running Locally
Serve the repository over HTTP (`python3 -m http.server 8000`) and open `index.html`.
- Automated verification: `python3 tests/verify.py`
