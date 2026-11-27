#!/usr/bin/env python3
"""
Fetches real-time US streaming availability (Free, Subscription, Rent/Buy + lowest price + JustWatch path)
from JustWatch GraphQL API for all Movies and TV Shows in data/movies.json.
Caches normalized per-IMDb-ID records to /tmp/movie_raw/justwatch_us_offers.json.
"""
import base64
import concurrent.futures
import json
import os
import re
import time
import urllib.error
import urllib.request

MOVIES_JSON = "/home/antigravity/landrcy/movie/data/movies.json"
OUT_CACHE = "/tmp/movie_raw/justwatch_us_offers.json"
JW_URL = "https://apis.justwatch.com/graphql"

# Priority order for canonical services (earlier = shown first!)
FREE_PRIORITY = [
    "Tubi", "Pluto TV", "Plex", "Roku Channel", "YouTube Free",
    "Kanopy", "Hoopla", "Fandango Free", "Prime Video", "Peacock",
    "Crunchyroll", "PBS", "The CW", "Xumo"
]

SUB_PRIORITY = [
    "Netflix", "Max", "Prime Video", "Disney+", "Hulu", "Apple TV+",
    "Paramount+", "Peacock", "Crunchyroll", "Criterion", "MUBI",
    "Shudder", "AMC+", "MGM+", "Starz", "BritBox", "Acorn TV",
    "PBS", "HIDIVE", "Kanopy", "Hoopla", "fuboTV", "Sling TV", "Philo"
]

BUY_PRIORITY = [
    "Prime Video", "Apple TV", "Fandango", "YouTube / Google Play",
    "Plex", "Microsoft"
]

# Physical media or junk non-streaming stores to ignore
IGNORE_STORES = {
    "amazon dvd / blu-ray", "barnes & noble", "target", "walmart",
    "best buy", "amc theatres", "regal cinemas", "cinemark", "atom tickets",
    "fandango", "harkins theatres", "marcus theatres", "b&b theatres",
    "cinepolis cinemas", "alamo drafthouse", "showcase cinemas", "plex live tv"
}


def canon_provider(clear_name: str, mon_type: str):
    """Map raw JustWatch clearName + monetizationType -> (tier, canonical_name) or None."""
    if not clear_name:
        return None
    low = clear_name.strip().lower()
    if low in IGNORE_STORES:
        return None
    if mon_type in ("CINEMA", "FAST"):
        return None

    # Physical / theater safety check
    if "dvd" in low or "blu-ray" in low or "theatres" in low or "cinemas" in low:
        return None

    if mon_type in ("RENT", "BUY"):
        if "amazon video" in low or "amazon prime" in low:
            return ("buy", "Prime Video")
        if "apple tv" in low or "itunes" in low:
            return ("buy", "Apple TV")
        if "fandango at home" in low or "vudu" in low:
            return ("buy", "Fandango")
        if "google play" in low or "youtube" in low:
            return ("buy", "YouTube / Google Play")
        if "plex" in low:
            return ("buy", "Plex")
        if "microsoft" in low:
            return ("buy", "Microsoft")
        return None

    # FREE or ADS
    if mon_type in ("FREE", "ADS"):
        if "tubi" in low:
            return ("free", "Tubi")
        if "pluto" in low:
            return ("free", "Pluto TV")
        if "plex" in low:
            return ("free", "Plex")
        if "roku" in low:
            return ("free", "Roku Channel")
        if "youtube" in low:
            return ("free", "YouTube Free")
        if "kanopy" in low:
            return ("free", "Kanopy")
        if "hoopla" in low:
            return ("free", "Hoopla")
        if "fandango" in low or "vudu" in low:
            return ("free", "Fandango Free")
        if "freevee" in low or "amazon prime" in low:
            return ("free", "Prime Video")
        if "peacock" in low:
            return ("free", "Peacock")
        if "crunchyroll" in low:
            return ("free", "Crunchyroll")
        if "pbs" in low:
            return ("free", "PBS")
        if "the cw" in low or low == "cw":
            return ("free", "The CW")
        if "xumo" in low:
            return ("free", "Xumo")
        return None

    # FLATRATE (Subscription)
    if mon_type == "FLATRATE":
        if "netflix" in low:
            return ("sub", "Netflix")
        if "hbo max" in low or low == "max" or low.startswith("max "):
            return ("sub", "Max")
        if "amazon prime" in low:
            return ("sub", "Prime Video")
        if "disney" in low and "now" not in low:
            return ("sub", "Disney+")
        if "hulu" in low:
            return ("sub", "Hulu")
        if "apple tv" in low and "channel" not in low and "store" not in low:
            return ("sub", "Apple TV+")
        if "paramount" in low:
            return ("sub", "Paramount+")
        if "peacock" in low:
            return ("sub", "Peacock")
        if "crunchyroll" in low:
            return ("sub", "Crunchyroll")
        if "criterion" in low:
            return ("sub", "Criterion")
        if "mubi" in low:
            return ("sub", "MUBI")
        if "shudder" in low:
            return ("sub", "Shudder")
        if "amc+" in low or "amc plus" in low or low == "amc":
            return ("sub", "AMC+")
        if "mgm" in low or "epix" in low:
            return ("sub", "MGM+")
        if "starz" in low:
            return ("sub", "Starz")
        if "britbox" in low:
            return ("sub", "BritBox")
        if "acorn" in low:
            return ("sub", "Acorn TV")
        if "pbs" in low:
            return ("sub", "PBS")
        if "hidive" in low:
            return ("sub", "HIDIVE")
        if "kanopy" in low:
            return ("sub", "Kanopy")
        if "hoopla" in low:
            return ("sub", "Hoopla")
        if "fubo" in low:
            return ("sub", "fuboTV")
        if "sling" in low:
            return ("sub", "Sling TV")
        if "philo" in low:
            return ("sub", "Philo")
        return None

    return None


def parse_price(price_str):
    if not price_str:
        return None
    m = re.search(r"(\d+(?:\.\d{1,2})?)", str(price_str))
    if not m:
        return None
    val = float(m.group(1))
    if val <= 0 or val > 99:
        return None
    return val


def normalize_node_offers(node):
    offers = node.get("offers") or []
    free_set = set()
    sub_set = set()
    buy_set = set()
    min_rent = None
    min_buy = None

    for o in offers:
        mt = o.get("monetizationType") or ""
        pkg = o.get("package") or {}
        cname = pkg.get("clearName") or ""
        mapped = canon_provider(cname, mt)
        if not mapped:
            continue
        tier, prov = mapped
        if tier == "free":
            free_set.add(prov)
        elif tier == "sub":
            sub_set.add(prov)
        elif tier == "buy":
            buy_set.add(prov)
            p = parse_price(o.get("retailPrice"))
            if p is not None:
                if mt == "RENT":
                    if min_rent is None or p < min_rent:
                        min_rent = p
                else:
                    if min_buy is None or p < min_buy:
                        min_buy = p

    # If a service is already FREE (like Kanopy/Hoopla/Prime Freevee/Peacock Free), don't duplicate in sub unless distinct
    # Keep Prime Video in sub if it's FLATRATE (most people check Prime sub!), remove from free if also in sub
    for p in ("Kanopy", "Hoopla"):
        if p in free_set and p in sub_set:
            sub_set.discard(p)

    # Drop live-TV cable bundles (fuboTV, Sling TV, Philo) if ANY mainstream SVOD or Free option exists
    live_tv = {"fuboTV", "Sling TV", "Philo"}
    mainstream_sub = sub_set - live_tv
    if mainstream_sub or free_set:
        sub_set = mainstream_sub

    def order_list(s, prio):
        rank = {name: idx for idx, name in enumerate(prio)}
        return sorted(s, key=lambda x: (rank.get(x, 999), x))

    free_list = order_list(free_set, FREE_PRIORITY)
    sub_list = order_list(sub_set, SUB_PRIORITY)
    buy_list = order_list(buy_set, BUY_PRIORITY)

    best_price = min_rent if min_rent is not None else min_buy
    price_str = f"${best_price:.2f}" if best_price is not None else ""
    full_path = ((node.get("content") or {}).get("fullPath")) or ""

    return {
        "f": free_list[:5],
        "s": sub_list[:6],
        "b": buy_list[:4],
        "p": price_str,
        "jw": full_path,
    }


def jw_request(query, variables=None, retries=3):
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    for attempt in range(retries):
        req = urllib.request.Request(
            JW_URL,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(1.0 * (attempt + 1))
                continue
            return None
        except Exception:
            time.sleep(0.8 * (attempt + 1))
    return None


BULK_QUERY = """query GetPopular($c: Country!, $l: Language!, $first: Int!, $after: String, $f: TitleFilter) {
  popularTitles(country: $c, first: $first, after: $after, filter: $f) {
    pageInfo { endCursor hasNextPage }
    edges {
      node {
        objectType
        content(country: $c, language: $l) {
          title
          originalReleaseYear
          fullPath
          externalIds { imdbId }
        }
        offers(country: $c, platform: WEB) {
          monetizationType
          retailPrice(language: $l)
          package { clearName }
        }
      }
    }
  }
}"""


def sweep_slice(obj_type, y_min, y_max, max_pages, wanted_imdb):
    found = {}
    after = None
    for page in range(max_pages):
        vars_obj = {
            "c": "US",
            "l": "en",
            "first": 100,
            "after": after,
            "f": {
                "objectTypes": [obj_type],
                "releaseYear": {"min": y_min, "max": y_max},
            },
        }
        data = jw_request(BULK_QUERY, vars_obj)
        if not data or "data" not in data or not data["data"].get("popularTitles"):
            break
        pt = data["data"]["popularTitles"]
        edges = pt.get("edges") or []
        if not edges:
            break
        for edge in edges:
            node = edge.get("node") or {}
            content = node.get("content") or {}
            imdb_id = (content.get("externalIds") or {}).get("imdbId") or ""
            if imdb_id and imdb_id in wanted_imdb and imdb_id not in found:
                rec = normalize_node_offers(node)
                if rec["f"] or rec["s"] or rec["b"] or rec["jw"]:
                    found[imdb_id] = rec
        pi = pt.get("pageInfo") or {}
        if not pi.get("hasNextPage") or not pi.get("endCursor"):
            break
        after = pi["endCursor"]
    return found


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower())


def escape_gql(s):
    return (s or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def fetch_alias_batch(items):
    """Query up to 12 titles in one GraphQL HTTP request using field aliases."""
    parts = ["query {"]
    for idx, it in enumerate(items):
        q = escape_gql(it["t"])
        otype = "SHOW" if it["is_tv"] else "MOVIE"
        y = it["y"] or 2000
        y_lo = max(1900, y - 2)
        y_hi = min(2027, y + 2)
        parts.append(
            f'  q{idx}: popularTitles(country: "US", first: 4, filter: {{searchQuery: "{q}", objectTypes: [{otype}], releaseYear: {{min: {y_lo}, max: {y_hi}}}}}) {{'
            f' edges {{ node {{ content(country: "US", language: "en") {{ title originalReleaseYear fullPath externalIds {{ imdbId }} }}'
            f' offers(country: "US", platform: WEB) {{ monetizationType retailPrice(language: "en") package {{ clearName }} }} }} }} }}'
        )
    parts.append("}")
    res = jw_request("\n".join(parts))
    found = {}
    if not res or "data" not in res or not res["data"]:
        return found
    for idx, it in enumerate(items):
        block = res["data"].get(f"q{idx}")
        if not block:
            continue
        edges = block.get("edges") or []
        best_node = None
        target_tc = it["tc"]
        target_nt = norm_title(it["t"])
        target_y = it["y"] or 0
        for edge in edges:
            node = edge.get("node") or {}
            c = node.get("content") or {}
            eid = (c.get("externalIds") or {}).get("imdbId") or ""
            if eid == target_tc:
                best_node = node
                break
        if best_node is None:
            for edge in edges:
                node = edge.get("node") or {}
                c = node.get("content") or {}
                nt = norm_title(c.get("title") or "")
                ry = c.get("originalReleaseYear") or 0
                if nt == target_nt and (not target_y or not ry or abs(ry - target_y) <= 1):
                    best_node = node
                    break
        if best_node is not None:
            rec = normalize_node_offers(best_node)
            if rec["f"] or rec["s"] or rec["b"] or rec["jw"]:
                found[target_tc] = rec
    return found


def main():
    t0 = time.time()
    with open(MOVIES_JSON, "r", encoding="utf-8") as f:
        db = json.load(f)

    # Load existing cache if present so reruns are incremental
    offers_map = {}
    if os.path.exists(OUT_CACHE):
        try:
            with open(OUT_CACHE, "r", encoding="utf-8") as f:
                offers_map = json.load(f)
        except Exception:
            offers_map = {}

    screen_items = []
    wanted_imdb = set()
    for m in db["movies"]:
        mt = m.get("mt", 0)
        if mt in (0, 1, 2) and m.get("tc", "").startswith("tt"):
            wanted_imdb.add(m["tc"])
            screen_items.append({
                "tc": m["tc"],
                "t": m["t"],
                "y": m.get("y") or 0,
                "iv": m.get("iv") or 0,
                "is_tv": mt in (1, 2),
            })

    print(f"Total Movies & Shows to map: {len(screen_items)} (cached: {len(offers_map)})")

    # Phase 1: Parallel year-sliced bulk sweeps
    slices = [
        # Movies (20 slices -> covers ~28k popular US films across all eras!)
        ("MOVIE", 2026, 2026, 10),
        ("MOVIE", 2025, 2025, 14),
        ("MOVIE", 2024, 2024, 15),
        ("MOVIE", 2023, 2023, 15),
        ("MOVIE", 2022, 2022, 15),
        ("MOVIE", 2021, 2021, 14),
        ("MOVIE", 2020, 2020, 14),
        ("MOVIE", 2018, 2019, 16),
        ("MOVIE", 2016, 2017, 16),
        ("MOVIE", 2014, 2015, 16),
        ("MOVIE", 2011, 2013, 16),
        ("MOVIE", 2008, 2010, 16),
        ("MOVIE", 2005, 2007, 15),
        ("MOVIE", 2000, 2004, 16),
        ("MOVIE", 1995, 1999, 15),
        ("MOVIE", 1990, 1994, 14),
        ("MOVIE", 1980, 1989, 15),
        ("MOVIE", 1970, 1979, 12),
        ("MOVIE", 1920, 1969, 14),
        # TV Shows (12 slices)
        ("SHOW", 2025, 2026, 10),
        ("SHOW", 2024, 2024, 10),
        ("SHOW", 2022, 2023, 12),
        ("SHOW", 2020, 2021, 12),
        ("SHOW", 2018, 2019, 10),
        ("SHOW", 2015, 2017, 12),
        ("SHOW", 2010, 2014, 12),
        ("SHOW", 2000, 2009, 10),
        ("SHOW", 1950, 1999, 8),
    ]

    if len(offers_map) < 7000:
        print(f"Phase 1: Sweeping {len(slices)} JustWatch US year-slices...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            futs = [ex.submit(sweep_slice, ot, y0, y1, mp, wanted_imdb) for (ot, y0, y1, mp) in slices]
            done = 0
            for fut in concurrent.futures.as_completed(futs):
                done += 1
                res = fut.result()
                offers_map.update(res)
                if done % 6 == 0 or done == len(slices):
                    print(f"  Phase 1 progress: {done}/{len(slices)} slices -> {len(offers_map)} matched ({time.time()-t0:.1f}s)")

        with open(OUT_CACHE, "w", encoding="utf-8") as f:
            json.dump(offers_map, f)

    # Phase 2: Targeted GraphQL alias fill for ALL remaining unmatched movies & shows
    missing = [it for it in screen_items if it["tc"] not in offers_map]
    missing.sort(key=lambda x: x["iv"], reverse=True)
    print(f"Phase 2: Targeted alias fill for {len(missing)} remaining titles...")

    batches = [missing[i:i + 12] for i in range(0, len(missing), 12)]
    done_b = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(fetch_alias_batch, b) for b in batches]
        for fut in concurrent.futures.as_completed(futs):
            done_b += 1
            res = fut.result()
            offers_map.update(res)
            if done_b % 30 == 0 or done_b == len(batches):
                print(f"  Phase 2 progress: {done_b}/{len(batches)} batches -> {len(offers_map)}/{len(screen_items)} matched ({time.time()-t0:.1f}s)")

    with open(OUT_CACHE, "w", encoding="utf-8") as f:
        json.dump(offers_map, f)

    # Summary stats
    has_free = sum(1 for v in offers_map.values() if v.get("f"))
    has_sub = sum(1 for v in offers_map.values() if v.get("s"))
    has_buy = sum(1 for v in offers_map.values() if v.get("b"))
    has_any = sum(1 for v in offers_map.values() if v.get("f") or v.get("s") or v.get("b"))
    print(f"\nDONE in {time.time()-t0:.1f}s!")
    print(f"  Matched in JustWatch: {len(offers_map)}/{len(screen_items)} ({len(offers_map)*100/len(screen_items):.1f}%)")
    print(f"  With active offers:   {has_any} | Free: {has_free} | Subscription: {has_sub} | Rent/Buy: {has_buy}")


if __name__ == "__main__":
    main()
