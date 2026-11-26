#!/usr/bin/env python3
"""
MOVIE — High-Signal Cinema Catalog Compiler
===========================================
Merges official live IMDb feature film records & ratings, TMDB metadata/keywords/posters/backdrops,
composers & cinematographers (bloc_10k), MPAA ratings (mpaa_7k + imdb_top1k), Metacritic scores,
and major 2024–2026 theatrical hits (via IMDb suggestion + Wikipedia REST summaries) into a
compact, string-interned static database at data/movies.json (~4,500–5,200 films, ~2.8–3.5 MB).
"""
import collections
import concurrent.futures
import csv
import gzip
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
}

MOOD_SLUGS = [
    "mind-bending", "slow-burn", "feel-good", "adrenaline", "dark-gritty", "witty",
    "visual-feast", "tearjerker", "cozy", "whodunit", "arthouse", "epic"
]

GENRE_CANON = {
    "Sci-Fi": "Science Fiction",
    "Science Fiction": "Science Fiction",
    "Action": "Action",
    "Adventure": "Adventure",
    "Animation": "Animation",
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
}

STARTER_TCONSTS = [
    "tt0816692",  # Interstellar
    "tt6751668",  # Parasite
    "tt0468569",  # The Dark Knight
    "tt0245429",  # Spirited Away
    "tt8946378",  # Knives Out
    "tt6710474",  # Everything Everywhere All at Once
    "tt2582802",  # Whiplash
    "tt2278388",  # The Grand Budapest Hotel
    "tt4633694",  # Spider-Man: Into the Spider-Verse
    "tt5052448",  # Get Out
    "tt15239678", # Dune: Part Two
    "tt0111161",  # The Shawshank Redemption
    "tt3783958",  # La La Land
    "tt0829482",  # Superbad
    "tt2543164",  # Arrival
    "tt15398776", # Oppenheimer
]


def norm_title(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def clean_mpaa(raw: str) -> str:
    s = (raw or "").strip().upper()
    if s in ("G", "PG", "PG-13", "R", "NC-17"):
        return s
    if s in ("U", "ALL"):
        return "G"
    if s in ("UA", "U/A", "GP", "TV-PG", "APPROVED", "PASSED"):
        return "PG"
    if s in ("12", "12A", "TV-14", "PG13"):
        return "PG-13"
    if s in ("15", "16", "18", "A", "TV-MA", "X", "M", "M/PG"):
        return "R"
    return "NR"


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


def fetch_recent_enrichment(item):
    """Fetch official IMDb poster + cast + Wikipedia synopsis/director for major 2024–2026 hits."""
    tc, title, yr, rt, genres, ir, iv = item
    poster = ""
    cast = []
    overview = ""
    directors = []
    try:
        u = f"https://v3.sg.media-imdb.com/suggestion/t/{tc}.json"
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            d = json.loads(r.read().decode("utf-8", errors="ignore"))
        for row in d.get("d", []):
            if row.get("id") == tc or not poster:
                iu = (row.get("i") or {}).get("imageUrl", "")
                if iu:
                    # Use clean IMDb CDN resized poster (~380px wide) so thumbnails load fast!
                    poster = re.sub(r"\._V1_.*\.jpg$", "._V1_QL75_UX380_.jpg", iu)
                if row.get("s"):
                    cast = [x.strip() for x in row["s"].split(",") if x.strip()][:6]
                if row.get("id") == tc:
                    break
    except Exception:
        pass

    # Try Wikipedia REST summary for clean plot overview & director name
    wiki_slugs = [
        f"{title.replace(' ', '_')}_({yr}_film)",
        f"{title.replace(' ', '_')}_(film)",
        title.replace(" ", "_"),
    ]
    for slug in wiki_slugs:
        try:
            u = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(slug, safe="()_")
            req = urllib.request.Request(u, headers={"User-Agent": "LandrcyMovieRecommender/1.0"})
            with urllib.request.urlopen(req, timeout=7) as r:
                w = json.loads(r.read().decode("utf-8", errors="ignore"))
            ext = (w.get("extract") or "").strip()
            if ext and ("film" in ext.lower() or "movie" in ext.lower() or str(yr) in ext):
                overview = ext[:460]
                # Extract "directed by <Name>" cleanly
                m = re.search(r"directed by ([A-Z][a-zA-ZÀ-ÿ'.\-]+(?: [A-Z][a-zA-ZÀ-ÿ'.\-]+){1,2})", ext)
                if m:
                    directors = [m.group(1).strip(" .,")]
                break
        except Exception:
            continue

    return {
        "tc": tc, "title": title, "year": yr, "runtime": rt, "genres": genres,
        "ir": ir, "iv": iv, "poster": poster, "cast": cast,
        "overview": overview, "directors": directors
    }


def compute_aspects_and_moods(m: dict, dir_acclaim: dict[str, float]) -> tuple[list[int], list[str]]:
    """
    Compute 12-dimension craft & feel scores (0..100):
    [0:story, 1:twists, 2:acting, 3:directing, 4:visuals, 5:score,
     6:tension, 7:humor, 8:emotion, 9:world, 10:vibe, 11:dialogue]
    plus curated mood tags from MOOD_SLUGS.
    """
    gset = set(m["genres"])
    kw_blob = (" ".join(m["keywords"]) + " " + m["overview"] + " " + m["tagline"]).lower()
    ir = m["ir"]
    mc = m["mc"]
    rt = m["runtime"]
    st_low = {s.lower() for s in m["studios"]}
    cp_low = {c.lower() for c in m["composers"]}
    dp_low = {d.lower() for d in m["dops"]}

    def kw_hits(words):
        return sum(1 for w in words if w in kw_blob)

    qual_base = max(0.0, min(30.0, (ir - 5.2) * 8.5))
    mc_bonus = max(0.0, (mc - 68) * 0.45) if mc else 0.0

    # 0: Story & Plot
    story = 32 + qual_base + mc_bonus * 0.6 + (12 if "Drama" in gset or "Mystery" in gset else 0) + min(18, kw_hits(
        ["novel", "based on", "conspiracy", "investigation", "mystery", "secret", "betrayal", "journalist", "biography", "true story", "crime", "courtroom", "political"]
    ) * 6)

    # 1: Mind-Bending / Twists
    twists_hits = kw_hits([
        "twist", "time travel", "time loop", "dream", "memory", "amnesia", "hallucination",
        "paradox", "multiverse", "parallel universe", "alternate reality", "simulation",
        "mind", "psychological", "surreal", "nonlinear", "unreliable", "identity", "whodunit",
        "deception", "con artist", "illusion", "labyrinth", "mystery", "doppelganger", "schizophrenia"
    ])
    twists = 14 + (14 if "Mystery" in gset else 0) + (10 if "Science Fiction" in gset else 0) + (8 if "Thriller" in gset else 0) + min(54, twists_hits * 14)

    # 2: Acting & Cast
    acting = 30 + qual_base + mc_bonus * 0.7 + (14 if "Drama" in gset else 0) + (8 if "History" in gset else 0) + min(16, kw_hits(
        ["character study", "family", "marriage", "relationship", "portrait", "biopic", "theatre", "actor", "ensemble", "coming of age", "grief", "brother", "father", "mother"]
    ) * 5)

    # 3: Directing (auteur track record + acclaim)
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
        "cat and mouse", "monster", "alien", "apocalypse", "war", "battle", "sniper", "stalker"
    ])
    tension = 18 + (22 if "Thriller" in gset else 0) + (18 if "Action" in gset or "Horror" in gset else 0) + (14 if "Crime" in gset or "War" in gset else 0) + min(34, tens_hits * 8)

    # 7: Humor & Wit
    hum_hits = kw_hits(["comedy", "satire", "parody", "dark comedy", "black comedy", "funny", "hilarious", "witty", "absurd", "slapstick", "buddy", "spoof", "farce", "irony", "deadpan"])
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
        "ancient", "time travel", "multiverse", "colony", "steampunk", "historical", "expedition"
    ])
    world = 16 + (26 if "Science Fiction" in gset or "Fantasy" in gset else 0) + (16 if "Adventure" in gset or "Animation" in gset else 0) + (10 if rt >= 140 else 0) + min(34, world_hits * 9)

    # 10: Atmosphere & Vibe
    vibe_hits = kw_hits([
        "noir", "neo-noir", "gothic", "atmospheric", "slow burn", "surreal", "dream", "haunted",
        "isolation", "rain", "fog", "lonely", "melancholy", "existential", "cult", "psychological",
        "cyberpunk", "vampire", "ghost", "folk horror", "mystery", "desert", "winter", "night"
    ])
    vibe = 24 + qual_base * 0.5 + (14 if "Horror" in gset or "Mystery" in gset or "Science Fiction" in gset else 0) + (14 if "a24" in st_low or "studio ghibli" in st_low or "neon" in st_low else 0) + min(32, vibe_hits * 9)

    # 11: Sharp Dialogue
    dial_hits = kw_hits(["courtroom", "lawyer", "satire", "witty", "dialogue", "journalist", "writer", "playwright", "theater", "con artist", "politics", "debate", "whodunit", "detective", "dark comedy", "gangster"])
    dialogue = 22 + qual_base * 0.55 + (14 if "Comedy" in gset or "Crime" in gset or "Mystery" in gset else 0) + min(34, dial_hits * 10)

    raw_asp = [story, twists, acting, directing, visuals, score, tension, humor, emotion, world, vibe, dialogue]
    asp = [int(max(8, min(99, round(v)))) for v in raw_asp]

    # Curated Mood Tags
    moods = []
    if twists >= 58 or kw_hits(["time travel", "dream", "paradox", "multiverse", "mind", "nonlinear", "simulation", "amnesia"]) >= 1:
        moods.append("mind-bending")
    if (vibe >= 60 and ("Thriller" in gset or "Mystery" in gset or "Drama" in gset or "Horror" in gset)) and "Action" not in gset and rt >= 102:
        moods.append("slow-burn")
    if (humor >= 52 or emotion >= 62) and "Horror" not in gset and ("Comedy" in gset or "Family" in gset or "Animation" in gset or "Romance" in gset or "Music" in gset) and kw_hits(["serial killer", "murder", "torture", "dystopia", "apocalypse"]) == 0:
        moods.append("feel-good")
    if tension >= 62 and ("Action" in gset or "Adventure" in gset or "Thriller" in gset) and kw_hits(["chase", "heist", "fight", "battle", "explosion", "assassin", "spy", "martial arts", "race", "mission", "escape", "survival"]) >= 1:
        moods.append("adrenaline")
    if ("Crime" in gset or "Horror" in gset or "Thriller" in gset or "War" in gset) and (kw_hits(["noir", "serial killer", "murder", "revenge", "dark", "brutal", "gangster", "cartel", "prison", "bleak", "corruption", "dystopia"]) >= 1 or m["mpaa"] == "R"):
        moods.append("dark-gritty")
    if humor >= 56 and (dialogue >= 54 or kw_hits(["satire", "dark comedy", "black comedy", "witty", "parody", "con artist", "irony", "deadpan"]) >= 1):
        moods.append("witty")
    if visuals >= 66 or has_leg_dop or "Animation" in gset:
        moods.append("visual-feast")
    if emotion >= 64 and ("Drama" in gset or "Romance" in gset or "War" in gset or "Animation" in gset) and kw_hits(["grief", "loss", "terminal", "heartbreak", "sacrifice", "love", "death", "father", "mother", "childhood", "holocaust", "tragedy"]) >= 1:
        moods.append("tearjerker")
    if ("Family" in gset or "Animation" in gset or "Romance" in gset or "Comedy" in gset) and "Horror" not in gset and "Thriller" not in gset and ("studio ghibli" in st_low or "pixar" in st_low or kw_hits(["christmas", "holiday", "cooking", "bakery", "small town", "friendship", "dog", "magic", "summer", "cozy", "charming"]) >= 1):
        moods.append("cozy")
    if "Mystery" in gset and kw_hits(["detective", "whodunit", "murder", "investigation", "clue", "suspect", "mansion", "disappearance", "missing", "conspiracy", "secret"]) >= 1:
        moods.append("whodunit")
    if ("a24" in st_low or "neon" in st_low or "searchlight pictures" in st_low or "fox searchlight pictures" in st_low or (m["lang"] != "en" and ir >= 7.5) or kw_hits(["surreal", "existential", "arthouse", "allegory", "absurd", "poetic", "experimental"]) >= 1) and ir >= 6.8:
        moods.append("arthouse")
    if (world >= 62 and rt >= 128) or (rt >= 145 and ("Adventure" in gset or "History" in gset or "War" in gset or "Science Fiction" in gset or "Fantasy" in gset)):
        moods.append("epic")

    return asp, moods


def main():
    t0 = time.time()
    os.makedirs(DATA_DIR, exist_ok=True)

    # 1. Load live 2026 IMDb ratings
    print("1/6 Loading live IMDb ratings...")
    imdb_rat = {}
    with gzip.open(os.path.join(RAW_DIR, "imdb_ratings.tsv.gz"), "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            tc, rt, nv = line.rstrip("\n").split("\t")
            nv_i = int(nv)
            if nv_i >= 5000:
                imdb_rat[tc] = (float(rt), nv_i)

    # 2. Load verified IMDb feature films (titleType == 'movie')
    print("2/6 Scanning verified IMDb feature films...")
    imdb_movies = {}
    with gzip.open(os.path.join(RAW_DIR, "imdb_basics.tsv.gz"), "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 9:
                continue
            tc, ttype, ptitle, otitle, is_adult, sy, ey, rt_min, genres = parts
            if ttype != "movie" or is_adult == "1":
                continue
            if tc not in imdb_rat:
                continue
            yr = int(sy) if sy.isdigit() else 0
            rm = int(rt_min) if rt_min.isdigit() else 0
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
    print(f"    Verified IMDb feature films (>=5k votes): {len(imdb_movies):,}")

    # 3. Load Composers & Cinematographers from bloc_10k + MPAA & Metacritic from mpaa_7k & imdb_top1k
    print("3/6 Loading composers, cinematographers, MPAA ratings & Metacritic scores...")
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

    # 4. Scan henry_tmdb_imdb.csv and select high-signal feature films
    print("4/6 Filtering high-signal TMDB+IMDb movies...")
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
            # Curated inclusion criteria: mainstream hits + acclaimed gems + modern 2023+ releases!
            keep = (
                (iv >= 52000)
                or (iv >= 18000 and ir >= 7.5)
                or (iv >= 12000 and ir >= 7.9)
                or (yr >= 2023 and iv >= 25000)
                or (tc in STARTER_TCONSTS)
            )
            if not keep:
                continue
            richness = len(row.get("keywords") or "") + len(row.get("cast") or "") + (200 if row.get("backdrop_path") else 0)
            prev = best_rows.get(tc)
            if prev is None or richness > prev[0]:
                best_rows[tc] = (richness, row)

    print(f"    Selected {len(best_rows):,} rich TMDB+IMDb films")

    # 5. Enrich top ~110 major 2024–2026 hits missing from henry_tmdb_imdb.csv!
    recent_missing = []
    for tc, (ptitle, yr, rm, im_genres) in imdb_movies.items():
        if tc in best_rows:
            continue
        ir, iv = imdb_rat[tc]
        if yr >= 2024 and iv >= 70000 and ir >= 5.2:
            recent_missing.append((iv, tc, ptitle, yr, rm, im_genres, ir))
    recent_missing.sort(reverse=True)
    recent_targets = [(tc, ptitle, yr, rm, im_genres, ir, iv) for (iv, tc, ptitle, yr, rm, im_genres, ir) in recent_missing[:110]]
    print(f"5/6 Enriching {len(recent_targets)} major 2024–2026 releases via IMDb + Wikipedia...")

    recent_enriched = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        for res in ex.map(fetch_recent_enrichment, recent_targets):
            if res["poster"] and res["overview"]:
                recent_enriched.append(res)
    print(f"    Successfully enriched {len(recent_enriched)} / {len(recent_targets)} 2024–2026 films!")

    # Assemble unified movie list
    movies = []
    seen_title_yr = set()

    for tc, (_, row) in best_rows.items():
        ptitle, yr, im_rt, im_genres = imdb_movies[tc]
        ir, iv = imdb_rat[tc]
        title = (row.get("title") or ptitle).strip()
        nt = norm_title(title)
        if (nt, yr) in seen_title_yr:
            continue
        seen_title_yr.add((nt, yr))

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
            genres = im_genres[:4]
        if not genres:
            genres = ["Drama"]

        directors = split_csv_list(row.get("directors", ""), 2)
        writers = split_csv_list(row.get("writers", ""), 3)
        cast = split_csv_list(row.get("cast", ""), 7)
        studios = split_csv_list(row.get("production_companies", ""), 3)
        keywords = [k.lower() for k in split_csv_list(row.get("keywords", ""), 16)]
        comp, dop = crew_by_tc.get(tc, ([], []))

        # MPAA & Metacritic lookup (±1 year tolerance)
        mp = mpaa_lookup.get((nt, yr)) or mpaa_lookup.get((nt, yr - 1)) or mpaa_lookup.get((nt, yr + 1)) or "NR"
        mc = meta_lookup.get((nt, yr)) or meta_lookup.get((nt, yr - 1)) or meta_lookup.get((nt, yr + 1)) or 0
        lang = (row.get("original_language") or "en").strip().lower()[:2] or "en"

        movies.append({
            "tc": tc,
            "title": title,
            "year": yr,
            "runtime": rt,
            "ir": round(ir, 1),
            "iv": iv,
            "tr": tr,
            "mc": mc,
            "mpaa": mp,
            "lang": lang,
            "genres": genres,
            "directors": directors,
            "writers": writers,
            "cast": cast,
            "composers": comp,
            "dops": dop,
            "studios": studios,
            "keywords": keywords,
            "poster": (row.get("poster_path") or "").strip(),
            "backdrop": (row.get("backdrop_path") or "").strip(),
            "overview": (row.get("overview") or "").strip()[:360],
            "tagline": (row.get("tagline") or "").strip()[:140],
        })

    for rec in recent_enriched:
        nt = norm_title(rec["title"])
        if (nt, rec["year"]) in seen_title_yr:
            continue
        seen_title_yr.add((nt, rec["year"]))
        movies.append({
            "tc": rec["tc"],
            "title": rec["title"],
            "year": rec["year"],
            "runtime": rec["runtime"] or 115,
            "ir": round(rec["ir"], 1),
            "iv": rec["iv"],
            "tr": round(rec["ir"], 1),
            "mc": 0,
            "mpaa": "NR",
            "lang": "en",
            "genres": rec["genres"] or ["Drama"],
            "directors": rec["directors"],
            "writers": [],
            "cast": rec["cast"],
            "composers": [],
            "dops": [],
            "studios": [],
            "keywords": [],
            "poster": rec["poster"],
            "backdrop": "",
            "overview": rec["overview"][:360],
            "tagline": "",
        })

    # Sort movies by blended prominence (votes * rating) so top films have clean low IDs
    movies.sort(key=lambda m: math.log10(m["iv"] + 10) * (m["ir"] ** 1.4), reverse=True)

    # 6. Build TF-IDF keyword + overview vocabulary, director acclaim averages, 12-dim aspects & moods!
    print(f"6/6 Computing TF-IDF vectors, 12-dim Craft DNA & Moods for {len(movies):,} films...")
    dir_ratings = collections.defaultdict(list)
    for m in movies:
        for d in m["directors"]:
            dir_ratings[d].append(m["ir"])
    dir_acclaim = {d: (sum(v) / len(v)) for d, v in dir_ratings.items()}

    # Bayesian quality baseline
    mean_r = sum(m["ir"] for m in movies) / max(1, len(movies))
    C = 45000.0

    # Tokenize semantic keywords + crisp overview nouns/adjectives
    doc_tokens = []
    df = collections.Counter()
    for m in movies:
        toks = []
        seen_t = set()
        # Priority 1: TMDB explicit keywords (rich phrases!)
        for kw in m["keywords"]:
            kclean = re.sub(r"[^a-z0-9 \-]", "", kw).strip()
            if len(kclean) >= 3 and kclean not in seen_t:
                seen_t.add(kclean)
                toks.append(kclean)
        # Priority 2: Meaningful synopsis & tagline words
        for w in re.findall(r"[a-z]{4,}", (m["overview"] + " " + m["tagline"]).lower()):
            if w in STOPWORDS or w in seen_t:
                continue
            # Light suffix trim so "murders"/"murdered" -> "murder"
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

    N = len(movies)
    max_df = int(N * 0.28)
    # Keep top 3,200 informative vocabulary terms
    vocab_terms = [t for t, c in df.items() if 4 <= c <= max_df]
    vocab_terms.sort(key=lambda t: df[t], reverse=True)
    vocab_terms = vocab_terms[:3200]
    kw_to_id = {t: i for i, t in enumerate(vocab_terms)}
    kw_idf = [round(math.log((N + 1.0) / (df[t] + 1.0)) + 1.0, 2) for t in vocab_terms]

    # Intern genres, people, studios, moods
    genre_list = sorted({g for m in movies for g in m["genres"]})
    genre_id = {g: i for i, g in enumerate(genre_list)}
    mood_id = {s: i for i, s in enumerate(MOOD_SLUGS)}

    person_id = {}
    person_list = []

    def intern_person(name: str) -> int:
        if name not in person_id:
            person_id[name] = len(person_list)
            person_list.append(name)
        return person_id[name]

    studio_counts = collections.Counter(s for m in movies for s in m["studios"])
    studio_list = [s for s, c in studio_counts.items() if c >= 3]
    studio_list.sort()
    studio_id = {s: i for i, s in enumerate(studio_list)}

    movies_out = []
    tc_to_out_id = {}

    for i, m in enumerate(movies):
        tc_to_out_id[m["tc"]] = i
        # Pick up to 14 highest-IDF semantic tokens (prioritizing TMDB keywords first)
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
        bayes = ((m["iv"] / (m["iv"] + C)) * m["ir"] + (C / (m["iv"] + C)) * mean_r)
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
        movies_out.append(rec)

    starter_ids = [tc_to_out_id[tc] for tc in STARTER_TCONSTS if tc in tc_to_out_id]

    payload = {
        "version": 1,
        "builtAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "count": len(movies_out),
        "starterIds": starter_ids,
        "dict": {
            "genres": genre_list,
            "moods": MOOD_SLUGS,
            "people": person_list,
            "studios": studio_list,
            "keywords": vocab_terms,
            "kwIdf": kw_idf,
        },
        "movies": movies_out,
    }

    out_path = os.path.join(DATA_DIR, "movies.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)

    sz_mb = os.path.getsize(out_path) / (1024.0 * 1024.0)
    yrs = [m["y"] for m in movies_out if m["y"]]
    mpaa_cnt = sum(1 for m in movies_out if m.get("mp"))
    comp_cnt = sum(1 for m in movies_out if m.get("cp"))
    recent_cnt = sum(1 for m in movies_out if m["y"] >= 2024)
    print(f"\nDONE in {time.time()-t0:.1f}s!")
    print(f"  data/movies.json: {sz_mb:.2f} MB ({len(movies_out):,} films, years {min(yrs)}–{max(yrs)})")
    print(f"  People indexed: {len(person_list):,} | Studios: {len(studio_list):,} | TF-IDF terms: {len(vocab_terms):,}")
    print(f"  With MPAA rating: {mpaa_cnt:,} | With Composer: {comp_cnt:,} | 2024–2026 films: {recent_cnt:,}")
    print(f"  Starter calibration films: {len(starter_ids)}/{len(STARTER_TCONSTS)}")


if __name__ == "__main__":
    main()
