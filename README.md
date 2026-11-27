# recommend — Connected Movies, Shows, Books & Games Recommender

Four dedicated sections — **Movies**, **Shows**, **Books**, and **Video Games** (plus an **All Four** blend) — all powered by one shared cross-media recommendation engine across **14,600+ verified titles** through **2026**, with real-time **US Streaming Availability** on Movies and Shows.

Live at: **https://landrcy.github.io/movie/**

## Live US Streaming Availability (Movies & Shows)
- **Prioritized Tiers (`Free` → `Included with Subscription` → `Rent / Buy`)**: Powered by US JustWatch availability across 9,500+ movies & shows, clearly surfacing **Free to Watch** services (*Tubi, Pluto TV, Plex, Roku Channel, Kanopy, Hoopla, YouTube Free*) and **Included with Subscription** platforms (*Netflix, Max, Prime Video, Disney+, Hulu, Apple TV+, Paramount+, Peacock, Crunchyroll, Criterion, MUBI, Shudder, AMC+*) first — while transparently listing **Rent / Buy** stores (*Prime Video, Apple TV, Fandango, YouTube / Google Play*) with starting prices below.
- **Watch On (US) Filter**: Filter Movies & Shows strictly by where they are **Free** or **Included with a subscription** (e.g., filtering by *Prime Video* only matches titles included with Prime, never Rent/Buy-only listings).

## How All 4 Sections Pull From Each Other
- **Shared Cross-Media Taste DNA (`js/recommender.js`)**: Every movie, show, book, or video game you rate trains the exact same TF-IDF plot/theme vector space, unified genres, 12 moods, and 12-dimension Craft DNA (*Story, Twists, Acting/Characters, Directing/Prose/Gameplay, Visuals/Art Style, Score/Soundtrack, Tension/Challenge, Humor, Emotion, Worldbuilding, Atmosphere, Dialogue/Choices*).
- **Shared Creative Graph**: Directors, showrunners, actors, composers, writers, book authors, and game developers/creators live in one unified graph (e.g. *George R.R. Martin*, *Neil Druckmann*, *Andrzej Sapkowski*, *Dmitry Glukhovsky* connect across their books, films, shows, and games).
- **4-Way Bidirectional Adaptation & Universe Links (`rel`)**: `900+` titles link directly across Movies ↔ Shows ↔ Books ↔ Games (*The Last of Us* Show ↔ Game, *Fallout* Show ↔ Games, *The Witcher* Books/Show ↔ Games, *Cyberpunk 2077* ↔ *Edgerunners*, *Arcane* ↔ *League of Legends*, *Elden Ring* ↔ *A Game of Thrones*, *Dune* Book ↔ Films, *Project Hail Mary* Book ↔ 2026 Film, *Metro 2033* Book ↔ Games).
- **Unique Per-Person Profiles & Share Links (`js/store.js`)**: Every visitor gets an isolated local profile with a unique discovery seed, a topbar **Profile Switcher** (`+ New` person, switch, rename, delete), **Shuffle**, and **Copy My Link** (`#p=…`).

## Medium-Specific Fine-Tuning
- **Movies (`8,772`, 1920–2026)**: Watch On (US) streaming services, MPAA rating, runtime, directors/actors/composers/studios, IMDb & Metacritic.
- **Shows (`1,445`, 1955–2026)**: Watch On (US) streaming services, series length (`1S / Mini`, `2–4S`, `5S+`), Completed series only, episode length, creators & networks.
- **Books (`2,278`, classics–2026)**: Book format (`Standalone` / `Series`), category (`Fiction` / `Non-Fiction`), page length, 5-star reader rating, authors & publishers.
- **Video Games (`2,163`, 1990–2026 including 421 2024–2026 releases)**: Platform (`PC`, `PlayStation`, `Xbox`, `Switch`), Play Mode (`Solo`, `Co-op`, `Multiplayer`), Playtime Length (`<12h`, `12–40h`, `40h+`), gaming genres (`RPG`, `Roguelike`, `Strategy`, `Platformer`, `Shooter`, `Puzzle`, `Simulation`), Steam % & Metacritic, developers & publishers.

## Running Locally
Serve the repository over HTTP (`python3 -m http.server 8000`) and open `index.html`.
- Automated verification: `python3 tests/verify.py`
