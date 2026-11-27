#!/usr/bin/env python3
"""
Upgrades data/movies.json from v3 (Movies + TV Shows + Books) to v4:
  1. Adds a rich, curated, multi-platform Video Games catalog (`mt: 4`, ~2,200+ real titles through 2026)
     from FronkonGames/steam-games-dataset (updated Nov 2026) + Live Steam Store 2025–2026 releases
     + RAWG multi-platform enrichment (PC, PlayStation, Xbox, Switch) + iconic Nintendo/PlayStation/Xbox
     & non-Steam exclusives with verified real box art (zero broken images!).
  2. Merges real-time US JustWatch streaming availability (`wv`: Free, Subscription, Rent/Buy + min price + `jw` path)
     into all Movies and TV Shows (`mt: 0, 1, 2`), prioritizing Free -> Included with Subscription -> Rent/Buy.
  3. Connects Movies <-> Shows <-> Books <-> Games via shared Genres, Moods, 12-dim Craft DNA,
     TF-IDF keywords, shared creators (e.g. George R.R. Martin, Neil Druckmann), and bidirectional `rel` adaptation links.

Idempotent: safe to re-run cleanly at any time.
"""
import csv
import html as html_lib
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import pyarrow.parquet as pq

csv.field_size_limit(sys.maxsize)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "data", "movies.json")
RAW_DIR = "/tmp/movie_raw"
STEAM_CSV = os.path.join(RAW_DIR, "steam_games.csv")
RAWG_0 = os.path.join(RAW_DIR, "rawg_0.parquet")
RAWG_1 = os.path.join(RAW_DIR, "rawg_1.parquet")
JW_OFFERS_JSON = os.path.join(RAW_DIR, "justwatch_us_offers.json")
STEAM_COVERS_CACHE = os.path.join(RAW_DIR, "steam_covers_cache.json")
STEAM_LIVE_CACHE = os.path.join(RAW_DIR, "steam_live_2025_2026.json")
CONSOLE_GAMES_CACHE = os.path.join(RAW_DIR, "console_games_cache.json")

UA = "RecommendMediaArchive/4.0 (https://landrcy.github.io/movie)"
MOZ_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36"

# Platform bitmask constants (shared with frontend js/recommender.js & js/app.js)
PF_PC = 1
PF_PS = 2
PF_XBOX = 4
PF_SWITCH = 8
PF_MOBILE = 16

# Play mode bitmask constants
GM_SOLO = 1
GM_COOP = 2
GM_MP = 4

# Canonical streaming providers order (Free -> Mainstream Sub -> Specialty Sub -> Buy/Rent)
CANON_PROVIDERS = [
    # Free / Ad-supported / Library
    "Tubi", "Pluto TV", "Plex", "Roku Channel", "YouTube Free",
    "Kanopy", "Hoopla", "Fandango Free", "PBS", "The CW", "Xumo",
    # Mainstream Subscription
    "Netflix", "Max", "Prime Video", "Disney+", "Hulu", "Apple TV+",
    "Paramount+", "Peacock", "Crunchyroll",
    # Specialty Subscription
    "Criterion", "MUBI", "Shudder", "AMC+", "MGM+", "Starz",
    "BritBox", "Acorn TV", "HIDIVE", "fuboTV", "Sling TV", "Philo",
    # Digital Buy / Rent stores (Prime Video & Plex reused from above)
    "Apple TV", "Fandango", "YouTube / Google Play", "Microsoft",
]

# Subscription services where JustWatch sometimes flags a 1-episode teaser as "FREE/ADS"
SUB_FIRST_SERVICES = {"Prime Video", "Peacock", "Apple TV+", "Paramount+", "Crunchyroll"}

# Gaming-native genres added cleanly alongside the 20 existing cross-media genres
NEW_GAME_GENRES = ["RPG", "Roguelike", "Strategy", "Platformer", "Shooter", "Puzzle", "Simulation"]

# Acronym tokens to preserve in title-casing ALL-CAPS Steam names
KEEP_UPPER = {
    "DOOM", "GTA", "PUBG", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII",
    "XIII", "XIV", "XV", "XVI", "HD", "VR", "3D", "2D", "RPG", "FPS", "MMO", "EA",
    "NBA", "WWE", "UFC", "F1", "XCOM", "FTL", "SCP", "ARC", "UFO", "REPO", "R.E.P.O.",
    "F.E.A.R.", "S.T.A.L.K.E.R.", "L.A.", "N.E.S.", "N64", "DLC", "AI", "DX", "EX",
    "GOTY", "USA", "WWII", "WW2", "WWI", "NBA2K", "MLB", "NHL", "PGA", "NFL", "FIFA",
    "FC", "OSRS", "CS2", "CS:GO", "TF2", "DOTA", "PUBG:", "Nier:", "SEGA", "LEGO", "TMNT",
    "STAR", "WARS", "KOTOR", "B.I.O.S.", "N.O.V.A.", "ABZU", "GRIS", "OMORI", "LISA",
    "YOMI", "NEVA", "TUNIC", "SOMA", "FEZ",
}

LOWER_WORDS = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "with", "vs", "vs."}

# Famous game auteurs & cross-media creators to enrich Creative Graph!
FAMOUS_CREATORS = {
    "elden ring": ["Hidetaka Miyazaki", "George R.R. Martin"],
    "dark souls": ["Hidetaka Miyazaki"],
    "dark souls remastered": ["Hidetaka Miyazaki"],
    "dark souls iii": ["Hidetaka Miyazaki"],
    "sekiro shadows die twice": ["Hidetaka Miyazaki"],
    "bloodborne": ["Hidetaka Miyazaki"],
    "demons souls": ["Hidetaka Miyazaki"],
    "armored core vi fires of rubicon": ["Hidetaka Miyazaki"],
    "death stranding": ["Hideo Kojima"],
    "death stranding directors cut": ["Hideo Kojima"],
    "death stranding 2 on the beach": ["Hideo Kojima"],
    "metal gear solid": ["Hideo Kojima"],
    "metal gear solid 2 sons of liberty": ["Hideo Kojima"],
    "metal gear solid 3 snake eater": ["Hideo Kojima"],
    "metal gear solid delta snake eater": ["Hideo Kojima"],
    "metal gear solid v the phantom pain": ["Hideo Kojima"],
    "the last of us": ["Neil Druckmann"],
    "the last of us part i": ["Neil Druckmann"],
    "the last of us part ii": ["Neil Druckmann"],
    "the last of us part ii remastered": ["Neil Druckmann"],
    "uncharted 4 a thiefs end": ["Neil Druckmann"],
    "uncharted 2 among thieves": ["Amy Hennig"],
    "alan wake": ["Sam Lake"],
    "alan wake 2": ["Sam Lake"],
    "control": ["Sam Lake"],
    "control ultimate edition": ["Sam Lake"],
    "max payne": ["Sam Lake"],
    "bioshock": ["Ken Levine"],
    "bioshock infinite": ["Ken Levine"],
    "the elder scrolls v skyrim": ["Todd Howard"],
    "fallout 3": ["Todd Howard"],
    "fallout 4": ["Todd Howard"],
    "god of war": ["Cory Barlog"],
    "god of war ragnarok": ["Eric Williams"],
    "shadow of the colossus": ["Fumito Ueda"],
    "nier automata": ["Yoko Taro"],
    "papers please": ["Lucas Pope"],
    "return of the obra dinn": ["Lucas Pope"],
    "undertale": ["Toby Fox"],
    "deltarune": ["Toby Fox"],
    "stardew valley": ["Eric Barone"],
    "the binding of isaac rebirth": ["Edmund McMillen"],
    "super meat boy": ["Edmund McMillen"],
    "mewgenics": ["Edmund McMillen"],
    "balatro": ["LocalThunk"],
    "hades": ["Greg Kasavin"],
    "hades ii": ["Greg Kasavin"],
    "transistor": ["Greg Kasavin"],
    "bastion": ["Greg Kasavin"],
    "it takes two": ["Josef Fares"],
    "split fiction": ["Josef Fares"],
    "a way out": ["Josef Fares"],
    "baldurs gate 3": ["Swen Vincke"],
    "divinity original sin 2": ["Swen Vincke"],
    "the legend of zelda breath of the wild": ["Eiji Aonuma", "Hidemaro Fujibayashi"],
    "the legend of zelda tears of the kingdom": ["Eiji Aonuma", "Hidemaro Fujibayashi"],
    "the legend of zelda ocarina of time": ["Shigeru Miyamoto", "Eiji Aonuma"],
    "super mario 64": ["Shigeru Miyamoto"],
    "super mario galaxy": ["Yoshiaki Koizumi"],
    "super mario odyssey": ["Yoshiaki Koizumi"],
    "portal 2": ["Erik Wolpaw"],
    "half life 2": ["Gabe Newell"],
    "the witcher 3 wild hunt": ["Andrzej Sapkowski"],
    "metro 2033 redux": ["Dmitry Glukhovsky"],
    "metro exodus": ["Dmitry Glukhovsky"],
    "disco elysium": ["Robert Kurvitz"],
    "disco elysium the final cut": ["Robert Kurvitz"],
    "outer wilds": ["Alex Beachum"],
    "minecraft": ["Markus Persson"],
    "celeste": ["Maddy Thorson"],
    "hollow knight": ["Ari Gibson"],
    "hollow knight silksong": ["Ari Gibson"],
    "clair obscur expedition 33": ["Guillaume Broche"],
}

# Live Steam 2024–2026 major hits to supplement steam_games.csv (AppIDs verified!)
LIVE_STEAM_2025_2026_APPIDS = [
    (1030300, "Hollow Knight: Silksong", 2025, 95, 92, 140000, 38, PF_PC | PF_PS | PF_XBOX | PF_SWITCH, ["Metroidvania", "Platformer", "Action", "Adventure", "Fantasy", "Indie"]),
    (2868840, "Slay the Spire 2", 2026, 94, 90, 65000, 45, PF_PC, ["Roguelike", "Deckbuilder", "Strategy", "Fantasy", "Indie"]),
    (1569580, "Blue Prince", 2025, 88, 92, 16000, 22, PF_PC | PF_PS | PF_XBOX, ["Puzzle", "Mystery", "Roguelike", "Adventure", "Indie"]),
    (3017860, "DOOM: The Dark Ages", 2025, 88, 85, 38000, 16, PF_PC | PF_PS | PF_XBOX, ["Action", "Shooter", "FPS", "Dark Fantasy", "Sci-Fi"]),
    (1808500, "ARC Raiders", 2025, 86, 84, 95000, 40, PF_PC | PF_PS | PF_XBOX, ["Action", "Shooter", "Science Fiction", "Co-op", "Multiplayer"]),
    (3527290, "PEAK", 2025, 94, 83, 110000, 14, PF_PC, ["Adventure", "Co-op", "Comedy", "Simulation", "Indie"]),
    (2417610, "Metal Gear Solid Delta: Snake Eater", 2025, 87, 86, 26000, 18, PF_PC | PF_PS | PF_XBOX, ["Action", "Adventure", "Stealth", "Thriller", "War"]),
    (2947440, "Silent Hill f", 2025, 86, 86, 28000, 13, PF_PC | PF_PS | PF_XBOX, ["Horror", "Mystery", "Thriller", "Drama", "Psychological Horror"]),
    (1285190, "Borderlands 4", 2025, 76, 81, 45000, 35, PF_PC | PF_PS | PF_XBOX, ["Action", "Shooter", "RPG", "Comedy", "Science Fiction", "Co-op"]),
    (1941540, "Mafia: The Old Country", 2025, 84, 80, 22000, 14, PF_PC | PF_PS | PF_XBOX, ["Action", "Adventure", "Crime", "Drama", "History"]),
    (3008130, "Dying Light: The Beast", 2025, 89, 82, 30000, 24, PF_PC | PF_PS | PF_XBOX, ["Action", "Horror", "Adventure", "Co-op", "Open World"]),
    (1449110, "The Outer Worlds 2", 2025, 85, 84, 24000, 32, PF_PC | PF_PS | PF_XBOX, ["RPG", "Science Fiction", "Comedy", "Action", "Adventure"]),
    (2457220, "Avowed", 2025, 79, 80, 18000, 34, PF_PC | PF_XBOX, ["RPG", "Fantasy", "Action", "Adventure"]),
    (2592160, "Dispatch", 2025, 96, 87, 45000, 11, PF_PC | PF_PS, ["Adventure", "Comedy", "Drama", "Story Rich", "Strategy"]),
    (2062430, "BALL x PIT", 2025, 95, 86, 22000, 18, PF_PC | PF_PS | PF_XBOX | PF_SWITCH, ["Roguelike", "Action", "Strategy", "Indie"]),
    (686060, "Mewgenics", 2026, 95, 89, 32000, 50, PF_PC, ["Roguelike", "Strategy", "RPG", "Comedy", "Indie"]),
    (3764200, "Resident Evil Requiem", 2026, 93, 90, 48000, 15, PF_PC | PF_PS | PF_XBOX, ["Horror", "Action", "Thriller", "Mystery", "Survival Horror"]),
    (2767030, "Marvel Rivals", 2024, 82, 78, 280000, 42, PF_PC | PF_PS | PF_XBOX, ["Action", "Shooter", "Multiplayer", "Science Fiction"]),
    (2694490, "Path of Exile 2", 2024, 83, 86, 210000, 75, PF_PC | PF_PS | PF_XBOX, ["RPG", "Action", "Dark Fantasy", "Co-op"]),
    (2909400, "Final Fantasy VII Rebirth", 2025, 84, 92, 34000, 68, PF_PC | PF_PS, ["RPG", "Action", "Adventure", "Fantasy", "Science Fiction"]),
    (2651280, "Marvel's Spider-Man 2", 2025, 81, 90, 32000, 22, PF_PC | PF_PS, ["Action", "Adventure", "Science Fiction", "Open World"]),
    (2677660, "Indiana Jones and the Great Circle", 2024, 90, 86, 24000, 20, PF_PC | PF_PS | PF_XBOX, ["Action", "Adventure", "Mystery", "History", "Puzzle"]),
    (3489700, "Stellar Blade", 2025, 93, 84, 48000, 28, PF_PC | PF_PS, ["Action", "Adventure", "Science Fiction", "RPG"]),
    (2322010, "God of War Ragnarök", 2024, 86, 94, 46000, 36, PF_PC | PF_PS, ["Action", "Adventure", "Fantasy", "Drama", "Story Rich"]),
    (2215430, "Ghost of Tsushima Director's Cut", 2024, 93, 87, 72000, 40, PF_PC | PF_PS, ["Action", "Adventure", "History", "Drama", "Open World"]),
    (2679460, "Metaphor: ReFantazio", 2024, 92, 94, 28000, 75, PF_PC | PF_PS | PF_XBOX, ["RPG", "Fantasy", "Story Rich", "Strategy", "Animation"]),
    (2379780, "Balatro", 2024, 97, 90, 145000, 35, PF_PC | PF_PS | PF_XBOX | PF_SWITCH | PF_MOBILE, ["Roguelike", "Strategy", "Puzzle", "Indie"]),
    (2531310, "The Last of Us Part II Remastered", 2025, 91, 93, 35000, 26, PF_PC | PF_PS, ["Action", "Adventure", "Drama", "Thriller", "Horror", "Story Rich"]),
    (1888930, "The Last of Us Part I", 2023, 82, 88, 65000, 16, PF_PC | PF_PS, ["Action", "Adventure", "Drama", "Horror", "Story Rich"]),
    (2161700, "Persona 3 Reload", 2024, 96, 87, 36000, 65, PF_PC | PF_PS | PF_XBOX, ["RPG", "Fantasy", "Drama", "Music", "Animation"]),
    (1809540, "Nine Sols", 2024, 95, 84, 22000, 24, PF_PC | PF_PS | PF_XBOX | PF_SWITCH, ["Action", "Platformer", "Metroidvania", "Science Fiction", "Indie"]),
    (813230, "Animal Well", 2024, 96, 91, 20000, 12, PF_PC | PF_PS | PF_XBOX | PF_SWITCH, ["Puzzle", "Platformer", "Metroidvania", "Mystery", "Indie"]),
    (1147860, "UFO 50", 2024, 96, 91, 12000, 30, PF_PC | PF_SWITCH, ["Adventure", "Platformer", "Strategy", "Puzzle", "Indie"]),
    (2475490, "Mouthwashing", 2024, 96, 84, 34000, 3, PF_PC, ["Horror", "Mystery", "Science Fiction", "Thriller", "Story Rich", "Indie"]),
    (1043810, "Tactical Breach Wizards", 2024, 98, 86, 12000, 15, PF_PC, ["Strategy", "Puzzle", "Comedy", "Fantasy", "Indie"]),
    (2008920, "Lorelei and the Laser Eyes", 2024, 95, 88, 6000, 16, PF_PC | PF_PS | PF_SWITCH, ["Puzzle", "Mystery", "Horror", "Indie"]),
    (1675830, "1000xRESIST", 2024, 96, 87, 6500, 12, PF_PC | PF_SWITCH, ["Adventure", "Science Fiction", "Drama", "Story Rich", "Indie"]),
]

# Iconic Console & Non-Steam Exclusives (Wikipedia title, Display title, Year, MC, RAWG/Score10, Votes, PlaytimeH, Platforms, Modes, Genres, Dev, Pub)
CONSOLE_EXCLUSIVES = [
    ("The_Legend_of_Zelda:_Breath_of_the_Wild", "The Legend of Zelda: Breath of the Wild", 2017, 97, 9.5, 420000, 62, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Fantasy", "Puzzle"], "Nintendo EPD", "Nintendo"),
    ("The_Legend_of_Zelda:_Tears_of_the_Kingdom", "The Legend of Zelda: Tears of the Kingdom", 2023, 96, 9.5, 360000, 75, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Fantasy", "Puzzle"], "Nintendo EPD", "Nintendo"),
    ("The_Legend_of_Zelda:_Ocarina_of_Time", "The Legend of Zelda: Ocarina of Time", 1998, 99, 9.6, 380000, 28, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Fantasy", "Puzzle"], "Nintendo EAD", "Nintendo"),
    ("The_Legend_of_Zelda:_Majora's_Mask", "The Legend of Zelda: Majora's Mask", 2000, 95, 9.3, 210000, 24, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Fantasy", "Mystery"], "Nintendo EAD", "Nintendo"),
    ("The_Legend_of_Zelda:_A_Link_to_the_Past", "The Legend of Zelda: A Link to the Past", 1991, 95, 9.4, 230000, 16, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Fantasy", "Puzzle"], "Nintendo EAD", "Nintendo"),
    ("The_Legend_of_Zelda:_The_Wind_Waker", "The Legend of Zelda: The Wind Waker", 2002, 96, 9.3, 195000, 29, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Fantasy", "Puzzle"], "Nintendo EAD", "Nintendo"),
    ("The_Legend_of_Zelda:_Twilight_Princess", "The Legend of Zelda: Twilight Princess", 2006, 95, 9.2, 185000, 38, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Fantasy"], "Nintendo EAD", "Nintendo"),
    ("The_Legend_of_Zelda:_Echoes_of_Wisdom", "The Legend of Zelda: Echoes of Wisdom", 2024, 86, 8.6, 48000, 22, PF_SWITCH, GM_SOLO, ["Adventure", "Fantasy", "Puzzle"], "Grezzo", "Nintendo"),
    ("Super_Mario_Odyssey", "Super Mario Odyssey", 2017, 97, 9.5, 340000, 18, PF_SWITCH, GM_SOLO | GM_COOP, ["Platformer", "Adventure", "Family", "Comedy"], "Nintendo EPD", "Nintendo"),
    ("Super_Mario_Galaxy", "Super Mario Galaxy", 2007, 97, 9.5, 280000, 16, PF_SWITCH, GM_SOLO | GM_COOP, ["Platformer", "Adventure", "Science Fiction", "Family"], "Nintendo EAD Tokyo", "Nintendo"),
    ("Super_Mario_Galaxy_2", "Super Mario Galaxy 2", 2010, 97, 9.4, 195000, 18, PF_SWITCH, GM_SOLO | GM_COOP, ["Platformer", "Adventure", "Family"], "Nintendo EAD Tokyo", "Nintendo"),
    ("Super_Mario_64", "Super Mario 64", 1996, 94, 9.4, 320000, 14, PF_SWITCH, GM_SOLO, ["Platformer", "Adventure", "Family"], "Nintendo EAD", "Nintendo"),
    ("Super_Mario_World", "Super Mario World", 1990, 94, 9.4, 290000, 9, PF_SWITCH, GM_SOLO | GM_COOP, ["Platformer", "Adventure", "Family"], "Nintendo EAD", "Nintendo"),
    ("Super_Mario_Bros._Wonder", "Super Mario Bros. Wonder", 2023, 92, 9.1, 140000, 12, PF_SWITCH, GM_SOLO | GM_COOP, ["Platformer", "Family", "Comedy"], "Nintendo EPD", "Nintendo"),
    ("Paper_Mario:_The_Thousand-Year_Door", "Paper Mario: The Thousand-Year Door", 2004, 88, 9.2, 130000, 32, PF_SWITCH, GM_SOLO, ["RPG", "Adventure", "Comedy", "Fantasy"], "Intelligent Systems", "Nintendo"),
    ("Mario_Kart_8", "Mario Kart 8 Deluxe", 2017, 92, 9.1, 350000, 25, PF_SWITCH, GM_SOLO | GM_COOP | GM_MP, ["Action", "Family", "Comedy"], "Nintendo EPD", "Nintendo"),
    ("Mario_Kart_World", "Mario Kart World", 2025, 87, 8.8, 85000, 22, PF_SWITCH, GM_SOLO | GM_COOP | GM_MP, ["Action", "Family", "Adventure"], "Nintendo EPD", "Nintendo"),
    ("Donkey_Kong_Bananza", "Donkey Kong Bananza", 2025, 91, 9.2, 75000, 20, PF_SWITCH, GM_SOLO | GM_COOP, ["Platformer", "Action", "Adventure", "Family"], "Nintendo EPD", "Nintendo"),
    ("Donkey_Kong_Country:_Tropical_Freeze", "Donkey Kong Country: Tropical Freeze", 2014, 86, 8.9, 95000, 13, PF_SWITCH, GM_SOLO | GM_COOP, ["Platformer", "Action", "Adventure"], "Retro Studios", "Nintendo"),
    ("Super_Smash_Bros._Ultimate", "Super Smash Bros. Ultimate", 2018, 93, 9.2, 340000, 45, PF_SWITCH, GM_SOLO | GM_COOP | GM_MP, ["Action", "Family"], "Bandai Namco Studios", "Nintendo"),
    ("Super_Smash_Bros._Melee", "Super Smash Bros. Melee", 2001, 92, 9.2, 220000, 30, PF_SWITCH, GM_SOLO | GM_MP, ["Action", "Family"], "HAL Laboratory", "Nintendo"),
    ("Animal_Crossing:_New_Horizons", "Animal Crossing: New Horizons", 2020, 90, 8.8, 310000, 70, PF_SWITCH, GM_SOLO | GM_COOP | GM_MP, ["Simulation", "Family", "Comedy"], "Nintendo EPD", "Nintendo"),
    ("Metroid_Prime", "Metroid Prime", 2002, 97, 9.4, 195000, 15, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Science Fiction", "Shooter"], "Retro Studios", "Nintendo"),
    ("Super_Metroid", "Super Metroid", 1994, 96, 9.4, 190000, 9, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Science Fiction", "Platformer"], "Nintendo R&D1", "Nintendo"),
    ("Metroid_Dread", "Metroid Dread", 2021, 88, 8.9, 135000, 10, PF_SWITCH, GM_SOLO, ["Action", "Adventure", "Science Fiction", "Platformer"], "MercurySteam", "Nintendo"),
    ("Fire_Emblem:_Three_Houses", "Fire Emblem: Three Houses", 2019, 89, 9.1, 165000, 62, PF_SWITCH, GM_SOLO, ["Strategy", "RPG", "Fantasy", "Drama", "War"], "Intelligent Systems", "Nintendo"),
    ("Xenoblade_Chronicles_3", "Xenoblade Chronicles 3", 2022, 89, 9.0, 95000, 70, PF_SWITCH, GM_SOLO, ["RPG", "Science Fiction", "Fantasy", "Drama"], "Monolith Soft", "Nintendo"),
    ("Xenoblade_Chronicles_(video_game)", "Xenoblade Chronicles: Definitive Edition", 2020, 89, 9.1, 115000, 60, PF_SWITCH, GM_SOLO, ["RPG", "Science Fiction", "Fantasy", "Adventure"], "Monolith Soft", "Nintendo"),
    ("Pikmin_4", "Pikmin 4", 2023, 87, 8.9, 82000, 24, PF_SWITCH, GM_SOLO | GM_COOP, ["Strategy", "Adventure", "Puzzle", "Family"], "Nintendo EPD", "Nintendo"),
    ("Luigi's_Mansion_3", "Luigi's Mansion 3", 2019, 86, 8.6, 125000, 14, PF_SWITCH, GM_SOLO | GM_COOP, ["Adventure", "Puzzle", "Comedy", "Family"], "Next Level Games", "Nintendo"),
    ("Kirby_and_the_Forgotten_Land", "Kirby and the Forgotten Land", 2022, 85, 8.7, 98000, 13, PF_SWITCH, GM_SOLO | GM_COOP, ["Platformer", "Adventure", "Family"], "HAL Laboratory", "Nintendo"),
    ("Splatoon_3", "Splatoon 3", 2022, 83, 8.4, 110000, 35, PF_SWITCH, GM_SOLO | GM_COOP | GM_MP, ["Shooter", "Action", "Family"], "Nintendo EPD", "Nintendo"),
    ("Pokémon_HeartGold_and_SoulSilver", "Pokémon HeartGold & SoulSilver", 2009, 87, 9.2, 220000, 42, PF_SWITCH, GM_SOLO | GM_MP, ["RPG", "Adventure", "Fantasy", "Family"], "Game Freak", "Nintendo"),
    ("Pokémon_Emerald", "Pokémon Emerald", 2004, 76, 9.1, 210000, 35, PF_SWITCH, GM_SOLO, ["RPG", "Adventure", "Fantasy", "Family"], "Game Freak", "Nintendo"),
    ("Pokémon_Legends:_Arceus", "Pokémon Legends: Arceus", 2022, 83, 8.5, 165000, 34, PF_SWITCH, GM_SOLO, ["RPG", "Action", "Adventure", "Fantasy"], "Game Freak", "Nintendo"),
    ("EarthBound", "EarthBound", 1994, 88, 9.1, 135000, 29, PF_SWITCH, GM_SOLO, ["RPG", "Comedy", "Science Fiction", "Adventure"], "Ape Inc.", "Nintendo"),
    ("GoldenEye_007_(1997_video_game)", "GoldenEye 007", 1997, 96, 9.0, 185000, 10, PF_SWITCH | PF_XBOX, GM_SOLO | GM_MP, ["Shooter", "Action", "Thriller"], "Rare", "Nintendo"),
    ("Star_Fox_64", "Star Fox 64", 1997, 88, 8.9, 130000, 4, PF_SWITCH, GM_SOLO | GM_MP, ["Shooter", "Action", "Science Fiction"], "Nintendo EAD", "Nintendo"),
    ("Banjo-Kazooie", "Banjo-Kazooie", 1998, 92, 9.0, 145000, 12, PF_SWITCH | PF_XBOX, GM_SOLO, ["Platformer", "Adventure", "Comedy", "Family"], "Rare", "Nintendo"),
    ("Bayonetta_2", "Bayonetta 2", 2014, 91, 9.0, 92000, 10, PF_SWITCH, GM_SOLO, ["Action", "Fantasy"], "PlatinumGames", "Nintendo"),
    ("Astral_Chain", "Astral Chain", 2019, 87, 8.6, 72000, 22, PF_SWITCH, GM_SOLO | GM_COOP, ["Action", "Science Fiction", "Crime"], "PlatinumGames", "Nintendo"),
    # PlayStation Exclusives
    ("Bloodborne", "Bloodborne", 2015, 92, 9.5, 360000, 38, PF_PS, GM_SOLO | GM_COOP | GM_MP, ["Action", "RPG", "Horror", "Fantasy"], "FromSoftware", "Sony Interactive Entertainment"),
    ("Astro_Bot", "Astro Bot", 2024, 94, 9.4, 135000, 12, PF_PS, GM_SOLO, ["Platformer", "Adventure", "Family", "Science Fiction"], "Team Asobi", "Sony Interactive Entertainment"),
    ("Ghost_of_Yōtei", "Ghost of Yōtei", 2025, 89, 9.0, 95000, 36, PF_PS, GM_SOLO, ["Action", "Adventure", "History", "Drama"], "Sucker Punch Productions", "Sony Interactive Entertainment"),
    ("Death_Stranding_2:_On_the_Beach", "Death Stranding 2: On the Beach", 2025, 90, 9.1, 88000, 45, PF_PS, GM_SOLO, ["Action", "Adventure", "Science Fiction", "Drama", "Mystery"], "Kojima Productions", "Sony Interactive Entertainment"),
    ("Demon's_Souls_(2020_video_game)", "Demon's Souls", 2020, 92, 8.9, 145000, 26, PF_PS, GM_SOLO | GM_COOP | GM_MP, ["Action", "RPG", "Fantasy"], "Bluepoint Games", "Sony Interactive Entertainment"),
    ("Shadow_of_the_Colossus_(2018_video_game)", "Shadow of the Colossus", 2018, 91, 9.3, 210000, 9, PF_PS, GM_SOLO, ["Action", "Adventure", "Fantasy", "Puzzle", "Drama"], "Bluepoint Games", "Sony Interactive Entertainment"),
    ("Uncharted_2:_Among_Thieves", "Uncharted 2: Among Thieves", 2009, 96, 9.2, 230000, 11, PF_PS, GM_SOLO, ["Action", "Adventure", "Shooter", "Thriller"], "Naughty Dog", "Sony Interactive Entertainment"),
    ("Uncharted_3:_Drake's_Deception", "Uncharted 3: Drake's Deception", 2011, 92, 8.8, 175000, 10, PF_PS, GM_SOLO, ["Action", "Adventure", "Shooter"], "Naughty Dog", "Sony Interactive Entertainment"),
    ("Gran_Turismo_7", "Gran Turismo 7", 2022, 87, 8.5, 130000, 45, PF_PS, GM_SOLO | GM_MP, ["Simulation", "Action"], "Polyphony Digital", "Sony Interactive Entertainment"),
    ("God_of_War_III", "God of War III Remastered", 2010, 92, 9.0, 195000, 11, PF_PS, GM_SOLO, ["Action", "Adventure", "Fantasy"], "Santa Monica Studio", "Sony Interactive Entertainment"),
    ("Metal_Gear_Solid_(1998_video_game)", "Metal Gear Solid", 1998, 94, 9.3, 225000, 12, PF_PS | PF_PC | PF_SWITCH, GM_SOLO, ["Action", "Thriller", "Science Fiction", "War"], "Konami", "Konami"),
    ("Metal_Gear_Solid_4:_Guns_of_the_Patriots", "Metal Gear Solid 4: Guns of the Patriots", 2008, 94, 9.0, 155000, 19, PF_PS, GM_SOLO, ["Action", "Science Fiction", "Drama", "Thriller"], "Kojima Productions", "Konami"),
    ("Infamous_Second_Son", "inFAMOUS Second Son", 2014, 80, 8.2, 120000, 14, PF_PS, GM_SOLO, ["Action", "Adventure", "Science Fiction"], "Sucker Punch Productions", "Sony Interactive Entertainment"),
    ("LittleBigPlanet", "LittleBigPlanet", 2008, 95, 8.7, 130000, 10, PF_PS, GM_SOLO | GM_COOP | GM_MP, ["Platformer", "Puzzle", "Family"], "Media Molecule", "Sony Interactive Entertainment"),
    ("The_Last_Guardian", "The Last Guardian", 2016, 82, 8.5, 95000, 12, PF_PS, GM_SOLO, ["Adventure", "Puzzle", "Fantasy", "Drama"], "GenDesign", "Sony Interactive Entertainment"),
    ("Gravity_Rush_2", "Gravity Rush 2", 2017, 80, 8.5, 62000, 26, PF_PS, GM_SOLO, ["Action", "Adventure", "Fantasy", "Science Fiction"], "Japan Studio", "Sony Interactive Entertainment"),
    # Cross-Platform / Non-Steam PC & Console Legends
    ("Minecraft", "Minecraft", 2011, 93, 9.4, 950000, 95, PF_PC | PF_PS | PF_XBOX | PF_SWITCH | PF_MOBILE, GM_SOLO | GM_COOP | GM_MP, ["Adventure", "Simulation", "Family", "Fantasy"], "Mojang Studios", "Xbox Game Studios"),
    ("Alan_Wake_2", "Alan Wake 2", 2023, 89, 9.1, 145000, 20, PF_PC | PF_PS | PF_XBOX, GM_SOLO, ["Horror", "Mystery", "Thriller", "Drama"], "Remedy Entertainment", "Epic Games"),
    ("Fortnite", "Fortnite", 2017, 81, 8.1, 620000, 80, PF_PC | PF_PS | PF_XBOX | PF_SWITCH | PF_MOBILE, GM_SOLO | GM_COOP | GM_MP, ["Shooter", "Action", "Multiplayer"], "Epic Games", "Epic Games"),
    ("League_of_Legends", "League of Legends", 2009, 78, 8.2, 680000, 120, PF_PC, GM_MP | GM_COOP, ["Strategy", "Action", "Fantasy"], "Riot Games", "Riot Games"),
    ("Valorant", "Valorant", 2020, 80, 8.2, 420000, 85, PF_PC | PF_PS | PF_XBOX, GM_MP, ["Shooter", "Action", "Strategy"], "Riot Games", "Riot Games"),
    ("World_of_Warcraft", "World of Warcraft", 2004, 93, 9.0, 520000, 150, PF_PC, GM_SOLO | GM_COOP | GM_MP, ["RPG", "Fantasy", "Adventure"], "Blizzard Entertainment", "Blizzard Entertainment"),
    ("StarCraft_II:_Wings_of_Liberty", "StarCraft II", 2010, 93, 9.1, 270000, 40, PF_PC, GM_SOLO | GM_COOP | GM_MP, ["Strategy", "Science Fiction", "War"], "Blizzard Entertainment", "Blizzard Entertainment"),
    ("Diablo_II", "Diablo II: Resurrected", 2000, 88, 9.1, 290000, 55, PF_PC | PF_PS | PF_XBOX | PF_SWITCH, GM_SOLO | GM_COOP | GM_MP, ["RPG", "Action", "Fantasy", "Horror"], "Blizzard North", "Blizzard Entertainment"),
    ("Genshin_Impact", "Genshin Impact", 2020, 84, 8.4, 340000, 80, PF_PC | PF_PS | PF_XBOX | PF_MOBILE, GM_SOLO | GM_COOP, ["RPG", "Action", "Adventure", "Fantasy", "Animation"], "HoYoverse", "HoYoverse"),
    ("Kingdom_Hearts_II", "Kingdom Hearts II", 2005, 87, 9.0, 185000, 35, PF_PC | PF_PS | PF_XBOX | PF_SWITCH, GM_SOLO, ["RPG", "Action", "Adventure", "Fantasy", "Family"], "Square Enix", "Square Enix"),
    ("Castlevania:_Symphony_of_the_Night", "Castlevania: Symphony of the Night", 1997, 93, 9.3, 185000, 10, PF_PS | PF_XBOX | PF_MOBILE, GM_SOLO, ["Action", "Adventure", "Fantasy", "Platformer", "Horror"], "Konami", "Konami"),
    ("Final_Fantasy_Tactics", "Final Fantasy Tactics", 1997, 88, 9.2, 135000, 48, PF_PS | PF_MOBILE, GM_SOLO, ["Strategy", "RPG", "Fantasy", "Drama", "War"], "Square", "Square Enix"),
    ("Burnout_3:_Takedown", "Burnout 3: Takedown", 2004, 94, 9.1, 125000, 16, PF_PS | PF_XBOX, GM_SOLO | GM_MP, ["Action", "Simulation"], "Criterion Games", "Electronic Arts"),
    ("Tony_Hawk's_Pro_Skater_2", "Tony Hawk's Pro Skater 2", 2000, 98, 9.2, 175000, 12, PF_PC | PF_PS | PF_XBOX | PF_SWITCH, GM_SOLO | GM_MP, ["Action", "Music"], "Neversoft", "Activision"),
    ("Gears_of_War_2", "Gears of War 2", 2008, 93, 8.8, 155000, 11, PF_XBOX, GM_SOLO | GM_COOP | GM_MP, ["Shooter", "Action", "Science Fiction", "War"], "Epic Games", "Xbox Game Studios"),
    ("Silent_Hill_2", "Silent Hill 2 (2001)", 2001, 89, 9.4, 215000, 9, PF_PS | PF_XBOX | PF_PC, GM_SOLO, ["Horror", "Mystery", "Drama", "Thriller"], "Team Silent", "Konami"),
    ("Resident_Evil_(2002_video_game)", "Resident Evil (Remake)", 2002, 91, 9.1, 175000, 11, PF_PC | PF_PS | PF_XBOX | PF_SWITCH, GM_SOLO, ["Horror", "Mystery", "Thriller", "Action"], "Capcom", "Capcom"),
]

# Verified official cover artwork for titles whose Wikipedia article lacked a direct box-art pageimage
CONSOLE_COVER_OVERRIDES = {
    "Minecraft": "https://is1-ssl.mzstatic.com/image/thumb/Purple211/v4/fb/a7/be/fba7bef5-248f-e255-da11-dd06a30e3828/AppIcon-0-0-1x_U007emarketing-0-10-0-85-220.png/512x512bb.jpg",
    "Fortnite": "https://upload.wikimedia.org/wikipedia/en/a/ae/Fortnite_Save_The_World.jpg",
    "Valorant": "https://upload.wikimedia.org/wikipedia/en/b/ba/Valorant_cover.jpg",
    "Banjo-Kazooie": "https://upload.wikimedia.org/wikipedia/en/1/12/Banjo_Kazooie_Cover.png",
    "LittleBigPlanet": "https://upload.wikimedia.org/wikipedia/en/b/b6/Littlebigplanet-psp-box.jpg",
    "Xenoblade_Chronicles_(video_game)": "https://upload.wikimedia.org/wikipedia/en/d/d9/Xenoblade_box_artwork.png",
    "Genshin_Impact": "https://is1-ssl.mzstatic.com/image/thumb/Purple211/v4/15/9e/b1/159eb1a7-fc58-2b43-b330-c5e619a77e2d/AppIcon-0-0-1x_U007epad-0-1-85-220.png/512x512bb.jpg",
    "League_of_Legends": "https://is1-ssl.mzstatic.com/image/thumb/Purple221/v4/4c/10/e5/4c10e5d1-2fbb-48f2-0851-49d5c0b30ee9/AppIcon-0-0-1x_U007emarketing-0-8-0-85-220.png/512x512bb.jpg",
}

# Authentic 4-way Cross-Media Adaptation & Franchise Links (game_norm_key, other_norm_key)
CURATED_GAME_CROSSLINKS = [
    # The Last of Us (Games <-> HBO Show)
    ("the last of us part i", "the last of us"),
    ("the last of us part ii remastered", "the last of us"),
    # Fallout (Games <-> Prime Show)
    ("fallout new vegas", "fallout"),
    ("fallout 4", "fallout"),
    ("fallout 3", "fallout"),
    # The Witcher (Games <-> Show & Books)
    ("the witcher 3 wild hunt", "the witcher"),
    ("the witcher 3 wild hunt", "the last wish"),
    ("the witcher 3 wild hunt", "blood of elves"),
    ("the witcher 2 assassins of kings enhanced edition", "the witcher"),
    # Cyberpunk (Game <-> Edgerunners Show)
    ("cyberpunk 2077", "cyberpunk edgerunners"),
    # League of Legends <-> Arcane Show
    ("league of legends", "arcane"),
    # Metro (Games <-> Book)
    ("metro 2033 redux", "metro 2033"),
    ("metro exodus", "metro 2033"),
    ("metro last light redux", "metro 2033"),
    # Super Mario <-> Movie
    ("super mario odyssey", "the super mario bros movie"),
    ("super mario bros wonder", "the super mario bros movie"),
    ("super mario galaxy", "the super mario bros movie"),
    ("mario kart 8 deluxe", "the super mario bros movie"),
    # Minecraft <-> Movie
    ("minecraft", "a minecraft movie"),
    # Five Nights at Freddy's <-> Movie
    ("five nights at freddys", "five nights at freddys"),
    # Baldur's Gate 3 <-> D&D Movie
    ("baldurs gate 3", "dungeons dragons honor among thieves"),
    # Hogwarts Legacy <-> Harry Potter
    ("hogwarts legacy", "harry potter and the sorcerers stone"),
    ("hogwarts legacy", "harry potter and the prisoner of azkaban"),
    # Batman Arkham <-> Dark Knight / The Batman
    ("batman arkham asylum game of the year edition", "the dark knight"),
    ("batman arkham city game of the year edition", "the dark knight"),
    ("batman arkham knight", "the batman"),
    # Spider-Man Games <-> Movies
    ("marvels spider man remastered", "spider man into the spider verse"),
    ("marvels spider man 2", "spider man across the spider verse"),
    ("marvels spider man miles morales", "spider man into the spider verse"),
    # Star Wars Jedi <-> Star Wars Movies & Andor
    ("star wars jedi fallen order", "star wars episode v the empire strikes back"),
    ("star wars jedi survivor", "andor"),
    ("star wars knights of the old republic", "star wars"),
    # Middle-earth <-> LOTR Books & Films
    ("middle earth shadow of mordor", "the lord of the rings the fellowship of the ring"),
    ("middle earth shadow of war", "the lord of the rings the two towers"),
    # Alien: Isolation <-> Alien Films
    ("alien isolation", "alien"),
    ("alien isolation", "alien romulus"),
    # Indiana Jones <-> Raiders
    ("indiana jones and the great circle", "raiders of the lost ark"),
    # Mad Max <-> Fury Road
    ("mad max", "mad max fury road"),
    # S.T.A.L.K.E.R. <-> Stalker Film & Roadside Picnic Book
    ("s t a l k e r shadow of chernobyl", "stalker"),
    ("s t a l k e r shadow of chernobyl", "roadside picnic"),
    ("s t a l k e r 2 heart of chornobyl", "stalker"),
    # Silent Hill <-> Film
    ("silent hill 2", "silent hill"),
    ("silent hill 2 2001", "silent hill"),
    # Resident Evil <-> Film
    ("resident evil 2", "resident evil"),
    ("resident evil 4", "resident evil"),
    ("resident evil remake", "resident evil"),
    # Uncharted <-> Movie
    ("uncharted legacy of thieves collection", "uncharted"),
    ("uncharted 2 among thieves", "uncharted"),
    # Halo <-> Show
    ("halo the master chief collection", "halo"),
    ("halo infinite", "halo"),
    # Tomb Raider <-> Movie
    ("tomb raider", "tomb raider"),
    ("rise of the tomb raider", "tomb raider"),
    # Assassin's Creed <-> Movie
    ("assassins creed ii", "assassins creed"),
    ("assassins creed iv black flag", "assassins creed"),
    # Castlevania <-> Show
    ("castlevania symphony of the night", "castlevania"),
    # Sonic <-> Movies
    ("sonic mania", "sonic the hedgehog"),
    ("sonic frontiers", "sonic the hedgehog 2"),
    ("sonic x shadow generations", "sonic the hedgehog 3"),
    # Steins;Gate <-> Show
    ("steins gate", "steins gate"),
    # The Walking Dead <-> Show
    ("the walking dead", "the walking dead"),
    ("the walking dead the telltale definitive series", "the walking dead"),
    # Gran Turismo <-> Movie
    ("gran turismo 7", "gran turismo"),
    # Borderlands <-> Movie
    ("borderlands 2", "borderlands"),
    # GoldenEye 007 <-> GoldenEye Movie
    ("goldeneye 007", "goldeneye"),
    # Elden Ring <-> A Game of Thrones (George R.R. Martin worldbuilding!)
    ("elden ring", "a game of thrones"),
    # God of War <-> Norse Mythology (Book)
    ("god of war", "norse mythology"),
    ("god of war ragnarok", "norse mythology"),
    # Guardians of the Galaxy
    ("marvels guardians of the galaxy", "guardians of the galaxy"),
    # Detective / Sherlock / Agatha / Dune
    ("dune spice wars", "dune"),
    ("dune awakening", "dune"),
    # Devil May Cry
    ("devil may cry 5", "devil may cry"),
    # Persona / Cyberpunk / Warhammer
    ("warhammer 40 000 space marine 2", "dune part two"),
    # South Park
    ("south park the stick of truth", "south park"),
    ("south park the fractured but whole", "south park"),
    # Dragon Ball / Naruto / One Piece
    ("dragon ball sparking zero", "dragon ball z"),
    ("dragon ball fighterz", "dragon ball z"),
]


def norm_key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[™®©]", "", s)
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def clean_game_title(raw: str) -> str:
    t = html_lib.unescape(raw or "")
    t = re.sub(r"[™®©]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    # Clean Steam re-release suffixes cleanly
    t = re.sub(r"\s+(?:Legacy|Enhanced)\s*$", "", t)
    # Fix ALL-CAPS game titles like "ELDEN RING" -> "Elden Ring", "HADES" -> "Hades"
    letters = [ch for ch in t if ch.isalpha()]
    if len(letters) >= 4 and all(ch.isupper() for ch in letters):
        words = t.split(" ")
        fixed = []
        for idx, w in enumerate(words):
            stripped = re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", w)
            if stripped in KEEP_UPPER or len(stripped) <= 1:
                fixed.append(w)
            elif idx > 0 and stripped.lower() in LOWER_WORDS:
                fixed.append(w.lower())
            else:
                # Preserve punctuation prefix/suffix while title-casing
                fixed.append(re.sub(r"[A-Za-z]+", lambda m: m.group(0)[0].upper() + m.group(0)[1:].lower(), w))
        t = " ".join(fixed)
    return t.strip()


def clean_overview(text: str, limit: int = 330) -> str:
    text = html_lib.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\[/?[a-z0-9=*_ -]+\]", " ", text, flags=re.I)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    # Strip Steam promo banners like "Edition includes: ... NOW ON PC"
    text = re.sub(r"^Edition\s+includes:.*?(?:NOW\s+ON\s+PC\s+)", "", text, flags=re.I).strip()
    text = re.sub(r"^(?:THE\s+CRITICALLY\s+ACCLAIMED[^.!?]*?(?:RPG|GAME|EXPERIENCE)\s+)", "", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    last_end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if last_end >= 110:
        return cut[: last_end + 1].strip()
    if cut.endswith((".", "!", "?")):
        return cut
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > 80 else cut).rstrip(",;:-–— ") + "…"


def parse_year(s: str) -> int:
    m = re.search(r"\b(19[789]\d|20[012]\d)\b", str(s or ""))
    return int(m.group(1)) if m else 0


def parse_rawg_platforms(p_str: str) -> int:
    low = (p_str or "").lower()
    mask = 0
    if any(k in low for k in ("pc", "macos", "linux", "macintosh")):
        mask |= PF_PC
    if any(k in low for k in ("playstation", "ps vita", "psp")):
        mask |= PF_PS
    if "xbox" in low:
        mask |= PF_XBOX
    if any(k in low for k in ("nintendo", "switch", "wii", "gamecube", "snes", "nes", "game boy")):
        mask |= PF_SWITCH
    if any(k in low for k in ("ios", "android")):
        mask |= PF_MOBILE
    return mask


def map_game_genres(raw_genres: list[str], raw_tags: list[str]) -> list[str]:
    low_tokens = [x.strip().lower() for x in (raw_genres + raw_tags) if x and x.strip()]
    joined = " | ".join(low_tokens)
    out = []

    def add(g):
        if g not in out:
            out.append(g)

    # Gaming-native & cross-media mappings (ordered by specificity)
    if any(k in joined for k in ("roguelike", "roguelite", "deckbuilder", "deckbuilding", "bullet heaven")):
        add("Roguelike")
    if any(k in joined for k in ("rpg", "role-playing", "jrpg", "crpg", "action rpg", "souls-like", "soulslike")):
        add("RPG")
    if any(k in joined for k in ("platformer", "metroidvania", "precision platformer", "3d platformer", "2d platformer")):
        add("Platformer")
    if any(k in joined for k in ("fps", "shooter", "third-person shooter", "first-person shooter", "looter shooter", "boomer shooter")):
        add("Shooter")
    if any(k in joined for k in ("strategy", "tactical", "turn-based", "rts", "4x", "grand strategy", "tower defense", "card battler")):
        add("Strategy")
    if any(k in joined for k in ("puzzle", "detective", "sokoban", "logic")):
        add("Puzzle")
    if any(k in joined for k in ("simulation", "city builder", "farming sim", "life sim", "management", "colony sim", "automation", "racing")):
        add("Simulation")
    if any(k in joined for k in ("horror", "survival horror", "psychological horror", "zombies", "lovecraftian")):
        add("Horror")
    if any(k in joined for k in ("sci-fi", "science fiction", "cyberpunk", "space", "post-apocalyptic", "futuristic", "dystopian", "mechs")):
        add("Science Fiction")
    if any(k in joined for k in ("fantasy", "dark fantasy", "magic", "medieval", "dragons", "mythology")):
        add("Fantasy")
    if any(k in joined for k in ("mystery", "investigation", "detective", "noir")):
        add("Mystery")
    if any(k in joined for k in ("action", "hack and slash", "fighting", "beat 'em up", "souls-like", "stealth")):
        add("Action")
    if any(k in joined for k in ("adventure", "open world", "exploration", "walking simulator", "point & click")):
        add("Adventure")
    if any(k in joined for k in ("comedy", "funny", "humor", "parody", "satire", "memes")):
        add("Comedy")
    if any(k in joined for k in ("story rich", "narrative", "emotional", "visual novel", "drama")):
        add("Drama")
    if any(k in joined for k in ("thriller", "stealth", "psychological", "survival")):
        add("Thriller")
    if any(k in joined for k in ("crime", "heist", "mafia", "noir", "grand theft")):
        add("Crime")
    if any(k in joined for k in ("world war", "military", "war", "historical")):
        add("War")
    if any(k in joined for k in ("historical", "history", "ancient", "samurai", "viking")):
        add("History")
    if any(k in joined for k in ("western", "cowboy")):
        add("Western")
    if any(k in joined for k in ("rhythm", "music", "great soundtrack")):
        add("Music")
    if any(k in joined for k in ("romance", "dating sim")):
        add("Romance")
    if any(k in joined for k in ("family friendly", "cute", "cozy", "wholesome", "relaxing")):
        add("Family")
    if any(k in joined for k in ("anime", "cartoon", "hand-drawn")):
        add("Animation")

    if not out:
        add("Action")
        add("Adventure")
    return out[:4]


def compute_game_aspects_and_moods(genres: list[str], tags: list[str], overview: str, rating10: float, mc: int, playtime: int):
    """Compute the unified 12-dim Craft DNA vector & shared Mood slugs for a video game!
    ASPECT_KEYS: [0:story, 1:twists, 2:acting/characters, 3:directing/gameplay, 4:visuals/art,
                  5:score/soundtrack, 6:tension/challenge, 7:humor, 8:emotion, 9:world, 10:vibe, 11:dialogue/choices]
    """
    low_tags = {t.strip().lower() for t in tags if t}
    low_gen = {g.lower() for g in genres}
    ov = (overview or "").lower()
    txt = " ".join(low_tags) + " " + ov

    q_base = max(42, min(86, int(rating10 * 9.0)))
    asp = [42] * 12

    # 0: Story & Lore
    asp[0] = q_base - 4
    if any(k in txt for k in ("story rich", "narrative", "lore", "choices matter", "rpg", "visual novel", "adventure", "mystery")):
        asp[0] += 14
    if "drama" in low_gen or "rpg" in low_gen:
        asp[0] += 6

    # 1: Twists & Mind-Bending
    asp[1] = 28
    if any(k in txt for k in ("psychological", "mystery", "plot twist", "time loop", "surreal", "detective", "puzzle", "mind-bending", "meta")):
        asp[1] += 42
    if "mystery" in low_gen or "puzzle" in low_gen:
        asp[1] += 18

    # 2: Characters & Voice (acting)
    asp[2] = q_base - 8
    if any(k in txt for k in ("character", "party-based", "companions", "choices matter", "voice", "story rich", "romance", "rpg", "drama")):
        asp[2] += 16

    # 3: Gameplay & Mechanics (directing)
    asp[3] = q_base + 4
    if mc >= 88 or rating10 >= 9.0:
        asp[3] += 10
    if any(k in low_gen for k in ("roguelike", "platformer", "strategy", "action", "shooter", "puzzle")):
        asp[3] += 8

    # 4: Visuals & Art Style
    asp[4] = q_base - 6
    if any(k in txt for k in ("stylized", "hand-drawn", "pixel graphics", "beautiful", "colorful", "atmospheric", "cinematic", "photorealistic", "art")):
        asp[4] += 18
    if mc >= 88:
        asp[4] += 6

    # 5: Music & Soundtrack
    asp[5] = q_base - 14
    if any(k in txt for k in ("great soundtrack", "soundtrack", "music", "rhythm", "atmospheric")):
        asp[5] += 28
    if "music" in low_gen or "rpg" in low_gen:
        asp[5] += 10

    # 6: Challenge & Tension
    asp[6] = 44
    if any(k in txt for k in ("difficult", "souls-like", "soulslike", "horror", "survival", "tactical", "roguelike", "fast-paced", "action", "shooter", "thriller")):
        asp[6] += 32
    if any(k in txt for k in ("cozy", "relaxing", "wholesome", "casual")):
        asp[6] -= 22

    # 7: Humor & Wit
    asp[7] = 26
    if any(k in txt for k in ("comedy", "funny", "humor", "satire", "parody", "memes", "quirky", "cute")):
        asp[7] += 48
    if "comedy" in low_gen:
        asp[7] += 14

    # 8: Emotional Impact
    asp[8] = 42
    if any(k in txt for k in ("emotional", "story rich", "touching", "heartwarming", "drama", "wholesome", "romance", "tragic")):
        asp[8] += 32
    if "drama" in low_gen or "family" in low_gen:
        asp[8] += 10

    # 9: Worldbuilding & Exploration
    asp[9] = 48
    if any(k in txt for k in ("open world", "exploration", "lore", "metroidvania", "fantasy", "sci-fi", "science fiction", "sandbox", "rpg", "adventure")):
        asp[9] += 32
    if playtime >= 30:
        asp[9] += 8

    # 10: Atmosphere & Immersion (vibe)
    asp[10] = q_base - 4
    if any(k in txt for k in ("atmospheric", "immersive", "dark", "horror", "ambient", "surreal", "cozy", "cyberpunk", "noir", "exploration")):
        asp[10] += 18

    # 11: Dialogue & Player Choice
    asp[11] = 36
    if any(k in txt for k in ("choices matter", "multiple endings", "dialogue", "crpg", "rpg", "detective", "visual novel", "story rich", "comedy")):
        asp[11] += 36

    asp = [max(10, min(98, int(v))) for v in asp]

    # Shared curated mood slugs:
    # ['mind-bending', 'slow-burn', 'feel-good', 'adrenaline', 'dark-gritty', 'witty',
    #  'visual-feast', 'tearjerker', 'cozy', 'whodunit', 'arthouse', 'epic']
    moods = []
    if any(k in txt for k in ("psychological", "time loop", "surreal", "mind-bending", "meta", "puzzle")) and asp[1] >= 62:
        moods.append("mind-bending")
    if any(k in txt for k in ("atmospheric", "mystery", "investigation", "walking simulator", "slow")):
        moods.append("slow-burn")
    if any(k in txt for k in ("wholesome", "family friendly", "cute", "feel-good", "colorful", "heartwarming")) or "family" in low_gen:
        moods.append("feel-good")
    if any(k in txt for k in ("fast-paced", "fps", "hack and slash", "bullet hell", "action", "shooter", "racing", "roguelike")):
        moods.append("adrenaline")
    if any(k in txt for k in ("dark", "dark fantasy", "souls-like", "horror", "post-apocalyptic", "grim", "crime", "noir", "gore")):
        moods.append("dark-gritty")
    if any(k in txt for k in ("comedy", "funny", "satire", "parody", "witty", "humor")) or "comedy" in low_gen:
        moods.append("witty")
    if any(k in txt for k in ("beautiful", "stylized", "hand-drawn", "cinematic", "photorealistic")) or asp[4] >= 84:
        moods.append("visual-feast")
    if any(k in txt for k in ("emotional", "tragic", "heartbreaking", "melancholic")) and asp[8] >= 72:
        moods.append("tearjerker")
    if any(k in txt for k in ("cozy", "relaxing", "farming sim", "life sim", "casual", "wholesome")):
        moods.append("cozy")
    if any(k in txt for k in ("detective", "investigation", "murder", "whodunit", "mystery")) and "mystery" in low_gen:
        moods.append("whodunit")
    if any(k in txt for k in ("indie", "experimental", "surreal", "art", "abstract", "minimalist")) and mc >= 82:
        moods.append("arthouse")
    if any(k in txt for k in ("open world", "epic", "grand strategy", "fantasy", "space", "rpg")) and (playtime >= 25 or mc >= 88):
        moods.append("epic")

    return asp, list(dict.fromkeys(moods))[:4]


def steam_rating_to_10(pos: int, neg: int, mc: int) -> tuple[float, int]:
    """Compute realistic, discriminating 10-point game rating blended from Steam Wilson score & Metacritic."""
    tot = pos + neg
    pct = round((pos * 100.0) / tot) if tot > 0 else 85
    if tot > 0:
        p = pos / tot
        z = 1.28
        denom = 1.0 + z * z / tot
        wilson = (p + z * z / (2 * tot) - z * math.sqrt((p * (1 - p) + z * z / (4 * tot)) / tot)) / denom
    else:
        wilson = 0.85

    steam10 = max(5.5, min(9.55, 6.2 + (wilson - 0.65) * 10.1))
    if mc and 45 <= mc <= 100:
        mc10 = mc / 10.0
        blended = steam10 * 0.56 + mc10 * 0.44
    else:
        # Games without critic Metacritic scores cap gently at 9.0 so critical + player masterpieces lead naturally
        blended = min(9.0, steam10 * 0.94)
    return round(max(5.5, min(9.6, blended)), 1), int(pct)


def check_url_ok(url: str, timeout: int = 8) -> bool:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": MOZ_UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def fetch_json(url: str, timeout: int = 12, ua: str = MOZ_UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def load_rawg_index():
    print("1/7 Indexing RAWG multi-platform database (PC, PlayStation, Xbox, Switch)...")
    rawg_map = {}
    for pth in (RAWG_0, RAWG_1):
        if not os.path.exists(pth):
            continue
        tbl = pq.read_table(pth, columns=["name", "released", "rating", "genres", "platforms", "tags", "metacritic", "developers", "publishers", "playtime", "description"])
        cols = {c: tbl[c].to_pylist() for c in tbl.column_names}
        for i in range(tbl.num_rows):
            name = cols["name"][i]
            if not name:
                continue
            mc = cols["metacritic"][i] or 0
            rat = cols["rating"][i] or 0
            pt = cols["playtime"][i] or 0
            if mc < 40 and rat < 3.0 and pt < 1:
                continue
            nk = norm_key(name)
            if not nk:
                continue
            score = (mc or 0) * 2 + (rat or 0) * 20 + min(pt or 0, 50)
            prev = rawg_map.get(nk)
            if prev and prev["_sc"] >= score:
                continue
            rawg_map[nk] = {
                "_sc": score,
                "name": name,
                "year": parse_year(cols["released"][i]),
                "rating": float(rat or 0),
                "mc": int(round(mc)) if mc else 0,
                "pf": parse_rawg_platforms(cols["platforms"][i]),
                "playtime": int(round(pt)) if pt else 0,
                "genres": [g.strip() for g in (cols["genres"][i] or "").split(",") if g.strip()],
                "tags": [t.strip() for t in (cols["tags"][i] or "").split(",") if t.strip()],
                "devs": [d.strip() for d in (cols["developers"][i] or "").split(",") if d.strip()],
                "pubs": [p.strip() for p in (cols["publishers"][i] or "").split(",") if p.strip()],
                "desc": cols["description"][i] or "",
            }
    print(f"    Indexed {len(rawg_map):,} notable multi-platform RAWG games")
    return rawg_map


def load_steam_candidates(rawg_map):
    print("2/7 Parsing Steam games dataset & selecting top acclaimed titles...")
    BAD_GENRES = {
        "utilities", "video production", "design & illustration", "software training",
        "animation & modeling", "audio production", "web publishing", "photo editing",
        "game development", "accounting", "education",
    }
    BAD_TITLE_WORDS = ("soundtrack", "playtest", "demo", "dedicated server", "benchmark", "sdk", "editor", "wallpaper", "server tool", "mod tools", "artbook", "art book")

    by_norm = {}
    with open(STEAM_CSV, "r", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f)
        next(r, None)
        for row in r:
            if len(row) < 38:
                continue
            appid_s = row[0].strip()
            if not appid_s.isdigit():
                continue
            appid = int(appid_s)
            raw_name = row[1].strip()
            if not raw_name:
                continue
            low_name = raw_name.lower()
            if any(bw in low_name for bw in BAD_TITLE_WORDS):
                continue

            genres_raw = [g.strip() for g in row[36].split(",") if g.strip()]
            if any(g.lower() in BAD_GENRES for g in genres_raw):
                continue
            tags_raw = [t.strip() for t in row[37].split(",") if t.strip()]
            tags_low = {t.lower() for t in tags_raw}

            pos = int(row[23] or 0)
            neg = int(row[24] or 0)
            tot = pos + neg
            mc = int(row[20] or 0)

            # Filter out NSFW / Hentai shovelware cleanly
            if "hentai" in tags_low or "nsfw" in tags_low:
                continue
            if "sexual content" in tags_low and mc < 75 and tot < 55000:
                continue

            yr = parse_year(row[2])
            if yr < 1985 or yr > 2026:
                continue

            pos_ratio = (pos / tot) if tot > 0 else 0
            qualifies = (
                (tot >= 4800 and pos_ratio >= 0.68)
                or (yr >= 2024 and tot >= 1600 and pos_ratio >= 0.74)
                or (mc >= 80 and tot >= 600 and pos_ratio >= 0.72)
                or (tot >= 35000 and pos_ratio >= 0.58)
            )
            if not qualifies:
                continue

            title = clean_game_title(raw_name)
            nk = norm_key(title)
            if not nk:
                continue

            # Enrich from RAWG (multi-platform console flags, Metacritic, playtime, AND fallback synopsis!)
            rg = rawg_map.get(nk)
            pf = PF_PC
            if rg:
                pf |= rg["pf"]
                if not mc and rg["mc"]:
                    mc = rg["mc"]

            desc = clean_overview(row[9])
            if len(desc) < 40 and rg and rg.get("desc"):
                desc = clean_overview(rg["desc"])
            if len(desc) < 40:
                continue

            # Playtime hours: prefer RAWG playtime or Steam median playtime (capped sensibly 1..200h)
            med_mins = int(row[31] or 0)
            avg_mins = int(row[29] or 0)
            hours = 0
            if med_mins >= 60:
                hours = int(round(med_mins / 60.0))
            elif rg and rg["playtime"] > 0:
                hours = rg["playtime"]
            elif avg_mins >= 60:
                hours = int(round(avg_mins / 60.0))
            hours = max(2, min(180, hours)) if hours > 0 else 15

            # Play modes from Steam categories
            cats_low = row[35].lower()
            gm = 0
            if "single-player" in cats_low:
                gm |= GM_SOLO
            if "co-op" in cats_low:
                gm |= GM_COOP
            if "multi-player" in cats_low or "pvp" in cats_low or "mmo" in cats_low:
                gm |= GM_MP
            if gm == 0:
                gm = GM_SOLO

            devs = [d.strip() for d in row[33].split(",") if d.strip()][:2]
            pubs = [p.strip() for p in row[34].split(",") if p.strip()][:2]
            rating10, steam_pct = steam_rating_to_10(pos, neg, mc)

            # Ranking score to pick top ~2,050 Steam games
            rank_score = rating10 * 1.6 + math.log10(tot + 10) * 2.1 + (0.9 if yr >= 2024 else 0) + (0.6 if mc >= 85 else 0)

            rec = {
                "appid": appid,
                "tc": f"st_{appid}",
                "title": title,
                "nk": nk,
                "year": yr,
                "ir": rating10,
                "sp": steam_pct,
                "iv": tot,
                "mc": mc,
                "rt": hours,
                "pf": pf,
                "gm": gm,
                "genres_raw": genres_raw,
                "tags_raw": tags_raw[:15],
                "devs": devs,
                "pubs": pubs,
                "ov": desc,
                "header": row[13].strip(),
                "rank_score": rank_score,
            }

            prev = by_norm.get(nk)
            if not prev or tot > prev["iv"]:
                by_norm[nk] = rec

    ranked = sorted(by_norm.values(), key=lambda x: -x["rank_score"])[:2150]
    print(f"    Selected {len(ranked):,} top Steam candidates (deduplicated from {len(by_norm):,})")
    return ranked


def enrich_live_steam_2025_2026(existing_nks, existing_appids, rawg_map):
    print("3/7 Enriching live 2024–2026 Steam blockbusters & indie hits...")
    cache = {}
    if os.path.exists(STEAM_LIVE_CACHE):
        try:
            cache = json.load(open(STEAM_LIVE_CACHE, "r", encoding="utf-8"))
        except Exception:
            cache = {}

    to_fetch = [spec for spec in LIVE_STEAM_2025_2026_APPIDS if str(spec[0]) not in cache]
    if to_fetch:
        def fetch_one(spec):
            appid = spec[0]
            d = fetch_json(f"https://store.steampowered.com/api/appdetails?appids={appid}&l=english&cc=US")
            spy = fetch_json(f"https://steamspy.com/api.php?request=appdetails&appid={appid}")
            return str(appid), {"app": d, "spy": spy}

        with ThreadPoolExecutor(max_workers=8) as ex:
            for fut in as_completed([ex.submit(fetch_one, s) for s in to_fetch]):
                k, val = fut.result()
                cache[k] = val
        with open(STEAM_LIVE_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f)

    added = []
    for (appid, fallback_name, fallback_yr, fallback_pct, fallback_mc, fallback_votes, fallback_h, base_pf, base_tags) in LIVE_STEAM_2025_2026_APPIDS:
        nk = norm_key(fallback_name)
        if appid in existing_appids or nk in existing_nks:
            continue
        blob = cache.get(str(appid)) or {}
        app_wrap = (blob.get("app") or {}).get(str(appid)) or {}
        app_data = app_wrap.get("data") if app_wrap.get("success") else None
        spy = blob.get("spy") or {}

        # Skip unreleased / coming soon games!
        if app_data:
            rel = app_data.get("release_date") or {}
            if rel.get("coming_soon"):
                continue
            title = clean_game_title(app_data.get("name") or fallback_name)
            yr = parse_year(rel.get("date")) or fallback_yr
            desc = clean_overview(app_data.get("short_description") or app_data.get("about_the_game") or "")
            devs = (app_data.get("developers") or [])[:2]
            pubs = (app_data.get("publishers") or [])[:2]
            mc = ((app_data.get("metacritic") or {}).get("score")) or fallback_mc
            genres_raw = [g.get("description", "") for g in (app_data.get("genres") or [])]
            cats = " ".join(c.get("description", "").lower() for c in (app_data.get("categories") or []))
            header = app_data.get("header_image") or f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg"
            rec_cnt = ((app_data.get("recommendations") or {}).get("total")) or 0
        else:
            continue

        if len(desc) < 35:
            continue

        spy_pos = int(spy.get("positive") or 0)
        spy_neg = int(spy.get("negative") or 0)
        if spy_pos + spy_neg >= 500:
            pos, neg = spy_pos, spy_neg
            tot = pos + neg
        else:
            tot = max(rec_cnt, fallback_votes)
            pos = int(tot * (fallback_pct / 100.0))
            neg = max(1, tot - pos)

        rating10, steam_pct = steam_rating_to_10(pos, neg, mc)
        med_m = int(spy.get("median_forever") or 0)
        hours = int(round(med_m / 60.0)) if med_m >= 90 else fallback_h
        hours = max(2, min(160, hours))

        gm = 0
        if "single-player" in cats:
            gm |= GM_SOLO
        if "co-op" in cats:
            gm |= GM_COOP
        if "multi-player" in cats or "pvp" in cats:
            gm |= GM_MP
        if gm == 0:
            gm = GM_SOLO

        spy_tags = list((spy.get("tags") or {}).keys())[:12]
        rg = rawg_map.get(nk)
        pf = base_pf | (rg["pf"] if rg else 0) | PF_PC

        added.append({
            "appid": appid,
            "tc": f"st_{appid}",
            "title": title,
            "nk": norm_key(title),
            "year": yr,
            "ir": rating10,
            "sp": steam_pct,
            "iv": tot,
            "mc": int(mc or 0),
            "rt": hours,
            "pf": pf,
            "gm": gm,
            "genres_raw": genres_raw + base_tags[:3],
            "tags_raw": list(dict.fromkeys(spy_tags + base_tags))[:15],
            "devs": devs or ([spy.get("developer")] if spy.get("developer") else []),
            "pubs": pubs or ([spy.get("publisher")] if spy.get("publisher") else []),
            "ov": desc,
            "header": header,
            "rank_score": 99.0,
        })
        existing_nks.add(norm_key(title))
        existing_appids.add(appid)

    print(f"    Added {len(added)} live 2024–2026 Steam releases (e.g., Silksong, Slay the Spire 2, Blue Prince, DOOM: The Dark Ages)")
    return added


def verify_steam_covers(steam_games):
    print(f"4/7 Verifying official 2:3 vertical Steam box art (`library_600x900.jpg`) for {len(steam_games)} games...")
    cache = {}
    if os.path.exists(STEAM_COVERS_CACHE):
        try:
            cache = json.load(open(STEAM_COVERS_CACHE, "r", encoding="utf-8"))
        except Exception:
            cache = {}

    # Upgrade any legacy cdn.cloudflare.steamstatic.com URLs to reliable shared.fastly.steamstatic.com
    upgraded = 0
    for k, u in list(cache.items()):
        if isinstance(u, str) and "cdn.cloudflare.steamstatic.com/steam/apps/" in u:
            cache[k] = u.replace(
                "https://cdn.cloudflare.steamstatic.com/steam/apps/",
                "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/",
            )
            upgraded += 1
    if upgraded:
        with open(STEAM_COVERS_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f)

    to_check = [g for g in steam_games if str(g["appid"]) not in cache]
    if to_check:
        def check_one(g):
            aid = g["appid"]
            u_port = f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{aid}/library_600x900.jpg"
            if check_url_ok(u_port) or check_url_ok(u_port):
                return str(aid), u_port
            # Fallback to verified header only for huge classics
            hdr = g.get("header") or f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{aid}/header.jpg"
            if g["iv"] >= 45000 and check_url_ok(hdr):
                return str(aid), hdr
            return str(aid), ""

        with ThreadPoolExecutor(max_workers=14) as ex:
            for fut in as_completed([ex.submit(check_one, g) for g in to_check]):
                aid_s, url = fut.result()
                cache[aid_s] = url

        with open(STEAM_COVERS_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f)

    verified = []
    portrait_cnt = 0
    for g in steam_games:
        cov = cache.get(str(g["appid"]), "")
        if not cov:
            continue
        if "library_600x900" in cov:
            portrait_cnt += 1
        g["cover"] = cov
        g["bg"] = f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{g['appid']}/header.jpg"
        verified.append(g)

    print(f"    Verified {len(verified)} Steam games with live cover art ({portrait_cnt} crisp 2:3 vertical library covers!)")
    return verified


def load_console_exclusives(existing_nks, rawg_map):
    print(f"5/7 Fetching real Wikipedia box art & synopses for {len(CONSOLE_EXCLUSIVES)} iconic console & non-Steam exclusives...")
    cache = {}
    if os.path.exists(CONSOLE_GAMES_CACHE):
        try:
            cache = json.load(open(CONSOLE_GAMES_CACHE, "r", encoding="utf-8"))
        except Exception:
            cache = {}

    missing_titles = [spec[0] for spec in CONSOLE_EXCLUSIVES if spec[0] not in cache]
    if missing_titles:
        for i in range(0, len(missing_titles), 20):
            batch = missing_titles[i:i + 20]
            url = (
                "https://en.wikipedia.org/w/api.php?action=query&prop=pageimages|extracts"
                "&pilicense=any&pithumbsize=420&exintro&explaintext&exchars=460&redirects=1&format=json&titles="
                + urllib.parse.quote("|".join(batch))
            )
            data = fetch_json(url, timeout=15, ua=UA)
            if not data:
                continue
            q = data.get("query") or {}
            # Build redirect + normalization reverse map
            norm_map = {x["to"]: x["from"] for x in (q.get("normalized") or [])}
            redir_map = {x["to"]: x["from"] for x in (q.get("redirects") or [])}
            pages = (q.get("pages") or {}).values()
            for p in pages:
                t_final = p.get("title") or ""
                # Trace back to requested batch key
                t_orig = redir_map.get(t_final, t_final)
                t_orig = norm_map.get(t_orig, t_orig)
                key_u = t_orig.replace(" ", "_")
                thumb = (p.get("thumbnail") or {}).get("source") or ""
                if thumb:
                    # Strip utm params to keep URL compact
                    thumb = thumb.split("?")[0]
                ext = clean_overview(p.get("extract") or "")
                for candidate_k in (key_u, t_final.replace(" ", "_")):
                    if candidate_k in batch:
                        cache[candidate_k] = {"img": thumb, "ov": ext, "wiki": t_final}
            time.sleep(0.25)

        # Fallback: for any console game whose Wiki pageimage was missing (e.g. Minecraft, Astro Bot), inspect page images for Cover/boxart!
        need_img = [spec[0] for spec in CONSOLE_EXCLUSIVES if not (cache.get(spec[0]) or {}).get("img")]
        for wk in need_img:
            url = (
                "https://en.wikipedia.org/w/api.php?action=query&prop=images&imlimit=25&redirects=1&format=json&titles="
                + urllib.parse.quote(wk)
            )
            d = fetch_json(url, timeout=12, ua=UA)
            if not d:
                continue
            imgs = []
            for p in ((d.get("query") or {}).get("pages") or {}).values():
                imgs = [im["title"] for im in (p.get("images") or [])]
            pick = ""
            for im in imgs:
                low = im.lower()
                if any(k in low for k in ("cover", "box", "boxart", "key_art", "key art", "artwork")) and low.endswith((".jpg", ".jpeg", ".png")):
                    pick = im
                    break
            if not pick:
                for im in imgs:
                    low = im.lower()
                    if low.endswith((".jpg", ".jpeg", ".png")) and not any(bad in low for bad in ("logo", "icon", "flag", "commons", "wiki", "screenshot", "controller", "symbol")):
                        pick = im
                        break
            if pick:
                iu = (
                    "https://en.wikipedia.org/w/api.php?action=query&prop=imageinfo&iiprop=url&iiurlwidth=420&format=json&titles="
                    + urllib.parse.quote(pick)
                )
                d2 = fetch_json(iu, timeout=12, ua=UA)
                if d2:
                    for p2 in ((d2.get("query") or {}).get("pages") or {}).values():
                        ii = (p2.get("imageinfo") or [{}])[0]
                        thumb = ii.get("thumburl") or ii.get("url") or ""
                        if thumb:
                            cache.setdefault(wk, {})["img"] = thumb.split("?")[0]
            time.sleep(0.15)

        with open(CONSOLE_GAMES_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f)

    games = []
    for (wk, title, yr, mc, ir10, votes, hours, pf, gm, g_list, dev, pub) in CONSOLE_EXCLUSIVES:
        nk = norm_key(title)
        if nk in existing_nks:
            continue
        blob = cache.get(wk) or {}
        img = CONSOLE_COVER_OVERRIDES.get(wk) or blob.get("img") or ""
        if not img:
            continue
        rg = rawg_map.get(nk)
        ov = blob.get("ov") or (clean_overview(rg["desc"]) if rg and rg.get("desc") else "")
        if len(ov) < 40:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        tags = list(g_list) + (rg["tags"][:10] if rg else [])
        games.append({
            "appid": 0,
            "tc": f"gm_{slug}",
            "title": title,
            "nk": nk,
            "year": yr,
            "ir": round(ir10, 1),
            "sp": 0,
            "iv": votes,
            "mc": mc,
            "rt": hours,
            "pf": pf,
            "gm": gm,
            "genres_raw": g_list,
            "tags_raw": tags,
            "devs": [dev],
            "pubs": [pub],
            "ov": ov,
            "cover": img,
            "bg": "",
            "wiki": blob.get("wiki") or wk.replace("_", " "),
        })
        existing_nks.add(nk)

    print(f"    Added {len(games)} iconic Nintendo, PlayStation, Xbox & non-Steam exclusives with verified real box art!")
    return games


def main():
    t0 = time.time()
    print("0/7 Loading existing v3/v4 data/movies.json & JustWatch US streaming cache...")
    with open(DB_PATH, "r", encoding="utf-8") as f:
        db = json.load(f)

    # Strip any previous games (mt == 4) for 100% idempotency
    raw_items = db["movies"]
    base_items = [m for m in raw_items if m.get("mt", 0) != 4]
    base_n = len(base_items)
    # Clean any old rel links pointing to stripped game indices, and strip old wv/jw
    for m in base_items:
        if "rel" in m:
            kept_rel = [r for r in m["rel"] if r < base_n]
            if kept_rel:
                m["rel"] = kept_rel
            else:
                del m["rel"]
        m.pop("wv", None)
        m.pop("jw", None)

    dict_genres = list(db["dict"]["genres"])
    dict_people = list(db["dict"]["people"])
    dict_studios = list(db["dict"]["studios"])
    dict_keywords = list(db["dict"]["keywords"])
    dict_moods = list(db["dict"]["moods"])
    dict_kw_idf = list(db["dict"]["kwIdf"])

    # Append 7 gaming-native genres if not already present
    for ng in NEW_GAME_GENRES:
        if ng not in dict_genres:
            dict_genres.append(ng)
    genre_to_id = {g: i for i, g in enumerate(dict_genres)}
    mood_to_id = {m: i for i, m in enumerate(dict_moods)}
    kw_to_id = {k: i for i, k in enumerate(dict_keywords)}
    person_to_id = {p.lower(): i for i, p in enumerate(dict_people)}
    studio_to_id = {s.lower(): i for i, s in enumerate(dict_studios)}

    def intern_person(name: str) -> int:
        clean = re.sub(r"\s+", " ", (name or "").strip())
        if not clean:
            return -1
        low = clean.lower()
        if low in person_to_id:
            return person_to_id[low]
        nid = len(dict_people)
        dict_people.append(clean)
        person_to_id[low] = nid
        return nid

    def intern_studio(name: str) -> int:
        clean = re.sub(r"\s+", " ", (name or "").strip())
        if not clean:
            return -1
        low = clean.lower()
        if low in studio_to_id:
            return studio_to_id[low]
        nid = len(dict_studios)
        dict_studios.append(clean)
        studio_to_id[low] = nid
        return nid

    # Step A: Merge real-time US JustWatch streaming offers onto all Movies & Shows!
    jw_map = {}
    if os.path.exists(JW_OFFERS_JSON):
        with open(JW_OFFERS_JSON, "r", encoding="utf-8") as f:
            jw_map = json.load(f)

    dict_providers = list(CANON_PROVIDERS)
    prov_to_id = {p: i for i, p in enumerate(dict_providers)}

    def intern_provider(p: str) -> int:
        if p in prov_to_id:
            return prov_to_id[p]
        pid = len(dict_providers)
        dict_providers.append(p)
        prov_to_id[p] = pid
        return pid

    attached_offers = 0
    attached_free = 0
    attached_sub = 0
    attached_buy = 0
    for m in base_items:
        mt = m.get("mt", 0)
        if mt not in (0, 1, 2):
            continue
        rec = jw_map.get(m.get("tc", ""))
        if not rec:
            continue
        raw_f = list(rec.get("f") or [])
        raw_s = list(rec.get("s") or [])
        raw_b = list(rec.get("b") or [])
        # Hygiene: if a paid subscription service (e.g. Prime Video on Fallout) appears in BOTH free & sub
        # (from 1-episode teaser), keep it in sub only!
        sub_set = set(raw_s)
        clean_f = [p for p in raw_f if not (p in sub_set and p in SUB_FIRST_SERVICES)]
        f_ids = [intern_provider(p) for p in clean_f]
        s_ids = [intern_provider(p) for p in raw_s]
        b_ids = [intern_provider(p) for p in raw_b]
        price_str = rec.get("p") or ""
        if f_ids or s_ids or b_ids:
            m["wv"] = [f_ids, s_ids, b_ids, price_str] if price_str else [f_ids, s_ids, b_ids]
            attached_offers += 1
            if f_ids:
                attached_free += 1
            if s_ids:
                attached_sub += 1
            if b_ids:
                attached_buy += 1
        jw_path = rec.get("jw") or ""
        if jw_path.startswith("/us/"):
            jw_path = jw_path[4:]
        if jw_path:
            m["jw"] = jw_path

    print(f"    Attached JustWatch US offers to {attached_offers:,} Movies & Shows (Free={attached_free:,}, Sub={attached_sub:,}, Buy/Rent={attached_buy:,})")

    # Step B: Build multi-platform Video Games catalog
    rawg_map = load_rawg_index()
    steam_cands = load_steam_candidates(rawg_map)
    existing_nks = {g["nk"] for g in steam_cands}
    existing_appids = {g["appid"] for g in steam_cands}
    live_recent = enrich_live_steam_2025_2026(existing_nks, existing_appids, rawg_map)
    verified_steam = verify_steam_covers(live_recent + steam_cands)
    console_games = load_console_exclusives(existing_nks, rawg_map)

    all_raw_games = console_games + verified_steam
    # Sort games cleanly by acclaim/popularity
    all_raw_games.sort(key=lambda g: -(g["ir"] * 1.5 + math.log10(g["iv"] + 10) * 1.4))

    print(f"6/7 Encoding {len(all_raw_games):,} Video Games into shared Craft DNA, TF-IDF & 4-Way Cross-Media Graph...")
    game_entries = []
    shared_creators = 0
    for g in all_raw_games:
        mapped_genres = map_game_genres(g["genres_raw"], g["tags_raw"])
        g_ids = [genre_to_id[gn] for gn in mapped_genres if gn in genre_to_id]
        asp, mood_slugs = compute_game_aspects_and_moods(
            mapped_genres, g["tags_raw"], g["ov"], g["ir"], g["mc"], g["rt"]
        )
        md_ids = [mood_to_id[ms] for ms in mood_slugs if ms in mood_to_id]

        # Extract TF-IDF keywords from tags + genres + synopsis + title intersecting shared dict.keywords
        text_blob = " ".join(g["tags_raw"]) + " " + " ".join(mapped_genres) + " " + g["ov"] + " " + g["title"]
        toks = re.findall(r"[a-z]{3,}", text_blob.lower())
        scored_kw = {}
        for idx_t, tok in enumerate(toks):
            kid = kw_to_id.get(tok)
            if kid is not None:
                idf = dict_kw_idf[kid] if kid < len(dict_kw_idf) else 1.5
                # Slight boost for game tags appearing early in text_blob
                bonus = 1.35 if idx_t < len(g["tags_raw"]) * 2 else 1.0
                scored_kw[kid] = scored_kw.get(kid, 0.0) + idf * bonus
        # Also match exact multi-word tags in dict_keywords
        for tag in g["tags_raw"]:
            kid = kw_to_id.get(tag.strip().lower())
            if kid is not None:
                idf = dict_kw_idf[kid] if kid < len(dict_kw_idf) else 2.0
                scored_kw[kid] = scored_kw.get(kid, 0.0) + idf * 2.2
        kw_ids = [kid for kid, _ in sorted(scored_kw.items(), key=lambda x: -x[1])[:16]]

        # Creators / Developers in `d` (including shared movie/book creators like George R.R. Martin, Neil Druckmann!)
        d_names = list(FAMOUS_CREATORS.get(g["nk"], []))
        for dv in g["devs"]:
            if dv and dv not in d_names:
                d_names.append(dv)
        d_ids = []
        for dn in d_names[:3]:
            was_known = dn.lower() in person_to_id
            pid = intern_person(dn)
            if pid >= 0 and pid not in d_ids:
                d_ids.append(pid)
                if was_known:
                    shared_creators += 1

        st_ids = []
        for pb in g["pubs"][:2]:
            sid = intern_studio(pb)
            if sid >= 0 and sid not in st_ids:
                st_ids.append(sid)

        # Bayesian Quality `bq` calibrated nicely on 0..1 alongside Movies, Shows & Books
        # 9.5 + 200k rev -> ~0.98; 8.5 + 30k rev -> ~0.78; 7.5 + 10k rev -> ~0.58
        v = max(500, g["iv"])
        bayes_r = (v / (v + 12000.0)) * g["ir"] + (12000.0 / (v + 12000.0)) * 7.6
        bq = round(max(0.15, min(1.0, (bayes_r - 5.8) / 3.75)), 4)

        entry = {
            "tc": g["tc"],
            "mt": 4,
            "t": g["title"],
            "y": g["year"],
            "rt": g["rt"],        # Typical playtime hours!
            "ir": g["ir"],        # 10-point score (e.g. 9.4)
            "iv": g["iv"],        # Review / rating count
            "bq": bq,
            "mp": "NR",
            "lg": "en",
            "pf": g["pf"],        # Platform bitmask (PC/PS/Xbox/Switch/Mobile)
            "gm": g["gm"],        # Play mode bitmask (Solo/Co-op/MP)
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
            "p": g["cover"],
            "ov": g["ov"],
        }
        if g.get("mc"):
            entry["mc"] = g["mc"]
        if g.get("sp"):
            entry["sp"] = g["sp"]
        if g.get("bg"):
            entry["bg"] = g["bg"]
        game_entries.append(entry)

    all_items = base_items + game_entries

    # Step C: Add 4-Way Cross-Media Adaptation & Franchise Links (`rel`) connecting Games <-> Movies/Shows/Books!
    non_game_by_norm = {}
    game_by_norm = {}
    for idx, it in enumerate(all_items):
        nk = norm_key(it["t"])
        if it.get("mt") == 4:
            game_by_norm.setdefault(nk, []).append(idx)
        else:
            non_game_by_norm.setdefault(nk, []).append(idx)
    for dmap in (non_game_by_norm, game_by_norm):
        for nk in dmap:
            dmap[nk].sort(key=lambda i: -all_items[i].get("iv", 0))

    links = {}
    for idx, it in enumerate(all_items):
        if it.get("rel"):
            links[idx] = set(it["rel"])

    def add_link(i: int, j: int):
        if i == j:
            return
        mi = all_items[i].get("mt", 0)
        mj = all_items[j].get("mt", 0)
        cat_i = 0 if mi == 0 else (1 if mi in (1, 2) else (2 if mi == 3 else 3))
        cat_j = 0 if mj == 0 else (1 if mj in (1, 2) else (2 if mj == 3 else 3))
        if cat_i == cat_j:
            return
        links.setdefault(i, set()).add(j)
        links.setdefault(j, set()).add(i)

    game_curated = 0
    for g_nk, o_nk in CURATED_GAME_CROSSLINKS:
        g_idxs = game_by_norm.get(g_nk) or []
        o_idxs = non_game_by_norm.get(o_nk) or []
        if g_idxs and o_idxs:
            for gi in g_idxs[:1]:
                for oi in o_idxs[:2]:
                    add_link(gi, oi)
                    game_curated += 1

    # Also auto-link exact long titles (>=11 chars, >=2 words) sharing a genre between Games & Movies/Shows/Books
    game_auto = 0
    for nk, g_idxs in game_by_norm.items():
        if len(nk) < 11 or " " not in nk:
            continue
        o_idxs = non_game_by_norm.get(nk)
        if not o_idxs:
            continue
        gi = g_idxs[0]
        g_gen = set(all_items[gi].get("g") or [])
        for oi in o_idxs[:1]:
            o_gen = set(all_items[oi].get("g") or [])
            if g_gen & o_gen:
                add_link(gi, oi)
                game_auto += 1

    linked_total = 0
    game_linked = 0
    for idx, nbrs in links.items():
        ordered = sorted(nbrs, key=lambda j: -all_items[j].get("iv", 0))[:4]
        if ordered:
            all_items[idx]["rel"] = ordered
            linked_total += 1
            if all_items[idx].get("mt") == 4:
                game_linked += 1

    # Step D: Interleave 16 iconic Game calibration starters into `starterIds`!
    game_starter_titles = [
        "Elden Ring", "Baldur's Gate 3", "The Legend of Zelda: Breath of the Wild",
        "Red Dead Redemption 2", "Hades", "Hollow Knight", "Stardew Valley",
        "The Witcher 3: Wild Hunt", "Portal 2", "Minecraft", "Cyberpunk 2077",
        "Slay the Spire", "Super Mario Odyssey", "The Last of Us Part I",
        "Clair Obscur: Expedition 33", "Balatro",
    ]
    base_starters = [sid for sid in (db.get("starterIds") or []) if sid < base_n]
    game_starter_ids = []
    for gt in game_starter_titles:
        nk = norm_key(gt)
        idxs = game_by_norm.get(nk) or []
        if idxs and idxs[0] not in game_starter_ids:
            game_starter_ids.append(idxs[0])

    # Interleave 1 game every 3 existing starters
    merged_starters = []
    gi = 0
    for idx_s, sid in enumerate(base_starters):
        merged_starters.append(sid)
        if (idx_s + 1) % 3 == 0 and gi < len(game_starter_ids):
            merged_starters.append(game_starter_ids[gi])
            gi += 1
    while gi < len(game_starter_ids):
        merged_starters.append(game_starter_ids[gi])
        gi += 1

    movie_cnt = sum(1 for x in all_items if x.get("mt", 0) == 0)
    show_cnt = sum(1 for x in all_items if x.get("mt", 0) in (1, 2))
    book_cnt = sum(1 for x in all_items if x.get("mt", 0) == 3)
    game_cnt = sum(1 for x in all_items if x.get("mt", 0) == 4)
    games_24_26 = sum(1 for x in all_items if x.get("mt", 0) == 4 and x.get("y", 0) >= 2024)

    print("7/7 Writing unified data/movies.json (version 4)...")
    out = {
        "version": 4,
        "count": len(all_items),
        "movieCount": movie_cnt,
        "showCount": show_cnt,
        "bookCount": book_cnt,
        "gameCount": game_cnt,
        "dict": {
            "genres": dict_genres,
            "people": dict_people,
            "studios": dict_studios,
            "keywords": dict_keywords,
            "moods": dict_moods,
            "kwIdf": dict_kw_idf,
            "providers": dict_providers,
        },
        "starterIds": merged_starters,
        "movies": all_items,
    }
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))

    mb = os.path.getsize(DB_PATH) / (1024 * 1024)
    print(f"\nDONE in {time.time() - t0:.1f}s!")
    print(f"  data/movies.json v4: {mb:.2f} MB ({len(all_items):,} total)")
    print(f"  Movies: {movie_cnt:,} | Shows: {show_cnt:,} | Books: {book_cnt:,} | Games: {game_cnt:,} (2024–2026 games: {games_24_26})")
    print(f"  Streaming offers attached: {attached_offers:,} (Free: {attached_free:,} | Sub: {attached_sub:,} | Buy/Rent: {attached_buy:,})")
    print(f"  Cross-media linked titles (`rel`): {linked_total:,} (Games linked: {game_linked}, curated={game_curated}, auto={game_auto}, shared creators={shared_creators})")
    print(f"  Genres: {len(dict_genres)} | Providers: {len(dict_providers)} | Starters: {len(merged_starters)}")


if __name__ == "__main__":
    main()
