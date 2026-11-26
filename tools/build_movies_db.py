#!/usr/bin/env python3
"""
MOVIE — Unified Movies & TV Shows High-Signal Catalog Compiler (v2)
===================================================================
Compiles ~7,000+ real feature films (1920–2026, including 600+ recent 2024–2026 releases)
AND ~1,500+ real TV series & miniseries (1955–2026) into a compact string-interned static
database at data/movies.json (~6.5 MB uncompressed, ~1.9 MB gzipped).

Data sources:
- Live 2026 IMDb datasets (title.basics, title.ratings, title.crew, title.episode, name.basics)
- TMDB+IMDb feature metadata/keywords/posters/backdrops (henry_tmdb_imdb.csv)
- Composers & Cinematographers (bloc_10k.csv), MPAA & Metacritic (mpaa_7k.csv, imdb_top1k.csv)
- TVMaze full catalog index (networks/streamers, status, summaries, runtimes, posters)
- IMDb suggestion API (high-res 2:3 posters + lead cast) & Wikipedia REST summaries
"""

import collections
import concurrent.futures
import csv
import gzip
import html as html_lib
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request

csv.field_size_limit(10_000_000)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
RAW_DIR = "/tmp/movie_raw"

LEGENDARY_COMPOSERS = {
    "hans zimmer", "john williams", "ennio morricone", "joe hisaishi", "howard shore",
    "ludwig göransson", "ludwig goransson", "trent reznor", "atticus ross", "thomas newman",
    "alexandre desplat", "jonny greenwood", "max richter", "alan silvestri", "danny elfman",
    "james horner", "michael giacchino", "vangelis", "clint mansell", "ramin djawadi",
    "jóhann jóhannsson", "johann johannsson", "bernard herrmann", "nino rota",
    "ryuichi sakamoto", "justin hurwitz", "carter burwell", "james newton howard",
    "jerry goldsmith", "dario marianelli", "nicholas britell", "daniel pemberton",
    "mica levi", "disasterpeace", "kyle dixon", "michael stein", "yann tiersen",
    "gustavo santaolalla", "hildur guðnadóttir", "emile mosseri", "angelo badalamenti",
    "bear mccreary", "cristobal tapia de veer", "jeff russo", "mac quayle", "dave porter",
}

LEGENDARY_DOPS = {
    "roger deakins", "emmanuel lubezki", "hoyte van hoytema", "robert richardson",
    "janusz kamiński", "janusz kaminski", "greig fraser", "bradford young", "wally pfister",
    "gordon willis", "vittorio storaro", "christopher doyle", "rodrigo prieto",
    "darius khondji", "matthew libatique", "linus sandgren", "caleb deschanel",
    "robert elswit", "conrad hall", "conrad l. hall", "sven nykvist", "john seale",
    "mauro fiore", "claudio miranda", "jeff cronenweth", "bruno delbonnel",
    "dan laustsen", "pawel pogorzelski", "hong kyung-pyo", "chung chung-hoon",
    "benoit debie", "sean bobbitt", "jody lee lipes", "robbie ryan", "lukasz zal",
}

PRESTIGE_STUDIOS = {
    "a24", "studio ghibli", "pixar", "neon", "searchlight pictures", "fox searchlight pictures",
    "focus features", "annapurna pictures", "plan b entertainment", "syncopy", "laika",
    "cartoon saloon", "miramax", "blumhouse productions", "monkeypaw productions",
    "lucasfilm ltd.", "marvel studios", "dc films", "dreamworks animation", "walt disney animation studios",
    "hbo", "hbo max", "fx", "apple tv+", "apple tv", "amc", "bbc one", "bbc two", "showtime",
}

TV_NETWORK_NORMALIZE = {
    "apple tv": "Apple TV+",
    "apple tv+": "Apple TV+",
    "hbo": "HBO",
    "hbo max": "HBO",
    "max": "HBO",
    "netflix": "Netflix",
    "amazon prime video": "Prime Video",
    "prime video": "Prime Video",
    "fx": "FX",
    "fxx": "FX",
    "fx on hulu": "FX",
    "hulu": "Hulu",
    "amc": "AMC",
    "amc+": "AMC",
    "disney+": "Disney+",
    "paramount+": "Paramount+",
    "peacock": "Peacock",
    "showtime": "Showtime",
    "starz": "Starz",
    "bbc one": "BBC",
    "bbc two": "BBC",
    "bbc three": "BBC",
    "bbc": "BBC",
    "adult swim": "Adult Swim",
    "comedy central": "Comedy Central",
    "cartoon network": "Cartoon Network",
    "nbc": "NBC",
    "cbs": "CBS",
    "abc": "ABC",
    "fox": "FOX",
    "the cw": "The CW",
    "syfy": "Syfy",
    "usa network": "USA Network",
    "tnt": "TNT",
    "channel 4": "Channel 4",
    "itv": "ITV",
    "itv1": "ITV",
    "sky atlantic": "Sky Atlantic",
    "crunchyroll": "Crunchyroll",
    "tokyo mx": "Anime",
    "tv tokyo": "Anime",
    "fuji tv": "Anime",
    "mbs": "Anime",
    "nhk": "NHK",
    "tvn": "tvN",
}

LANG_NAME_TO_ISO = {
    "english": "en", "korean": "ko", "japanese": "ja", "french": "fr", "spanish": "es",
    "italian": "it", "german": "de", "hindi": "hi", "chinese": "zh", "mandarin": "zh",
    "cantonese": "cn", "russian": "ru", "swedish": "sv", "danish": "da", "portuguese": "pt",
    "polish": "pl", "persian": "fa", "turkish": "tr", "thai": "th", "norwegian": "no",
    "dutch": "nl", "finnish": "fi", "arabic": "ar", "hebrew": "he", "icelandic": "is",
}

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "their", "they", "them",
    "have", "has", "had", "been", "were", "will", "would", "could", "should", "about",
    "after", "before", "when", "where", "which", "while", "who", "whom", "whose", "what",
    "only", "over", "under", "through", "between", "during", "without", "within", "against",
    "among", "along", "around", "across", "behind", "beyond", "above", "below", "near",
    "very", "just", "more", "most", "some", "such", "than", "then", "there", "these",
    "those", "both", "each", "other", "another", "much", "many", "must", "still", "also",
    "back", "down", "even", "find", "finds", "finding", "make", "makes", "making", "take",
    "takes", "taking", "become", "becomes", "becoming", "begin", "begins", "come", "comes",
    "goes", "going", "gets", "getting", "give", "gives", "keep", "keeps", "know", "knows",
    "life", "lives", "live", "living", "world", "story", "film", "movie", "directed",
    "written", "stars", "starring", "year", "years", "time", "young", "woman", "man",
    "men", "women", "people", "person", "one", "two", "three", "four", "first", "last",
    "new", "old", "own", "way", "day", "days", "night", "home", "help", "helps", "must",
    "tries", "trying", "try", "turns", "turn", "soon", "however", "though", "until",
    "set", "based", "american", "british", "released", "produced", "follows", "following",
    "discovers", "discover", "begins", "named", "called", "himself", "herself", "themselves",
    "series", "television", "show", "season", "seasons", "episode", "episodes", "created",
    "drama", "comedy", "premiered", "aired", "network", "streaming", "miniseries",
}

MOOD_SLUGS = [
    "mind-bending", "slow-burn", "feel-good", "adrenaline", "dark-gritty", "witty",
    "visual-feast", "tearjerker", "cozy", "whodunit", "arthouse", "epic"
]

GENRE_CANON = {
    "Sci-Fi": "Science Fiction",
    "Science Fiction": "Science Fiction",
    "Science-Fiction": "Science Fiction",
    "Action": "Action",
    "Adventure": "Adventure",
    "Animation": "Animation",
    "Anime": "Animation",
    "Comedy": "Comedy",
    "Crime": "Crime",
    "Documentary": "Documentary",
    "Drama": "Drama",
    "Family": "Family",
    "Fantasy": "Fantasy",
    "History": "History",
    "Horror": "Horror",
    "Music": "Music",
    "Musical": "Music",
    "Mystery": "Mystery",
    "Romance": "Romance",
    "Thriller": "Thriller",
    "War": "War",
    "Western": "Western",
    "Biography": "History",
    "Supernatural": "Fantasy",
    "Espionage": "Thriller",
    "Legal": "Drama",
    "Medical": "Drama",
}

EXCLUDED_TV_GENRES = {"Talk-Show", "News", "Game-Show", "Reality-TV", "Adult"}

# Balanced calibration starters: iconic movies + recent hits + iconic TV shows!
STARTER_TCONSTS = [
    "tt0816692",  # Interstellar
    "tt0903747",  # Breaking Bad (TV)
    "tt6751668",  # Parasite
    "tt11280740", # Severance (TV)
    "tt0468569",  # The Dark Knight
    "tt11126994", # Arcane (TV)
    "tt15239678", # Dune: Part Two
    "tt4574334",  # Stranger Things (TV)
    "tt0245429",  # Spirited Away
    "tt7660850",  # Succession (TV)
    "tt8946378",  # Knives Out
    "tt14452776", # The Bear (TV)
    "tt31193180", # Sinners (2025)
    "tt6710474",  # Everything Everywhere All at Once
    "tt2582802",  # Whiplash
    "tt7366338",  # Chernobyl (Miniseries)
    "tt4633694",  # Spider-Man: Into the Spider-Verse
    "tt2560140",  # Attack on Titan (TV)
    "tt5052448",  # Get Out
    "tt0111161",  # The Shawshank Redemption
]


def norm_title(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def clean_mpaa(raw: str) -> str:
    s = (raw or "").strip().upper()
    if s in ("G", "PG", "PG-13", "R", "NC-17"):
        return s
    if s in ("U", "ALL", "TV-G", "TV-Y", "TV-Y7"):
        return "G"
    if s in ("UA", "U/A", "GP", "TV-PG", "APPROVED", "PASSED"):
        return "PG"
    if s in ("12", "12A", "TV-14", "PG13"):
        return "PG-13"
    if s in ("15", "16", "18", "A", "TV-MA", "X", "M", "M/PG"):
        return "R"
    return "NR"


def strip_html(s: str) -> str:
    if not s:
        return ""
    txt = re.sub(r"<[^>]+>", " ", s)
    txt = html_lib.unescape(txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def split_csv_list(s: str, limit: int = 10) -> list[str]:
    if not s:
        return []
    out = []
    seen = set()
    for part in s.split(","):
        v = part.strip()
        if not v or v.lower() == "nan":
            continue
        vl = v.lower()
        if vl not in seen:
            seen.add(vl)
            out.append(v)
            if len(out) >= limit:
                break
    return out


def ensure_tvmaze_cache() -> dict[str, dict]:
    """Download & cache the full TVMaze show index keyed by IMDb tconst (~10-15s, reused on reruns)."""
    cache_path = os.path.join(RAW_DIR, "tvmaze_by_imdb.json")
    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 500_000:
        with open(cache_path, encoding="utf-8") as f:
            return json.load(f)

    print("    Fetching TVMaze global TV show index (pages 0..385)...")
    by_imdb = {}

    def fetch_page(p: int):
        url = f"https://api.tvmaze.com/shows?page={p}"
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "LandrcyMovieHub/2.0"})
                with urllib.request.urlopen(req, timeout=14) as r:
                    return json.loads(r.read().decode("utf-8", errors="ignore"))
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                time.sleep(0.5 * (attempt + 1))
            except Exception:
                time.sleep(0.5 * (attempt + 1))
        return []

    pages = list(range(0, 390))
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(fetch_page, pages):
            if not res:
                continue
            for row in res:
                tc = ((row.get("externals") or {}).get("imdb") or "").strip()
                if not tc or not tc.startswith("tt"):
                    continue
                net_obj = row.get("network") or row.get("webChannel") or {}
                net_raw = (net_obj.get("name") or "").strip()
                net = TV_NETWORK_NORMALIZE.get(net_raw.lower(), net_raw)
                img_obj = row.get("image") or {}
                poster = img_obj.get("medium") or img_obj.get("original") or ""
                rt = row.get("averageRuntime") or row.get("runtime") or 0
                status = (row.get("status") or "").strip()
                lang_raw = (row.get("language") or "English").strip().lower()
                lang = LANG_NAME_TO_ISO.get(lang_raw, "en")
                summary = strip_html(row.get("summary") or "")
                genres = row.get("genres") or []
                by_imdb[tc] = {
                    "net": net,
                    "poster": poster,
                    "rt": int(rt) if rt else 0,
                    "status": status,
                    "lang": lang,
                    "summary": summary[:420],
                    "genres": genres,
                }

    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(by_imdb, f, separators=(",", ":"), ensure_ascii=False)
    print(f"    Cached {len(by_imdb):,} TVMaze shows keyed by IMDb ID!")
    return by_imdb


def fetch_imdb_poster_cast(tc: str) -> tuple[str, list[str]]:
    """Fetch crisp official IMDb 2:3 poster + top cast from IMDb suggestion API."""
    poster = ""
    cast = []
    for attempt in range(2):
        try:
            u = f"https://v3.sg.media-imdb.com/suggestion/t/{tc}.json"
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                d = json.loads(r.read().decode("utf-8", errors="ignore"))
            for row in d.get("d", []):
                if row.get("id") == tc or not poster:
                    iu = (row.get("i") or {}).get("imageUrl", "")
                    if iu:
                        poster = re.sub(r"\._V1_.*\.jpg$", "._V1_QL75_UX380_.jpg", iu)
                    if row.get("s"):
                        cast = [x.strip() for x in row["s"].split(",") if x.strip()][:6]
                    if row.get("id") == tc:
                        break
            break
        except Exception:
            time.sleep(0.25)
    return poster, cast


def fetch_wikipedia_summary(title: str, yr: int, is_tv: bool = False) -> tuple[str, list[str]]:
    """Fetch clean Wikipedia lead overview + director/creator if present."""
    clean_t = title.replace(" ", "_")
    if is_tv:
        slugs = [
            f"{clean_t}_(TV_series)",
            f"{clean_t}_({yr}_TV_series)",
            f"{clean_t}_(miniseries)",
            clean_t,
        ]
    else:
        slugs = [
            f"{clean_t}_({yr}_film)",
            f"{clean_t}_(film)",
            clean_t,
        ]
    for slug in slugs:
        try:
            u = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(slug, safe="()_")
            req = urllib.request.Request(u, headers={"User-Agent": "LandrcyMovieRecommender/2.0"})
            with urllib.request.urlopen(req, timeout=7) as r:
                w = json.loads(r.read().decode("utf-8", errors="ignore"))
            if w.get("type") == "disambiguation":
                continue
            ext = (w.get("extract") or "").strip()
            low = ext.lower()
            if not ext or len(ext) < 40:
                continue
            if is_tv:
                if not any(k in low for k in ("series", "television", "miniseries", "sitcom", "anime", "show", str(yr))):
                    continue
                creators = []
                m = re.search(r"created by ([A-Z][a-zA-ZÀ-ÿ'.\-]+(?: [A-Z][a-zA-ZÀ-ÿ'.\-]+){1,2})", ext)
                if m:
                    creators = [m.group(1).strip(" .,")]
                return ext[:420], creators
            else:
                if not any(k in low for k in ("film", "movie", "directed by", str(yr))):
                    continue
                directors = []
                m = re.search(r"directed by ([A-Z][a-zA-ZÀ-ÿ'.\-]+(?: [A-Z][a-zA-ZÀ-ÿ'.\-]+){1,2})", ext)
                if m:
                    directors = [m.group(1).strip(" .,")]
                return ext[:420], directors
        except Exception:
            continue
    return "", []


def compute_aspects_and_moods(m: dict, dir_acclaim: dict[str, float]) -> tuple[list[int], list[str]]:
    """
    Compute 12-dimension craft & feel scores (0..100):
    [0:story, 1:twists, 2:acting, 3:directing, 4:visuals, 5:score,
     6:tension, 7:humor, 8:emotion, 9:world, 10:vibe, 11:dialogue]
    plus curated mood tags from MOOD_SLUGS. Works cleanly for both Movies and TV Shows!
    """
    gset = set(m["genres"])
    kw_blob = (" ".join(m["keywords"]) + " " + m["overview"] + " " + m["tagline"]).lower()
    ir = m["ir"]
    mc = m["mc"]
    rt = m["runtime"]
    is_tv = bool(m.get("tv"))
    st_low = {s.lower() for s in m["studios"]}
    cp_low = {c.lower() for c in m["composers"]}
    dp_low = {d.lower() for d in m["dops"]}

    def kw_hits(words):
        return sum(1 for w in words if w in kw_blob)

    qual_base = max(0.0, min(30.0, (ir - 5.2) * 8.5))
    mc_bonus = max(0.0, (mc - 68) * 0.45) if mc else 0.0

    # 0: Story & Plot
    story = 32 + qual_base + mc_bonus * 0.6 + (12 if "Drama" in gset or "Mystery" in gset else 0) + (6 if is_tv and ir >= 8.0 else 0) + min(18, kw_hits(
        ["novel", "based on", "conspiracy", "investigation", "mystery", "secret", "betrayal", "journalist", "biography", "true story", "crime", "courtroom", "political"]
    ) * 6)

    # 1: Mind-Bending / Twists
    twists_hits = kw_hits([
        "twist", "time travel", "time loop", "dream", "memory", "amnesia", "hallucination",
        "paradox", "multiverse", "parallel universe", "alternate reality", "simulation",
        "mind", "psychological", "surreal", "nonlinear", "unreliable", "identity", "whodunit",
        "deception", "con artist", "illusion", "labyrinth", "mystery", "doppelganger", "severance", "conspiracy"
    ])
    twists = 14 + (14 if "Mystery" in gset else 0) + (10 if "Science Fiction" in gset else 0) + (8 if "Thriller" in gset else 0) + min(54, twists_hits * 14)

    # 2: Acting & Cast
    acting = 30 + qual_base + mc_bonus * 0.7 + (14 if "Drama" in gset else 0) + (8 if "History" in gset else 0) + (5 if is_tv and "Drama" in gset else 0) + min(16, kw_hits(
        ["character study", "family", "marriage", "relationship", "portrait", "biopic", "theatre", "actor", "ensemble", "coming of age", "grief", "brother", "father", "mother"]
    ) * 5)

    # 3: Directing / Showrunning
    d_avg = max((dir_acclaim.get(d, ir) for d in m["directors"]), default=ir)
    directing = 28 + max(0.0, (d_avg - 5.5) * 16.0) + mc_bonus * 0.8 + (8 if any(s in PRESTIGE_STUDIOS for s in st_low) else 0)

    # 4: Cinematography & Visuals
    has_leg_dop = any(d in LEGENDARY_DOPS for d in dp_low)
    vis_hits = kw_hits([
        "cinematography", "visual", "neon", "space", "desert", "ocean", "cyberpunk", "futuristic",
        "animation", "stop motion", "anime", "epic", "landscape", "dystopia", "fantasy", "dreamlike",
        "color", "black and white", "noir", "gothic", "post-apocalyptic", "wilderness"
    ])
    visuals = 24 + qual_base * 0.55 + (24 if has_leg_dop else 0) + (16 if "Animation" in gset or "Science Fiction" in gset or "Fantasy" in gset else 0) + min(26, vis_hits * 8)

    # 5: Music & Score
    has_leg_comp = any(c in LEGENDARY_COMPOSERS for c in cp_low)
    score_hits = kw_hits(["music", "musical", "musician", "jazz", "rock", "band", "singer", "piano", "orchestra", "opera", "soundtrack", "song", "drummer", "concert", "composer"])
    score = 22 + qual_base * 0.45 + (34 if has_leg_comp else 0) + (28 if "Music" in gset else 0) + min(24, score_hits * 9)

    # 6: Pacing & Tension
    tens_hits = kw_hits([
        "heist", "chase", "hostage", "survival", "killer", "murder", "assassin", "spy", "espionage",
        "bomb", "escape", "thriller", "suspense", "kidnapping", "prison", "revenge", "cartel",
        "cat and mouse", "monster", "alien", "apocalypse", "war", "battle", "sniper", "stalker", "vampire", "zombie"
    ])
    tension = 18 + (22 if "Thriller" in gset else 0) + (18 if "Action" in gset or "Horror" in gset else 0) + (14 if "Crime" in gset or "War" in gset else 0) + min(34, tens_hits * 8)

    # 7: Humor & Wit
    hum_hits = kw_hits(["comedy", "satire", "parody", "dark comedy", "black comedy", "funny", "hilarious", "witty", "absurd", "slapstick", "buddy", "spoof", "farce", "irony", "deadpan", "sitcom", "workplace"])
    humor = 12 + (44 if "Comedy" in gset else 0) + (10 if "Animation" in gset or "Family" in gset else 0) + min(34, hum_hits * 11)

    # 8: Emotional Depth
    emo_hits = kw_hits([
        "love", "romance", "friendship", "grief", "loss", "heartbreak", "family", "father", "mother",
        "coming of age", "childhood", "hope", "sacrifice", "redemption", "terminal", "cancer",
        "memory", "nostalgia", "loneliness", "inspirational", "dog", "growing up", "wedding"
    ])
    emotion = 20 + qual_base * 0.5 + (24 if "Romance" in gset else 0) + (16 if "Drama" in gset or "Family" in gset else 0) + min(30, emo_hits * 8)

    # 9: Worldbuilding & Scale
    world_hits = kw_hits([
        "space", "planet", "galaxy", "empire", "kingdom", "magic", "wizard", "dragon", "dystopia",
        "post-apocalyptic", "future", "cyberpunk", "alien", "superhero", "mythology", "medieval",
        "ancient", "time travel", "multiverse", "colony", "steampunk", "historical", "expedition", "wasteland", "samurai"
    ])
    world = 16 + (26 if "Science Fiction" in gset or "Fantasy" in gset else 0) + (16 if "Adventure" in gset or "Animation" in gset else 0) + (10 if (not is_tv and rt >= 140) or (is_tv and m.get("seasons", 1) >= 2 and ("Fantasy" in gset or "Science Fiction" in gset)) else 0) + min(34, world_hits * 9)

    # 10: Atmosphere & Vibe
    vibe_hits = kw_hits([
        "noir", "neo-noir", "gothic", "atmospheric", "slow burn", "surreal", "dream", "haunted",
        "isolation", "rain", "fog", "lonely", "melancholy", "existential", "cult", "psychological",
        "cyberpunk", "vampire", "ghost", "folk horror", "mystery", "desert", "winter", "night"
    ])
    vibe = 24 + qual_base * 0.5 + (14 if "Horror" in gset or "Mystery" in gset or "Science Fiction" in gset else 0) + (14 if any(s in {"a24", "studio ghibli", "neon", "hbo", "apple tv+"} for s in st_low) else 0) + min(32, vibe_hits * 9)

    # 11: Sharp Dialogue
    dial_hits = kw_hits(["courtroom", "lawyer", "satire", "witty", "dialogue", "journalist", "writer", "playwright", "theater", "con artist", "politics", "debate", "whodunit", "detective", "dark comedy", "gangster", "dynasty", "corporate"])
    dialogue = 22 + qual_base * 0.55 + (14 if "Comedy" in gset or "Crime" in gset or "Mystery" in gset else 0) + min(34, dial_hits * 10)

    raw_asp = [story, twists, acting, directing, visuals, score, tension, humor, emotion, world, vibe, dialogue]
    asp = [int(max(8, min(99, round(v)))) for v in raw_asp]

    # Curated Mood Tags
    moods = []
    if twists >= 58 or kw_hits(["time travel", "dream", "paradox", "multiverse", "mind", "nonlinear", "simulation", "amnesia", "severance"]) >= 1:
        moods.append("mind-bending")
    if (vibe >= 60 and ("Thriller" in gset or "Mystery" in gset or "Drama" in gset or "Horror" in gset)) and "Action" not in gset and (rt >= 102 or (is_tv and rt >= 44)):
        moods.append("slow-burn")
    if (humor >= 52 or emotion >= 62) and "Horror" not in gset and ("Comedy" in gset or "Family" in gset or "Animation" in gset or "Romance" in gset or "Music" in gset) and kw_hits(["serial killer", "murder", "torture", "dystopia", "apocalypse"]) == 0:
        moods.append("feel-good")
    if tension >= 62 and ("Action" in gset or "Adventure" in gset or "Thriller" in gset) and kw_hits(["chase", "heist", "fight", "battle", "explosion", "assassin", "spy", "martial arts", "race", "mission", "escape", "survival"]) >= 1:
        moods.append("adrenaline")
    if ("Crime" in gset or "Horror" in gset or "Thriller" in gset or "War" in gset) and (kw_hits(["noir", "serial killer", "murder", "revenge", "dark", "brutal", "gangster", "cartel", "prison", "bleak", "corruption", "dystopia"]) >= 1 or m["mpaa"] == "R"):
        moods.append("dark-gritty")
    if humor >= 56 and (dialogue >= 54 or kw_hits(["satire", "dark comedy", "black comedy", "witty", "parody", "con artist", "irony", "deadpan", "sitcom"]) >= 1):
        moods.append("witty")
    if visuals >= 66 or has_leg_dop or "Animation" in gset:
        moods.append("visual-feast")
    if emotion >= 64 and ("Drama" in gset or "Romance" in gset or "War" in gset or "Animation" in gset) and kw_hits(["grief", "loss", "terminal", "heartbreak", "sacrifice", "love", "death", "father", "mother", "childhood", "holocaust", "tragedy"]) >= 1:
        moods.append("tearjerker")
    if ("Family" in gset or "Animation" in gset or "Romance" in gset or "Comedy" in gset) and "Horror" not in gset and "Thriller" not in gset and ("studio ghibli" in st_low or "pixar" in st_low or kw_hits(["christmas", "holiday", "cooking", "bakery", "small town", "friendship", "dog", "magic", "summer", "cozy", "charming", "sitcom"]) >= 1):
        moods.append("cozy")
    if "Mystery" in gset and kw_hits(["detective", "whodunit", "murder", "investigation", "clue", "suspect", "mansion", "disappearance", "missing", "conspiracy", "secret"]) >= 1:
        moods.append("whodunit")
    if ("a24" in st_low or "neon" in st_low or "searchlight pictures" in st_low or "fox searchlight pictures" in st_low or (m["lang"] != "en" and ir >= 7.5) or kw_hits(["surreal", "existential", "arthouse", "allegory", "absurd", "poetic", "experimental"]) >= 1) and ir >= 6.8:
        moods.append("arthouse")
    if (world >= 62 and (rt >= 128 or is_tv)) or ((not is_tv and rt >= 145) and ("Adventure" in gset or "History" in gset or "War" in gset or "Science Fiction" in gset or "Fantasy" in gset)):
        moods.append("epic")

    return asp, moods


def main():
    t0 = time.time()
    os.makedirs(DATA_DIR, exist_ok=True)

    # 1. Load live 2026 IMDb ratings (down to 2,200 votes for fresh 2026 releases!)
    print("1/8 Loading live 2026 IMDb ratings...")
    imdb_rat = {}
    with gzip.open(os.path.join(RAW_DIR, "imdb_ratings.tsv.gz"), "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            tc, rt, nv = line.rstrip("\n").split("\t")
            nv_i = int(nv)
            if nv_i >= 2200:
                imdb_rat[tc] = (float(rt), nv_i)

    # 2. Scan IMDb basics for BOTH feature films AND TV series / miniseries
    print("2/8 Scanning IMDb movies & TV shows (1920–2026)...")
    imdb_movies = {}
    imdb_shows = {}
    with gzip.open(os.path.join(RAW_DIR, "imdb_basics.tsv.gz"), "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 9:
                continue
            tc, ttype, ptitle, otitle, is_adult, sy, ey, rt_min, genres = parts
            if is_adult == "1" or tc not in imdb_rat:
                continue
            yr = int(sy) if sy.isdigit() else 0
            end_yr = int(ey) if ey.isdigit() else 0
            rm = int(rt_min) if rt_min.isdigit() else 0

            if ttype == "movie":
                if yr < 1920 or yr > 2026:
                    continue
                if rm and rm < 58:
                    continue
                g_list = []
                if genres and genres != "\\N":
                    for g in genres.split(","):
                        cg = GENRE_CANON.get(g.strip())
                        if cg and cg not in g_list:
                            g_list.append(cg)
                imdb_movies[tc] = (ptitle, yr, rm, g_list)

            elif ttype in ("tvSeries", "tvMiniSeries"):
                if yr < 1955 or yr > 2026:
                    continue
                raw_gs = [g.strip() for g in genres.split(",")] if (genres and genres != "\\N") else []
                ir, iv = imdb_rat[tc]
                if any(g in EXCLUDED_TV_GENRES for g in raw_gs) and not (ir >= 8.2 and iv >= 45000):
                    continue
                g_list = []
                for g in raw_gs:
                    cg = GENRE_CANON.get(g)
                    if cg and cg not in g_list:
                        g_list.append(cg)
                imdb_shows[tc] = (ptitle, yr, end_yr, rm, g_list, 2 if ttype == "tvMiniSeries" else 1)

    print(f"    IMDb verified movies: {len(imdb_movies):,} | TV shows/miniseries: {len(imdb_shows):,}")

    # 3. Load Composers, Cinematographers, MPAA & Metacritic
    print("3/8 Loading crew, MPAA ratings & Metacritic scores...")
    crew_by_tc = {}
    with open(os.path.join(RAW_DIR, "bloc_10k.csv"), encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            tc = (row.get("imdb_id") or "").strip()
            if not tc:
                continue
            comp = split_csv_list(row.get("music_composer", ""), 2)
            dop = split_csv_list(row.get("director_of_photography", ""), 2)
            if comp or dop:
                crew_by_tc[tc] = (comp, dop)

    mpaa_lookup = {}
    with open(os.path.join(RAW_DIR, "mpaa_7k.csv"), encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            nt = norm_title(row.get("name", ""))
            yr = int(row["year"]) if (row.get("year") or "").isdigit() else 0
            mp = clean_mpaa(row.get("rating", ""))
            if nt and yr and mp != "NR":
                mpaa_lookup[(nt, yr)] = mp

    meta_lookup = {}
    with open(os.path.join(RAW_DIR, "imdb_top1k.csv"), encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            nt = norm_title(row.get("Series_Title", ""))
            yr = int(row["Released_Year"]) if (row.get("Released_Year") or "").isdigit() else 0
            mp = clean_mpaa(row.get("Certificate", ""))
            mc = int(float(row["Meta_score"])) if (row.get("Meta_score") or "").replace(".", "", 1).isdigit() else 0
            if nt and yr:
                if mp != "NR" and (nt, yr) not in mpaa_lookup:
                    mpaa_lookup[(nt, yr)] = mp
                if mc > 0:
                    meta_lookup[(nt, yr)] = mc

    # 4. Expand rich all-era movies from henry_tmdb_imdb.csv
    print("4/8 Selecting expanded TMDB+IMDb movies across all eras...")
    best_rows = {}
    with open(os.path.join(RAW_DIR, "henry_tmdb_imdb.csv"), encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            tc = (row.get("tconst") or "").strip()
            if tc not in imdb_movies:
                continue
            if (row.get("adult") or "False").lower() == "true":
                continue
            if not row.get("poster_path") or not row.get("overview"):
                continue
            ir, iv = imdb_rat[tc]
            ptitle, yr, rm, im_genres = imdb_movies[tc]
            keep = (
                (iv >= 28000)
                or (iv >= 11000 and ir >= 7.3)
                or (iv >= 6500 and ir >= 7.8)
                or (yr >= 2022 and iv >= 11000)
                or (tc in STARTER_TCONSTS)
            )
            if not keep:
                continue
            richness = len(row.get("keywords") or "") + len(row.get("cast") or "") + (200 if row.get("backdrop_path") else 0)
            prev = best_rows.get(tc)
            if prev is None or richness > prev[0]:
                best_rows[tc] = (richness, row)
    print(f"    Selected {len(best_rows):,} rich TMDB+IMDb films")

    # 5. Select missing 2024–2026 recent movies + ~1,450 top TV shows & miniseries!
    recent_missing = []
    for tc, (ptitle, yr, rm, im_genres) in imdb_movies.items():
        if tc in best_rows:
            continue
        ir, iv = imdb_rat[tc]
        keep_recent = (
            (yr == 2024 and (iv >= 15000 or (iv >= 8500 and ir >= 7.0)))
            or (yr == 2025 and (iv >= 9000 or (iv >= 5000 and ir >= 6.8)))
            or (yr == 2026 and (iv >= 3500 or (iv >= 2200 and ir >= 6.4)))
            or (tc in STARTER_TCONSTS)
        )
        if keep_recent and ir >= 4.5:
            # Boost 2025–2026 prominence so all major new releases make the cut
            score_sort = iv * (2.6 if yr == 2026 else 1.6 if yr == 2025 else 1.0)
            recent_missing.append((score_sort, tc, ptitle, yr, rm, im_genres, ir, iv))
    recent_missing.sort(reverse=True)
    recent_targets = recent_missing[:620]

    show_candidates = []
    for tc, (ptitle, yr, end_yr, rm, im_genres, tv_kind) in imdb_shows.items():
        ir, iv = imdb_rat[tc]
        keep_tv = (
            (iv >= 26000 and ir >= 6.2)
            or (iv >= 12000 and ir >= 7.7)
            or (yr >= 2024 and iv >= 7500 and ir >= 6.2)
            or (yr >= 2025 and iv >= 4500 and ir >= 6.8)
            or (yr == 2026 and iv >= 2500 and ir >= 6.4)
            or (tc in STARTER_TCONSTS)
        )
        if keep_tv:
            score_sort = iv * (2.5 if yr == 2026 else 1.6 if yr == 2025 else 1.25 if yr == 2024 else 1.0)
            show_candidates.append((score_sort, tc, ptitle, yr, end_yr, rm, im_genres, tv_kind, ir, iv))
    show_candidates.sort(reverse=True)
    show_targets = show_candidates[:1450]

    need_crew_tcs = {x[1] for x in recent_targets} | {x[1] for x in show_targets}
    show_tc_set = {x[1] for x in show_targets}
    print(f"5/8 Selected {len(recent_targets)} recent 2024–2026 movies & {len(show_targets)} TV shows to enrich!")

    # 6. Scan IMDb episodes (for exact season & episode counts) + IMDb crew + IMDb names + TVMaze index!
    print("6/8 Loading exact season/episode counts, official IMDb directors/writers & TVMaze show index...")
    tvmaze_map = ensure_tvmaze_cache()

    ep_counts = collections.Counter()
    max_seasons = collections.defaultdict(int)
    with gzip.open(os.path.join(RAW_DIR, "imdb_episodes.tsv.gz"), "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 4:
                continue
            ptc = parts[1]
            if ptc not in show_tc_set:
                continue
            ep_counts[ptc] += 1
            if parts[2].isdigit():
                sn = int(parts[2])
                if 1 <= sn <= 50 and sn > max_seasons[ptc]:
                    max_seasons[ptc] = sn

    crew_nconsts = {}
    needed_nids = set()
    with gzip.open(os.path.join(RAW_DIR, "imdb_crew.tsv.gz"), "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3 or parts[0] not in need_crew_tcs:
                continue
            d_ids = [x for x in parts[1].split(",") if x and x != "\\N"][:2]
            w_ids = [x for x in parts[2].split(",") if x and x != "\\N"][:3]
            crew_nconsts[parts[0]] = (d_ids, w_ids)
            needed_nids.update(d_ids)
            needed_nids.update(w_ids)

    nid_to_name = {}
    with gzip.open(os.path.join(RAW_DIR, "imdb_names.tsv.gz"), "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[0] in needed_nids:
                nid_to_name[parts[0]] = parts[1]

    print(f"    Resolved {len(nid_to_name):,} IMDb directors/creators/writers & {len(ep_counts):,} TV show episode tables")

    # 7. Parallel enrichment of 2024–2026 recent movies & TV shows (posters, cast, summaries!)
    print("7/8 Enriching 2024–2026 movies & TV shows via IMDb + TVMaze + Wikipedia...")

    def enrich_recent_movie(rec):
        _, tc, title, yr, rt, im_genres, ir, iv = rec
        poster, cast = fetch_imdb_poster_cast(tc)
        if not poster:
            return None
        d_ids, w_ids = crew_nconsts.get(tc, ([], []))
        directors = [nid_to_name[x] for x in d_ids if x in nid_to_name][:2]
        writers = [nid_to_name[x] for x in w_ids if x in nid_to_name][:3]
        overview, wiki_dirs = fetch_wikipedia_summary(title, yr, is_tv=False)
        if not directors and wiki_dirs:
            directors = wiki_dirs
        if not overview:
            # Clean factual fallback for brand-new 2025/2026 films without a Wikipedia film slug yet
            g_str = " / ".join(im_genres[:2]) if im_genres else "feature"
            parts = [f"A {yr} {g_str.lower()} film"]
            if directors:
                parts.append(f"directed by {', '.join(directors[:2])}")
            if cast:
                parts.append(f"starring {', '.join(cast[:3])}")
            overview = " ".join(parts) + "."
        return {
            "tc": tc, "title": title, "year": yr, "runtime": rt or 112,
            "ir": round(ir, 1), "iv": iv, "tr": round(ir, 1),
            "mc": 0, "mpaa": "NR", "lang": "en",
            "genres": im_genres or ["Drama"],
            "directors": directors, "writers": writers, "cast": cast,
            "composers": [], "dops": [], "studios": [], "keywords": [],
            "poster": poster, "backdrop": "", "overview": overview[:360], "tagline": "",
        }

    def enrich_tv_show(rec):
        _, tc, title, yr, end_yr, rm, im_genres, tv_kind, ir, iv = rec
        tz = tvmaze_map.get(tc) or {}
        poster, cast = fetch_imdb_poster_cast(tc)
        if not poster:
            poster = tz.get("poster") or ""
        if not poster:
            return None

        d_ids, w_ids = crew_nconsts.get(tc, ([], []))
        # For TV shows, IMDb writers are usually the showrunners/creators; directors often list guest episode directors.
        # Prefer Wikipedia "created by", then IMDb writers (top 2), then directors!
        im_writers = [nid_to_name[x] for x in w_ids if x in nid_to_name][:3]
        im_dirs = [nid_to_name[x] for x in d_ids if x in nid_to_name][:2]

        overview = tz.get("summary") or ""
        wiki_creators = []
        if not overview or len(overview) < 60 or not im_writers:
            w_ov, wiki_creators = fetch_wikipedia_summary(title, yr, is_tv=True)
            if not overview and w_ov:
                overview = w_ov

        creators = wiki_creators or im_writers[:2] or im_dirs[:2]
        writers = [w for w in im_writers if w not in creators][:2]

        genres = list(im_genres)
        for tg in (tz.get("genres") or []):
            cg = GENRE_CANON.get(tg)
            if cg and cg not in genres and len(genres) < 4:
                genres.append(cg)
        if not genres:
            genres = ["Drama"]

        net = tz.get("net") or ""
        studios = [net] if net else []
        rt = tz.get("rt") or rm or (30 if "Comedy" in genres or "Animation" in genres else 48)
        if rt > 110:
            rt = 52
        lang = tz.get("lang") or "en"
        seasons = max_seasons.get(tc, 1) or 1
        episodes = ep_counts.get(tc, 0)
        if tv_kind == 2:
            seasons = 1
            rs = "M"
        else:
            st_raw = (tz.get("status") or "").lower()
            if end_yr > 0 or st_raw == "ended":
                rs = "E"
            else:
                rs = "R"

        if not overview:
            kind_lbl = "miniseries" if tv_kind == 2 else "TV series"
            g_str = " / ".join(genres[:2]).lower()
            parts = [f"A {yr} {g_str} {kind_lbl}"]
            if creators:
                parts.append(f"created by {', '.join(creators[:2])}")
            if cast:
                parts.append(f"starring {', '.join(cast[:3])}")
            overview = " ".join(parts) + "."

        return {
            "tc": tc, "title": title, "year": yr, "endYear": end_yr,
            "runtime": int(rt), "ir": round(ir, 1), "iv": iv, "tr": round(ir, 1),
            "mc": 0, "mpaa": "NR", "lang": lang,
            "genres": genres, "directors": creators, "writers": writers, "cast": cast,
            "composers": [], "dops": [], "studios": studios, "keywords": [],
            "poster": poster, "backdrop": "", "overview": overview[:360], "tagline": "",
            "tv": tv_kind, "seasons": seasons, "episodes": episodes, "runStatus": rs,
        }

    recent_enriched = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        for res in ex.map(enrich_recent_movie, recent_targets):
            if res:
                recent_enriched.append(res)
    print(f"    Enriched {len(recent_enriched)} / {len(recent_targets)} recent 2024–2026 movies!")

    shows_enriched = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        for res in ex.map(enrich_tv_show, show_targets):
            if res:
                shows_enriched.append(res)
    print(f"    Enriched {len(shows_enriched)} / {len(show_targets)} TV shows & miniseries!")

    # Assemble unified Movies + TV Shows catalog
    entries = []
    seen_tc = set()
    seen_title_yr_kind = set()

    for tc, (_, row) in best_rows.items():
        ptitle, yr, im_rt, im_genres = imdb_movies[tc]
        ir, iv = imdb_rat[tc]
        title = (row.get("title") or ptitle).strip()
        nt = norm_title(title)
        if tc in seen_tc or (nt, yr, 0) in seen_title_yr_kind:
            continue
        seen_tc.add(tc)
        seen_title_yr_kind.add((nt, yr, 0))

        rt = int(float(row.get("runtime") or 0)) or im_rt or 105
        if rt < 58 or rt > 400:
            rt = im_rt or 105
        tr = round(float(row.get("vote_average") or ir), 1)
        if tr <= 0 or tr > 10:
            tr = ir

        genres = []
        for g in split_csv_list(row.get("genres", ""), 5):
            cg = GENRE_CANON.get(g)
            if cg and cg not in genres:
                genres.append(cg)
        if not genres:
            genres = im_genres[:4] or ["Drama"]

        directors = split_csv_list(row.get("directors", ""), 2)
        writers = split_csv_list(row.get("writers", ""), 3)
        cast = split_csv_list(row.get("cast", ""), 7)
        studios = split_csv_list(row.get("production_companies", ""), 3)
        keywords = [k.lower() for k in split_csv_list(row.get("keywords", ""), 16)]
        comp, dop = crew_by_tc.get(tc, ([], []))

        mp = mpaa_lookup.get((nt, yr)) or mpaa_lookup.get((nt, yr - 1)) or mpaa_lookup.get((nt, yr + 1)) or "NR"
        mc = meta_lookup.get((nt, yr)) or meta_lookup.get((nt, yr - 1)) or meta_lookup.get((nt, yr + 1)) or 0
        lang = (row.get("original_language") or "en").strip().lower()[:2] or "en"

        entries.append({
            "tc": tc, "title": title, "year": yr, "runtime": rt,
            "ir": round(ir, 1), "iv": iv, "tr": tr, "mc": mc, "mpaa": mp, "lang": lang,
            "genres": genres, "directors": directors, "writers": writers, "cast": cast,
            "composers": comp, "dops": dop, "studios": studios, "keywords": keywords,
            "poster": (row.get("poster_path") or "").strip(),
            "backdrop": (row.get("backdrop_path") or "").strip(),
            "overview": (row.get("overview") or "").strip()[:360],
            "tagline": (row.get("tagline") or "").strip()[:140],
        })

    for rec in recent_enriched:
        nt = norm_title(rec["title"])
        if rec["tc"] in seen_tc or (nt, rec["year"], 0) in seen_title_yr_kind:
            continue
        seen_tc.add(rec["tc"])
        seen_title_yr_kind.add((nt, rec["year"], 0))
        entries.append(rec)

    for rec in shows_enriched:
        nt = norm_title(rec["title"])
        if rec["tc"] in seen_tc or (nt, rec["year"], 1) in seen_title_yr_kind:
            continue
        seen_tc.add(rec["tc"])
        seen_title_yr_kind.add((nt, rec["year"], 1))
        entries.append(rec)

    # Sort by blended prominence so top movies & shows have low IDs
    entries.sort(key=lambda m: math.log10(m["iv"] + 10) * (m["ir"] ** 1.4), reverse=True)

    # 8. Build unified TF-IDF vocabulary, 12-dim Craft DNA, Moods & interned dictionaries!
    print(f"8/8 Computing TF-IDF, Craft DNA & Moods for {len(entries):,} movies & TV shows...")
    dir_ratings = collections.defaultdict(list)
    for m in entries:
        for d in m["directors"]:
            dir_ratings[d].append(m["ir"])
    dir_acclaim = {d: (sum(v) / len(v)) for d, v in dir_ratings.items()}

    mean_r = sum(m["ir"] for m in entries) / max(1, len(entries))
    C = 42000.0

    doc_tokens = []
    df = collections.Counter()
    for m in entries:
        toks = []
        seen_t = set()
        for kw in m["keywords"]:
            kclean = re.sub(r"[^a-z0-9 \-]", "", kw).strip()
            if len(kclean) >= 3 and kclean not in seen_t:
                seen_t.add(kclean)
                toks.append(kclean)
        for w in re.findall(r"[a-z]{4,}", (m["overview"] + " " + m["tagline"]).lower()):
            if w in STOPWORDS or w in seen_t:
                continue
            if len(w) > 6 and w.endswith("ing"):
                w = w[:-3]
            elif len(w) > 5 and w.endswith("ed"):
                w = w[:-2]
            elif len(w) > 5 and w.endswith("s") and not w.endswith("ss"):
                w = w[:-1]
            if len(w) >= 4 and w not in STOPWORDS and w not in seen_t:
                seen_t.add(w)
                toks.append(w)
        doc_tokens.append(toks)
        for t in toks:
            df[t] += 1

    N = len(entries)
    max_df = int(N * 0.28)
    vocab_terms = [t for t, c in df.items() if 4 <= c <= max_df]
    vocab_terms.sort(key=lambda t: df[t], reverse=True)
    vocab_terms = vocab_terms[:3600]
    kw_to_id = {t: i for i, t in enumerate(vocab_terms)}
    kw_idf = [round(math.log((N + 1.0) / (df[t] + 1.0)) + 1.0, 2) for t in vocab_terms]

    genre_list = sorted({g for m in entries for g in m["genres"]})
    genre_id = {g: i for i, g in enumerate(genre_list)}
    mood_id = {s: i for i, s in enumerate(MOOD_SLUGS)}

    person_id = {}
    person_list = []

    def intern_person(name: str) -> int:
        if name not in person_id:
            person_id[name] = len(person_list)
            person_list.append(name)
        return person_id[name]

    studio_counts = collections.Counter(s for m in entries for s in m["studios"])
    studio_list = [s for s, c in studio_counts.items() if c >= 3]
    studio_list.sort()
    studio_id = {s: i for i, s in enumerate(studio_list)}

    out_items = []
    tc_to_out_id = {}

    for i, m in enumerate(entries):
        tc_to_out_id[m["tc"]] = i
        raw_kw_set = set(m["keywords"])
        scored_toks = []
        for t in doc_tokens[i]:
            if t in kw_to_id:
                kid = kw_to_id[t]
                prio = kw_idf[kid] * (1.35 if t in raw_kw_set else 1.0)
                scored_toks.append((prio, kid))
        scored_toks.sort(reverse=True)
        top_kids = [kid for _, kid in scored_toks[:14]]

        asp, moods = compute_aspects_and_moods(m, dir_acclaim)
        # Slightly lower Bayesian prior for recent 2025/2026 titles & TV shows so fresh gems aren't artificially buried
        c_eff = C * (0.45 if m["year"] >= 2025 else 0.7 if m.get("tv") else 1.0)
        bayes = ((m["iv"] / (m["iv"] + c_eff)) * m["ir"] + (c_eff / (m["iv"] + c_eff)) * mean_r)
        if m["mc"] >= 50:
            bayes = bayes * 0.84 + (m["mc"] / 10.0) * 0.16
        bq = round(max(0.05, min(1.0, (bayes - 4.8) / 4.2)), 3)

        rec = {
            "tc": m["tc"],
            "t": m["title"],
            "y": m["year"],
            "rt": m["runtime"],
            "ir": m["ir"],
            "iv": m["iv"],
            "tr": m["tr"],
            "bq": bq,
            "lg": m["lang"],
            "g": [genre_id[g] for g in m["genres"]],
            "d": [intern_person(p) for p in m["directors"]],
            "c": [intern_person(p) for p in m["cast"]],
            "kw": top_kids,
            "md": [mood_id[s] for s in moods],
            "asp": asp,
            "p": m["poster"],
            "ov": m["overview"],
        }
        if m.get("tv"):
            rec["tv"] = m["tv"]  # 1 = TV Series, 2 = Miniseries
            if m.get("seasons"):
                rec["sn"] = m["seasons"]
            if m.get("episodes"):
                rec["ep"] = m["episodes"]
            if m.get("endYear"):
                rec["ey"] = m["endYear"]
            if m.get("runStatus"):
                rec["rs"] = m["runStatus"]
        if m["mc"]:
            rec["mc"] = m["mc"]
        if m["mpaa"] != "NR":
            rec["mp"] = m["mpaa"]
        if m["writers"]:
            rec["w"] = [intern_person(p) for p in m["writers"]]
        if m["composers"]:
            rec["cp"] = [intern_person(p) for p in m["composers"]]
        if m["dops"]:
            rec["dp"] = [intern_person(p) for p in m["dops"]]
        st_ids = [studio_id[s] for s in m["studios"] if s in studio_id]
        if st_ids:
            rec["st"] = st_ids
        if m["backdrop"]:
            rec["bg"] = m["backdrop"]
        if m["tagline"]:
            rec["tl"] = m["tagline"]
        out_items.append(rec)

    starter_ids = [tc_to_out_id[tc] for tc in STARTER_TCONSTS if tc in tc_to_out_id]
    movie_cnt = sum(1 for x in out_items if not x.get("tv"))
    tv_cnt = sum(1 for x in out_items if x.get("tv"))

    payload = {
        "version": 2,
        "builtAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "count": len(out_items),
        "movieCount": movie_cnt,
        "showCount": tv_cnt,
        "starterIds": starter_ids,
        "dict": {
            "genres": genre_list,
            "moods": MOOD_SLUGS,
            "people": person_list,
            "studios": studio_list,
            "keywords": vocab_terms,
            "kwIdf": kw_idf,
        },
        "movies": out_items,
    }

    out_path = os.path.join(DATA_DIR, "movies.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)

    sz_mb = os.path.getsize(out_path) / (1024.0 * 1024.0)
    yrs_m = collections.Counter(m["y"] for m in out_items if not m.get("tv"))
    yrs_tv = collections.Counter(m["y"] for m in out_items if m.get("tv"))
    print(f"\nDONE in {time.time() - t0:.1f}s!")
    print(f"  data/movies.json: {sz_mb:.2f} MB ({len(out_items):,} total: {movie_cnt:,} movies + {tv_cnt:,} TV shows)")
    print(f"  Recent movies -> 2024: {yrs_m[2024]}, 2025: {yrs_m[2025]}, 2026: {yrs_m[2026]}")
    print(f"  Recent shows  -> 2024: {yrs_tv[2024]}, 2025: {yrs_tv[2025]}, 2026: {yrs_tv[2026]}")
    print(f"  People indexed: {len(person_list):,} | Studios & Networks: {len(studio_list):,} | TF-IDF terms: {len(vocab_terms):,}")
    print(f"  Starter calibration items: {len(starter_ids)}/{len(STARTER_TCONSTS)}")


if __name__ == "__main__":
    main()
