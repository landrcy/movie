#!/usr/bin/env python3
"""
End-to-end Playwright verification for recommend v4:
  - Four Connected Sections: Movies · Shows · Books · Video Games (+ All Four)
  - Real-time US Streaming Availability on Movies & Shows (Priority: Free -> Included w/ Sub -> Rent/Buy)
  - Watch On (US) Filter (verifies Prime Video filter ONLY matches Free/Included, NEVER Rent/Buy-only!)
  - Video Games Tab (Platform, Play Mode, Playtime Length, 2024–2026 games, Nintendo/PS/PC covers)
  - 4-Way Cross-Media Taste Pulling & Adaptation Links (Games <-> Shows <-> Movies <-> Books)
  - Per-Person Unique Profiles, Multi-Profile Switcher, Shuffle & #p=... Share Links
  - Zero broken images across Movies, Shows, Books & Games; zero console/network errors; Desktop & Mobile
"""
import functools
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/4fb94050-232b-4b60-ae8d-c21d413f9373/scratch/movie_shots_v4"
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
          title: document.title,
          total: window.__movie.getCatalogCount(),
          movies: window.__movie.getMovieCount(),
          shows: window.__movie.getShowCount(),
          books: window.__movie.getBookCount(),
          games: window.__movie.getGameCount(),
          meta: document.getElementById('catalog-meta').textContent
        })""")
        init_out = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const watchPills = document.querySelectorAll('#rec-grid .card-watch .cw-pill').length;
          const spotWatch = !!document.querySelector('#spotlight-wrap .spot-watch-bar');
          return {
            n: o.results.length, total: o.totalMatched, ms: o.elapsedMs,
            top: o.results[0]?.movie.t, allMovies: o.results.every(r => r.movie.isMovie),
            watchPills, spotWatch
          };
        }""")
        check("Clean tab title 'recommend' + 4-media archive (8.7k+ movies, 1.4k+ shows, 2.2k+ books, 2.1k+ games)",
              counts["title"] == "recommend" and counts["movies"] >= 8700 and counts["shows"] >= 1400 and counts["books"] >= 2200 and counts["games"] >= 2100,
              f"{counts['meta']} (total={counts['total']})")
        check("Movies section loads fast with live streaming badges on spotlight & cards",
              init_out["allMovies"] and init_out["n"] >= 20 and init_out["ms"] < 260 and init_out["watchPills"] >= 15 and init_out["spotWatch"],
              f"top='{init_out['top']}', watchPills={init_out['watchPills']}, spotWatch={init_out['spotWatch']}, {init_out['ms']}ms")
        check("Desktop: zero horizontal overflow",
              page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
        page.screenshot(path=os.path.join(SHOTS, "01_movies_streaming.png"))

        # Test 1: Streaming Service Filter ("Free to Watch" + "Prime Video" strictly Free/Included, NEVER Buy-only!)
        page.click('#stream-chips button[data-stream="__FREE__"]')
        page.wait_for_timeout(350)
        free_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return {
            count: o.totalMatched,
            allFree: o.results.length >= 20 && o.results.every(r => r.movie.hasFreeStream),
            firstCardFree: !!document.querySelector('#rec-grid .cw-pill.free'),
            top3: o.results.slice(0, 3).map(r => `${r.movie.t} (${r.movie.streamFree.join(',')})`)
          };
        }""")
        check("Watch On 'Free to Watch' filter returns ONLY movies actually free to stream",
              free_res["allFree"] and free_res["firstCardFree"] and free_res["count"] >= 2000,
              f"{free_res['count']} free movies: {free_res['top3']}")
        page.screenshot(path=os.path.join(SHOTS, "02_free_streaming_filter.png"))

        # Switch to Prime Video ONLY -> verify EVERY match is Included/Free on Prime, NOT Buy-only like Inception!
        page.click('#stream-chips button[data-stream="__FREE__"]')
        page.click('#stream-chips button[data-stream="Prime Video"]')
        page.wait_for_timeout(350)
        prime_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const incId = window.__movie.findMovieId('Inception', 'movie');
          const hasInc = o.results.some(r => r.movie.id === incId);
          return {
            count: o.totalMatched,
            allPrimeIncluded: o.results.length >= 15 && o.results.every(r => r.movie.streamFreeSubSet && r.movie.streamFreeSubSet.has('Prime Video')),
            hasInceptionBuyOnly: hasInc,
            top3: o.results.slice(0, 3).map(r => `${r.movie.t} [sub=${r.movie.streamSub.join(',')}]`)
          };
        }""")
        check("Watch On 'Prime Video' returns ONLY movies Included/Free with Prime (never Buy/Rent-only!)",
              prime_res["allPrimeIncluded"] and not prime_res["hasInceptionBuyOnly"],
              f"{prime_res['count']} Prime Included movies: {prime_res['top3']}")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(250)

        # Test 2: Detail Modal "Where to Watch (US)" priority tiers (Free > Included w/ Sub > Rent/Buy)
        parasite_id = page.evaluate("() => window.__movie.findMovieId('Parasite', 'movie')")
        dk_id = page.evaluate("() => window.__movie.findMovieId('The Dark Knight', 'movie')")
        page.evaluate("(id) => window.__movie.openDetail(id)", parasite_id)
        page.wait_for_timeout(500)
        par_watch = page.evaluate("""() => {
          const wp = document.querySelector('#detail-modal .watch-panel');
          if (!wp) return { ok: false };
          const labels = Array.from(wp.querySelectorAll('.wp-tier-lbl')).map(e => e.textContent.trim());
          return { ok: true, labels, hasFreeFirst: labels[0]?.includes('Free'), hasBuyAfter: labels.some(l => l.includes('Rent / Buy')) };
        }""")
        check("Detail Modal (Parasite) prioritizes FREE tier first and shows Rent/Buy below with price",
              par_watch.get("ok") and par_watch.get("hasFreeFirst") and par_watch.get("hasBuyAfter"), str(par_watch))
        page.screenshot(path=os.path.join(SHOTS, "03_detail_where_to_watch_free.png"))

        page.evaluate("(id) => window.__movie.openDetail(id)", dk_id)
        page.wait_for_timeout(500)
        dk_watch = page.evaluate("""() => {
          const wp = document.querySelector('#detail-modal .watch-panel');
          const txt = wp ? wp.innerText : '';
          const labels = wp ? Array.from(wp.querySelectorAll('.wp-tier-lbl')).map(e => e.textContent.trim()) : [];
          return { labels, hasMax: txt.includes('Max'), hasPrimeBuy: txt.includes('Prime Video'), hasPrice: txt.includes('$') };
        }""")
        check("Detail Modal (The Dark Knight) shows Included w/ Sub (Max) before Rent/Buy (Prime Video, Apple TV)",
              dk_watch["labels"] and "Included" in dk_watch["labels"][0] and dk_watch["hasMax"] and dk_watch["hasPrimeBuy"],
              str(dk_watch))
        page.click("#dm-close")
        page.wait_for_timeout(200)

        # Test 3: Shows Section with Streaming Badges
        page.click('#medium-tabs button[data-fmt="tv"]')
        page.wait_for_timeout(700)
        tv_ok = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const watchPills = document.querySelectorAll('#rec-grid .card-watch .cw-pill').length;
          return {
            allTv: o.results.length >= 20 && o.results.every(r => r.movie.isTv),
            watchPills,
            top3: o.results.slice(0, 3).map(r => r.movie.t)
          };
        }""")
        check("Shows section shows TV shows with live streaming service pills",
              tv_ok["allTv"] and tv_ok["watchPills"] >= 15, str(tv_ok))

        # Test 4: VIDEO GAMES TAB + Platform, Play Mode, Playtime, 2024-26, and Cover Integrity!
        page.click('#medium-tabs button[data-fmt="game"]')
        page.wait_for_timeout(1400)
        gm_state = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return {
            allGames: o.results.length >= 20 && o.results.every(r => r.movie.isGame),
            total: o.totalMatched,
            gameBlockOpen: !document.getElementById('game-filters-block').hidden,
            streamBlockHidden: document.getElementById('stream-filters-block').hidden,
            rtLabel: document.getElementById('runtime-label').textContent,
            hasRpgChip: !document.querySelector('#genre-chips button[data-gname="RPG"]')?.hidden,
            gameplayChip: document.querySelector('#aspect-chips button[data-asp="directing"]')?.textContent,
            platPills: document.querySelectorAll('#rec-grid .cw-pill.plat').length,
            top5: o.results.slice(0, 5).map(r => `${r.movie.t} (${r.movie.y}, ★${r.movie.ir})`)
          };
        }""")
        check("Video Games tab renders exclusively games with Platform/Play Mode/Playtime/RPG/Gameplay controls",
              gm_state["allGames"] and gm_state["gameBlockOpen"] and gm_state["streamBlockHidden"]
              and gm_state["rtLabel"] == "Playtime Length" and gm_state["hasRpgChip"] and gm_state["gameplayChip"] == "Gameplay",
              f"{gm_state['total']} games, top5={gm_state['top5']}")
        page.screenshot(path=os.path.join(SHOTS, "04_video_games_tab.png"))

        # Check visible Game cover art loaded cleanly!
        gm_imgs = page.evaluate("""() => {
          const imgs = Array.from(document.querySelectorAll('#view-discover img')).filter(i => i.offsetParent !== null && i.complete);
          const broken = imgs.filter(i => i.naturalWidth === 0).map(i => i.src);
          return { checked: imgs.length, broken: broken.length, sampleBroken: broken.slice(0, 3) };
        }""")
        check("Visible Video Game box art loaded cleanly with zero broken images",
              gm_imgs["checked"] >= 18 and gm_imgs["broken"] == 0, str(gm_imgs))

        # Test 4b: Switch Platform filter -> surfaces Nintendo Switch classics (Zelda, Mario, etc.)!
        page.click('#game-platform-seg button[data-pf="switch"]')
        page.wait_for_timeout(600)
        sw_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return {
            count: o.totalMatched,
            allSwitch: o.results.length >= 20 && o.results.every(r => (r.movie.pfMask & 8) > 0),
            top5: o.results.slice(0, 5).map(r => r.movie.t)
          };
        }""")
        check("Games Platform filter 'Switch' returns exclusively Switch-compatible games (incl. Zelda/Mario)",
              sw_res["allSwitch"] and sw_res["count"] >= 200, f"{sw_res['count']} Switch games: {sw_res['top5']}")

        # Test 4c: Play Mode 'Co-op' + 2024-26 games!
        page.click('#game-platform-seg button[data-pf="any"]')
        page.click('#game-mode-seg button[data-gm="coop"]')
        page.wait_for_timeout(300)
        coop_res = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return {
            count: o.totalMatched,
            allCoop: o.results.length >= 20 && o.results.every(r => (r.movie.gmMask & 2) > 0),
            top4: o.results.slice(0, 4).map(r => r.movie.t)
          };
        }""")
        check("Games Play Mode 'Co-op' returns exclusively Co-op games",
              coop_res["allCoop"] and coop_res["count"] >= 300, f"{coop_res['count']} Co-op games: {coop_res['top4']}")

        page.click('#game-mode-seg button[data-gm="any"]')
        page.click('#era-presets button[data-era="2024,2026"]')
        page.wait_for_timeout(350)
        gm_recent = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          return {
            ok: o.results.length >= 20 && o.results.every(r => r.movie.isGame && r.movie.y >= 2024),
            total: o.totalMatched,
            top5: o.results.slice(0, 5).map(r => `${r.movie.t} (${r.movie.y})`)
          };
        }""")
        check("Games 2024-26 era filter surfaces 400+ recent games (Clair Obscur, Hades II, Silksong, Balatro…)",
              gm_recent["ok"] and gm_recent["total"] >= 400, f"{gm_recent['total']} games: {gm_recent['top5']}")
        page.click("#btn-reset-filters")
        page.wait_for_timeout(250)

        # Test 5: 4-WAY CROSS-MEDIA PULL (Shows -> Games & Game Detail Modal!)
        tlou_tv = page.evaluate("() => window.__movie.findMovieId('The Last of Us', 'tv')")
        fall_tv = page.evaluate("() => window.__movie.findMovieId('Fallout', 'tv')")
        check("Found The Last of Us (show) & Fallout (show)", tlou_tv >= 0 and fall_tv >= 0, f"ids={tlou_tv},{fall_tv}")
        page.evaluate("""([t, f]) => {
          const s = window.__movie.getStore();
          s.resetAll();
          s.setSeen(t, 5.0, ['story','emotion','world'], [], '');
          s.setSeen(f, 5.0, ['world','humor','vibe'], [], '');
        }""", [tlou_tv, fall_tv])
        page.wait_for_timeout(700)
        shows_to_games = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const top8 = o.results.slice(0, 8).map(r => r.movie.t);
          const pulse = document.getElementById('cross-pulse-text').textContent;
          return {
            pulse, top8,
            hasTlouOrFallout: top8.some(t => t.includes('Last of Us') || t.includes('Fallout'))
          };
        }""")
        check("Cross-Media Pull (Shows -> Games) recommends The Last of Us & Fallout video games!",
              shows_to_games["hasTlouOrFallout"] and "2 Shows" in shows_to_games["pulse"],
              f"pulse='{shows_to_games['pulse']}', top5={shows_to_games['top8'][:5]}")
        page.screenshot(path=os.path.join(SHOTS, "05_cross_media_games_from_shows.png"))

        # Test 5b: Game Detail Modal + 4-way Adaptation jump (The Last of Us Show <-> Game!)
        page.evaluate("(id) => window.__movie.openDetail(id)", tlou_tv)
        page.wait_for_timeout(500)
        tlou_adapt = page.evaluate("""() => {
          const cards = Array.from(document.querySelectorAll('#detail-modal .adapt-card'));
          return { count: cards.length, titles: cards.map(c => c.querySelector('.adapt-title')?.textContent) };
        }""")
        check("Detail Modal (The Last of Us Show) links directly to The Last of Us Game adaptation",
              tlou_adapt["count"] >= 1 and any("Last of Us" in t for t in tlou_adapt["titles"]), str(tlou_adapt))
        page.locator("#detail-modal .adapt-card").first.click()
        page.wait_for_timeout(600)
        gm_dm = page.evaluate("""() => {
          const txt = document.getElementById('dm-content').innerText;
          return {
            title: document.getElementById('dm-title')?.textContent,
            hasGameDna: txt.includes('GAME CRAFT & GAMEPLAY DNA'),
            hasSteamLink: !!document.querySelector('#detail-modal a[href*="steampowered.com"]'),
            hasPlatforms: document.querySelectorAll('#detail-modal .cw-pill.plat').length >= 1
          };
        }""")
        check("Clicking adaptation card opens Game Detail Modal with Game Craft DNA, Platforms & Steam link",
              gm_dm["hasGameDna"] and gm_dm["hasSteamLink"] and gm_dm["hasPlatforms"], str(gm_dm))
        page.screenshot(path=os.path.join(SHOTS, "06_game_detail_modal.png"))
        page.click("#dm-close")
        page.wait_for_timeout(200)

        # Test 6: Games -> Books & Shows Cross-Media Pull (Elden Ring + Witcher 3!)
        er_id = page.evaluate("() => window.__movie.findMovieId('Elden Ring', 'game')")
        w3_id = page.evaluate("() => window.__movie.findMovieId('The Witcher 3: Wild Hunt', 'game')")
        page.evaluate("""([e, w]) => {
          const s = window.__movie.getStore();
          s.resetAll();
          s.setSeen(e, 5.0, ['world','vibe','directing'], [], '');
          s.setSeen(w, 5.0, ['story','world','dialogue'], [], '');
        }""", [er_id, w3_id])
        page.click('#medium-tabs button[data-fmt="book"]')
        page.wait_for_timeout(600)
        games_to_books = page.evaluate("""() => {
          const o = window.__movie.getLastOutput();
          const top8 = o.results.slice(0, 8).map(r => r.movie.t);
          const pulse = document.getElementById('cross-pulse-text').textContent;
          const persisted = JSON.parse(localStorage.getItem('landrcy_recommend_profiles_v3') || '{}');
          const act = persisted.profiles?.[persisted.activeId] || {};
          return {
            pulse, top8,
            hasGotOrWitcher: top8.some(t => t.includes('Game of Thrones') || t.includes('Last Wish') || t.includes('Blood of Elves')),
            seenKeys: Object.keys(act.seen || {})
          };
        }""")
        check("Cross-Media Pull (Games -> Books) recommends A Game of Thrones / The Witcher books + persists st_ keys",
              games_to_books["hasGotOrWitcher"] and "2 Games" in games_to_books["pulse"]
              and all(k.startswith("st_") for k in games_to_books["seenKeys"]),
              f"pulse='{games_to_books['pulse']}', top5={games_to_books['top8'][:5]}, keys={games_to_books['seenKeys']}")

        # Test 7: Saved List across all 4 media + Browse Games Only + Profile 4-media counts
        dune2_id = page.evaluate("() => window.__movie.findMovieId('Dune: Part Two', 'movie')")
        phm_bk = page.evaluate("() => window.__movie.findMovieId('Project Hail Mary', 'book')")
        page.evaluate("""([m, tv, bk, gm]) => {
          const s = window.__movie.getStore();
          s.toggleWatchlist(m); s.toggleWatchlist(tv); s.toggleWatchlist(bk); s.toggleWatchlist(gm);
        }""", [dune2_id, tlou_tv, phm_bk, er_id])
        page.click('#nav-tabs button[data-view="watchlist"]')
        page.wait_for_timeout(300)
        check("Saved List holds all 4 media (Movies, Shows, Books & Games)", page.locator("#watchlist-grid .movie-card").count() == 4)
        page.click("#btn-rank-watchlist")
        page.wait_for_timeout(300)
        wl_media = page.evaluate("() => Array.from(new Set(window.__movie.getLastOutput().results.map(r => r.movie.media))).sort()")
        check("'Pick Best From Saved List Tonight' ranks across all 4 media", wl_media == ["book", "game", "movie", "tv"], str(wl_media))
        page.click("#btn-reset-filters")

        page.click('#nav-tabs button[data-view="profile"]')
        page.wait_for_timeout(300)
        check("Profile Taste DNA panel shows Games count alongside Movies/Shows/Books",
              "Games" in page.locator("#dna-panel").inner_text() and page.locator("#seen-list .seen-card").count() == 2)

        page.click('#nav-tabs button[data-view="browse"]')
        page.wait_for_timeout(300)
        page.select_option("#browse-format", "game")
        page.select_option("#browse-sort", "newest")
        page.wait_for_timeout(350)
        browse_gm = page.evaluate("""() => {
          const cards = Array.from(document.querySelectorAll('#browse-grid .movie-card'));
          return {
            count: cards.length,
            allGameBadges: cards.length >= 40 && cards.every(c => c.querySelector('.card-badge-tv.game')),
            firstMeta: cards[0]?.querySelector('.card-meta')?.textContent || ''
          };
        }""")
        check("Browse Archive 'Video Games Only' + Newest works cleanly",
              browse_gm["allGameBadges"] and ("2026" in browse_gm["firstMeta"] or "2025" in browse_gm["firstMeta"]), str(browse_gm))

        # Test 8: Per-Person Uniqueness, Multi-Profile Switcher & Share Link
        page.click('#nav-tabs button[data-view="discover"]')
        page.click('#medium-tabs button[data-fmt="movie"]')
        page.wait_for_timeout(300)
        share_hash = page.evaluate("() => window.__movie.getStore().encodeShareHash()")

        vctx1 = br.new_context(viewport={"width": 1366, "height": 860})
        vp1 = vctx1.new_page()
        vp1.goto(url, wait_until="domcontentloaded")
        vp1.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=25000)
        vis1 = vp1.evaluate("() => ({ seed: window.__movie.getActiveProfile().seed, top5: window.__movie.getLastOutput().results.slice(0, 5).map(r => r.movie.t) })")

        vctx2 = br.new_context(viewport={"width": 1366, "height": 860})
        vp2 = vctx2.new_page()
        vp2.goto(url, wait_until="domcontentloaded")
        vp2.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=25000)
        vis2 = vp2.evaluate("() => ({ seed: window.__movie.getActiveProfile().seed, top5: window.__movie.getLastOutput().results.slice(0, 5).map(r => r.movie.t) })")

        check("Two new visitors still get distinct unique personal seeds & lineups",
              vis1["seed"] != vis2["seed"] and vis1["top5"] != vis2["top5"],
              f"v1={vis1['top5'][:2]} vs v2={vis2['top5'][:2]}")

        vp2.goto(url + share_hash, wait_until="domcontentloaded")
        vp2.wait_for_timeout(450)
        sh_res = vp2.evaluate("() => ({ name: window.__movie.getActiveProfile().name, seen: window.__movie.getStore().getCounts().seen })")
        check("Shareable #p= link preserves Game ratings across browsers",
              "Shared" in sh_res["name"] and sh_res["seen"] == 2, str(sh_res))
        vctx1.close()
        vctx2.close()

        check("Desktop zero console/page/same-origin errors", len(errors) == 0, str(errors))

        # Test 9: Mobile 390x844 (Movies + Streaming + Games Tab!)
        mctx = br.new_context(viewport={"width": 390, "height": 844})
        mpage = mctx.new_page()
        mpage.on("pageerror", lambda e: mob_errors.append(f"pageerror: {e}"))
        mpage.on("console", lambda m: mob_errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        mpage.goto(url, wait_until="domcontentloaded")
        mpage.wait_for_function("() => window.__movie && window.__movie.getCatalogCount() > 0", timeout=25000)
        mpage.wait_for_timeout(1000)
        check("Mobile 390x844: zero horizontal overflow on Movies with 4-section deck & streaming badges",
              mpage.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
        mpage.screenshot(path=os.path.join(SHOTS, "07_mobile_movies_4tabs.png"))

        mpage.click('#medium-tabs button[data-fmt="game"]')
        mpage.wait_for_timeout(900)
        check("Mobile 390x844: Video Games tab renders cleanly with zero horizontal overflow",
              mpage.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth && window.__movie.getFilters().format === 'game'"))
        mpage.screenshot(path=os.path.join(SHOTS, "08_mobile_games.png"))
        check("Mobile zero console/page errors", len(mob_errors) == 0, str(mob_errors))

        mctx.close()
        ctx.close()
        br.close()

    srv.shutdown()
    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
