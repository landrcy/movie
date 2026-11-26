# recommend — Connected Movies, Shows & Books Recommender

Three dedicated sections — **Movies**, **Shows**, and **Books** (plus an **All Three** blend) — all powered by one shared cross-media recommendation engine across **12,495 verified titles** (`8,772` movies, `1,445` TV shows & miniseries, and `2,278` books through **2026**).

Live at: **https://landrcy.github.io/movie/**

## How All 3 Sections Pull From Each Other
- **Shared Cross-Media Taste DNA (`js/recommender.js`)**: Every movie, show, or book you rate trains the exact same TF-IDF plot/theme vector space, 20 unified genres, 12 moods, and 12-dimension Craft DNA (*Story, Twists, Acting/Characters, Directing/Prose, Visuals/Imagery, Score/Lyricism, Tension, Humor, Emotion, Worldbuilding, Atmosphere, Dialogue*).
- **Shared Creative Graph**: `40,700+` directors, showrunners, actors, composers, writers, and authors live in one unified graph (`1,100+` authors link directly across their books, films, and TV adaptations).
- **Bidirectional Adaptation & Universe Links**: `812` titles are directly linked across Movies ↔ Shows ↔ Books (e.g., *Dune: Part Two* ↔ *Dune*, *Arrival* ↔ *Stories of Your Life and Others*, *Project Hail Mary* Book ↔ 2026 Film, *Game of Thrones* ↔ *A Game of Thrones*, *The Shawshank Redemption* ↔ *Different Seasons*, *Shōgun* Show ↔ Book). Loving one automatically surfaces its cross-media counterpart in the other sections and inside the **Also In Movies, Shows & Books** strip in every Detail Modal.
- **Unique Per-Person Profiles & Share Links (`js/store.js`)**: Every visitor gets a private browser-stored profile with its own unique discovery seed (so even fresh visitors don't see the same static list), one-click **Profile Switcher** (`+ New` for friends/family on the same device), **Shuffle**, and **Copy My Link** (`#p=…`) to carry your Taste DNA across devices or share it without overwriting anyone else's profile.

## Medium-Specific Fine-Tuning
- **Movies (`8,772`, 1920–2026 including `725` 2024–2026 releases)**: MPAA rating, runtime (`<100m`, `100–135m`, `135m+`), directors/actors/composers/studios, IMDb rating & Metacritic.
- **Shows (`1,445`, 1955–2026 including `225` 2024–2026 series)**: Series length (`1S / Mini`, `2–4S`, `5S+`), Completed series only toggle, episode length (`≤35m`, `36–55m`, `55m+`), creators & TV networks/streamers (`HBO`, `Netflix`, `Apple TV+`, `FX`, `AMC`, `Prime Video`, `BBC`, etc.).
- **Books (`2,278`, classics through 2026 including `185` 2021–2026 bestsellers)**: Book format (`Standalone` / `Series`), category (`Fiction` / `Non-Fiction`), page length (`<260p`, `260–450p`, `450p+`), 5-star reader rating filter, authors & publishers.
- **Persistent Stable Profile (`js/store.js`)**: All ratings, aspect tags, Saved List items, and dismissed titles persist under stable IMDb (`tt…`) and Book (`gr_…`/`ol_…`) IDs with JSON export/import.

## Running Locally
Serve the repository over HTTP (`python3 -m http.server 8000`) and open `index.html`.
- Automated verification: `python3 tests/verify.py`
