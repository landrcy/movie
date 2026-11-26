#!/usr/bin/env python3
"""
End-to-end Playwright verification for MOVIE v3 (Three Connected Sections: Movies · Shows · Books).
Verifies UI polish, cover/poster integrity, AND bidirectional cross-media recommendation accuracy across:
  - 12,400+ unified archive (8,770+ movies + 1,440+ shows + 2,270+ books through 2026)
  - Dedicated 3-Section Medium Deck (Movies / Shows / Books + All Three)
  - Medium-adaptive Fine-Tune Rail (MPAA/Runtime for Movies, Seasons/Completed/Episode Length for Shows,
    Standalone/Series, Fiction/Non-Fiction, Page Length & 5-star Rating for Books)
  - Cross-Media Pull Test #1: Rating Movies & Shows (Dune: Part Two, Arrival, Game of Thrones) steers Books
    section directly to Dune, Stories of Your Life and Others, A Game of Thrones + live Cross-Media Pulse!
  - Cross-Media Pull Toggle (ON vs OFF)
  - Cross-Media Pull Test #2: Rating Books (Project Hail Mary, The Hunger Games) steers Movies section
    directly to Project Hail Mary (2026), The Martian & The Hunger Games!
  - Detail Modal "Also In Movies, Shows & Books" clickable adaptation cards (Movie <-> Book roundtrip!)
  - Stable ID persistence in localStorage v2 for BOTH IMDb tt-IDs and Book gr_/ol_ IDs
  - Author/Director/Network filtering, Tri-state Genres, 2024-26 Books & Movies, Discovery Dial,
    Saved List Night-Picker across all 3 media, Browse Archive Books Only + 2026 sort
  - Zero broken visible covers/posters, zero console/network errors, Desktop 1366x860 & Mobile 390x844
"""
import functools
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/4fb94050-232b-4b60-ae8d-c21d413f9373/scratch/movie_shots_v3"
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
          books: window.__movie.getBookCount(),
          meta: document.getElementById('catalog-meta').textContent
        })""")
        init_out = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return { n: o.results.length, total: o.totalMatched, ms: o.elapsedMs, top: o.results[0]?.movie.t, allMovies: o.results.every(r => r.movie.isMovie) };
        }""")
        check("Unified 3-media archive loaded 8,700+ movies, 1,400+ shows & 2,200+ books",
              counts["movies"] >= 8700 and counts["shows"] >= 1400 and counts["books"] >= 2200,
              f"{counts['meta']} (total={counts['total']})")
        check("Movies section loads fast with exclusively movies",
              init_out["allMovies"] and init_out["n"] >= 20 and init_out["ms"] < 220,
              f"top='{init_out['top']}', {init_out['total']} movies in {init_out['ms']}ms")
        check("Desktop: zero horizontal overflow",
              page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
        page.screenshot(path=os.path.join(SHOTS, "01_movies_section.png"))

        # Test 1: Shows Section Tab
        page.click('#medium-tabs button[data-fmt="tv"]')
        page.wait_for_timeout(800)
        tv_ok = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return {
            allTv: o.results.length >= 20 && o.results.every(r => r.movie.isTv),
            tvBlock: !document.getElementById('tv-filters-block').hidden,
            bookBlockHidden: document.getElementById('book-filters-block').hidden,
            rtLabel: document.getElementById('runtime-label').textContent,
            top3: o.results.slice(0, 3).map(r => r.movie.t)
          };
        }""")
        check("Shows section shows exclusively TV shows + TV rail controls",
              tv_ok["allTv"] and tv_ok["tvBlock"] and tv_ok["bookBlockHidden"] and tv_ok["rtLabel"] == "Episode Length",
              str(tv_ok["top3"]))
        page.screenshot(path=os.path.join(SHOTS, "02_shows_section.png"))

        # Test 2: Books Section Tab + Book-specific filters + 2024-26 Books + Cover image check!
        page.click('#medium-tabs button[data-fmt="book"]')
        page.wait_for_timeout(1200)
        bk_state = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return {
            allBooks: o.results.length >= 20 && o.results.every(r => r.movie.isBook),
            total: o.totalMatched,
            bookBlock: !document.getElementById('book-filters-block').hidden,
            mpaaHidden: document.getElementById('mpaa-block').hidden,
            rtLabel: document.getElementById('runtime-label').textContent,
            minLabel: document.getElementById('min-rating-label').textContent,
            top5: o.results.slice(0, 5).map(r => `${r.movie.t} (${r.movie.y}, ★${r.movie.ir})`)
          };
        }""")
        check("Books section shows exclusively books + Book Length / Format / Category / 5★ controls",
              bk_state["allBooks"] and bk_state["bookBlock"] and bk_state["mpaaHidden"] and bk_state["rtLabel"] == "Book Length",
              f"{bk_state['total']} books, top5={bk_state['top5']}")
        page.screenshot(path=os.path.join(SHOTS, "03_books_section.png"))

        # Verify Book cover images load cleanly!
        bk_imgs = page.evaluate("""() => {
          const imgs = Array.from(document.querySelectorAll('#view-discover img')).filter(i => i.offsetParent !== null && i.complete);
          const broken = imgs.filter(i => i.naturalWidth === 0).map(i => i.src);
          return { checked: imgs.length, broken: broken.length, sampleBroken: broken.slice(0, 3) };
        }""")
        check("Visible Book covers loaded cleanly with zero broken images",
              bk_imgs["checked"] >= 15 and bk_imgs["broken"] == 0, str(bk_imgs))

        # Test 2b: Book filters (Non-Fiction, Standalone, 2024-26, 4.3★+)
        page.click('#book-cat-seg button[data-bc="nonfiction"]')
        page.wait_for_timeout(250)
        nf_ok = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return o.results.length >= 15 && o.results.every(r => r.movie.isBook && r.movie.isNonFiction);
        }""")
        check("Books Category 'Non-Fiction' returns exclusively Non-Fiction books", nf_ok)

        page.click('#book-cat-seg button[data-bc="any"]')
        page.click('#book-series-seg button[data-bs="standalone"]')
        page.wait_for_timeout(250)
        st_ok = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return o.results.length >= 15 && o.results.every(r => r.movie.isBook && !r.movie.series);
        }""")
        check("Books Format 'Standalone' excludes series books cleanly", st_ok)

        page.click('#book-series-seg button[data-bs="any"]')
        page.click('#era-presets button[data-era="2024,2026"]')
        page.wait_for_timeout(300)
        bk_recent = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return {
            ok: o.results.length >= 20 && o.results.every(r => r.movie.isBook && r.movie.y >= 2024),
            total: o.totalMatched,
            top5: o.results.slice(0, 5).map(r => `${r.movie.t} (${r.movie.y})`)
          };
        }""")
        check("Books 2024-26 era preset surfaces 80+ recent 2024-2026 books",
              bk_recent["ok"] and bk_recent["total"] >= 80, f"{bk_recent['total']} books: {bk_recent['top5']}")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(250)

        # Test 3: CROSS-MEDIA PULL #1 (Movies + Shows -> Books!!)
        # Rate ONLY Movies & Shows (Dune: Part Two, Arrival, Game of Thrones) — ZERO books rated!
        dune2_id = page.evaluate("() => window.__movie.findMovieId('Dune: Part Two', 'movie')")
        arr_id = page.evaluate("() => window.__movie.findMovieId('Arrival', 'movie')")
        got_id = page.evaluate("() => window.__movie.findMovieId('Game of Thrones', 'tv')")
        check("Found Dune: Part Two (movie), Arrival (movie) & Game of Thrones (show)",
              dune2_id >= 0 and arr_id >= 0 and got_id >= 0, f"ids={dune2_id},{arr_id},{got_id}")

        page.evaluate("""([d2, ar, gt]) => {
          const s = window.__movie.getStore();
          s.setSeen(d2, 5.0, ['world','visuals','story'], [], '');
          s.setSeen(ar, 5.0, ['twists','story','vibe'], [], '');
          s.setSeen(gt, 5.0, ['world','story','acting'], [], '');
        }""", [dune2_id, arr_id, got_id])
        page.wait_for_timeout(800)

        cross_books = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const pulse = document.getElementById('cross-pulse-text').textContent;
          const top10 = o.results.slice(0, 10).map(r => ({
            t: r.movie.t, reasons: r.reasons.map(x => x.text)
          }));
          const titles = top10.map(x => x.t);
          const hasAdapt = titles.includes('Dune') || titles.includes('A Game of Thrones') || titles.includes('Stories of Your Life and Others');
          return { pulse, top10, hasAdapt };
        }""")
        check("Cross-Media Pull (Movies + Shows -> Books) recommends Dune / A Game of Thrones / Arrival's book",
              cross_books["hasAdapt"] and "2 Movies" in cross_books["pulse"] and "1 Show" in cross_books["pulse"],
              f"pulse='{cross_books['pulse']}', top5={[x['t'] for x in cross_books['top10'][:5]]}, top1_reasons={cross_books['top10'][0]['reasons']}")
        page.screenshot(path=os.path.join(SHOTS, "04_cross_media_books_from_movies.png"))

        # Test 3b: Toggle Cross-Media Pull OFF vs ON
        page.locator('label[for="toggle-cross-media"]').click()
        page.wait_for_timeout(300)
        off_sig = page.evaluate("() => window.__movie.getLastOutput().hasPersonalSignals")
        check("Toggling Cross-Media Pull OFF isolates Books section when 0 books are rated", off_sig is False)
        page.locator('label[for="toggle-cross-media"]').click()
        page.wait_for_timeout(300)

        # Test 4: CROSS-MEDIA PULL #2 (Books -> Movies!!)
        # Reset seen ratings, rate Project Hail Mary (Book) & The Hunger Games (Book) -> check Movies section!
        phm_bk = page.evaluate("() => window.__movie.findMovieId('Project Hail Mary', 'book')")
        hg_bk = page.evaluate("() => window.__movie.findMovieId('The Hunger Games', 'book')")
        check("Found Project Hail Mary (book) & The Hunger Games (book)", phm_bk >= 0 and hg_bk >= 0, f"ids={phm_bk},{hg_bk}")

        page.evaluate("""([p, h]) => {
          const s = window.__movie.getStore();
          s.resetAll();
          s.setSeen(p, 5.0, ['story','world','humor'], [], 'Best sci-fi book ever');
          s.setSeen(h, 5.0, ['tension','story'], [], '');
        }""", [phm_bk, hg_bk])
        page.click('#medium-tabs button[data-fmt="movie"]')
        page.wait_for_timeout(600)

        cross_movies = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const pulse = document.getElementById('cross-pulse-text').textContent;
          const top8 = o.results.slice(0, 8).map(r => ({ t: r.movie.t, y: r.movie.y, reasons: r.reasons.map(x => x.text) }));
          const titles = top8.map(x => x.t);
          const persisted = JSON.parse(localStorage.getItem('landrcy_movie_profile_v2') || '{}');
          return {
            pulse, top8,
            hasPhmOrMartian: titles.includes('Project Hail Mary') || titles.includes('The Martian'),
            hasHg: titles.some(t => t.includes('Hunger Games')),
            seenKeys: Object.keys(persisted.seen || {})
          };
        }""")
        check("Cross-Media Pull (Books -> Movies) recommends Project Hail Mary (2026) / The Martian & Hunger Games",
              cross_movies["hasPhmOrMartian"] and cross_movies["hasHg"] and "2 Books" in cross_movies["pulse"],
              f"pulse='{cross_movies['pulse']}', top5={[x['t'] for x in cross_movies['top8'][:5]]}")
        check("Book ratings persist under stable gr_/ol_ IDs in localStorage v2",
              len(cross_movies["seenKeys"]) == 2 and all(k.startswith(("gr_", "ol_", "bk_")) for k in cross_movies["seenKeys"]),
              str(cross_movies["seenKeys"]))

        # Test 5: Detail Modal "Also In Movies, Shows & Books" Adaptations strip + roundtrip navigation!
        page.evaluate("(id) => window.__movie.openDetail(id)", dune2_id)
        page.wait_for_timeout(600)
        adapt_ok = page.evaluate("""() => {
          const cards = Array.from(document.querySelectorAll('#detail-modal .adapt-card'));
          return { count: cards.length, titles: cards.map(c => c.querySelector('.adapt-title')?.textContent) };
        }""")
        check("Detail Modal for Dune: Part Two shows clickable Dune (Book) adaptation card",
              adapt_ok["count"] >= 1 and "Dune" in adapt_ok["titles"], str(adapt_ok))
        page.screenshot(path=os.path.join(SHOTS, "05_detail_modal_adaptations.png"))

        # Click the Dune (Book) adaptation card to jump straight into the Book Detail Modal!
        page.locator("#detail-modal .adapt-card").first.click()
        page.wait_for_timeout(500)
        bk_dm = page.evaluate("""() => {
          const txt = document.getElementById('dm-content').innerText;
          return {
            title: document.getElementById('dm-title')?.textContent,
            hasBookDna: txt.includes('BOOK CRAFT DNA'),
            hasAuthor: txt.includes('Frank Herbert'),
            hasBackLink: document.querySelectorAll('#detail-modal .adapt-card').length >= 1
          };
        }""")
        check("Clicking adaptation card jumps cleanly to Dune (Book) Detail Modal with Book Craft DNA & back-links",
              bk_dm["title"] == "Dune" and bk_dm["hasBookDna"] and bk_dm["hasAuthor"] and bk_dm["hasBackLink"], str(bk_dm))
        page.click("#dm-close")
        page.wait_for_timeout(200)

        # Test 6: All Three Mix Section + Author/Creator Filter ("Andy Weir")
        page.click('#medium-tabs button[data-fmt="all"]')
        page.wait_for_timeout(400)
        page.fill("#people-input", "Andy Weir")
        page.wait_for_timeout(250)
        page.locator("#people-menu .dd-item").first.click()
        page.wait_for_timeout(350)
        weir_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return o.results.map(r => `${r.movie.t} [${r.movie.media}]`);
        }""")
        check("Shared person filter ('Andy Weir') surfaces his Books AND Film adaptations together",
              any("[book]" in x for x in weir_res) and any("[movie]" in x for x in weir_res), str(weir_res[:6]))
        page.click("#btn-reset-filters")

        # Test 7: Saved List across all 3 media + Profile View + Browse Books Only
        page.evaluate("""([mId, tvId, bkId]) => {
          const s = window.__movie.getStore();
          s.toggleWatchlist(mId);
          s.toggleWatchlist(tvId);
          s.toggleWatchlist(bkId);
        }""", [dune2_id, got_id, phm_bk])
        page.click('#nav-tabs button[data-view="watchlist"]')
        page.wait_for_timeout(300)
        check("Saved List holds Movies, Shows & Books together", page.locator("#watchlist-grid .movie-card").count() == 3)
        page.click("#btn-rank-watchlist")
        page.wait_for_timeout(300)
        wl_rank = page.evaluate("() => window.__movie.getLastOutput().results.map(r => r.movie.media)")
        check("'Pick Best From Saved List Tonight' ranks across all 3 media", set(wl_rank) == {"movie", "tv", "book"}, str(wl_rank))
        page.click("#btn-reset-filters")

        page.click('#nav-tabs button[data-view="profile"]')
        page.wait_for_timeout(350)
        check("My Cross-Media Taste DNA profile shows rated Books & Movies/Shows counts",
              page.locator("#seen-list .seen-card").count() == 2)

        page.click('#nav-tabs button[data-view="browse"]')
        page.wait_for_timeout(300)
        page.select_option("#browse-format", "book")
        page.select_option("#browse-sort", "newest")
        page.wait_for_timeout(350)
        browse_bk = page.evaluate("""() => {
          const cards = Array.from(document.querySelectorAll('#browse-grid .movie-card'));
          return {
            count: cards.length,
            allBookBadges: cards.length >= 40 && cards.every(c => c.querySelector('.card-badge-tv.book')),
            firstMeta: cards[0]?.querySelector('.card-meta')?.textContent || ''
          };
        }""")
        check("Browse Archive Books Only + Newest (2026) filter works cleanly",
              browse_bk["allBookBadges"] and "2026" in browse_bk["firstMeta"], str(browse_bk))

        # Test 8: Per-Person Uniqueness, Multi-Profile Switcher, Shuffle & Share Link Roundtrip
        page.click('#nav-tabs button[data-view="discover"]')
        page.wait_for_timeout(300)
        share_hash = page.evaluate("() => window.__movie.getStore().encodeShareHash()")
        check("Shareable personal profile link encodes compact #p= hash", share_hash.startswith("#p=") and len(share_hash) > 20, f"len={len(share_hash)}")

        # Open Profile Switcher & create new isolated person "Alex"
        page.click("#btn-profile-menu")
        page.wait_for_timeout(250)
        page.screenshot(path=os.path.join(SHOTS, "07_profile_switcher.png"))
        page.fill("#new-profile-input", "Alex")
        page.click("#btn-create-profile")
        page.wait_for_timeout(450)
        alex_state = page.evaluate("""() => {
          const p = window.__movie.getActiveProfile();
          const c = window.__movie.getStore().getCounts();
          const top5 = window.__movie.getLastOutput().results.slice(0, 5).map(r => r.movie.t);
          return { name: p.name, seed: p.seed, seen: c.seen, wl: c.watchlist, top5 };
        }""")
        check("Creating new profile 'Alex' isolates ratings (0 seen, 0 saved) cleanly",
              alex_state["name"] == "Alex" and alex_state["seen"] == 0 and alex_state["wl"] == 0, str(alex_state))

        # Test Shuffle button changes lineup deterministically
        seed_before = alex_state["seed"]
        top_before = alex_state["top5"]
        page.click("#btn-results-shuffle")
        page.wait_for_timeout(350)
        after_shuf = page.evaluate("""() => ({
          seed: window.__movie.getActiveProfile().seed,
          top5: window.__movie.getLastOutput().results.slice(0, 5).map(r => r.movie.t)
        })""")
        check("Shuffle button rolls a fresh unique seed & refreshes picks",
              after_shuf["seed"] != seed_before and after_shuf["top5"] != top_before,
              f"{top_before[:2]} -> {after_shuf['top5'][:2]}")

        # Verify two brand-new visitors (separate incognito contexts) get DIFFERENT unique seeds & lineups!
        vctx1 = br.new_context(viewport={"width": 1366, "height": 860})
        vp1 = vctx1.new_page()
        vp1.goto(url, wait_until="domcontentloaded")
        vp1.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=25000)
        vis1 = vp1.evaluate("() => ({ seed: window.__movie.getActiveProfile().seed, top5: window.__movie.getLastOutput().results.slice(0, 5).map(r => r.movie.t), topIr: window.__movie.getLastOutput().results[0].movie.ir })")

        vctx2 = br.new_context(viewport={"width": 1366, "height": 860})
        vp2 = vctx2.new_page()
        vp2.goto(url, wait_until="domcontentloaded")
        vp2.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=25000)
        vis2 = vp2.evaluate("() => ({ seed: window.__movie.getActiveProfile().seed, top5: window.__movie.getLastOutput().results.slice(0, 5).map(r => r.movie.t), topIr: window.__movie.getLastOutput().results[0].movie.ir })")

        check("Two brand-new visitors get unique personal seeds & distinct acclaimed top lineups",
              vis1["seed"] != vis2["seed"] and vis1["top5"] != vis2["top5"] and vis1["topIr"] >= 8.0 and vis2["topIr"] >= 8.0,
              f"vis1={vis1['top5'][:2]} (★{vis1['topIr']}) vs vis2={vis2['top5'][:2]} (★{vis2['topIr']})")

        # Open share_hash in visitor 2 -> imports cleanly into separate Shared profile without clobbering!
        vp2.goto(url + share_hash, wait_until="domcontentloaded")
        vp2.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=25000)
        vp2.wait_for_timeout(400)
        shared_res = vp2.evaluate("""() => ({
          name: window.__movie.getActiveProfile().name,
          seen: window.__movie.getStore().getCounts().seen,
          profiles: window.__movie.getStore().listProfiles().length,
          hashCleared: window.location.hash === ''
        })""")
        check("Opening personal #p= share link loads into its own separate profile with ratings intact",
              "Shared" in shared_res["name"] and shared_res["seen"] == 2 and shared_res["profiles"] == 2 and shared_res["hashCleared"],
              str(shared_res))
        vctx1.close()
        vctx2.close()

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
        check("Mobile 390x844: zero horizontal overflow with 3-section deck & Profile pill", mob_overflow)
        mpage.screenshot(path=os.path.join(SHOTS, "06_mobile_3sections.png"))
        mpage.click('#medium-tabs button[data-fmt="book"]')
        mpage.wait_for_timeout(400)
        check("Mobile 390x844: switching to Books section works with zero overflow",
              mpage.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth && window.__movie.getFilters().format === 'book'"))
        check("Mobile zero console/page errors", len(mob_errors) == 0, str(mob_errors))

        mctx.close()
        ctx.close()
        br.close()

    srv.shutdown()
    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
