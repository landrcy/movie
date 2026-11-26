#!/usr/bin/env python3
"""
Fast batch Wikipedia MediaWiki API enricher for recent movies & TV shows
in data/movies.json that currently have generic fallback overviews.
Uses MediaWiki action=query&prop=extracts in batches of 20 titles (zero 429s)
and validates each extract matches the film/series and release year, then
recomputes TF-IDF keywords, Craft DNA, and moods for updated items.
"""
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "data", "movies.json")
UA = "LandrcyMovieArchive/2.0 (https://landrcy.github.io/movie)"


def clean_sentence_trim(text, limit=360):
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    last_dot = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if last_dot >= 130:
        return cut[: last_dot + 1].strip()
    if cut.endswith((".", "!", "?")):
        return cut
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > 80 else cut).rstrip(",;:-–— ") + "…"


def fetch_batch(titles):
    if not titles:
        return {}
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "prop": "extracts",
        "exintro": 1,
        "explaintext": 1,
        "exchars": 460,
        "exlimit": 20,
        "redirects": 1,
        "titles": "|".join(titles),
    })
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception:
        return {}

    q = data.get("query", {})
    norm_map = {n["from"]: n["to"] for n in q.get("normalized", [])}
    redir_map = {r["from"]: r["to"] for r in q.get("redirects", [])}

    by_title = {}
    for pid, page in q.get("pages", {}).items():
        if int(pid) < 0:
            continue
        ext = (page.get("extract") or "").strip()
        if len(ext) > 40:
            by_title[page.get("title", "")] = ext

    out = {}
    for orig in titles:
        cur = norm_map.get(orig, orig)
        cur = redir_map.get(cur, cur)
        if cur in by_title:
            out[orig] = by_title[cur]
    return out


def extract_matches(ext, year, is_tv):
    low = ext.lower()
    if "may refer to:" in low or "disambiguation" in low:
        return False
    if is_tv:
        has_kind = any(k in low for k in (
            "television", "tv series", "miniseries", "mini-series",
            "anime", "sitcom", "drama series", "comedy series",
            "animated series", "web series", "streaming series",
            "docuseries", "soap opera", "reality", "broadcast",
            "created by", "aired", "premiered", "seasons", "episodes"
        ))
    else:
        has_kind = any(k in low for k in (
            "film", "movie", "directed by", "screenplay", "documentary",
            "thriller", "comedy", "drama", "horror", "action", "animation",
            "animated", "biographical", "superhero", "sci-fi", "science fiction"
        ))
    if not has_kind:
        return False
    if year:
        ys = {str(year), str(year - 1), str(year + 1)}
        if not any(y in ext for y in ys):
            # Allow if it still clearly says "is a ... film/series" without a conflicting distant decade
            m_yr = re.search(r"\b(19\d\d|20\d\d)\b", ext[:180])
            if m_yr and abs(int(m_yr.group(1)) - year) > 2:
                return False
    return True


def build_candidates(title, year, is_tv):
    cands = []
    variants = [title]
    if " - " in title:
        variants.append(title.replace(" - ", " – "))
        variants.append(title.replace(" - ", ": "))
    if ": " in title:
        variants.append(title.replace(": ", " "))
        prefix = title.split(": ", 1)[0].strip()
        if len(prefix) >= 2 and prefix.lower() not in ("the", "a", "an"):
            variants.append(prefix)

    seen = set()
    def add(s):
        if s and s not in seen:
            seen.add(s)
            cands.append(s)

    if is_tv:
        for v in variants[:2]:
            add(f"{v} ({year} TV series)")
            add(f"{v} (TV series)")
            add(f"{v} (miniseries)")
            add(v)
    else:
        for v in variants[:3]:
            add(f"{v} ({year} film)")
            add(f"{v} (film)")
            add(v)
    return cands


def main():
    t0 = time.time()
    d = json.load(open(DB_PATH))
    ms = d["movies"]
    targets = []
    for idx, m in enumerate(ms):
        ov = m.get("ov") or ""
        is_tv = bool(m.get("tv"))
        if ov.startswith(("A 202", "A 201", "A 200", "A 19")) and ("film directed by" in ov or "series" in ov or "miniseries" in ov or "show" in ov):
            targets.append(idx)

    print(f"Found {len(targets)} titles with generic fallback overviews. Enriching in batches...")

    # Multi-pass by candidate priority so we only hit Wikipedia once for already-matched items
    remaining = list(targets)
    matched = {}

    for pass_idx in range(6):
        if not remaining:
            break
        batch_reqs = []  # (idx, cand_title)
        for idx in remaining:
            m = ms[idx]
            cands = build_candidates(m["t"], m["y"], bool(m.get("tv")))
            if pass_idx < len(cands):
                batch_reqs.append((idx, cands[pass_idx]))

        if not batch_reqs:
            break

        next_remaining = set(remaining)
        for i in range(0, len(batch_reqs), 20):
            chunk = batch_reqs[i : i + 20]
            titles = [c for _, c in chunk]
            res = fetch_batch(titles)
            for idx, cand in chunk:
                ext = res.get(cand)
                if not ext:
                    continue
                m = ms[idx]
                if extract_matches(ext, m["y"], bool(m.get("tv"))):
                    matched[idx] = clean_sentence_trim(ext, 360)
                    next_remaining.discard(idx)
            time.sleep(0.05)

        remaining = [idx for idx in remaining if idx in next_remaining]
        print(f"  Pass {pass_idx + 1}: matched total {len(matched)}/{len(targets)} ({len(remaining)} left)")

    # Apply matched overviews AND enrich keywords + Craft DNA using the new real plot text
    kw_list = d["dict"]["keywords"]
    kw_to_id = {k: i for i, k in enumerate(kw_list)}
    kw_idf = d["dict"]["kwIdf"]

    # Import aspect/mood helpers directly from build_movies_db
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_movies_db as bdb

    genres_list = d["dict"]["genres"]
    moods_list = d["dict"]["moods"]
    mood_to_id = {m: i for i, m in enumerate(moods_list)}
    people_list = d["dict"]["people"]
    studios_list = d["dict"]["studios"]

    # Build director acclaim averages from existing catalog
    dir_scores = {}
    for m in ms:
        for pid in m.get("d") or []:
            nm = people_list[pid]
            dir_scores.setdefault(nm, []).append(m.get("ir") or 7.0)
    dir_acclaim = {nm: sum(v) / len(v) for nm, v in dir_scores.items()}

    for idx, new_ov in matched.items():
        m = ms[idx]
        m["ov"] = new_ov
        # Add any matching TF-IDF dictionary terms found in the newly fetched Wikipedia summary
        toks = re.findall(r"[a-z]{3,}", new_ov.lower())
        existing_kw = list(m.get("kw") or [])
        existing_set = set(existing_kw)
        new_terms = []
        for tok in toks:
            kid = kw_to_id.get(tok)
            if kid is not None and kid not in existing_set:
                existing_set.add(kid)
                new_terms.append((kw_idf[kid], kid))
        new_terms.sort(reverse=True)
        for _, kid in new_terms:
            if len(existing_kw) >= 16:
                break
            existing_kw.append(kid)
        m["kw"] = existing_kw

        # Recompute Craft DNA & moods with rich overview text!
        gnames = [genres_list[g] for g in m.get("g") or []]
        dnames = [people_list[p] for p in m.get("d") or []]
        stnames = [studios_list[s] for s in m.get("st") or []]
        fake_rec = {
            "genres": gnames,
            "keywords": [kw_list[k] for k in existing_kw],
            "overview": new_ov,
            "tagline": m.get("tl") or "",
            "directors": dnames,
            "composers": [people_list[p] for p in m.get("cp") or []],
            "dops": [people_list[p] for p in m.get("dp") or []],
            "studios": stnames,
            "ir": m.get("ir") or 7.0,
            "mc": m.get("mc") or 0,
            "runtime": m.get("rt") or 100,
            "mpaa": m.get("mp") or "NR",
            "lang": m.get("lg") or "en",
            "tv": m.get("tv") or 0,
            "seasons": m.get("sn") or 0,
        }
        asp, mds = bdb.compute_aspects_and_moods(fake_rec, dir_acclaim)
        m["asp"] = asp
        m["md"] = [mood_to_id[md] for md in mds if md in mood_to_id]

    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))

    mb = os.path.getsize(DB_PATH) / (1024 * 1024)
    print(f"DONE in {time.time() - t0:.1f}s! Upgraded {len(matched)}/{len(targets)} overviews -> data/movies.json ({mb:.2f} MB)")


if __name__ == "__main__":
    main()
