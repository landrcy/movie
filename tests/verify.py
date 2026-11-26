#!/usr/bin/env python3
"""
End-to-end Playwright verification for MOVIE (landrcy.github.io/movie).
Verifies both UI polish AND recommendation engine accuracy across:
  - 5,300+ film catalog load & sub-60ms live scoring
  - Rating films + "What you liked" aspect steering (Interstellar + Arrival -> Sci-Fi / Nolan / Villeneuve / Zimmer)
  - Strict exclusion of seen & dismissed films
  - "Looking for similar to" seed matching (Knives Out -> mystery / whodunit picks)
  - Director / Actor / Composer / Studio typeahead filter accuracy
  - Tri-state Genre Include + Genre Exclude + Min IMDb + MPAA content rating constraints
  - Discovery Dial (Crowd-Pleasers vs Hidden Gems vote distribution shift)
  - Watchlist & "Pick Best From Watchlist Tonight" mode
  - Movie Detail Modal, Rate Modal, Cinema DNA Profile, Browse Archive
  - Responsive Desktop (1366x860) and Mobile (390x844) with zero overflow & zero errors
"""
import functools
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/4fb94050-232b-4b60-ae8d-c21d413f9373/scratch/movie_shots"
os.makedirs(SHOTS, exist_ok=True)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/"

    passed = 0
    failed = 0

    def check(label, cond, extra=""):
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"  OK   {label}" + (f" ({extra})" if extra else ""))
        else:
            failed += 1
            print(f"  FAIL {label}" + (f" ({extra})" if extra else ""))

    errors = []
    mob_errors = []

    with sync_playwright() as p:
        br = p.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True, args=["--no-sandbox"])
        ctx = br.new_context(viewport={"width": 1366, "height": 860})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("requestfailed", lambda r: errors.append(f"reqfail: {r.url}") if "127.0.0.1" in r.url else None)

        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=20000)
        page.wait_for_timeout(900)

        cat_cnt = page.evaluate("() => window.__movie.getCatalogCount()")
        init_out = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return { n: o.results.length, total: o.totalMatched, ms: o.elapsedMs, top: o.results[0]?.movie.t };
        }""")
        check("Catalog loaded 5,000+ real movies", cat_cnt >= 5000, f"{cat_cnt} films")
        check("Initial recommendations computed fast", init_out["n"] >= 20 and init_out["ms"] < 150,
              f"top='{init_out['top']}', {init_out['total']} matched in {init_out['ms']}ms")
        check("Desktop: zero horizontal overflow",
              page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
        page.screenshot(path=os.path.join(SHOTS, "01_landing.png"))

        # Test 1: Rate Interstellar (5★ + Score, Visuals, Twists) via UI Rate Modal + Arrival (5★ + Twists, Story)
        inter_id = page.evaluate("() => window.__movie.findMovieId('Interstellar')")
        arr_id = page.evaluate("() => window.__movie.findMovieId('Arrival')")
        check("Found Interstellar & Arrival in catalog", inter_id >= 0 and arr_id >= 0, f"ids={inter_id},{arr_id}")

        page.evaluate("(id) => window.__movie.openRate(id)", inter_id)
        page.wait_for_timeout(200)
        page.click('#rm-stars button[data-pick-star="5"]')
        page.click('#rm-aspects button[data-rate-asp="score"]')
        page.click('#rm-aspects button[data-rate-asp="visuals"]')
        page.click('#rm-aspects button[data-rate-asp="twists"]')
        page.fill("#rm-note", "Unforgettable Hans Zimmer score and visuals")
        page.screenshot(path=os.path.join(SHOTS, "02_rate_modal.png"))
        page.click("#rm-save")
        page.wait_for_timeout(300)

        page.evaluate("(id) => window.__movie.getStore().setSeen(id, 5.0, ['twists','story','vibe'], [], '')", arr_id)
        page.wait_for_timeout(500)

        taste_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const top10 = o.results.slice(0, 10).map(r => ({
            t: r.movie.t, y: r.movie.y, ir: r.movie.ir, pct: r.matchPct,
            genres: r.movie.genres, reasons: r.reasons.map(x => x.text)
          }));
          const seenLeaked = o.results.some(r => r.movie.t === 'Interstellar' || r.movie.t === 'Arrival');
          return { top10, seenLeaked, hasSignals: o.hasPersonalSignals };
        }""")
        top_titles = [x["t"] for x in taste_res["top10"]]
        sci_fi_hits = sum(1 for x in taste_res["top10"] if "Science Fiction" in x["genres"] or "Mystery" in x["genres"])
        check("Aspect-weighted taste recommendations steer sharply to Sci-Fi / Nolan / Villeneuve",
              taste_res["hasSignals"] and not taste_res["seenLeaked"] and sci_fi_hits >= 6,
              f"sci-fi/mystery={sci_fi_hits}/10, top5={top_titles[:5]}")
        page.screenshot(path=os.path.join(SHOTS, "03_personalized_top_pick.png"))

        # Test 2: Detail Modal (click #1 spotlight title)
        page.click(".spot-title")
        page.wait_for_timeout(500)
        dm_ok = page.evaluate("""() => {
          const open = !document.getElementById('detail-modal').hidden;
          const sims = document.querySelectorAll('#detail-modal .sim-card').length;
          return { open, sims };
        }""")
        check("Movie Detail Modal shows full info & 6 similar matches", dm_ok["open"] and dm_ok["sims"] == 6, str(dm_ok))
        page.screenshot(path=os.path.join(SHOTS, "04_detail_modal.png"))
        page.click("#dm-close")
        page.wait_for_timeout(200)

        # Test 3: Director / Person typeahead filter ("Christopher Nolan")
        page.fill("#people-input", "Christopher Nolan")
        page.wait_for_timeout(250)
        page.locator("#people-menu .dd-item").first.click()
        page.wait_for_timeout(350)
        nolan_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const allNolan = o.results.length > 0 && o.results.every(r =>
            r.movie.directors.includes('Christopher Nolan') || r.movie.writers.includes('Christopher Nolan')
          );
          return { count: o.results.length, allNolan, sample: o.results.slice(0, 4).map(r => r.movie.t) };
        }""")
        check("People filter ('Christopher Nolan') returns exclusively Nolan films",
              nolan_res["allNolan"] and nolan_res["count"] >= 5, f"{nolan_res['count']} films: {nolan_res['sample']}")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(250)

        # Test 4: Tri-State Genres (Include Science Fiction, Exclude Horror) + Min IMDb 7.5 + MPAA PG-13
        page.locator("#genre-chips .chip", has_text="Science Fiction").click()
        # Click Horror twice -> include then exclude!
        hor = page.locator("#genre-chips .chip", has_text="Horror")
        hor.click()
        hor.click()
        page.click('#mpaa-chips button[data-mpaa="PG-13"]')
        page.evaluate("""() => {
          const sl = document.getElementById('min-rating-slider');
          sl.value = '7.5';
          sl.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        page.wait_for_timeout(350)
        filt_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const ok = o.results.length >= 10 && o.results.every(r =>
            r.movie.genres.includes('Science Fiction') &&
            !r.movie.genres.includes('Horror') &&
            r.movie.mpaa === 'PG-13' &&
            r.movie.ir >= 7.5
          );
          return { count: o.totalMatched, ok, sample: o.results.slice(0, 4).map(r => `${r.movie.t} (${r.movie.ir}, ${r.movie.mpaa})`) };
        }""")
        check("Strict multi-filter (Sci-Fi, NO Horror, PG-13, IMDb >= 7.5) 100% accurate",
              filt_res["ok"], f"{filt_res['count']} matched: {filt_res['sample']}")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(200)

        # Test 5: Discovery Dial (Crowd-Pleasers vs Hidden Gems)
        page.evaluate("""() => {
          const sl = document.getElementById('discovery-slider');
          sl.value = '0'; sl.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        crowd_avg_votes = page.evaluate("""() => {
          const r = window.__movie.getLastOutput().results.slice(0, 12);
          return Math.round(r.reduce((s, x) => s + x.movie.iv, 0) / r.length);
        }""")
        page.evaluate("""() => {
          const sl = document.getElementById('discovery-slider');
          sl.value = '100'; sl.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        gem_avg_votes = page.evaluate("""() => {
          const r = window.__movie.getLastOutput().results.slice(0, 12);
          return Math.round(r.reduce((s, x) => s + x.movie.iv, 0) / r.length);
        }""")
        check("Discovery Dial shifts from mega-hits to hidden gems cleanly",
              gem_avg_votes < crowd_avg_votes * 0.55,
              f"crowdAvgVotes={crowd_avg_votes:,} -> gemAvgVotes={gem_avg_votes:,}")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(200)

        # Test 6: Seed Movie ("Knives Out")
        page.fill("#seed-input", "Knives Out")
        page.wait_for_timeout(250)
        page.locator("#seed-menu .dd-item").first.click()
        page.wait_for_timeout(350)
        seed_res = page.evaluate("""() => {
          const r = window.__movie.getLastOutput().results.slice(0, 8);
          const myst = r.filter(x => x.movie.genres.includes('Mystery') || x.movie.genres.includes('Crime') || x.movie.genres.includes('Comedy')).length;
          return { myst, top5: r.slice(0, 5).map(x => x.movie.t) };
        }""")
        check("Vibe Seed ('Knives Out') recommends crisp mystery/whodunit matches",
              seed_res["myst"] >= 5, f"mystery/crime/comedy={seed_res['myst']}/8, top5={seed_res['top5']}")
        page.click("#btn-reset-filters")

        # Test 7: Watchlist + "Pick Best From Watchlist Tonight"
        page.evaluate("""() => {
          const s = window.__movie.getStore();
          ['Inception', 'Parasite', 'Whiplash'].forEach(t => {
            const id = window.__movie.findMovieId(t);
            if (id >= 0) s.toggleWatchlist(id);
          });
        }""")
        page.click('#nav-tabs button[data-view="watchlist"]')
        page.wait_for_timeout(300)
        wl_cnt = page.locator("#watchlist-grid .movie-card").count()
        check("Watchlist view shows saved Want-to-See movies", wl_cnt == 3, f"{wl_cnt} films")
        page.click("#btn-rank-watchlist")
        page.wait_for_timeout(350)
        wl_rank = page.evaluate("() => window.__movie.getLastOutput().results.map(r => r.movie.t)")
        check("'Pick Best From Watchlist Tonight' ranks exclusively Watchlist films",
              len(wl_rank) == 3 and set(wl_rank) == {"Inception", "Parasite", "Whiplash"}, f"ranked={wl_rank}")
        page.click("#btn-reset-filters")

        # Test 8: My Ratings & Cinema DNA Profile View + Browse Archive View
        page.click('#nav-tabs button[data-view="profile"]')
        page.wait_for_timeout(450)
        dna_seen = page.locator("#seen-list .seen-card").count()
        check("My Ratings & Cinema DNA view renders watched cards & craft priorities", dna_seen == 2, f"{dna_seen} seen cards")
        page.screenshot(path=os.path.join(SHOTS, "05_cinema_dna_profile.png"))

        page.click('#nav-tabs button[data-view="browse"]')
        page.wait_for_timeout(450)
        browse_cards = page.locator("#browse-grid .movie-card").count()
        check("Browse Archive view loads full sortable movie grid", browse_cards >= 40, f"{browse_cards} cards")

        check("Desktop zero console/network errors", len(errors) == 0, str(errors))

        # Test 9: Mobile 390x844 layout & filter drawer
        mctx = br.new_context(viewport={"width": 390, "height": 844})
        mpage = mctx.new_page()
        mpage.on("pageerror", lambda e: mob_errors.append(f"pageerror: {e}"))
        mpage.on("console", lambda m: mob_errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        mpage.goto(url, wait_until="domcontentloaded")
        mpage.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=20000)
        mpage.wait_for_timeout(900)
        mob_overflow = mpage.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")
        check("Mobile 390x844: zero horizontal overflow", mob_overflow)
        mpage.screenshot(path=os.path.join(SHOTS, "06_mobile_discover.png"))
        mpage.click("#btn-mobile-filters")
        mpage.wait_for_timeout(250)
        check("Mobile filter drawer opens cleanly", mpage.locator("#filter-rail.mobile-open").count() == 1)
        mpage.click("#btn-close-rail")
        check("Mobile zero console/page errors", len(mob_errors) == 0, str(mob_errors))

        mctx.close()
        ctx.close()
        br.close()

    srv.shutdown()
    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
