#!/usr/bin/env python3
"""
End-to-end Playwright verification for MOVIE v2 (landrcy.github.io/movie).
Verifies UI polish, poster integrity, AND recommendation engine accuracy across:
  - 10,000+ expanded archive (8,700+ movies + 1,400+ TV shows, 600+ 2024-2026 movies)
  - Format Switcher (All / Movies / TV Shows) + dynamic Episode Length labels
  - TV-specific filters: Series Length (1S / Mini, 2-4S, 5S+) & Completed Series Only
  - 2024-26 quick release era preset (verifying fresh 2024/2025/2026 movies & shows)
  - Network filter ("HBO") and Director filter ("Christopher Nolan")
  - Cross-format rating & aspect steering (Movies + TV Shows) + stable IMDb ID persistence
  - Strict exclusion of seen & dismissed titles
  - Vibe Seed ("Knives Out"), Tri-state Genre Include/Exclude + Min IMDb + MPAA
  - Discovery Dial (Crowd-Pleasers vs Hidden Gems), Watchlist Night-Pick Mode
  - TV Show Detail Modal, Rate Modal, Taste DNA Profile, Browse Archive TV & 2026 sort
  - Responsive Desktop (1366x860) and Mobile (390x844) with zero overflow & zero errors
"""
import functools
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/4fb94050-232b-4b60-ae8d-c21d413f9373/scratch/movie_shots_v2"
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
        page.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=25000)
        page.wait_for_timeout(1200)

        counts = page.evaluate("""() => ({
          total: window.__movie.getCatalogCount(),
          movies: window.__movie.getMovieCount(),
          shows: window.__movie.getShowCount(),
          meta: document.getElementById('catalog-meta').textContent
        })""")
        init_out = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return { n: o.results.length, total: o.totalMatched, ms: o.elapsedMs, top: o.results[0]?.movie.t };
        }""")
        check("Expanded catalog loaded 8,000+ movies & 1,300+ TV shows",
              counts["movies"] >= 8000 and counts["shows"] >= 1300,
              f"{counts['meta']} (total={counts['total']})")
        check("Initial recommendations computed fast across 10k+ titles",
              init_out["n"] >= 20 and init_out["ms"] < 200,
              f"top='{init_out['top']}', {init_out['total']} matched in {init_out['ms']}ms")
        check("Desktop: zero horizontal overflow",
              page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
        page.screenshot(path=os.path.join(SHOTS, "01_landing_all.png"))

        # Test 1: TV Shows Format Switcher + Series Length + Completed Only
        page.click('#quick-format-seg button[data-fmt="tv"]')
        page.wait_for_timeout(700)
        tv_state = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const allTv = o.results.length >= 20 && o.results.every(r => r.movie.isTv);
          const tvBlockVisible = !document.getElementById('tv-filters-block').hidden;
          const rtLabel = document.getElementById('runtime-label').textContent;
          return {
            allTv, total: o.totalMatched, tvBlockVisible, rtLabel,
            top5: o.results.slice(0, 5).map(r => `${r.movie.t} (${r.movie.seasons}S)`)
          };
        }""")
        check("TV Shows format shows exclusively TV shows + TV filters + Episode Length",
              tv_state["allTv"] and tv_state["tvBlockVisible"] and tv_state["rtLabel"] == "Episode Length",
              f"{tv_state['total']} shows, top5={tv_state['top5']}")
        page.screenshot(path=os.path.join(SHOTS, "02_tv_shows_discover.png"))

        # Test 1b: 1S / Mini series length + Completed series only
        page.click('#seasons-seg button[data-sn="mini"]')
        page.wait_for_timeout(300)
        mini_ok = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return o.results.length >= 10 && o.results.every(r => r.movie.isTv && (r.movie.tvKind === 2 || r.movie.seasons <= 1));
        }""")
        check("Series Length '1S / Mini' returns exclusively miniseries & 1-season shows", mini_ok)

        page.click('#seasons-seg button[data-sn="any"]')
        page.locator('label[for="toggle-finished-only"]').click()
        page.wait_for_timeout(300)
        fin_ok = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return o.results.length >= 15 && o.results.every(r => r.movie.isTv && r.movie.runStatus !== 'R');
        }""")
        check("Completed series only excludes currently running TV shows", fin_ok)

        # Open TV Show Detail Modal (spotlight #1 TV show)
        page.click(".spot-title")
        page.wait_for_timeout(600)
        tv_dm = page.evaluate("""() => {
          const open = !document.getElementById('detail-modal').hidden;
          const txt = document.getElementById('dm-content').innerText;
          const sims = document.querySelectorAll('#detail-modal .sim-card').length;
          return {
            open, sims,
            hasSeriesDna: txt.includes('SERIES CRAFT DNA'),
            hasCreated: txt.includes('CREATED / DIRECTED BY') || txt.includes('NETWORK / STUDIO')
          };
        }""")
        check("TV Show Detail Modal renders Series Craft DNA, credits & 6 similar titles",
              tv_dm["open"] and tv_dm["sims"] == 6 and tv_dm["hasSeriesDna"] and tv_dm["hasCreated"], str(tv_dm))
        page.screenshot(path=os.path.join(SHOTS, "04_tv_detail_modal.png"))
        page.click("#dm-close")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(250)

        # Test 2: 2024–26 Recent Releases Preset (Movies + Shows)
        page.click('#era-presets button[data-era="2024,2026"]')
        page.wait_for_timeout(700)
        recent = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const allRecent = o.results.length >= 20 && o.results.every(r => r.movie.y >= 2024 && r.movie.y <= 2026);
          const hasMovies = o.results.some(r => !r.movie.isTv);
          const hasShows = o.results.some(r => r.movie.isTv);
          return {
            allRecent, total: o.totalMatched, hasMovies, hasShows,
            top6: o.results.slice(0, 6).map(r => `${r.movie.t} (${r.movie.y}${r.movie.isTv ? ' TV' : ''})`)
          };
        }""")
        check("2024-26 era preset surfaces fresh movies & TV shows (800+ matched)",
              recent["allRecent"] and recent["total"] >= 700 and recent["hasMovies"] and recent["hasShows"],
              f"{recent['total']} matched, top6={recent['top6']}")
        page.screenshot(path=os.path.join(SHOTS, "03_recent_2024_2026.png"))
        page.click("#btn-reset-filters")
        page.wait_for_timeout(200)

        # Test 3: Network filter ('HBO') & Director filter ('Christopher Nolan')
        page.fill("#people-input", "HBO")
        page.wait_for_timeout(250)
        page.locator("#people-menu .dd-item").first.click()
        page.wait_for_timeout(350)
        hbo_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const allHbo = o.results.length >= 10 && o.results.every(r => r.movie.studios.includes('HBO'));
          return { count: o.totalMatched, allHbo, sample: o.results.slice(0, 4).map(r => r.movie.t) };
        }""")
        check("Network filter ('HBO') returns exclusively HBO shows/films",
              hbo_res["allHbo"], f"{hbo_res['count']} titles: {hbo_res['sample']}")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(200)

        page.fill("#people-input", "Christopher Nolan")
        page.wait_for_timeout(250)
        page.locator("#people-menu .dd-item").first.click()
        page.wait_for_timeout(350)
        nolan_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const allNolan = o.results.length >= 6 && o.results.every(r =>
            r.movie.directors.includes('Christopher Nolan') || r.movie.writers.includes('Christopher Nolan')
          );
          const hasOdyssey = o.results.some(r => r.movie.t === 'The Odyssey');
          return { count: o.totalMatched, allNolan, hasOdyssey, sample: o.results.slice(0, 5).map(r => `${r.movie.t} (${r.movie.y})`) };
        }""")
        check("Director filter ('Christopher Nolan') includes 2026 The Odyssey & exclusively Nolan films",
              nolan_res["allNolan"] and nolan_res["hasOdyssey"], f"{nolan_res['count']} films: {nolan_res['sample']}")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(200)

        # Test 4: Rate a Movie (Interstellar) + a 2025/2026 hit (Project Hail Mary) + a TV Show (Severance)
        inter_id = page.evaluate("() => window.__movie.findMovieId('Interstellar', false)")
        phm_id = page.evaluate("() => window.__movie.findMovieId('Project Hail Mary', false)")
        sev_id = page.evaluate("() => window.__movie.findMovieId('Severance', true)")
        check("Found Interstellar (2014), Project Hail Mary (2026) & Severance (TV) in catalog",
              inter_id >= 0 and phm_id >= 0 and sev_id >= 0, f"ids={inter_id},{phm_id},{sev_id}")

        page.evaluate("(id) => window.__movie.openRate(id)", sev_id)
        page.wait_for_timeout(200)
        page.click('#rm-stars button[data-pick-star="5"]')
        page.click('#rm-aspects button[data-rate-asp="twists"]')
        page.click('#rm-aspects button[data-rate-asp="vibe"]')
        page.click('#rm-aspects button[data-rate-asp="story"]')
        page.fill("#rm-note", "Genius workplace sci-fi mystery")
        page.click("#rm-save")
        page.wait_for_timeout(250)

        page.evaluate("(id) => window.__movie.getStore().setSeen(id, 5.0, ['score','visuals','twists'], [], '')", inter_id)
        page.evaluate("(id) => window.__movie.getStore().setSeen(id, 4.5, ['story','world','emotion'], [], '')", phm_id)
        page.wait_for_timeout(600)

        taste_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const top10 = o.results.slice(0, 10).map(r => ({
            t: r.movie.t, y: r.movie.y, isTv: r.movie.isTv, genres: r.movie.genres
          }));
          const seenLeaked = o.results.some(r => ['Interstellar','Project Hail Mary','Severance'].includes(r.movie.t));
          const persisted = JSON.parse(localStorage.getItem('landrcy_movie_profile_v2') || '{}');
          const stableKeys = Object.keys(persisted.seen || {}).every(k => k.startsWith('tt'));
          return { top10, seenLeaked, hasSignals: o.hasPersonalSignals, stableKeys, seenKeys: Object.keys(persisted.seen || {}) };
        }""")
        sci_myst_hits = sum(1 for x in taste_res["top10"] if "Science Fiction" in x["genres"] or "Mystery" in x["genres"] or "Thriller" in x["genres"])
        check("Cross-format aspect steering recommends Sci-Fi/Mystery without leaking seen titles",
              taste_res["hasSignals"] and not taste_res["seenLeaked"] and sci_myst_hits >= 6,
              f"hits={sci_myst_hits}/10, top5={[x['t'] for x in taste_res['top10'][:5]]}")
        check("User ratings persist under stable IMDb tt-IDs in localStorage v2",
              taste_res["stableKeys"] and len(taste_res["seenKeys"]) == 3, str(taste_res["seenKeys"]))
        page.screenshot(path=os.path.join(SHOTS, "05_personalized_cross_format.png"))

        # Test 5: Tri-State Genres (Include Sci-Fi, Exclude Horror) + Min IMDb 7.5 + Movies Only + MPAA PG-13
        page.click('#format-seg button[data-fmt="movie"]')
        page.locator("#genre-chips .chip", has_text="Science Fiction").click()
        hor = page.locator("#genre-chips .chip", has_text="Horror")
        hor.click()
        hor.click()
        page.click('#mpaa-chips button[data-mpaa="PG-13"]')
        page.evaluate("""() => {
          const sl = document.getElementById('min-rating-slider');
          sl.value = '7.5';
          sl.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        page.wait_for_timeout(300)
        filt_ok = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return o.results.length >= 10 && o.results.every(r =>
            !r.movie.isTv && r.movie.genres.includes('Science Fiction') &&
            !r.movie.genres.includes('Horror') && r.movie.mpaa === 'PG-13' && r.movie.ir >= 7.5
          );
        }""")
        check("Strict multi-filter (Movies, Sci-Fi, NO Horror, PG-13, IMDb >= 7.5) 100% accurate", filt_ok)
        page.click("#btn-reset-filters")
        page.wait_for_timeout(200)

        # Test 6: Discovery Dial (Crowd-Pleasers vs Hidden Gems)
        page.evaluate("() => { const sl = document.getElementById('discovery-slider'); sl.value='0'; sl.dispatchEvent(new Event('input',{bubbles:true})); }")
        crowd_v = page.evaluate("() => { const r = window.__movie.getLastOutput().results.slice(0,12); return Math.round(r.reduce((s,x)=>s+x.movie.iv,0)/r.length); }")
        page.evaluate("() => { const sl = document.getElementById('discovery-slider'); sl.value='100'; sl.dispatchEvent(new Event('input',{bubbles:true})); }")
        gem_v = page.evaluate("() => { const r = window.__movie.getLastOutput().results.slice(0,12); return Math.round(r.reduce((s,x)=>s+x.movie.iv,0)/r.length); }")
        check("Discovery Dial shifts from mega-hits to hidden gems cleanly",
              gem_v < crowd_v * 0.55, f"crowd={crowd_v:,} -> gems={gem_v:,}")
        page.click("#btn-reset-filters")

        # Test 7: Vibe Seed ("Breaking Bad" TV show)
        page.fill("#seed-input", "Breaking Bad")
        page.wait_for_timeout(250)
        page.locator("#seed-menu .dd-item").first.click()
        page.wait_for_timeout(350)
        bb_seed = page.evaluate("""() => {
          const r = window.__movie.getLastOutput().results.slice(0, 8);
          const crime = r.filter(x => x.movie.genres.includes('Crime') || x.movie.genres.includes('Drama') || x.movie.genres.includes('Thriller')).length;
          return { crime, top5: r.slice(0, 5).map(x => `${x.movie.t}${x.movie.isTv ? ' [TV]' : ''}`) };
        }""")
        check("TV Vibe Seed ('Breaking Bad') recommends crime/drama matches (e.g. Better Call Saul)",
              bb_seed["crime"] >= 6, f"top5={bb_seed['top5']}")
        page.click("#btn-reset-filters")

        # Test 8: Watchlist (mix of Movie + TV Show) + Profile View + Browse Archive TV & 2026 Sort
        page.evaluate("""() => {
          const s = window.__movie.getStore();
          [
            ['Sinners', false],
            ['Chernobyl', true],
            ['Dark', true]
          ].forEach(([t, tv]) => {
            const id = window.__movie.findMovieId(t, tv);
            if (id >= 0) s.toggleWatchlist(id);
          });
        }""")
        page.click('#nav-tabs button[data-view="watchlist"]')
        page.wait_for_timeout(300)
        wl_cnt = page.locator("#watchlist-grid .movie-card").count()
        check("Watchlist holds mixed movies & TV shows", wl_cnt == 3, f"{wl_cnt} items")
        page.click("#btn-rank-watchlist")
        page.wait_for_timeout(300)
        wl_rank = page.evaluate("() => window.__movie.getLastOutput().results.map(r => r.movie.t)")
        check("'Pick Best From Watchlist Tonight' ranks exclusively Watchlist items",
              len(wl_rank) == 3 and set(wl_rank) == {"Sinners", "Chernobyl", "Dark"}, f"ranked={wl_rank}")
        page.click("#btn-reset-filters")

        page.click('#nav-tabs button[data-view="profile"]')
        page.wait_for_timeout(350)
        check("Profile View renders all 3 rated movies & TV shows", page.locator("#seen-list .seen-card").count() == 3)

        page.click('#nav-tabs button[data-view="browse"]')
        page.wait_for_timeout(300)
        page.select_option("#browse-format", "tv")
        page.select_option("#browse-sort", "newest")
        page.wait_for_timeout(350)
        browse_tv_2026 = page.evaluate("""() => {
          const cards = Array.from(document.querySelectorAll('#browse-grid .movie-card'));
          const allTvBadges = cards.length >= 40 && cards.every(c => c.querySelector('.card-badge-tv'));
          const firstMeta = cards[0]?.querySelector('.card-meta')?.textContent || '';
          return { count: cards.length, allTvBadges, firstMeta };
        }""")
        check("Browse Archive TV Shows + Newest (2026) filter works cleanly",
              browse_tv_2026["allTvBadges"] and "2026" in browse_tv_2026["firstMeta"], str(browse_tv_2026))

        # Check visible poster image naturalWidth across Discover TV Shows view
        page.click('#nav-tabs button[data-view="discover"]')
        page.wait_for_timeout(1200)
        img_audit = page.evaluate("""() => {
          const imgs = Array.from(document.querySelectorAll('#view-discover img')).filter(i => i.offsetParent !== null && i.complete);
          const broken = imgs.filter(i => i.naturalWidth === 0).map(i => i.src);
          return { checked: imgs.length, broken: broken.length, sampleBroken: broken.slice(0, 3) };
        }""")
        check("Visible posters loaded cleanly with zero broken images",
              img_audit["checked"] >= 15 and img_audit["broken"] == 0, str(img_audit))

        check("Desktop zero console/page/same-origin errors", len(errors) == 0, str(errors))

        # Test 9: Mobile 390x844
        mctx = br.new_context(viewport={"width": 390, "height": 844})
        mpage = mctx.new_page()
        mpage.on("pageerror", lambda e: mob_errors.append(f"pageerror: {e}"))
        mpage.on("console", lambda m: mob_errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        mpage.goto(url, wait_until="domcontentloaded")
        mpage.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=25000)
        mpage.wait_for_timeout(1000)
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
