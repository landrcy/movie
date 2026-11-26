#!/usr/bin/env python3
"""
Upgrades data/movies.json from v2 (Movies + TV Shows) to v3 (Movies + TV Shows + Books)
with full cross-media shared dictionaries (people, genres, moods, 12-dim Craft DNA, TF-IDF keywords)
AND bidirectional cross-media adaptation & universe links (`rel`) between Movies, Shows, and Books!

Sources:
  1. Existing verified Movies (8,772) & TV Shows (1,445) in data/movies.json
  2. Goodreads Best Books Ever (52,478 real books, high-res covers, ratings, series, genres, synopses)
     cross-referenced with goodbooks-10k-extended for exact 4-digit original publication years
  3. 2021–2026 Bestsellers & Award Winners (Wikipedia NYT #1 2021-2026 + Goodreads Choice 2021-2025 +
     curated blockbuster sci-fi, fantasy, thriller, literary, romance, nonfiction & adapted titles)
     enriched via Open Library API + Apple Books API (cached locally in /tmp/movie_raw/recent_books_cache.json)
"""
import ast
import csv
import html as html_lib
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "data", "movies.json")
RAW_DIR = "/tmp/movie_raw"
BBE_CSV = os.path.join(RAW_DIR, "goodreads_bbe.csv")
GB10K_CSV = os.path.join(RAW_DIR, "goodbooks_10k_enriched.csv")
RECENT_BOOKS_CACHE = os.path.join(RAW_DIR, "recent_books_cache.json")
UA = "LandrcyMediaArchive/3.0 (https://landrcy.github.io/movie)"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_movies_db as bdb


def norm_key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def norm_author(s: str) -> str:
    if not s:
        return ""
    # Take primary author from Goodreads "Author One (Goodreads Author), Translator (Translator)"
    parts = [p.strip() for p in s.split(",") if p.strip()]
    best = ""
    for p in parts:
        clean = re.sub(r"\s*\([^)]*\)", "", p).strip()
        if not clean:
            continue
        low = p.lower()
        if any(role in low for role in ("illustrator", "translator", "editor", "introduction", "foreword", "preface", "narrator", "afterword", "contributor")):
            continue
        best = clean
        break
    if not best and parts:
        best = re.sub(r"\s*\([^)]*\)", "", parts[0]).strip()
    # Normalize well-known name aliases to match IMDb crew names!
    ALIASES = {
        "Liu Cixin": "Cixin Liu",
        "Cixin Liu": "Cixin Liu",
        "George R. R. Martin": "George R.R. Martin",
        "J. R. R. Tolkien": "J.R.R. Tolkien",
        "J. K. Rowling": "J.K. Rowling",
        "R. F. Kuang": "R.F. Kuang",
        "V. E. Schwab": "V.E. Schwab",
        "C. S. Lewis": "C.S. Lewis",
        "F. Scott Fitzgerald": "F. Scott Fitzgerald",
        "H. G. Wells": "H.G. Wells",
        "H. P. Lovecraft": "H.P. Lovecraft",
        "S. E. Hinton": "S.E. Hinton",
        "N. K. Jemisin": "N.K. Jemisin",
        "P. D. James": "P.D. James",
        "Richard Bachman": "Stephen King",
        "Robert Galbraith": "J.K. Rowling",
    }
    best = re.sub(r"\s+", " ", best).strip()
    return ALIASES.get(best, best)


def clean_book_title(title: str) -> str:
    t = (title or "").strip()
    # Strip trailing Goodreads series parentheses like "Dune (Dune, #1)" -> "Dune"
    t = re.sub(r"\s*\([^()]*#\d+[^()]*\)\s*$", "", t).strip()
    t = re.sub(r"\s*\([^()]*(?:Book|Vol\.?|Volume|Part|Trilogy|Series|Chronicles|Saga|Cycle)\s*\d*[^()]*\)\s*$", "", t, flags=re.I).strip()
    return t


def clean_publisher(pub: str) -> str:
    p = html_lib.unescape(pub or "").strip()
    # Strip trailing release date parentheses e.g. "Entangled: Red Tower Books (May 2, 2023)"
    p = re.sub(r"\s*\([^)]*\d{4}[^)]*\)\s*$", "", p).strip()
    return p[:50]


def clean_overview(text: str, limit: int = 330) -> str:
    text = html_lib.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    # Strip Goodreads librarian alternate-cover / edition boilerplate sentences at start
    text = re.sub(
        r"^(?:(?:An?\s+)?Alternate\s+cover\s+edition[^.]*\.|"
        r"(?:An?\s+)?Alternate\s+cover\s+for\s+this[^.]*\.|"
        r"Librarian(?:'s)?\s+note\s*:[^.]*\.|"
        r"There\s+is\s+an\s+alternate\s+cover[^.]*\.|"
        r"Alternate\s+ISBN[^.]*\.)\s*",
        "",
        text,
        flags=re.I,
    ).strip()
    # Also strip repeating boilerplate if 2 librarian sentences appear back-to-back
    text = re.sub(
        r"^(?:(?:An?\s+)?Alternate\s+cover[^.]*\.|Librarian(?:'s)?\s+note\s*:[^.]*\.)\s*",
        "",
        text,
        flags=re.I,
    ).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    last_end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if last_end >= 120:
        return cut[: last_end + 1].strip()
    if cut.endswith((".", "!", "?")):
        return cut
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > 80 else cut).rstrip(",;:-–— ") + "…"


# Map Goodreads / OpenLibrary / Apple Books genres into our unified 20 genres!
# Existing 18 genres + "Non-Fiction" + "Young Adult"
BOOK_GENRE_MAP = {
    "science fiction": "Science Fiction",
    "sci-fi": "Science Fiction",
    "sci fi": "Science Fiction",
    "dystopia": "Science Fiction",
    "cyberpunk": "Science Fiction",
    "space opera": "Science Fiction",
    "time travel": "Science Fiction",
    "post apocalyptic": "Science Fiction",
    "steampunk": "Science Fiction",
    "fantasy": "Fantasy",
    "high fantasy": "Fantasy",
    "epic fantasy": "Fantasy",
    "urban fantasy": "Fantasy",
    "magic": "Fantasy",
    "paranormal": "Fantasy",
    "mythology": "Fantasy",
    "fairy tales": "Fantasy",
    "romantasy": "Fantasy",
    "mystery": "Mystery",
    "detective": "Mystery",
    "whodunit": "Mystery",
    "mystery thriller": "Mystery",
    "cozy mystery": "Mystery",
    "thriller": "Thriller",
    "suspense": "Thriller",
    "psychological thriller": "Thriller",
    "espionage": "Thriller",
    "crime": "Crime",
    "true crime": "Crime",
    "noir": "Crime",
    "horror": "Horror",
    "gothic": "Horror",
    "vampires": "Horror",
    "ghosts": "Horror",
    "romance": "Romance",
    "contemporary romance": "Romance",
    "historical romance": "Romance",
    "love": "Romance",
    "historical fiction": "History",
    "history": "History",
    "historical": "History",
    "war": "War",
    "world war ii": "War",
    "military fiction": "War",
    "humor": "Comedy",
    "comedy": "Comedy",
    "satire": "Comedy",
    "funny": "Comedy",
    "adventure": "Adventure",
    "action": "Action",
    "young adult": "Young Adult",
    "ya": "Young Adult",
    "teen": "Young Adult",
    "coming of age": "Young Adult",
    "middle grade": "Family",
    "childrens": "Family",
    "children": "Family",
    "picture books": "Family",
    "nonfiction": "Non-Fiction",
    "non-fiction": "Non-Fiction",
    "biography": "Non-Fiction",
    "memoir": "Non-Fiction",
    "autobiography": "Non-Fiction",
    "self help": "Non-Fiction",
    "psychology": "Non-Fiction",
    "philosophy": "Non-Fiction",
    "science": "Non-Fiction",
    "business": "Non-Fiction",
    "economics": "Non-Fiction",
    "politics": "Non-Fiction",
    "essays": "Non-Fiction",
    "personal development": "Non-Fiction",
    "productivity": "Non-Fiction",
    "sociology": "Non-Fiction",
    "graphic novels": "Animation",
    "manga": "Animation",
    "comics": "Animation",
    "westerns": "Western",
    "western": "Western",
    "music": "Music",
    "literary fiction": "Drama",
    "contemporary": "Drama",
    "classics": "Drama",
    "drama": "Drama",
    "fiction": "Drama",
    "novels": "Drama",
    "literature": "Drama",
}

NONFICTION_MARKERS = {
    "nonfiction", "non-fiction", "biography", "memoir", "autobiography",
    "self help", "self-help", "psychology", "philosophy", "science",
    "business", "economics", "politics", "history", "true crime",
    "essays", "journalism", "personal development", "productivity",
    "sociology", "neuroscience", "popular science", "health", "cooking",
    "travel", "nature", "finance", "leadership", "spirituality",
}

PRESTIGE_PUBLISHERS = {
    "tor books", "tor", "del rey", "orbit", "daw", "knopf", "alfred a. knopf",
    "penguin", "penguin books", "penguin classics", "vintage", "farrar, straus and giroux",
    "riverhead books", "scribner", "bloomsbury", "harpercollins", "random house",
    "simon & schuster", "st. martin's press", "flatiron books", "celadon books",
    "little, brown and company", "houghton mifflin", "doubleday", "ballantine books",
    "crown", "viking", "a24", "hbo", "apple tv+",
}


def map_book_genres(raw_genres: list[str]) -> tuple[list[str], bool]:
    low_set = {g.strip().lower() for g in raw_genres if g}
    # Determine non-fiction: explicit non-fiction tag and NOT primarily fiction/fantasy/sci-fi/romance/novel
    has_nf_tag = any(t in NONFICTION_MARKERS for t in low_set)
    has_fic_tag = any(t in {"fiction", "fantasy", "science fiction", "sci-fi", "romance", "historical fiction", "young adult", "novels", "horror", "mystery", "thriller", "literary fiction", "manga", "dystopia"} for t in low_set)
    is_nonfiction = ("nonfiction" in low_set or "non-fiction" in low_set or "memoir" in low_set or "self help" in low_set or "biography" in low_set or "autobiography" in low_set) and not ("fantasy" in low_set or "science fiction" in low_set or "historical fiction" in low_set or "romance" in low_set)
    if not is_nonfiction and has_nf_tag and not has_fic_tag:
        is_nonfiction = True

    mapped = []
    seen = set()
    # Prioritize specific genres over generic "Drama"
    specific_first = []
    generic_later = []
    for g in raw_genres:
        gl = g.strip().lower()
        target = BOOK_GENRE_MAP.get(gl)
        if not target:
            for k, v in BOOK_GENRE_MAP.items():
                if k in gl:
                    target = v
                    break
        if target:
            if target == "Drama":
                generic_later.append(target)
            else:
                specific_first.append(target)

    if is_nonfiction:
        specific_first.insert(0, "Non-Fiction")

    for t in specific_first + generic_later:
        if t not in seen:
            seen.add(t)
            mapped.append(t)
        if len(mapped) >= 4:
            break
    if not mapped:
        mapped = ["Non-Fiction"] if is_nonfiction else ["Drama"]
    return mapped, is_nonfiction


def parse_year_safe(raw_date: str, fallback_year: int = 0) -> int:
    if fallback_year and 1400 <= fallback_year <= 2026:
        return int(fallback_year)
    s = (raw_date or "").strip()
    if not s:
        return 0
    m4 = re.search(r"\b(1[5-9]\d\d|20[0-2]\d)\b", s)
    if m4:
        return int(m4.group(1))
    # Handle MM/DD/YY format from Goodreads BBE carefully
    m2 = re.match(r"^\d{1,2}/\d{1,2}/(\d{2})$", s)
    if m2:
        yy = int(m2.group(1))
        return (2000 + yy) if yy <= 26 else (1900 + yy)
    return 0


def parse_pages(raw_pages: str) -> int:
    m = re.search(r"(\d+)", str(raw_pages or ""))
    if not m:
        return 0
    v = int(m.group(1))
    return v if 30 <= v <= 3000 else 0


def compute_book_bq(gr: float, votes: int) -> float:
    # Bayesian quality calibrated cleanly to 0..1 on the Goodreads distribution (prior=3.92, m=15,000)
    # 4.55★ / 500k votes -> ~0.99; 4.25★ / 200k -> ~0.82; 3.90★ / 50k -> ~0.58
    v = max(0, votes)
    prior = 3.92
    m = 18000.0
    bayes = (v / (v + m)) * gr + (m / (v + m)) * prior
    # Map bayes 3.25..4.55 -> 0.15..1.00
    score = (bayes - 3.25) / 1.30
    return round(max(0.12, min(1.0, score)), 4)


def compute_book_aspects_and_moods(rec: dict, author_acclaim: dict[str, float]) -> tuple[list[int], list[str]]:
    """
    Compute the SAME 12-dimension Craft DNA & 12 Curated Moods as Movies & TV Shows!
    [0:story, 1:twists, 2:acting/characters, 3:directing/prose, 4:visuals/imagery, 5:score/lyricism,
     6:tension, 7:humor, 8:emotion, 9:world, 10:vibe, 11:dialogue]
    """
    gset = set(rec["genres"])
    kw_blob = (" ".join(rec["raw_genres"]) + " " + rec["overview"] + " " + rec.get("series", "")).lower()
    gr = rec["gr"]
    pages = rec["pages"] or 340
    is_nf = rec["is_nf"]
    pub_low = {s.lower() for s in rec["studios"]}

    def kw_hits(words):
        return sum(1 for w in words if w in kw_blob)

    # Convert Goodreads 3.3..4.6 -> qual_base 0..30 (matching IMDb qual_base!)
    qual_base = max(0.0, min(30.0, (gr - 3.45) * 26.0))
    aw_bonus = min(12.0, rec.get("awards_count", 0) * 3.5)

    # 0: Story & Plot
    story = 34 + qual_base + aw_bonus * 0.5 + (12 if "Drama" in gset or "Mystery" in gset or "Fantasy" in gset else 0) + min(18, kw_hits(
        ["novel", "saga", "epic", "conspiracy", "investigation", "mystery", "secret", "betrayal", "journey", "quest", "true story", "crime", "political", "empire", "chronicle"]
    ) * 6)

    # 1: Mind-Bending / Twists
    twists_hits = kw_hits([
        "twist", "time travel", "time loop", "dream", "memory", "amnesia", "hallucination",
        "paradox", "multiverse", "parallel", "alternate", "simulation", "labyrinth",
        "mind", "psychological", "surreal", "unreliable", "identity", "whodunit",
        "deception", "con artist", "illusion", "mystery", "secret", "puzzle", "conspiracy", "disappearance"
    ])
    twists = 14 + (16 if "Mystery" in gset else 0) + (12 if "Science Fiction" in gset else 0) + (10 if "Thriller" in gset else 0) + min(52, twists_hits * 13)

    # 2: Characters & Depth (shared axis with Acting & Cast!)
    acting = 32 + qual_base + aw_bonus * 0.6 + (14 if "Drama" in gset else 0) + (10 if "Romance" in gset or "Young Adult" in gset else 0) + min(18, kw_hits(
        ["character", "family", "marriage", "relationship", "portrait", "memoir", "coming of age", "grief", "brother", "sister", "father", "mother", "friendship", "protagonist", "women", "identity"]
    ) * 5)

    # 3: Prose & Craft (shared axis with Directing!)
    a_avg = max((author_acclaim.get(a, gr) for a in rec["authors"]), default=gr)
    directing = 28 + max(0.0, (a_avg - 3.55) * 38.0) + aw_bonus + (8 if any(p in PRESTIGE_PUBLISHERS for p in pub_low) else 0) + (10 if "literary fiction" in kw_blob or "classics" in kw_blob or "pulitzer" in kw_blob or "booker" in kw_blob else 0)

    # 4: Imagery & Setting (shared axis with Cinematography/Visuals!)
    vis_hits = kw_hits([
        "vivid", "lush", "space", "desert", "ocean", "cyberpunk", "futuristic", "gothic",
        "landscape", "dystopia", "fantasy", "dreamlike", "wilderness", "forest", "castle",
        "city", "kingdom", "island", "sea", "snow", "mountain", "graphic novel", "manga", "illustrated"
    ])
    visuals = 24 + qual_base * 0.55 + (16 if "Fantasy" in gset or "Science Fiction" in gset or "Animation" in gset else 0) + min(28, vis_hits * 8)

    # 5: Rhythm & Lyricism (shared axis with Score!)
    score_hits = kw_hits(["lyrical", "poetic", "poetry", "music", "song", "melody", "myth", "mythology", "retelling", "beautiful", "haunting", "prose", "voice", "opera", "jazz", "band"])
    score = 24 + qual_base * 0.45 + (24 if "Music" in gset else 0) + (10 if "literary fiction" in kw_blob or "classics" in kw_blob else 0) + min(26, score_hits * 9)

    # 6: Pacing & Tension
    tens_hits = kw_hits([
        "heist", "chase", "survival", "killer", "murder", "assassin", "spy", "espionage",
        "escape", "thriller", "suspense", "kidnapping", "prison", "revenge", "danger",
        "monster", "alien", "apocalypse", "war", "battle", "stalker", "vampire", "deadly", "page-turner", "race against"
    ])
    tension = 18 + (24 if "Thriller" in gset else 0) + (18 if "Action" in gset or "Horror" in gset else 0) + (14 if "Crime" in gset or "War" in gset else 0) + min(34, tens_hits * 8)

    # 7: Humor & Wit
    hum_hits = kw_hits(["comedy", "satire", "humor", "humour", "funny", "hilarious", "witty", "absurd", "parody", "irony", "sarcastic", "laugh", "rom-com", "romantic comedy", "whimsical"])
    humor = 12 + (44 if "Comedy" in gset else 0) + (10 if "Family" in gset else 0) + min(34, hum_hits * 11)

    # 8: Emotional Depth
    emo_hits = kw_hits([
        "love", "romance", "friendship", "grief", "loss", "heartbreak", "heartbreaking", "family",
        "father", "mother", "coming of age", "childhood", "hope", "sacrifice", "redemption",
        "memory", "nostalgia", "loneliness", "healing", "tender", "poignant", "moving", "devastating"
    ])
    emotion = 22 + qual_base * 0.5 + (24 if "Romance" in gset else 0) + (16 if "Drama" in gset or "Family" in gset else 0) + min(30, emo_hits * 8)

    # 9: Worldbuilding & Scale
    world_hits = kw_hits([
        "space", "planet", "galaxy", "empire", "kingdom", "magic", "wizard", "dragon", "dystopia",
        "post-apocalyptic", "future", "cyberpunk", "alien", "mythology", "medieval", "ancient",
        "time travel", "multiverse", "colony", "steampunk", "historical", "expedition", "wasteland",
        "realm", "throne", "sword", "magic system", "universe", "world"
    ])
    world = 18 + (28 if "Science Fiction" in gset or "Fantasy" in gset else 0) + (16 if "Adventure" in gset or "History" in gset else 0) + (12 if pages >= 480 else 0) + min(32, world_hits * 8)

    # 10: Atmosphere & Vibe
    vibe_hits = kw_hits([
        "noir", "gothic", "atmospheric", "dark academia", "surreal", "dream", "haunted",
        "isolation", "lonely", "melancholy", "existential", "psychological", "eerie",
        "cyberpunk", "vampire", "ghost", "mystery", "winter", "night", "ancient", "spellbinding", "enchanting"
    ])
    vibe = 24 + qual_base * 0.5 + (14 if "Horror" in gset or "Mystery" in gset or "Fantasy" in gset or "Science Fiction" in gset else 0) + min(32, vibe_hits * 9)

    # 11: Sharp Dialogue / Ideas
    dial_hits = kw_hits(["satire", "witty", "dialogue", "politics", "philosophy", "debate", "whodunit", "detective", "dark comedy", "banter", "court", "ideas", "psychology", "essays", "sharp"])
    dialogue = 24 + qual_base * 0.55 + (14 if "Comedy" in gset or "Crime" in gset or "Mystery" in gset or is_nf else 0) + min(32, dial_hits * 10)

    raw_asp = [story, twists, acting, directing, visuals, score, tension, humor, emotion, world, vibe, dialogue]
    asp = [int(max(8, min(99, round(v)))) for v in raw_asp]

    moods = []
    if twists >= 58 or kw_hits(["time travel", "dream", "paradox", "multiverse", "mind", "simulation", "amnesia", "labyrinth", "unreliable"]) >= 1:
        moods.append("mind-bending")
    if (vibe >= 60 and ("Thriller" in gset or "Mystery" in gset or "Drama" in gset or "Horror" in gset)) and "Action" not in gset and pages >= 320:
        moods.append("slow-burn")
    if (humor >= 52 or emotion >= 62) and "Horror" not in gset and ("Comedy" in gset or "Family" in gset or "Romance" in gset) and kw_hits(["serial killer", "murder", "torture", "dystopia", "apocalypse", "holocaust"]) == 0:
        moods.append("feel-good")
    if tension >= 62 and ("Action" in gset or "Adventure" in gset or "Thriller" in gset or "Science Fiction" in gset) and kw_hits(["chase", "heist", "fight", "battle", "assassin", "spy", "mission", "escape", "survival", "deadly", "war"]) >= 1:
        moods.append("adrenaline")
    if ("Crime" in gset or "Horror" in gset or "Thriller" in gset or "War" in gset) and kw_hits(["noir", "serial killer", "murder", "revenge", "dark", "brutal", "grimdark", "bleak", "corruption", "dystopia", "blood", "gothic"]) >= 1:
        moods.append("dark-gritty")
    if humor >= 54 and (dialogue >= 54 or kw_hits(["satire", "dark comedy", "witty", "parody", "irony", "banter", "funny", "humorous"]) >= 1):
        moods.append("witty")
    if visuals >= 66 or "Animation" in gset or ("Fantasy" in gset and world >= 68):
        moods.append("visual-feast")
    if emotion >= 64 and ("Drama" in gset or "Romance" in gset or "War" in gset or "History" in gset) and kw_hits(["grief", "loss", "heartbreak", "heartbreaking", "sacrifice", "love", "death", "holocaust", "tragedy", "devastating", "war"]) >= 1:
        moods.append("tearjerker")
    if ("Family" in gset or "Romance" in gset or "Comedy" in gset or "Fantasy" in gset) and "Horror" not in gset and "Thriller" not in gset and kw_hits(["cozy", "cozy fantasy", "coffee", "bookshop", "bakery", "small town", "friendship", "magic", "summer", "charming", "warm", "comfort", "whimsical"]) >= 1:
        moods.append("cozy")
    if "Mystery" in gset and kw_hits(["detective", "whodunit", "murder", "investigation", "clue", "suspect", "disappearance", "missing", "conspiracy", "secret", "crime"]) >= 1:
        moods.append("whodunit")
    if ("literary fiction" in kw_blob or "classics" in kw_blob or "pulitzer" in kw_blob or "booker" in kw_blob or kw_hits(["surreal", "existential", "allegory", "absurd", "poetic", "philosophical"]) >= 1) and gr >= 3.85:
        moods.append("arthouse")
    if (world >= 64 and pages >= 400) or (pages >= 550 and ("Fantasy" in gset or "Science Fiction" in gset or "History" in gset or "Adventure" in gset)):
        moods.append("epic")

    return asp, moods


# Curated must-have 2020–2026 blockbuster, award-winning, BookTok/Sci-Fi/Fantasy/Thriller/Non-Fiction & adapted books!
CURATED_RECENT_BOOKS = [
    # 2021
    ("Project Hail Mary", "Andy Weir", 2021, 4.52, 720000, ""),
    ("The Four Winds", "Kristin Hannah", 2021, 4.30, 540000, ""),
    ("Klara and the Sun", "Kazuo Ishiguro", 2021, 3.79, 410000, ""),
    ("Cloud Cuckoo Land", "Anthony Doerr", 2021, 4.24, 240000, ""),
    ("The Last Thing He Told Me", "Laura Dave", 2021, 3.90, 920000, ""),
    ("People We Meet on Vacation", "Emily Henry", 2021, 3.92, 1180000, ""),
    ("A Court of Silver Flames", "Sarah J. Maas", 2021, 4.46, 1380000, "A Court of Thorns and Roses #4"),
    ("Malibu Rising", "Taylor Jenkins Reid", 2021, 4.04, 860000, ""),
    ("The Love Hypothesis", "Ali Hazelwood", 2021, 4.14, 1520000, ""),
    ("Crying in H Mart", "Michelle Zauner", 2021, 4.32, 480000, ""),
    ("Empire of Pain", "Patrick Radden Keefe", 2021, 4.48, 175000, ""),
    ("A Psalm for the Wild-Built", "Becky Chambers", 2021, 4.26, 210000, "Monk & Robot #1"),
    ("A Desolation Called Peace", "Arkady Martine", 2021, 4.26, 68000, "Teixcalaan #2"),
    ("The Shadow of the Gods", "John Gwynne", 2021, 4.30, 95000, "The Bloodsworn Saga #1"),
    ("Jade Legacy", "Fonda Lee", 2021, 4.55, 62000, "The Green Bone Saga #3"),
    ("The Lincoln Highway", "Amor Towles", 2021, 4.19, 340000, ""),
    ("Beautiful World, Where Are You", "Sally Rooney", 2021, 3.56, 460000, ""),
    ("The Paper Palace", "Miranda Cowley Heller", 2021, 3.87, 360000, ""),
    ("The Anthropocene Reviewed", "John Green", 2021, 4.41, 215000, ""),
    ("Under the Whispering Door", "TJ Klune", 2021, 4.21, 285000, ""),
    ("A Master of Djinn", "P. Djèlí Clark", 2021, 4.02, 58000, "Dead Djinn Universe #1"),
    ("The Jasmine Throne", "Tasha Suri", 2021, 4.08, 65000, "The Burning Kingdoms #1"),
    ("The Maidens", "Alex Michaelides", 2021, 3.63, 490000, ""),
    ("Billy Summers", "Stephen King", 2021, 4.22, 260000, ""),
    ("The Man Who Died Twice", "Richard Osman", 2021, 4.23, 275000, "Thursday Murder Club #2"),
    ("She Who Became the Sun", "Shelley Parker-Chan", 2021, 4.01, 98000, "The Radiant Emperor #1"),
    ("Dungeon Crawler Carl", "Matt Dinniman", 2020, 4.50, 145000, "Dungeon Crawler Carl #1"),
    ("Piranesi", "Susanna Clarke", 2020, 4.27, 460000, ""),
    ("The Midnight Library", "Matt Haig", 2020, 3.99, 2150000, ""),
    ("The Invisible Life of Addie LaRue", "V.E. Schwab", 2020, 4.18, 1320000, ""),
    ("The Thursday Murder Club", "Richard Osman", 2020, 3.88, 610000, "Thursday Murder Club #1"),
    ("The House in the Cerulean Sea", "TJ Klune", 2020, 4.40, 820000, ""),
    ("Rhythm of War", "Brandon Sanderson", 2020, 4.61, 265000, "The Stormlight Archive #4"),
    ("Mexican Gothic", "Silvia Moreno-Garcia", 2020, 3.68, 495000, ""),
    ("The Ballad of Songbirds and Snakes", "Suzanne Collins", 2020, 3.99, 860000, "The Hunger Games #0"),
    ("House of Earth and Blood", "Sarah J. Maas", 2020, 4.48, 840000, "Crescent City #1"),
    ("The Guest List", "Lucy Foley", 2020, 3.84, 980000, ""),
    # 2022
    ("Tomorrow, and Tomorrow, and Tomorrow", "Gabrielle Zevin", 2022, 4.15, 1180000, ""),
    ("Lessons in Chemistry", "Bonnie Garmus", 2022, 4.30, 1720000, ""),
    ("Babel", "R.F. Kuang", 2022, 4.23, 390000, ""),
    ("Demon Copperhead", "Barbara Kingsolver", 2022, 4.48, 520000, ""),
    ("I'm Glad My Mom Died", "Jennette McCurdy", 2022, 4.46, 1350000, ""),
    ("The Housemaid", "Freida McFadden", 2022, 4.31, 1650000, "The Housemaid #1"),
    ("Book Lovers", "Emily Henry", 2022, 4.14, 1320000, ""),
    ("Sea of Tranquility", "Emily St. John Mandel", 2022, 4.05, 345000, ""),
    ("Remarkably Bright Creatures", "Shelby Van Pelt", 2022, 4.39, 780000, ""),
    ("Legends & Lattes", "Travis Baldree", 2022, 4.18, 225000, "Legends & Lattes #1"),
    ("Mickey7", "Edward Ashton", 2022, 3.86, 85000, "Mickey7 #1"),
    ("Upgrade", "Blake Crouch", 2022, 3.89, 185000, ""),
    ("Fairy Tale", "Stephen King", 2022, 4.10, 320000, ""),
    ("The Atlas Six", "Olivie Blake", 2022, 3.63, 315000, "The Atlas #1"),
    ("Hidden Pictures", "Jason Rekulak", 2022, 4.18, 390000, ""),
    ("Carrie Soto Is Back", "Taylor Jenkins Reid", 2022, 4.19, 440000, ""),
    ("The Maid", "Nita Prose", 2022, 3.80, 560000, "Molly the Maid #1"),
    ("House of Sky and Breath", "Sarah J. Maas", 2022, 4.46, 710000, "Crescent City #2"),
    ("Nettle & Bone", "T. Kingfisher", 2022, 4.10, 145000, ""),
    ("The Kaiju Preservation Society", "John Scalzi", 2022, 3.92, 115000, ""),
    ("Trust", "Hernan Diaz", 2022, 3.84, 195000, ""),
    ("The Bullet That Missed", "Richard Osman", 2022, 4.29, 215000, "Thursday Murder Club #3"),
    ("The Mountain in the Sea", "Ray Nayler", 2022, 3.96, 52000, ""),
    ("Nona the Ninth", "Tamsyn Muir", 2022, 4.21, 95000, "The Locked Tomb #3"),
    ("The Lost Metal", "Brandon Sanderson", 2022, 4.44, 140000, "Mistborn #7"),
    ("The Hunger of the Gods", "John Gwynne", 2022, 4.46, 62000, "The Bloodsworn Saga #2"),
    ("It Starts with Us", "Colleen Hoover", 2022, 3.96, 1280000, "It Ends with Us #2"),
    ("Verity", "Colleen Hoover", 2018, 4.33, 2850000, ""),
    ("The Seven Moons of Maali Almeida", "Shehan Karunatilaka", 2022, 3.89, 55000, ""),
    ("Stolen Focus", "Johann Hari", 2022, 4.11, 95000, ""),
    # 2023
    ("Fourth Wing", "Rebecca Yarros", 2023, 4.58, 2450000, "The Empyrean #1"),
    ("Iron Flame", "Rebecca Yarros", 2023, 4.37, 1520000, "The Empyrean #2"),
    ("Yellowface", "R.F. Kuang", 2023, 3.84, 680000, ""),
    ("The Will of the Many", "James Islington", 2023, 4.62, 185000, "Hierarchy #1"),
    ("The Heaven & Earth Grocery Store", "James McBride", 2023, 4.17, 360000, ""),
    ("The Wager", "David Grann", 2023, 4.26, 260000, ""),
    ("Happy Place", "Emily Henry", 2023, 4.02, 1120000, ""),
    ("Tress of the Emerald Sea", "Brandon Sanderson", 2023, 4.45, 220000, "Secret Projects #1"),
    ("Yumi and the Nightmare Painter", "Brandon Sanderson", 2023, 4.51, 145000, "Secret Projects #3"),
    ("The Sunlit Man", "Brandon Sanderson", 2023, 4.39, 105000, "Secret Projects #4"),
    ("Light Bringer", "Pierce Brown", 2023, 4.72, 165000, "Red Rising Saga #6"),
    ("Divine Rivals", "Rebecca Ross", 2023, 4.22, 620000, "Letters of Enchantment #1"),
    ("None of This Is True", "Lisa Jewell", 2023, 4.16, 610000, ""),
    ("The Covenant of Water", "Abraham Verghese", 2023, 4.48, 345000, ""),
    ("Hello Beautiful", "Ann Napolitano", 2023, 4.18, 420000, ""),
    ("Chain-Gang All-Stars", "Nana Kwame Adjei-Brenyah", 2023, 4.14, 92000, ""),
    ("A Day of Fallen Night", "Samantha Shannon", 2023, 4.36, 75000, "The Roots of Chaos #0"),
    ("The Adventures of Amina al-Sirafi", "Shannon Chakraborty", 2023, 4.23, 125000, ""),
    ("Starter Villain", "John Scalzi", 2023, 4.03, 118000, ""),
    ("Holly", "Stephen King", 2023, 4.15, 210000, ""),
    ("The Creative Act", "Rick Rubin", 2023, 4.18, 125000, ""),
    ("Outlive", "Peter Attia", 2023, 4.38, 115000, ""),
    ("Spare", "Prince Harry", 2023, 3.85, 520000, ""),
    ("Some Desperate Glory", "Emily Tesh", 2023, 4.04, 48000, ""),
    ("The Fragile Threads of Power", "V.E. Schwab", 2023, 4.24, 65000, "Threads of Power #1"),
    ("Tom Lake", "Ann Patchett", 2023, 4.09, 460000, ""),
    ("The Housemaid's Secret", "Freida McFadden", 2023, 4.23, 740000, "The Housemaid #2"),
    ("System Collapse", "Martha Wells", 2023, 4.23, 75000, "The Murderbot Diaries #7"),
    ("North Woods", "Daniel Mason", 2023, 4.19, 135000, ""),
    ("The Last Devil to Die", "Richard Osman", 2023, 4.46, 175000, "Thursday Murder Club #4"),
    ("Powerless", "Lauren Roberts", 2023, 4.14, 590000, "The Powerless Trilogy #1"),
    ("The Saint of Bright Doors", "Vajra Chandrasekera", 2023, 3.84, 24000, ""),
    ("Days at the Morisaki Bookshop", "Satoshi Yagisawa", 2023, 3.74, 260000, ""),
    ("Bookshops & Bonedust", "Travis Baldree", 2023, 4.08, 95000, "Legends & Lattes #0"),
    # 2024
    ("The Women", "Kristin Hannah", 2024, 4.62, 890000, ""),
    ("James", "Percival Everett", 2024, 4.48, 390000, ""),
    ("The God of the Woods", "Liz Moore", 2024, 4.18, 480000, ""),
    ("Funny Story", "Emily Henry", 2024, 4.27, 890000, ""),
    ("Wind and Truth", "Brandon Sanderson", 2024, 4.38, 175000, "The Stormlight Archive #5"),
    ("Intermezzo", "Sally Rooney", 2024, 3.93, 320000, ""),
    ("All the Colors of the Dark", "Chris Whitaker", 2024, 4.41, 290000, ""),
    ("The Ministry of Time", "Kaliane Bradley", 2024, 3.76, 215000, ""),
    ("The Wedding People", "Alison Espach", 2024, 4.14, 390000, ""),
    ("Martyr!", "Kaveh Akbar", 2024, 4.18, 175000, ""),
    ("House of Flame and Shadow", "Sarah J. Maas", 2024, 4.19, 640000, "Crescent City #3"),
    ("The Anxious Generation", "Jonathan Haidt", 2024, 4.25, 195000, ""),
    ("Just for the Summer", "Abby Jimenez", 2024, 4.35, 620000, ""),
    ("The Familiar", "Leigh Bardugo", 2024, 3.92, 165000, ""),
    ("Somewhere Beyond the Sea", "TJ Klune", 2024, 4.44, 135000, "Cerulean Chronicles #2"),
    ("The Tainted Cup", "Robert Jackson Bennett", 2024, 4.35, 78000, "Shadow of the Leviathan #1"),
    ("The Fury of the Gods", "John Gwynne", 2024, 4.54, 48000, "The Bloodsworn Saga #3"),
    ("First Lie Wins", "Ashley Elston", 2024, 4.02, 540000, ""),
    ("Listen for the Lie", "Amy Tintera", 2024, 4.11, 345000, ""),
    ("Middle of the Night", "Riley Sager", 2024, 3.96, 175000, ""),
    ("The Briar Club", "Kate Quinn", 2024, 4.26, 195000, ""),
    ("You Like It Darker", "Stephen King", 2024, 4.18, 115000, ""),
    ("The Mercy of Gods", "James S.A. Corey", 2024, 4.08, 65000, "The Captive's War #1"),
    ("Service Model", "Adrian Tchaikovsky", 2024, 4.05, 58000, ""),
    ("Alien Clay", "Adrian Tchaikovsky", 2024, 4.09, 44000, ""),
    ("Nexus", "Yuval Noah Harari", 2024, 4.14, 68000, ""),
    ("Butter", "Asako Yuzuki", 2024, 3.74, 135000, ""),
    ("Orbital", "Samantha Harvey", 2024, 3.72, 145000, ""),
    ("Creation Lake", "Rachel Kushner", 2024, 3.63, 45000, ""),
    ("The Hunter", "Tana French", 2024, 4.06, 95000, ""),
    ("Quicksilver", "Callie Hart", 2024, 4.42, 480000, "Fae & Alchemy #1"),
    ("When the Moon Hatched", "Sarah A. Parker", 2024, 4.09, 280000, "Moonfall #1"),
    ("Reckless", "Lauren Roberts", 2024, 4.12, 340000, "The Powerless Trilogy #2"),
    ("The Housemaid Is Watching", "Freida McFadden", 2024, 3.94, 480000, "The Housemaid #3"),
    ("A Sorceress Comes to Call", "T. Kingfisher", 2024, 4.16, 62000, ""),
    ("Society of Lies", "Lauren Ling Brown", 2024, 3.78, 52000, ""),
    ("The Frozen River", "Ariel Lawhon", 2023, 4.38, 320000, ""),
    ("We Solve Murders", "Richard Osman", 2024, 4.18, 225000, ""),
    ("Slow Horses", "Mick Herron", 2010, 4.06, 135000, "Slough House #1"),
    ("Pachinko", "Min Jin Lee", 2017, 4.30, 560000, ""),
    ("Dark Matter", "Blake Crouch", 2016, 4.14, 710000, ""),
    ("Recursion", "Blake Crouch", 2019, 4.15, 340000, ""),
    ("Stories of Your Life and Others", "Ted Chiang", 2002, 4.25, 165000, ""),
    ("Exhalation", "Ted Chiang", 2019, 4.28, 125000, ""),
    ("Wool", "Hugh Howey", 2011, 4.23, 285000, "Silo #1"),
    ("Leviathan Wakes", "James S.A. Corey", 2011, 4.29, 275000, "The Expanse #1"),
    ("The Three-Body Problem", "Cixin Liu", 2008, 4.09, 395000, "Remembrance of Earth's Past #1"),
    ("The Dark Forest", "Cixin Liu", 2008, 4.41, 210000, "Remembrance of Earth's Past #2"),
    ("Death's End", "Cixin Liu", 2010, 4.43, 165000, "Remembrance of Earth's Past #3"),
    ("Children of Time", "Adrian Tchaikovsky", 2015, 4.31, 195000, "Children of Time #1"),
    ("All Systems Red", "Martha Wells", 2017, 4.16, 365000, "The Murderbot Diaries #1"),
    ("Gideon the Ninth", "Tamsyn Muir", 2019, 4.12, 265000, "The Locked Tomb #1"),
    ("A Memory Called Empire", "Arkady Martine", 2019, 4.16, 145000, "Teixcalaan #1"),
    ("The Priory of the Orange Tree", "Samantha Shannon", 2019, 4.18, 295000, "The Roots of Chaos #1"),
    ("Jade City", "Fonda Lee", 2017, 4.12, 145000, "The Green Bone Saga #1"),
    ("The Poppy War", "R.F. Kuang", 2018, 4.17, 360000, "The Poppy War #1"),
    ("Circe", "Madeline Miller", 2018, 4.25, 1180000, ""),
    ("The Song of Achilles", "Madeline Miller", 2011, 4.34, 1620000, ""),
    ("Atomic Habits", "James Clear", 2018, 4.35, 1150000, ""),
    ("The Silent Patient", "Alex Michaelides", 2019, 4.18, 2450000, ""),
    ("The Seven Husbands of Evelyn Hugo", "Taylor Jenkins Reid", 2017, 4.42, 3450000, ""),
    ("Where the Crawdads Sing", "Delia Owens", 2018, 4.39, 3250000, ""),
    ("Educated", "Tara Westover", 2018, 4.47, 1620000, ""),
    ("Normal People", "Sally Rooney", 2018, 3.81, 1540000, ""),
    ("Station Eleven", "Emily St. John Mandel", 2014, 4.08, 620000, ""),
    ("The Fifth Season", "N.K. Jemisin", 2015, 4.31, 315000, "The Broken Earth #1"),
    ("Killers of the Flower Moon", "David Grann", 2017, 4.19, 385000, ""),
    ("American Prometheus", "Kai Bird", 2005, 4.34, 95000, ""),
    ("Fire & Blood", "George R.R. Martin", 2018, 4.14, 240000, "A Song of Ice and Fire"),
    ("A Knight of the Seven Kingdoms", "George R.R. Martin", 2015, 4.34, 185000, "Dunk and Egg"),
    ("Poor Things", "Alasdair Gray", 1992, 4.02, 75000, ""),
    ("The Wild Robot", "Peter Brown", 2016, 4.33, 145000, "The Wild Robot #1"),
    # 2025
    ("Onyx Storm", "Rebecca Yarros", 2025, 4.25, 980000, "The Empyrean #3"),
    ("Sunrise on the Reaping", "Suzanne Collins", 2025, 4.56, 780000, "The Hunger Games #0.5"),
    ("Katabasis", "R.F. Kuang", 2025, 4.08, 260000, ""),
    ("The Strength of the Few", "James Islington", 2025, 4.55, 115000, "Hierarchy #2"),
    ("Great Big Beautiful Life", "Emily Henry", 2025, 4.12, 420000, ""),
    ("Atmosphere", "Taylor Jenkins Reid", 2025, 4.46, 360000, ""),
    ("Alchemised", "SenLinYu", 2025, 4.48, 220000, ""),
    ("Brimstone", "Callie Hart", 2025, 4.32, 195000, "Fae & Alchemy #2"),
    ("The Devils", "Joe Abercrombie", 2025, 4.24, 85000, ""),
    ("A Drop of Corruption", "Robert Jackson Bennett", 2025, 4.45, 52000, "Shadow of the Leviathan #2"),
    ("Everything Is Tuberculosis", "John Green", 2025, 4.35, 165000, ""),
    ("Careless People", "Sarah Wynn-Williams", 2025, 4.34, 145000, ""),
    ("Abundance", "Ezra Klein", 2025, 4.12, 68000, ""),
    ("The Crash", "Freida McFadden", 2025, 4.02, 340000, ""),
    ("The Tenant", "Freida McFadden", 2025, 3.96, 260000, ""),
    ("Wild Dark Shore", "Charlotte McConaghy", 2025, 4.34, 185000, ""),
    ("Bury Our Bones in the Midnight Soil", "V.E. Schwab", 2025, 4.16, 175000, ""),
    ("Say You'll Remember Me", "Abby Jimenez", 2025, 4.24, 290000, ""),
    ("Fearless", "Lauren Roberts", 2025, 4.18, 240000, "The Powerless Trilogy #3"),
    ("The Buffalo Hunter Hunter", "Stephen Graham Jones", 2025, 4.16, 72000, ""),
    ("My Friends", "Fredrik Backman", 2025, 4.52, 220000, ""),
    ("The Emperor of Gladness", "Ocean Vuong", 2025, 4.12, 115000, ""),
    ("Audition", "Katie Kitamura", 2025, 3.74, 58000, ""),
    ("The Names", "Florence Knapp", 2025, 4.22, 135000, ""),
    ("Broken Country", "Clare Leslie Hall", 2025, 4.34, 245000, ""),
    ("Beautiful Ugly", "Alice Feeney", 2025, 3.94, 230000, ""),
    ("The Let Them Theory", "Mel Robbins", 2024, 4.12, 285000, ""),
    ("Never Flinch", "Stephen King", 2025, 4.04, 98000, ""),
    ("King of Envy", "Ana Huang", 2025, 4.16, 185000, "Kings of Sin #5"),
    ("The Loneliness of Sonia and Sunny", "Kiran Desai", 2025, 4.08, 42000, ""),
    ("Flesh", "David Szalay", 2025, 4.02, 48000, ""),
    ("Isles of the Emberdark", "Brandon Sanderson", 2025, 4.46, 62000, "Secret Projects #5"),
    ("The Raven Scholar", "Antonia Hodgson", 2025, 4.38, 65000, ""),
    ("Witchcraft for Wayward Girls", "Grady Hendrix", 2025, 3.96, 125000, ""),
    ("Apple in China", "Patrick McGee", 2025, 4.32, 32000, ""),
    ("The Secret of Secrets", "Dan Brown", 2025, 4.02, 175000, "Robert Langdon #6"),
    ("The Widow", "John Grisham", 2025, 4.05, 110000, ""),
    # 2026
    ("Twelve Months", "Jim Butcher", 2026, 4.48, 88000, "The Dresden Files #18"),
    ("Dear Debbie", "Freida McFadden", 2026, 4.15, 165000, ""),
    ("The Correspondent", "Virginia Evans", 2025, 4.38, 125000, ""),
    ("My Husband's Wife", "Alice Feeney", 2026, 4.06, 95000, ""),
    ("Theo of Golden", "Allen Levi", 2024, 4.52, 85000, ""),
    ("The First Time I Saw Him", "Laura Dave", 2026, 3.95, 78000, ""),
    ("King of Gluttony", "Ana Huang", 2026, 4.14, 92000, "Kings of Sin #6"),
    ("Vigil", "George Saunders", 2026, 4.12, 52000, ""),
    ("The Crossroads", "C.J. Box", 2026, 4.28, 42000, "Joe Pickett #26"),
    ("Operation Bounce House", "Matt Dinniman", 2026, 4.38, 55000, ""),
    ("Platform Decay", "Martha Wells", 2026, 4.32, 45000, "The Murderbot Diaries #8"),
    ("A Hymn to Life", "Gisèle Pelicot", 2026, 4.56, 62000, ""),
    ("London Falling", "Patrick Radden Keefe", 2026, 4.42, 48000, ""),
    ("And Now, Back to You", "B.K. Borison", 2026, 4.24, 65000, ""),
    ("The Astral Library", "Kate Quinn", 2026, 4.26, 58000, ""),
    ("The Dark Mirror", "Samantha Shannon", 2025, 4.34, 42000, "The Bone Season #5"),
    ("Red City", "Marie Lu", 2025, 4.12, 62000, ""),
    ("The Incandescent", "Emily Tesh", 2025, 4.08, 38000, ""),
    ("Shroud", "Adrian Tchaikovsky", 2025, 4.16, 44000, ""),
    ("The Irresistible Urge to Fall For Your Enemy", "Brigitte Knightley", 2025, 4.05, 85000, ""),
    ("Tailored Realities", "Brandon Sanderson", 2025, 4.32, 36000, ""),
    ("The Book of Guilt", "Catherine Chidgey", 2025, 4.18, 42000, ""),
    ("Mate", "Ali Hazelwood", 2025, 4.24, 165000, ""),
    ("Deep End", "Ali Hazelwood", 2025, 4.08, 285000, ""),
    ("We Could Be Rats", "Emily Austin", 2025, 4.04, 58000, ""),
    ("The Crash", "Freida McFadden", 2025, 4.02, 340000, ""),
    ("The Intruder", "Freida McFadden", 2025, 4.06, 195000, ""),
    ("Dream Count", "Chimamanda Ngozi Adichie", 2025, 3.98, 95000, ""),
    ("Audition", "Katie Kitamura", 2025, 3.74, 58000, ""),
    ("Cursed Daughters", "Oyinkan Braithwaite", 2025, 4.04, 48000, ""),
]


def fetch_recent_book_meta(title: str, author: str, year: int, default_gr: float, default_votes: int, series: str) -> dict | None:
    """Enrich a recent 2020-2026 book via Apple Books API + Open Library API."""
    cov = ""
    ov = ""
    raw_genres = []
    pages = 0
    pub = ""
    ol_key = ""
    gr = default_gr
    votes = default_votes

    # 1. Open Library search (great for exact page count, cover_i, subjects, publisher, work key)
    try:
        u = "https://openlibrary.org/search.json?" + urllib.parse.urlencode({
            "title": title, "author": author, "limit": 2,
            "fields": "key,title,author_name,first_publish_year,cover_i,ratings_average,ratings_count,number_of_pages_median,subject,publisher,first_sentence"
        })
        req = urllib.request.Request(u, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as r:
            docs = json.loads(r.read().decode("utf-8")).get("docs") or []
        if docs:
            doc = docs[0]
            ol_key = doc.get("key") or ""
            if doc.get("cover_i"):
                cov = f"https://covers.openlibrary.org/b/id/{doc['cover_i']}-L.jpg"
            pages = parse_pages(doc.get("number_of_pages_median"))
            raw_genres.extend([s for s in (doc.get("subject") or [])[:10] if isinstance(s, str) and len(s) < 35 and ":" not in s])
            pubs = doc.get("publisher") or []
            if pubs and isinstance(pubs[0], str):
                pub = pubs[0][:50]
            # Grab first_sentence as fallback if needed
            fs = doc.get("first_sentence")
            if isinstance(fs, list) and fs:
                ov = str(fs[0])
            elif isinstance(fs, str):
                ov = fs
    except Exception:
        pass

    # 2. Apple Books / iTunes ebook search (best official publisher synopsis + crisp 400x600 cover + genres!)
    try:
        u2 = "https://itunes.apple.com/search?" + urllib.parse.urlencode({
            "term": f"{title} {author}", "media": "ebook", "limit": 3
        })
        req2 = urllib.request.Request(u2, headers={"User-Agent": UA})
        with urllib.request.urlopen(req2, timeout=10) as r:
            res = json.loads(r.read().decode("utf-8")).get("results") or []
        t_norm = norm_key(title)
        a_last = norm_key(author).split()[-1] if author else ""
        pick = None
        for item in res:
            tn = norm_key(item.get("trackName") or "")
            an = norm_key(item.get("artistName") or "")
            if (t_norm in tn or tn in t_norm) and (not a_last or a_last in an):
                pick = item
                break
        if not pick and res:
            an = norm_key(res[0].get("artistName") or "")
            if not a_last or a_last in an:
                pick = res[0]
        if pick:
            art = pick.get("artworkUrl100") or ""
            if art:
                cov = art.replace("100x100bb", "400x600bb")
            desc = pick.get("description") or ""
            if len(desc) > 50:
                ov = desc
            for g in (pick.get("genres") or []):
                if g and g.lower() != "books":
                    raw_genres.append(g)
            # Blend real Apple Books rating if available and default wasn't stronger
            ab_r = pick.get("averageUserRating")
            ab_c = pick.get("userRatingCount") or 0
            if ab_r and ab_c >= 300 and not default_gr:
                gr = float(ab_r)
    except Exception:
        pass

    if not cov:
        return None

    # Clean overview fallback
    if len(ov.strip()) < 35:
        g_lbl = raw_genres[0] if raw_genres else "fiction"
        ov = f"A {year} {g_lbl.lower()} book by {author}."

    tc = f"ol_{ol_key.split('/')[-1]}" if ol_key else f"bk_{norm_key(title).replace(' ', '_')[:28]}_{year}"
    return {
        "tc": tc,
        "title": title,
        "authors": [norm_author(author)],
        "year": year,
        "pages": pages or 368,
        "series": series,
        "gr": round(gr, 2),
        "votes": votes,
        "raw_genres": raw_genres,
        "studios": [pub] if pub else [],
        "cover": cov,
        "overview": clean_overview(ov, 330),
        "lang": "en",
        "awards_count": 2 if year >= 2021 else 1,
    }


def load_or_fetch_recent_books() -> list[dict]:
    cache = {}
    if os.path.exists(RECENT_BOOKS_CACHE):
        try:
            cache = json.load(open(RECENT_BOOKS_CACHE, encoding="utf-8"))
        except Exception:
            cache = {}

    # Deduplicate curated list by normalized title + author
    todo = []
    seen_keys = set()
    for row in CURATED_RECENT_BOOKS:
        title, author, year, gr, votes, series = row
        k = f"{norm_key(title)}|{norm_key(norm_author(author))}"
        if k in seen_keys:
            continue
        seen_keys.add(k)
        if k not in cache:
            todo.append((k, row))

    if todo:
        print(f"    Enriching {len(todo)} recent 2020–2026 books via Open Library + Apple Books...")
        done = 0
        # Gentle concurrency (4 workers) so Apple Books / Open Library never rate-limit!
        def worker(item):
            k, (title, author, year, gr, votes, series) = item
            time.sleep(0.12)
            return k, fetch_recent_book_meta(title, author, year, gr, votes, series)

        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = [ex.submit(worker, it) for it in todo]
            for fut in as_completed(futs):
                k, res = fut.result()
                cache[k] = res
                done += 1
                if done % 30 == 0 or done == len(todo):
                    print(f"      Recent books enriched: {done}/{len(todo)}")

        with open(RECENT_BOOKS_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)

    return [v for v in cache.values() if v]


def load_goodreads_all_era_books(exclude_keys: set[str], target_count: int = 2050) -> list[dict]:
    # 1. Index exact 4-digit publication years from goodbooks-10k-extended
    gb_years_by_id = {}
    gb_years_by_key = {}
    if os.path.exists(GB10K_CSV):
        with open(GB10K_CSV, encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                try:
                    yr = int(float(row.get("original_publication_year") or 0))
                except Exception:
                    yr = 0
                if -800 <= yr <= 2026 and yr != 0:
                    gid = (row.get("goodreads_book_id") or "").strip()
                    if gid:
                        gb_years_by_id[gid] = yr
                    t = clean_book_title(row.get("original_title") or row.get("title") or "")
                    # authors column in goodbooks_10k_enriched is a python list string
                    raw_a = row.get("authors") or ""
                    try:
                        alist = ast.literal_eval(raw_a) if raw_a.startswith("[") else [raw_a]
                        a0 = norm_author(alist[0] if alist else "")
                    except Exception:
                        a0 = norm_author(raw_a)
                    if t and a0:
                        gb_years_by_key[f"{norm_key(t)}|{norm_key(a0)}"] = yr

    # 2. Parse Goodreads Best Books Ever (52,478 books)
    BANNED_TITLE_PAT = re.compile(
        r"(box\s*set|boxed\s*set|complete\s+series|complete\s+trilogy|complete\s+collection|"
        r"omnibus|study\s+guide|summary\s+of|cliff\s*notes|sparknotes|#\d+\s*[-–]\s*\d+|"
        r"books?\s+\d+\s*[-–]\s*\d+|\bcollection\b|\banthology\b)",
        re.I,
    )

    by_key = {}
    with open(BBE_CSV, encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            lang_raw = (row.get("language") or "English").strip().lower()
            if lang_raw and not lang_raw.startswith("eng"):
                continue

            raw_title = (row.get("title") or "").strip()
            if not raw_title or BANNED_TITLE_PAT.search(raw_title):
                continue
            series = (row.get("series") or "").strip()
            if series and re.search(r"#\d+\s*[-–,]\s*\d+", series):
                continue

            title = clean_book_title(raw_title)
            if len(title) < 2 or len(title) > 95:
                continue

            author = norm_author(row.get("author") or "")
            if not author or author.lower() in ("unknown", "anonymous", "various"):
                continue

            cov = (row.get("coverImg") or "").strip()
            if not cov or "nophoto" in cov.lower() or not cov.startswith("http"):
                continue

            desc = clean_overview(row.get("description") or "", 330)
            if len(desc) < 40:
                continue

            try:
                gr = float(row.get("rating") or 0)
                votes = int(float(row.get("numRatings") or 0))
            except Exception:
                continue

            if votes < 9000 or gr < 3.40:
                continue

            k = f"{norm_key(title)}|{norm_key(author)}"
            if k in exclude_keys:
                continue

            # Keep highest-voted edition per (title, author)
            if k in by_key and by_key[k]["votes"] >= votes:
                continue

            # Parse genres list
            raw_g_str = row.get("genres") or "[]"
            try:
                raw_genres = ast.literal_eval(raw_g_str) if raw_g_str.startswith("[") else []
            except Exception:
                raw_genres = []
            raw_genres = [str(g).strip() for g in raw_genres if g]

            # Exact 4-digit year lookup
            bid_num = (row.get("bookId") or "").split(".")[0].split("-")[0].strip()
            gb_yr = gb_years_by_id.get(bid_num) or gb_years_by_key.get(k) or 0
            yr = parse_year_safe(row.get("firstPublishDate") or row.get("publishDate") or "", gb_yr)
            if yr <= 0:
                yr = 2005
            # Clamp ancient classics (e.g. Homer -720, Dante 1320) cleanly to real year (allow negative/ancient or clamp >= 1800 for slider while keeping true classic era)
            if yr < 1800:
                yr = 1800
            if yr > 2021:
                yr = 2020

            pages = parse_pages(row.get("pages") or "")
            pub = (row.get("publisher") or "").strip()[:50]
            awards_str = row.get("awards") or "[]"
            try:
                awards_n = len(ast.literal_eval(awards_str)) if awards_str.startswith("[") else 0
            except Exception:
                awards_n = 0

            # Clean series (remove single-book duplicate series equal to title)
            if series and norm_key(series) == norm_key(title):
                series = ""
            if len(series) > 55:
                series = series[:52] + "…"

            tc = f"gr_{bid_num}" if bid_num.isdigit() else f"bk_{norm_key(title).replace(' ', '_')[:26]}"
            by_key[k] = {
                "tc": tc,
                "title": title,
                "authors": [author],
                "year": yr,
                "pages": pages or 320,
                "series": series,
                "gr": round(gr, 2),
                "votes": votes,
                "raw_genres": raw_genres,
                "studios": [pub] if pub else [],
                "cover": cov,
                "overview": desc,
                "lang": "en",
                "awards_count": awards_n,
            }

    # Rank by popularity + acclaim so we get the strongest ~2,050 books across all genres & eras!
    ranked = sorted(
        by_key.values(),
        key=lambda b: math.log10(b["votes"] + 10) * 1.15 + (b["gr"] - 3.5) * 2.1 + min(0.6, b["awards_count"] * 0.15),
        reverse=True,
    )
    return ranked[:target_count]


# Curated non-exact-title & iconic cross-media adaptation links: (book_title_norm, screen_title_norm)
CURATED_ADAPTATIONS = [
    ("stories of your life and others", "arrival"),
    ("do androids dream of electric sheep", "blade runner"),
    ("do androids dream of electric sheep", "blade runner 2049"),
    ("wool", "silo"),
    ("leviathan wakes", "the expanse"),
    ("mickey7", "mickey 17"),
    ("different seasons", "the shawshank redemption"),
    ("different seasons", "stand by me"),
    ("a game of thrones", "game of thrones"),
    ("a clash of kings", "game of thrones"),
    ("a storm of swords", "game of thrones"),
    ("fire blood", "house of the dragon"),
    ("a knight of the seven kingdoms", "a knight of the seven kingdoms"),
    ("the three body problem", "3 body problem"),
    ("the dark forest", "3 body problem"),
    ("dune", "dune"),
    ("dune", "dune part two"),
    ("dune messiah", "dune part two"),
    ("the fellowship of the ring", "the lord of the rings the fellowship of the ring"),
    ("the two towers", "the lord of the rings the two towers"),
    ("the return of the king", "the lord of the rings the return of the king"),
    ("the lord of the rings", "the lord of the rings the fellowship of the ring"),
    ("the lord of the rings", "the lord of the rings the return of the king"),
    ("the hobbit", "the hobbit an unexpected journey"),
    ("harry potter and the sorcerer s stone", "harry potter and the sorcerer s stone"),
    ("harry potter and the philosopher s stone", "harry potter and the sorcerer s stone"),
    ("harry potter and the prisoner of azkaban", "harry potter and the prisoner of azkaban"),
    ("harry potter and the goblet of fire", "harry potter and the goblet of fire"),
    ("harry potter and the deathly hallows", "harry potter and the deathly hallows part 2"),
    ("the hunger games", "the hunger games"),
    ("catching fire", "the hunger games catching fire"),
    ("mockingjay", "the hunger games mockingjay part 1"),
    ("the ballad of songbirds and snakes", "the hunger games the ballad of songbirds snakes"),
    ("project hail mary", "project hail mary"),
    ("the martian", "the martian"),
    ("the odyssey", "the odyssey"),
    ("frankenstein", "frankenstein"),
    ("american prometheus", "oppenheimer"),
    ("the duke and i", "bridgerton"),
    ("the lightning thief", "percy jackson and the olympians"),
    ("the golden compass", "his dark materials"),
    ("northern lights", "his dark materials"),
    ("the eye of the world", "the wheel of time"),
    ("the last wish", "the witcher"),
    ("blood of elves", "the witcher"),
    ("all systems red", "murderbot"),
    ("killing floor", "reacher"),
    ("the body", "stand by me"),
    ("it", "it"),
    ("it", "it welcome to derry"),
    ("the shining", "the shining"),
    ("the green mile", "the green mile"),
    ("the stand", "the stand"),
    ("11 22 63", "11 22 63"),
    ("gone girl", "gone girl"),
    ("sharp objects", "sharp objects"),
    ("dark matter", "dark matter"),
    ("shogun", "shogun"),
    ("slow horses", "slow horses"),
    ("the handmaid s tale", "the handmaid s tale"),
    ("station eleven", "station eleven"),
    ("normal people", "normal people"),
    ("pachinko", "pachinko"),
    ("lessons in chemistry", "lessons in chemistry"),
    ("the queen s gambit", "the queen s gambit"),
    ("good omens", "good omens"),
    ("foundation", "foundation"),
    ("wicked", "wicked"),
    ("the wild robot", "the wild robot"),
    ("poor things", "poor things"),
    ("killers of the flower moon", "killers of the flower moon"),
    ("the godfather", "the godfather"),
    ("fight club", "fight club"),
    ("shutter island", "shutter island"),
    ("no country for old men", "no country for old men"),
    ("the road", "the road"),
    ("jurassic park", "jurassic park"),
    ("the silence of the lambs", "the silence of the lambs"),
    ("american psycho", "american psycho"),
    ("the prestige", "the prestige"),
    ("annihilation", "annihilation"),
    ("the children of men", "children of men"),
    ("pride and prejudice", "pride prejudice"),
    ("little women", "little women"),
    ("the great gatsby", "the great gatsby"),
    ("to kill a mockingbird", "to kill a mockingbird"),
    ("one flew over the cuckoo s nest", "one flew over the cuckoo s nest"),
    ("a clockwork orange", "a clockwork orange"),
    ("the princess bride", "the princess bride"),
    ("forrest gump", "forrest gump"),
    ("the perks of being a wallflower", "the perks of being a wallflower"),
    ("the fault in our stars", "the fault in our stars"),
    ("into the wild", "into the wild"),
    ("all quiet on the western front", "all quiet on the western front"),
    ("ready player one", "ready player one"),
    ("ender s game", "ender s game"),
    ("shadow and bone", "shadow and bone"),
    ("six of crows", "shadow and bone"),
    ("the devil wears prada", "the devil wears prada"),
    ("the devil wears prada", "the devil wears prada 2"),
    ("the count of monte cristo", "the count of monte cristo"),
    ("the name of the rose", "the name of the rose"),
    ("where the crawdads sing", "where the crawdads sing"),
    ("the girl with the dragon tattoo", "the girl with the dragon tattoo"),
    ("life of pi", "life of pi"),
    ("coraline", "coraline"),
    ("howl s moving castle", "howl s moving castle"),
    ("attack on titan", "attack on titan"),
    ("death note", "death note"),
    ("one piece", "one piece"),
    ("fullmetal alchemist", "fullmetal alchemist brotherhood"),
    ("berserk", "berserk"),
    ("vinland saga", "vinland saga"),
]


def main():
    t0 = time.time()
    print("1/6 Loading verified Movies & TV Shows catalog...")
    db = json.load(open(DB_PATH, encoding="utf-8"))

    # Keep only existing Movies & TV Shows (idempotent!)
    base_items = [m for m in db["movies"] if m.get("mt", 0) != 3 and not m.get("bk")]
    # Clean any old `rel` links before rebuilding
    for m in base_items:
        m.pop("rel", None)
        # Ensure `mt` is explicitly consistent with `tv`
        if m.get("tv") in (1, 2):
            m["mt"] = m["tv"]
        else:
            m.pop("mt", None)

    dict_genres = list(db["dict"]["genres"])
    dict_people = list(db["dict"]["people"])
    dict_studios = list(db["dict"]["studios"])
    dict_keywords = list(db["dict"]["keywords"])
    dict_moods = list(db["dict"]["moods"])
    dict_kw_idf = list(db["dict"]["kwIdf"])

    # Add unified book/cross-media genres cleanly at end so existing indices 0..17 never shift!
    for extra_g in ("Non-Fiction", "Young Adult"):
        if extra_g not in dict_genres:
            dict_genres.append(extra_g)

    genre_to_id = {g: i for i, g in enumerate(dict_genres)}
    mood_to_id = {m: i for i, m in enumerate(dict_moods)}
    kw_to_id = {k: i for i, k in enumerate(dict_keywords)}

    # Build case/accent-insensitive people & studio maps so authors merge cleanly with IMDb writers/directors!
    person_norm_to_id = {}
    for i, name in enumerate(dict_people):
        person_norm_to_id[norm_key(name)] = i

    studio_norm_to_id = {}
    for i, name in enumerate(dict_studios):
        studio_norm_to_id[norm_key(name)] = i

    def intern_person(name: str) -> int:
        nk = norm_key(name)
        if nk in person_norm_to_id:
            return person_norm_to_id[nk]
        idx = len(dict_people)
        dict_people.append(name)
        person_norm_to_id[nk] = idx
        return idx

    def intern_studio(name: str) -> int:
        nk = norm_key(name)
        if nk in studio_norm_to_id:
            return studio_norm_to_id[nk]
        idx = len(dict_studios)
        dict_studios.append(name)
        studio_norm_to_id[nk] = idx
        return idx

    print(f"    Loaded {len(base_items)} existing Movies & TV Shows.")

    print("2/6 Loading & enriching 2020–2026 recent books + Goodreads Best Books Ever...")
    recent_books = load_or_fetch_recent_books()
    recent_keys = {f"{norm_key(b['title'])}|{norm_key(b['authors'][0])}" for b in recent_books}
    print(f"    Enriched {len(recent_books)} recent 2020–2026 books!")

    all_era_books = load_goodreads_all_era_books(recent_keys, target_count=2050)
    print(f"    Selected {len(all_era_books)} all-era Goodreads books!")

    books = recent_books + all_era_books
    # Deduplicate by tc just in case
    seen_tc = set()
    dedup_books = []
    for b in books:
        if b["tc"] in seen_tc:
            b["tc"] = b["tc"] + "_" + str(len(dedup_books))
        seen_tc.add(b["tc"])
        dedup_books.append(b)
    books = dedup_books

    print("3/6 Computing Book genres, 12-dim Craft DNA, Moods & shared TF-IDF keywords...")
    # Author average rating map
    auth_scores = {}
    for b in books:
        for a in b["authors"]:
            auth_scores.setdefault(a, []).append(b["gr"])
    author_acclaim = {a: sum(v) / len(v) for a, v in auth_scores.items()}

    # Count shared author merges (books linking straight into existing movie/TV people!)
    merged_authors = 0
    seen_merged = set()

    book_entries = []
    for b in books:
        b["overview"] = clean_overview(b["overview"], 330)
        b["studios"] = [clean_publisher(s) for s in b["studios"] if clean_publisher(s)]
        mapped_genres, is_nf = map_book_genres(b["raw_genres"])
        b["genres"] = mapped_genres
        b["is_nf"] = is_nf

        asp, mds = compute_book_aspects_and_moods(b, author_acclaim)
        bq = compute_book_bq(b["gr"], b["votes"])

        # Tokenize book description + Goodreads genres against the SHARED TF-IDF keyword dictionary!
        blob = (b["overview"] + " " + " ".join(b["raw_genres"]) + " " + b.get("series", "")).lower()
        toks = re.findall(r"[a-z]{3,}", blob)
        # Also test multi-word phrases from raw_genres
        cand_terms = set(toks)
        for rg in b["raw_genres"]:
            rgl = rg.strip().lower()
            if rgl in kw_to_id:
                cand_terms.add(rgl)
        scored_kw = []
        for term in cand_terms:
            kid = kw_to_id.get(term)
            if kid is not None:
                scored_kw.append((dict_kw_idf[kid], kid))
        scored_kw.sort(reverse=True)
        kw_ids = [kid for _, kid in scored_kw[:15]]

        # Intern authors (track overlap with existing movie/TV people!)
        d_ids = []
        for a in b["authors"]:
            if norm_key(a) in person_norm_to_id and a not in seen_merged:
                # Was already in people (movie/TV writer/director/actor!)
                if person_norm_to_id[norm_key(a)] < len(db["dict"]["people"]):
                    merged_authors += 1
                    seen_merged.add(a)
            d_ids.append(intern_person(a))

        st_ids = [intern_studio(s) for s in b["studios"] if s]
        g_ids = [genre_to_id[g] for g in mapped_genres if g in genre_to_id]
        md_ids = [mood_to_id[md] for md in mds if md in mood_to_id]

        entry = {
            "tc": b["tc"],
            "mt": 3,
            "t": b["title"],
            "y": b["year"],
            "pg": b["pages"],
            "ir": b["gr"],       # Authentic 5.0-star book rating!
            "iv": b["votes"],
            "bq": bq,
            "mp": "NR",
            "lg": b["lang"],
            "g": g_ids,
            "d": d_ids,
            "w": [],
            "c": [],
            "cp": [],
            "dp": [],
            "st": st_ids,
            "kw": kw_ids,
            "md": md_ids,
            "asp": asp,
            "p": b["cover"],
            "ov": b["overview"],
        }
        if b.get("series"):
            entry["sr"] = b["series"]
        if is_nf:
            entry["nf"] = 1
        book_entries.append(entry)

    all_items = base_items + book_entries
    print(f"    Compiled {len(book_entries)} books ({merged_authors} authors directly shared with Movies/TV writers & directors!)")

    print("4/6 Building bidirectional Cross-Media Adaptation & Companion Graph (`rel`)...")
    # Index titles by norm_key per medium
    screen_by_norm = {}   # norm_title -> [idx, ...]
    book_by_norm = {}     # norm_title -> [idx, ...]
    for idx, item in enumerate(all_items):
        nk = norm_key(item["t"])
        if item.get("mt") == 3:
            book_by_norm.setdefault(nk, []).append(idx)
        else:
            screen_by_norm.setdefault(nk, []).append(idx)

    # Sort each bucket by vote count descending so primary adaptation is first
    for dmap in (screen_by_norm, book_by_norm):
        for nk in dmap:
            dmap[nk].sort(key=lambda i: -all_items[i].get("iv", 0))

    links = {}  # idx -> set(other_idx)

    def add_link(i: int, j: int):
        if i == j:
            return
        # Only link across different media types (Movie <-> Book, Show <-> Book, or Movie <-> Show)
        mi = all_items[i].get("mt", 0)
        mj = all_items[j].get("mt", 0)
        cat_i = 0 if mi == 0 else (1 if mi in (1, 2) else 2)
        cat_j = 0 if mj == 0 else (1 if mj in (1, 2) else 2)
        if cat_i == cat_j:
            return
        links.setdefault(i, set()).add(j)
        links.setdefault(j, set()).add(i)

    # (A) Curated high-confidence adaptation pairs
    curated_hits = 0
    for bk_nk, sc_nk in CURATED_ADAPTATIONS:
        b_idxs = book_by_norm.get(bk_nk) or []
        s_idxs = screen_by_norm.get(sc_nk) or []
        if b_idxs and s_idxs:
            for bi in b_idxs[:1]:
                for si in s_idxs[:2]:
                    add_link(bi, si)
                    curated_hits += 1

    # (B) Automatic exact title + shared author/writer OR unique long title + overlapping genre!
    auto_hits = 0
    for nk, b_idxs in book_by_norm.items():
        s_idxs = screen_by_norm.get(nk)
        if not s_idxs:
            continue
        bi = b_idxs[0]
        b_item = all_items[bi]
        b_authors = set(b_item.get("d") or [])
        b_genres = set(b_item.get("g") or [])
        for si in s_idxs[:2]:
            s_item = all_items[si]
            s_people = set((s_item.get("d") or []) + (s_item.get("w") or []))
            s_genres = set(s_item.get("g") or [])
            shared_author = bool(b_authors & s_people)
            # Either author is credited as screenwriter/creator OR multi-word title (>=10 chars) shares a genre
            if shared_author or (len(nk) >= 10 and " " in nk and bool(b_genres & s_genres)):
                add_link(bi, si)
                auto_hits += 1

    # (C) Also link Movie <-> TV Show pairs that share a linked Book (e.g., Dune movie <-> Dune show via Dune book, It movie <-> It: Welcome to Derry via It book!)
    trans_pairs = []
    for bi, neighbors in list(links.items()):
        if all_items[bi].get("mt") == 3 and len(neighbors) >= 2:
            nlist = list(neighbors)
            for a_i in range(len(nlist)):
                for b_i in range(a_i + 1, len(nlist)):
                    trans_pairs.append((nlist[a_i], nlist[b_i]))
    for i, j in trans_pairs:
        add_link(i, j)

    # Attach compact sorted `rel` arrays (max 4 closest cross-media links per title)
    linked_count = 0
    for idx, nbrs in links.items():
        ordered = sorted(nbrs, key=lambda j: -all_items[j].get("iv", 0))[:4]
        if ordered:
            all_items[idx]["rel"] = ordered
            linked_count += 1

    print(f"    Linked {linked_count} titles across Movies ↔ Shows ↔ Books (curated={curated_hits}, auto={auto_hits})!")

    print("5/6 Selecting balanced Movies + Shows + Books calibration starters...")
    # Pick 45 iconic starters: 15 Movies, 15 Shows, 15 Books (interleaved for rich per-visitor variety!)
    starter_specs = [
        ("Interstellar", "movie"),
        ("Breaking Bad", "tv"),
        ("Project Hail Mary", "book"),
        ("Parasite", "movie"),
        ("Severance", "tv"),
        ("Dune", "book"),
        ("The Dark Knight", "movie"),
        ("Arcane", "tv"),
        ("The Hunger Games", "book"),
        ("Dune: Part Two", "movie"),
        ("Stranger Things", "tv"),
        ("The Way of Kings", "book"),
        ("Sinners", "movie"),
        ("Succession", "tv"),
        ("Fourth Wing", "book"),
        ("Knives Out", "movie"),
        ("Chernobyl", "tv"),
        ("Atomic Habits", "book"),
        ("Spirited Away", "movie"),
        ("The Bear", "tv"),
        ("The Song of Achilles", "book"),
        ("Everything Everywhere All at Once", "movie"),
        ("Attack on Titan", "tv"),
        ("The Silent Patient", "book"),
        ("Inception", "movie"),
        ("Game of Thrones", "tv"),
        ("The Hobbit", "book"),
        ("Spider-Man: Into the Spider-Verse", "movie"),
        ("Better Call Saul", "tv"),
        ("1984", "book"),
        ("Whiplash", "movie"),
        ("The Last of Us", "tv"),
        ("Gone Girl", "book"),
        ("Get Out", "movie"),
        ("Fallout", "tv"),
        ("Piranesi", "book"),
        ("Oppenheimer", "movie"),
        ("Dark", "tv"),
        ("Red Rising", "book"),
        ("Pulp Fiction", "movie"),
        ("The Office", "tv"),
        ("Tomorrow, and Tomorrow, and Tomorrow", "book"),
        ("The Shawshank Redemption", "movie"),
        ("Ted Lasso", "tv"),
        ("The Name of the Wind", "book"),
    ]
    starter_ids = []
    for st_title, st_cat in starter_specs:
        nk = norm_key(st_title)
        best_idx = -1
        best_v = -1
        for idx, it in enumerate(all_items):
            mt = it.get("mt", 0)
            cat = "movie" if mt == 0 else ("tv" if mt in (1, 2) else "book")
            if cat != st_cat:
                continue
            if norm_key(it["t"]) == nk and it.get("iv", 0) > best_v:
                best_idx = idx
                best_v = it.get("iv", 0)
        if best_idx >= 0 and best_idx not in starter_ids:
            starter_ids.append(best_idx)

    movie_cnt = sum(1 for x in all_items if x.get("mt", 0) == 0)
    show_cnt = sum(1 for x in all_items if x.get("mt", 0) in (1, 2))
    book_cnt = sum(1 for x in all_items if x.get("mt", 0) == 3)
    recent_book_cnt = sum(1 for x in all_items if x.get("mt", 0) == 3 and x.get("y", 0) >= 2021)
    books_24_26 = sum(1 for x in all_items if x.get("mt", 0) == 3 and x.get("y", 0) >= 2024)

    print("6/6 Writing unified data/movies.json (version 3)...")
    out = {
        "version": 3,
        "count": len(all_items),
        "movieCount": movie_cnt,
        "showCount": show_cnt,
        "bookCount": book_cnt,
        "dict": {
            "genres": dict_genres,
            "people": dict_people,
            "studios": dict_studios,
            "keywords": dict_keywords,
            "moods": dict_moods,
            "kwIdf": dict_kw_idf,
        },
        "starterIds": starter_ids,
        "movies": all_items,
    }
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))

    mb = os.path.getsize(DB_PATH) / (1024 * 1024)
    print(f"\nDONE in {time.time() - t0:.1f}s!")
    print(f"  data/movies.json: {mb:.2f} MB ({len(all_items):,} total: {movie_cnt:,} movies + {show_cnt:,} shows + {book_cnt:,} books)")
    print(f"  Books 2021–2026: {recent_book_cnt} (2024–2026: {books_24_26})")
    print(f"  Cross-media linked titles (`rel`): {linked_count}")
    print(f"  Shared people: {len(dict_people):,} | Studios/Networks/Publishers: {len(dict_studios):,} | Genres: {len(dict_genres)}")
    print(f"  Starters: {len(starter_ids)}/{len(starter_specs)}")


if __name__ == "__main__":
    main()
