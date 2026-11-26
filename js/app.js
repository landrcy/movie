/* MOVIE — Main Interactive UI Controller
   Connects data/movies.json, js/store.js, and js/recommender.js to deliver instant
   multi-signal cinema recommendations, aspect-weighted star logging, clickable crew/cast
   filtering, Cinema DNA visualization, Watchlist night-picker, and full catalog exploration. */
(function () {
  'use strict';

  var MOVIE = window.MOVIE;
  var store = MOVIE.createStore();
  var engine = MOVIE.engine;

  var MOOD_META = [
    { slug: 'mind-bending', label: 'Mind-Bending' },
    { slug: 'slow-burn',    label: 'Slow-Burn' },
    { slug: 'feel-good',    label: 'Feel-Good' },
    { slug: 'adrenaline',   label: 'Adrenaline' },
    { slug: 'dark-gritty',  label: 'Dark & Gritty' },
    { slug: 'witty',        label: 'Witty & Satirical' },
    { slug: 'visual-feast', label: 'Visual Feast' },
    { slug: 'tearjerker',   label: 'Tearjerker' },
    { slug: 'cozy',         label: 'Cozy' },
    { slug: 'whodunit',     label: 'Whodunit' },
    { slug: 'arthouse',     label: 'Arthouse' },
    { slug: 'epic',         label: 'Epic Scale' }
  ];

  var LANG_NAMES = {
    en: 'English', ko: 'Korean', ja: 'Japanese', fr: 'French', es: 'Spanish',
    it: 'Italian', de: 'German', hi: 'Hindi', zh: 'Chinese', ru: 'Russian',
    sv: 'Swedish', da: 'Danish', pt: 'Portuguese', pl: 'Polish', fa: 'Persian',
    cn: 'Cantonese', tr: 'Turkish', th: 'Thai', no: 'Norwegian', nl: 'Dutch'
  };

  /* DOM handles */
  var bootLoader = document.getElementById('boot-loader');
  var bootLoaderText = document.getElementById('boot-loader-text');
  var catalogMeta = document.getElementById('catalog-meta');
  var navTabs = document.getElementById('nav-tabs');
  var navSeenCount = document.getElementById('nav-seen-count');
  var navWlCount = document.getElementById('nav-wl-count');

  var omniSearch = document.getElementById('omni-search');
  var omniDropdown = document.getElementById('omni-dropdown');

  var filterRail = document.getElementById('filter-rail');
  var btnMobileFilters = document.getElementById('btn-mobile-filters');
  var btnCloseRail = document.getElementById('btn-close-rail');
  var mobileFilterBadge = document.getElementById('mobile-filter-badge');
  var mobileMatchCount = document.getElementById('mobile-match-count');
  var railActiveSummary = document.getElementById('rail-active-summary');
  var btnResetFilters = document.getElementById('btn-reset-filters');

  var seedInput = document.getElementById('seed-input');
  var seedMenu = document.getElementById('seed-menu');
  var seedTokens = document.getElementById('seed-tokens');

  var peopleInput = document.getElementById('people-input');
  var peopleMenu = document.getElementById('people-menu');
  var peopleTokens = document.getElementById('people-tokens');

  var genreChips = document.getElementById('genre-chips');
  var moodChips = document.getElementById('mood-chips');
  var aspectChips = document.getElementById('aspect-chips');

  var minRatingSlider = document.getElementById('min-rating-slider');
  var minRatingVal = document.getElementById('min-rating-val');
  var mpaaChips = document.getElementById('mpaa-chips');
  var eraPresets = document.getElementById('era-presets');
  var eraVal = document.getElementById('era-val');
  var yearMinIn = document.getElementById('year-min');
  var yearMaxIn = document.getElementById('year-max');
  var runtimeSeg = document.getElementById('runtime-seg');
  var langSelect = document.getElementById('lang-select');
  var discoverySlider = document.getElementById('discovery-slider');
  var discoveryVal = document.getElementById('discovery-val');
  var toggleWlOnly = document.getElementById('toggle-wl-only');
  var toggleIncludeSeen = document.getElementById('toggle-include-seen');

  var calBar = document.getElementById('calibration-bar');
  var calStrip = document.getElementById('cal-strip');
  var btnHideCal = document.getElementById('btn-hide-cal');
  var spotlightWrap = document.getElementById('spotlight-wrap');
  var resultsHeading = document.getElementById('results-heading');
  var resultsStats = document.getElementById('results-stats');
  var btnSurprisePick = document.getElementById('btn-surprise-pick');
  var recGrid = document.getElementById('rec-grid');
  var recMoreWrap = document.getElementById('rec-more-wrap');
  var btnRecMore = document.getElementById('btn-rec-more');
  var recEmpty = document.getElementById('rec-empty');
  var btnEmptyReset = document.getElementById('btn-empty-reset');

  var profileAddInput = document.getElementById('profile-add-input');
  var profileAddMenu = document.getElementById('profile-add-menu');
  var dnaPanel = document.getElementById('dna-panel');
  var profileSort = document.getElementById('profile-sort');
  var seenList = document.getElementById('seen-list');
  var btnExportProfile = document.getElementById('btn-export-profile');
  var inputImportProfile = document.getElementById('input-import-profile');
  var btnClearDismissed = document.getElementById('btn-clear-dismissed');

  var watchlistGrid = document.getElementById('watchlist-grid');
  var watchlistEmpty = document.getElementById('watchlist-empty');
  var btnRankWatchlist = document.getElementById('btn-rank-watchlist');

  var browseSub = document.getElementById('browse-sub');
  var browseSearch = document.getElementById('browse-search');
  var browseGenre = document.getElementById('browse-genre');
  var browseSort = document.getElementById('browse-sort');
  var browseGrid = document.getElementById('browse-grid');
  var browseMoreWrap = document.getElementById('browse-more-wrap');
  var btnBrowseMore = document.getElementById('btn-browse-more');

  var detailModal = document.getElementById('detail-modal');
  var dmClose = document.getElementById('dm-close');
  var dmContent = document.getElementById('dm-content');

  var rateModal = document.getElementById('rate-modal');
  var rmClose = document.getElementById('rm-close');
  var rmPoster = document.getElementById('rm-poster');
  var rmTitle = document.getElementById('rm-title');
  var rmMeta = document.getElementById('rm-meta');
  var rmScoreReadout = document.getElementById('rm-score-readout');
  var rmStars = document.getElementById('rm-stars');
  var rmAspects = document.getElementById('rm-aspects');
  var rmNote = document.getElementById('rm-note');
  var rmSave = document.getElementById('rm-save');
  var rmRemove = document.getElementById('rm-remove');

  var toastEl = document.getElementById('toast');

  /* Application State */
  var catalog = null;
  var activeView = 'discover';
  var calDismissed = false;
  var recLimit = 37; /* #1 spotlight + 36 grid cards */
  var lastRecOutput = null;
  var browseShown = 48;
  var toastTimer = 0;

  var filters = createDefaultFilters();

  var rateDraft = {
    movieId: -1,
    rating: 4.5,
    likes: new Set(),
    dislikes: new Set()
  };

  function createDefaultFilters() {
    return {
      seeds: [],          /* [movieId...] */
      people: [],         /* [{ type: 'person'|'studio', id, name, role }...] */
      includeGenres: [],  /* [genreId...] */
      excludeGenres: [],  /* [genreId...] */
      moods: [],          /* [moodSlug...] */
      desiredAspects: [], /* [aspectKey...] */
      minRating: 0,
      mpaa: [],           /* ['G','PG','PG-13','R','NR'] */
      yearMin: 1920,
      yearMax: 2026,
      runtime: 'any',
      language: 'any',
      discovery: 45,
      watchlistOnly: false,
      includeSeen: false
    };
  }

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatRuntime(mins) {
    if (!mins) return '';
    var h = Math.floor(mins / 60);
    var m = mins % 60;
    return h > 0 ? (h + 'h ' + m + 'm') : (m + 'm');
  }

  function formatVotes(v) {
    if (!v) return '';
    if (v >= 1000000) return (v / 1000000).toFixed(1) + 'M';
    if (v >= 1000) return Math.round(v / 1000) + 'k';
    return String(v);
  }

  function cleanOverview(ov) {
    var s = (ov || '').trim();
    if (!s) return '';
    if (/[.!?…"”]$/.test(s)) return s;
    var lastEnd = Math.max(s.lastIndexOf('. '), s.lastIndexOf('! '), s.lastIndexOf('? '));
    if (lastEnd >= 120) return s.slice(0, lastEnd + 1);
    var sp = s.lastIndexOf(' ');
    return (sp > 60 ? s.slice(0, sp) : s).replace(/[,;:\-–—]+$/, '') + '…';
  }

  function posterHtml(m, alt) {
    if (m.p) {
      return '<img src="' + esc(m.p) + '" alt="' + esc(alt || m.t) + '" loading="lazy" decoding="async" onerror="this.style.display=\'none\';this.nextElementSibling.style.display=\'flex\';">' +
        '<div class="poster-fallback" style="display:none;"><span>' + esc(m.t) + '</span><small>' + esc(m.y) + '</small></div>';
    }
    return '<div class="poster-fallback"><span>' + esc(m.t) + '</span><small>' + esc(m.y) + '</small></div>';
  }

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.classList.remove('show');
    }, 2400);
  }

  /* ---------- Navigation & Counts ---------- */
  function syncCounts() {
    var c = store.getCounts();
    navSeenCount.textContent = String(c.seen);
    navWlCount.textContent = String(c.watchlist);
  }

  function setView(viewName) {
    activeView = viewName;
    navTabs.querySelectorAll('.nav-tab').forEach(function (b) {
      b.classList.toggle('active', b.dataset.view === viewName);
    });
    ['discover', 'profile', 'watchlist', 'browse'].forEach(function (v) {
      var el = document.getElementById('view-' + v);
      if (el) el.hidden = v !== viewName;
    });
    if (viewName === 'discover') renderDiscover();
    else if (viewName === 'profile') renderProfileView();
    else if (viewName === 'watchlist') renderWatchlistView();
    else if (viewName === 'browse') renderBrowseView();
    window.scrollTo({ top: 0, behavior: 'instant' });
  }

  /* ---------- Filter Rail Building & Sync ---------- */
  function buildFilterControls() {
    /* Genre tri-state chips */
    genreChips.innerHTML = catalog.genres.map(function (g, id) {
      return '<button type="button" class="chip" data-gid="' + id + '">' + esc(g) + '</button>';
    }).join('');

    /* Mood chips */
    moodChips.innerHTML = MOOD_META.map(function (mm) {
      return '<button type="button" class="chip" data-mood="' + esc(mm.slug) + '">' + esc(mm.label) + '</button>';
    }).join('');

    /* Craft Aspect chips */
    aspectChips.innerHTML = MOVIE.ASPECTS.map(function (a) {
      return '<button type="button" class="chip" data-asp="' + esc(a.id) + '">' + esc(a.short) + '</button>';
    }).join('');

    /* Browse genre dropdown */
    browseGenre.innerHTML = '<option value="">All Genres</option>' + catalog.genres.map(function (g, id) {
      return '<option value="' + id + '">' + esc(g) + '</option>';
    }).join('');
  }

  function countActiveFilters() {
    var n = 0;
    n += filters.seeds.length + filters.people.length + filters.includeGenres.length + filters.excludeGenres.length;
    n += filters.moods.length + filters.desiredAspects.length + filters.mpaa.length;
    if (filters.minRating > 0) n++;
    if (filters.yearMin > 1920 || filters.yearMax < 2026) n++;
    if (filters.runtime !== 'any') n++;
    if (filters.language !== 'any') n++;
    if (filters.watchlistOnly) n++;
    if (filters.includeSeen) n++;
    return n;
  }

  function syncFilterUi() {
    var activeN = countActiveFilters();
    railActiveSummary.textContent = activeN > 0 ? (activeN + ' active filter' + (activeN === 1 ? '' : 's')) : 'All criteria open';
    mobileFilterBadge.hidden = activeN === 0;

    /* Seed tokens */
    seedTokens.innerHTML = filters.seeds.map(function (id) {
      var m = catalog.byId[id];
      if (!m) return '';
      return '<span class="token"><span>' + esc(m.t) + '</span><button type="button" class="token-x" data-rm-seed="' + id + '" aria-label="Remove ' + esc(m.t) + '">×</button></span>';
    }).join('');

    /* People / Studio tokens */
    peopleTokens.innerHTML = filters.people.map(function (p, idx) {
      return '<span class="token"><span class="token-role">' + esc(p.role || 'Crew') + '</span><span>' + esc(p.name) + '</span><button type="button" class="token-x" data-rm-person="' + idx + '" aria-label="Remove ' + esc(p.name) + '">×</button></span>';
    }).join('');

    /* Genres */
    var incSet = new Set(filters.includeGenres);
    var excSet = new Set(filters.excludeGenres);
    genreChips.querySelectorAll('.chip').forEach(function (el) {
      var gid = Number(el.dataset.gid);
      el.classList.toggle('inc', incSet.has(gid));
      el.classList.toggle('exc', excSet.has(gid));
    });

    /* Moods */
    var mSet = new Set(filters.moods);
    moodChips.querySelectorAll('.chip').forEach(function (el) {
      el.classList.toggle('inc', mSet.has(el.dataset.mood));
    });

    /* Desired aspects */
    var aSet = new Set(filters.desiredAspects);
    aspectChips.querySelectorAll('.chip').forEach(function (el) {
      el.classList.toggle('inc', aSet.has(el.dataset.asp));
    });

    /* Rating, MPAA, Era, Runtime, Lang, Dial, Toggles */
    minRatingSlider.value = String(filters.minRating);
    minRatingVal.textContent = filters.minRating > 0 ? (filters.minRating.toFixed(1) + '+') : 'Any';

    var mpSet = new Set(filters.mpaa);
    mpaaChips.querySelectorAll('.pill-btn').forEach(function (el) {
      el.classList.toggle('active', mpSet.has(el.dataset.mpaa));
    });

    yearMinIn.value = String(filters.yearMin);
    yearMaxIn.value = String(filters.yearMax);
    eraVal.textContent = filters.yearMin + ' – ' + filters.yearMax;
    eraPresets.querySelectorAll('.mini-pill').forEach(function (el) {
      var parts = el.dataset.era.split(',');
      el.classList.toggle('active', Number(parts[0]) === filters.yearMin && Number(parts[1]) === filters.yearMax);
    });

    runtimeSeg.querySelectorAll('.pill-btn').forEach(function (el) {
      el.classList.toggle('active', el.dataset.rt === filters.runtime);
    });

    langSelect.value = filters.language;

    discoverySlider.value = String(filters.discovery);
    if (filters.discovery <= 20) discoveryVal.textContent = 'Crowd-Pleasers';
    else if (filters.discovery <= 40) discoveryVal.textContent = 'Popular';
    else if (filters.discovery <= 60) discoveryVal.textContent = 'Balanced';
    else if (filters.discovery <= 80) discoveryVal.textContent = 'Offbeat';
    else discoveryVal.textContent = 'Hidden Gems';

    toggleWlOnly.checked = !!filters.watchlistOnly;
    toggleIncludeSeen.checked = !!filters.includeSeen;
  }

  function addSeedMovie(id) {
    id = Number(id);
    if (!catalog.byId[id]) return;
    if (filters.seeds.indexOf(id) < 0) {
      if (filters.seeds.length >= 5) filters.seeds.shift();
      filters.seeds.push(id);
    }
    syncFilterUi();
    if (activeView !== 'discover') setView('discover');
    else renderDiscover();
    showToast('Matching movies like "' + catalog.byId[id].t + '"');
  }

  function addPersonFilter(entity) {
    var exists = filters.people.some(function (p) { return p.type === entity.type && p.id === entity.id; });
    if (!exists) {
      filters.people.push({ type: entity.type, id: entity.id, name: entity.name, role: entity.role });
    }
    syncFilterUi();
    if (activeView !== 'discover') setView('discover');
    else renderDiscover();
    showToast('Filtered by ' + entity.name);
  }

  /* ---------- Render Calibration Strip ---------- */
  function renderCalibration() {
    var seenCnt = store.getCounts().seen;
    if (calDismissed || seenCnt >= 5 || !catalog.starterIds.length) {
      calBar.hidden = true;
      return;
    }
    calBar.hidden = false;
    var unseenStarters = catalog.starterIds.filter(function (id) { return !store.isSeen(id); }).slice(0, 10);
    if (!unseenStarters.length) {
      calBar.hidden = true;
      return;
    }
    calStrip.innerHTML = unseenStarters.map(function (id) {
      var m = catalog.byId[id];
      if (!m) return '';
      var stars = [1, 2, 3, 4, 5].map(function (s) {
        return '<button type="button" class="cal-star-btn" data-cal-rate="' + id + '" data-stars="' + s + '" title="Rate ' + esc(m.t) + ' ' + s + '★">★</button>';
      }).join('');
      return (
        '<div class="cal-card">' +
          '<button type="button" class="cal-poster-btn" data-open-rate="' + id + '" title="Rate & tag what you liked about ' + esc(m.t) + '">' +
            posterHtml(m) +
          '</button>' +
          '<span class="cal-card-title" title="' + esc(m.t) + '">' + esc(m.t) + '</span>' +
          '<div class="cal-stars">' + stars + '</div>' +
        '</div>'
      );
    }).join('');
  }

  /* ---------- Render #1 Top Pick Spotlight & Ranked Grid ---------- */
  function renderMovieCard(item, opts) {
    opts = opts || {};
    var m = item.movie || item;
    var matchPct = item.matchPct || 0;
    var reason = (item.reasons && item.reasons[0]) ? item.reasons[0].text : (m.genres.slice(0, 2).join(' · ') + (m.directors[0] ? (' · ' + m.directors[0]) : ''));
    var wl = store.isWatchlisted(m.id);
    var seenRec = store.getSeen(m.id);

    return (
      '<article class="movie-card" data-mid="' + m.id + '">' +
        '<div class="poster-box" data-open-detail="' + m.id + '">' +
          posterHtml(m) +
          (matchPct ? ('<span class="card-badge-tl">' + matchPct + '%</span>') : '') +
          '<span class="card-badge-tr">★ ' + m.ir.toFixed(1) + '</span>' +
        '</div>' +
        '<div class="card-body">' +
          '<h3 class="card-title" data-open-detail="' + m.id + '">' + esc(m.t) + '</h3>' +
          '<div class="card-meta">' + esc(m.y) + (m.rt ? (' · ' + formatRuntime(m.rt)) : '') + (m.mpaa !== 'NR' ? (' · ' + esc(m.mpaa)) : '') + '</div>' +
          '<div class="card-reason">' + esc(reason) + '</div>' +
          '<div class="card-actions">' +
            '<button type="button" class="card-act-btn" data-open-rate="' + m.id + '">' + (seenRec ? (seenRec.r + '★') : 'Seen') + '</button>' +
            '<button type="button" class="card-act-btn' + (wl ? ' active-wl' : '') + '" data-toggle-wl="' + m.id + '">' + (wl ? 'Saved' : '+ List') + '</button>' +
            (!opts.hideDismiss ? '<button type="button" class="card-act-btn icon-only" data-add-seed="' + m.id + '" title="Find movies similar to ' + esc(m.t) + '">≈</button>' : '') +
            (!opts.hideDismiss ? '<button type="button" class="card-act-btn icon-only" data-dismiss="' + m.id + '" title="Not interested">×</button>' : '') +
          '</div>' +
        '</div>' +
      '</article>'
    );
  }

  function renderSpotlight(top) {
    if (!top) {
      spotlightWrap.innerHTML = '';
      return;
    }
    var m = top.movie;
    var wl = store.isWatchlisted(m.id);
    var seenRec = store.getSeen(m.id);
    var bgStyle = (m.bg || m.p) ? ('background-image:url(\'' + esc(m.bg || m.p) + '\')') : '';

    var reasonsHtml = top.reasons.map(function (r) {
      return '<span class="reason-chip kind-' + esc(r.kind) + '">' + esc(r.text) + '</span>';
    }).join('');

    var bdHtml = top.breakdown.map(function (b) {
      return (
        '<div class="bd-cell">' +
          '<div class="bd-head"><span>' + esc(b.label) + '</span><strong>' + b.pct + '%</strong></div>' +
          '<div class="bd-track"><div class="bd-fill" style="width:' + b.pct + '%"></div></div>' +
        '</div>'
      );
    }).join('');

    var creditsParts = [];
    if (m.directors.length) creditsParts.push('<strong>Director:</strong> ' + esc(m.directors.join(', ')));
    if (m.cast.length) creditsParts.push('<strong>Cast:</strong> ' + esc(m.cast.slice(0, 4).join(', ')));
    if (m.composers.length) creditsParts.push('<strong>Score:</strong> ' + esc(m.composers.join(', ')));

    spotlightWrap.innerHTML =
      '<article class="spotlight" data-mid="' + m.id + '">' +
        '<div class="spot-backdrop" style="' + bgStyle + '"></div>' +
        '<div class="spot-vignette"></div>' +
        '<div class="spot-body">' +
          '<div class="spot-poster-wrap" data-open-detail="' + m.id + '">' + posterHtml(m) + '</div>' +
          '<div class="spot-copy">' +
            '<div class="spot-top-row">' +
              '<span class="eyebrow">' + (filters.watchlistOnly ? '#1 Pick From Your Watchlist' : '#1 Next Watch For You') + '</span>' +
              '<span class="match-badge">' + top.matchPct + '% Match</span>' +
            '</div>' +
            '<h2 class="spot-title" data-open-detail="' + m.id + '">' + esc(m.t) + '</h2>' +
            (m.tl ? ('<p class="spot-tagline">“' + esc(m.tl) + '”</p>') : '') +
            '<div class="meta-strip">' +
              '<span>' + esc(m.y) + '</span>' +
              (m.rt ? ('<span>· ' + formatRuntime(m.rt) + '</span>') : '') +
              (m.mpaa !== 'NR' ? ('<span class="meta-pill">' + esc(m.mpaa) + '</span>') : '') +
              '<span class="imdb-chip">IMDb ' + m.ir.toFixed(1) + ' (' + formatVotes(m.iv) + ')</span>' +
              (m.mc ? ('<span class="meta-pill">Metacritic ' + m.mc + '</span>') : '') +
              '<span>· ' + esc(m.genres.slice(0, 3).join(', ')) + '</span>' +
            '</div>' +
            '<p class="spot-overview">' + esc(cleanOverview(m.ov)) + '</p>' +
            (creditsParts.length ? ('<div class="spot-credits">' + creditsParts.join(' &nbsp;·&nbsp; ') + '</div>') : '') +
            '<div class="reason-row">' + reasonsHtml + '</div>' +
            '<div class="breakdown-grid">' + bdHtml + '</div>' +
            '<div class="spot-actions">' +
              '<button type="button" class="btn btn-primary" data-open-detail="' + m.id + '">Inspect Film</button>' +
              '<button type="button" class="btn btn-subtle" data-open-rate="' + m.id + '">' + (seenRec ? ('Rated ' + seenRec.r + '★ · Edit') : 'Mark Seen & Rate') + '</button>' +
              '<button type="button" class="btn btn-subtle' + (wl ? ' active-wl' : '') + '" data-toggle-wl="' + m.id + '">' + (wl ? '✓ On Watchlist' : '+ Want to See') + '</button>' +
              '<button type="button" class="btn btn-ghost" data-add-seed="' + m.id + '">More Like This</button>' +
              '<button type="button" class="btn btn-ghost danger" data-dismiss="' + m.id + '">Not Interested</button>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</article>';
  }

  function renderDiscover() {
    if (!catalog) return;
    renderCalibration();

    var out = engine.recommend(catalog, store.getData(), filters, recLimit);
    lastRecOutput = out;

    var countTxt = out.totalMatched.toLocaleString() + ' matching films · ' + out.elapsedMs + 'ms';
    resultsStats.textContent = countTxt;
    mobileMatchCount.textContent = out.totalMatched.toLocaleString() + ' matches';

    if (filters.watchlistOnly) {
      resultsHeading.textContent = 'Ranked From Your Watchlist';
    } else if (filters.seeds.length > 0) {
      var names = filters.seeds.slice(0, 2).map(function (id) { return catalog.byId[id].t; }).join(' + ');
      resultsHeading.textContent = 'Closest Matches To ' + names;
    } else if (out.hasPersonalSignals) {
      resultsHeading.textContent = 'Tailored For Your Taste';
    } else {
      resultsHeading.textContent = 'Top Acclaimed Picks';
    }

    if (out.results.length === 0) {
      spotlightWrap.innerHTML = '';
      recGrid.innerHTML = '';
      recMoreWrap.hidden = true;
      recEmpty.hidden = false;
      return;
    }

    recEmpty.hidden = true;
    renderSpotlight(out.results[0]);

    var rest = out.results.slice(1);
    recGrid.innerHTML = rest.map(function (item) { return renderMovieCard(item); }).join('');
    recMoreWrap.hidden = out.results.length >= out.totalMatched || recLimit >= 180;
  }

  /* ---------- Render My Ratings & Cinema DNA View ---------- */
  function renderProfileView() {
    if (!catalog) return;
    var out = engine.recommend(catalog, store.getData(), createDefaultFilters(), 10);
    var ts = out.tasteSummary;
    var data = store.getData();

    /* DNA summary cards */
    var aspectMax = Math.max(0.5, ts.topAspects.length ? Math.abs(ts.topAspects[0].val) : 1);
    var aspBars = ts.topAspects.slice(0, 5).map(function (a) {
      var pct = Math.max(12, Math.min(100, Math.round((Math.max(0, a.val) / aspectMax) * 100)));
      return '<div class="dna-bar-row"><span>' + esc(a.label) + '</span><div class="bd-track"><div class="bd-fill" style="width:' + pct + '%"></div></div></div>';
    }).join('');

    var genChips = ts.topGenres.length
      ? ts.topGenres.map(function (g) {
          return '<button type="button" class="person-link" data-quick-genre="' + g.id + '">' + esc(g.name) + '</button>';
        }).join('')
      : '<span class="fg-hint">Rate 2+ movies to reveal your top genres.</span>';

    var pplChips = ts.topPeople.length
      ? ts.topPeople.map(function (p) {
          return '<button type="button" class="person-link" data-jump-person="' + p.id + '">' + esc(p.name) + '</button>';
        }).join('')
      : '<span class="fg-hint">Rate movies & tag aspects to discover your favorite directors, actors & composers.</span>';

    dnaPanel.innerHTML =
      '<div class="dna-card">' +
        '<h3>Your Viewing Stats</h3>' +
        '<div class="dna-big-stats">' +
          '<div><div class="dna-stat-num">' + ts.seenCount + '</div><div class="dna-stat-lbl">Films Rated</div></div>' +
          '<div><div class="dna-stat-num">' + (ts.seenCount ? (ts.avgRating.toFixed(1) + '★') : '—') + '</div><div class="dna-stat-lbl">Avg Rating</div></div>' +
          '<div><div class="dna-stat-num">' + data.watchlist.length + '</div><div class="dna-stat-lbl">Watchlist</div></div>' +
        '</div>' +
        '<div class="person-links">' + genChips + '</div>' +
      '</div>' +
      '<div class="dna-card">' +
        '<h3>Craft Priorities Learned</h3>' +
        (ts.seenCount ? ('<div class="dna-bars">' + aspBars + '</div>') : '<span class="fg-hint">Tag what you loved (Story, Score, Cinematography, Twists…) when rating a movie.</span>') +
      '</div>' +
      '<div class="dna-card">' +
        '<h3>Top Filmmakers &amp; Cast</h3>' +
        '<div class="person-links">' + pplChips + '</div>' +
      '</div>';

    /* Watched list */
    var entries = Object.keys(data.seen).map(function (idStr) {
      return { id: Number(idStr), movie: catalog.byId[Number(idStr)], rec: data.seen[idStr] };
    }).filter(function (x) { return !!x.movie; });

    var sortMode = profileSort.value;
    entries.sort(function (a, b) {
      if (sortMode === 'rating-desc') return (b.rec.r - a.rec.r) || (b.rec.ts - a.rec.ts);
      if (sortMode === 'rating-asc') return (a.rec.r - b.rec.r) || (b.rec.ts - a.rec.ts);
      if (sortMode === 'title') return a.movie.t.localeCompare(b.movie.t);
      return (b.rec.ts || 0) - (a.rec.ts || 0);
    });

    if (!entries.length) {
      seenList.innerHTML = '<div class="empty-state" style="grid-column:1/-1;"><h3>No watched movies logged yet</h3><p>Use the search bar above to log movies you\'ve seen, rate them, and tell us what you loved about them.</p></div>';
      return;
    }

    seenList.innerHTML = entries.map(function (e) {
      var m = e.movie;
      var tags = [];
      (e.rec.likes || []).forEach(function (k) {
        tags.push('<span class="tag-pill like">+ ' + esc(engine.ASPECT_LABELS[k] || k) + '</span>');
      });
      (e.rec.dislikes || []).forEach(function (k) {
        tags.push('<span class="tag-pill dislike">− ' + esc(engine.ASPECT_LABELS[k] || k) + '</span>');
      });
      return (
        '<article class="seen-card">' +
          '<img class="seen-poster" src="' + esc(m.p) + '" alt="' + esc(m.t) + '" data-open-detail="' + m.id + '">' +
          '<div class="seen-info">' +
            '<div class="seen-top">' +
              '<span class="seen-title" data-open-detail="' + m.id + '">' + esc(m.t) + ' <small style="color:var(--ink-muted);font-weight:500;">(' + esc(m.y) + ')</small></span>' +
              '<span class="seen-stars">' + e.rec.r.toFixed(1) + ' ★</span>' +
            '</div>' +
            (tags.length ? ('<div class="seen-tags">' + tags.join('') + '</div>') : '') +
            (e.rec.note ? ('<p class="seen-note">“' + esc(e.rec.note) + '”</p>') : '') +
            '<div class="seen-actions">' +
              '<button type="button" class="text-btn" data-open-rate="' + m.id + '">Edit Rating</button>' +
              '<button type="button" class="text-btn" data-add-seed="' + m.id + '">Find Similar</button>' +
              '<button type="button" class="text-btn" style="color:var(--ink-muted)" data-rm-seen="' + m.id + '">Remove</button>' +
            '</div>' +
          '</div>' +
        '</article>'
      );
    }).join('');
  }

  /* ---------- Render Watchlist View ---------- */
  function renderWatchlistView() {
    if (!catalog) return;
    var wl = store.getData().watchlist;
    if (!wl.length) {
      watchlistGrid.innerHTML = '';
      watchlistEmpty.hidden = false;
      btnRankWatchlist.disabled = true;
      return;
    }
    watchlistEmpty.hidden = true;
    btnRankWatchlist.disabled = false;
    var items = wl.map(function (id) { return catalog.byId[id]; }).filter(Boolean);
    watchlistGrid.innerHTML = items.map(function (m) {
      return renderMovieCard({ movie: m, reasons: [] }, { hideDismiss: true });
    }).join('');
  }

  /* ---------- Render Browse Archive View ---------- */
  function renderBrowseView() {
    if (!catalog) return;
    var q = (browseSearch.value || '').trim().toLowerCase();
    var gid = browseGenre.value === '' ? -1 : Number(browseGenre.value);
    var sortBy = browseSort.value;

    var list = catalog.movies.filter(function (m) {
      if (gid >= 0 && !m.gSet.has(gid)) return false;
      if (q && m.searchTitle.indexOf(q) < 0 && m.searchPeople.indexOf(q) < 0) return false;
      return true;
    });

    if (sortBy === 'imdb') list.sort(function (a, b) { return (b.ir - a.ir) || (b.iv - a.iv); });
    else if (sortBy === 'votes') list.sort(function (a, b) { return b.iv - a.iv; });
    else if (sortBy === 'newest') list.sort(function (a, b) { return (b.y - a.y) || (b.iv - a.iv); });
    else if (sortBy === 'gems') {
      list = list.filter(function (m) { return m.iv < 180000 && m.ir >= 7.3; });
      list.sort(function (a, b) { return (b.ir - a.ir) || (a.iv - b.iv); });
    } else if (sortBy === 'short') {
      list = list.filter(function (m) { return m.rt >= 60 && m.rt <= 105; });
      list.sort(function (a, b) { return b.bq - a.bq; });
    } else {
      list.sort(function (a, b) { return b.bq - a.bq; });
    }

    browseSub.textContent = list.length.toLocaleString() + ' films matching archive view · sorted by ' + browseSort.options[browseSort.selectedIndex].text;
    var slice = list.slice(0, browseShown);
    browseGrid.innerHTML = slice.map(function (m) {
      return renderMovieCard({ movie: m, reasons: [] }, { hideDismiss: true });
    }).join('');
    browseMoreWrap.hidden = slice.length >= list.length;
  }

  /* ---------- Movie Detail Modal ---------- */
  function openDetailModal(movieId) {
    var m = catalog.byId[Number(movieId)];
    if (!m) return;
    var wl = store.isWatchlisted(m.id);
    var seenRec = store.getSeen(m.id);
    var sim = engine.findSimilarMovies(catalog, m.id, 6);
    var bgStyle = (m.bg || m.p) ? ('background-image:url(\'' + esc(m.bg || m.p) + '\')') : '';

    function personButtons(ids, type, role) {
      return ids.map(function (id) {
        var name = type === 'studio' ? catalog.studios[id] : catalog.people[id];
        return '<button type="button" class="person-link" data-pick-entity-type="' + type + '" data-pick-entity-id="' + id + '" data-pick-entity-role="' + esc(role) + '">' + esc(name) + '</button>';
      }).join('');
    }

    var craftTop = [];
    for (var ai = 0; ai < 12; ai++) {
      craftTop.push({ label: engine.ASPECT_LABELS[engine.ASPECT_KEYS[ai]], pct: Math.round(m.asp[ai] * 100) });
    }
    craftTop.sort(function (a, b) { return b.pct - a.pct; });

    var craftHtml = craftTop.slice(0, 6).map(function (c) {
      return (
        '<div class="bd-cell">' +
          '<div class="bd-head"><span>' + esc(c.label) + '</span><strong>' + c.pct + '</strong></div>' +
          '<div class="bd-track"><div class="bd-fill" style="width:' + c.pct + '%"></div></div>' +
        '</div>'
      );
    }).join('');

    var simHtml = sim.map(function (s) {
      return (
        '<button type="button" class="sim-card" data-open-detail="' + s.movie.id + '">' +
          '<img src="' + esc(s.movie.p) + '" alt="' + esc(s.movie.t) + '" loading="lazy">' +
          '<span class="sim-title">' + esc(s.movie.t) + '</span>' +
          '<span class="sim-sub">' + s.matchPct + '% · ★ ' + s.movie.ir.toFixed(1) + '</span>' +
        '</button>'
      );
    }).join('');

    var langName = LANG_NAMES[m.lang] || m.lang.toUpperCase();

    dmContent.innerHTML =
      '<div class="dm-hero">' +
        '<div class="spot-backdrop" style="' + bgStyle + '"></div>' +
        '<div class="spot-vignette"></div>' +
        '<div class="dm-grid">' +
          '<img class="dm-poster" src="' + esc(m.p) + '" alt="' + esc(m.t) + '">' +
          '<div class="spot-copy">' +
            '<h2 class="spot-title" id="dm-title">' + esc(m.t) + '</h2>' +
            (m.tl ? ('<p class="spot-tagline">“' + esc(m.tl) + '”</p>') : '') +
            '<div class="meta-strip">' +
              '<span>' + esc(m.y) + '</span>' +
              (m.rt ? ('<span>· ' + formatRuntime(m.rt) + '</span>') : '') +
              (m.mpaa !== 'NR' ? ('<span class="meta-pill">' + esc(m.mpaa) + '</span>') : '') +
              '<span>· ' + esc(langName) + '</span>' +
              '<span class="imdb-chip">IMDb ' + m.ir.toFixed(1) + ' (' + formatVotes(m.iv) + ')</span>' +
              (m.mc ? ('<span class="meta-pill">Metacritic ' + m.mc + '</span>') : '') +
            '</div>' +
            '<div class="reason-row">' +
              m.genres.map(function (g) { return '<span class="reason-chip">' + esc(g) + '</span>'; }).join('') +
            '</div>' +
            '<p class="spot-overview">' + esc(cleanOverview(m.ov)) + '</p>' +
            '<div class="spot-actions">' +
              '<button type="button" class="btn btn-primary" data-open-rate="' + m.id + '">' + (seenRec ? ('Your Rating: ' + seenRec.r + '★ · Edit') : 'Mark Seen & Rate') + '</button>' +
              '<button type="button" class="btn btn-subtle' + (wl ? ' active-wl' : '') + '" data-toggle-wl="' + m.id + '">' + (wl ? '✓ On Watchlist' : '+ Want to See') + '</button>' +
              '<button type="button" class="btn btn-subtle" data-add-seed="' + m.id + '">Find Movies Like This</button>' +
              (m.tc ? ('<a class="btn btn-ghost" href="https://www.imdb.com/title/' + esc(m.tc) + '/" target="_blank" rel="noopener">IMDb ↗</a>') : '') +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div>' +
      '<div class="dm-body">' +
        '<div>' +
          '<h3 class="fg-label" style="margin:0 0 10px;">Film Craft DNA</h3>' +
          '<div class="breakdown-grid" style="grid-template-columns:repeat(auto-fit,minmax(130px,1fr));">' + craftHtml + '</div>' +
        '</div>' +
        '<div class="credits-grid">' +
          (m.d.length ? ('<div class="credit-block"><h4>Directed By (click to filter)</h4><div class="person-links">' + personButtons(m.d, 'person', 'Director') + '</div></div>') : '') +
          (m.c.length ? ('<div class="credit-block"><h4>Starring</h4><div class="person-links">' + personButtons(m.c.slice(0, 6), 'person', 'Actor') + '</div></div>') : '') +
          (m.cp.length ? ('<div class="credit-block"><h4>Music &amp; Score</h4><div class="person-links">' + personButtons(m.cp, 'person', 'Composer') + '</div></div>') : '') +
          (m.dp.length ? ('<div class="credit-block"><h4>Cinematography</h4><div class="person-links">' + personButtons(m.dp, 'person', 'Cinematographer') + '</div></div>') : '') +
          (m.w.length ? ('<div class="credit-block"><h4>Written By</h4><div class="person-links">' + personButtons(m.w.slice(0, 3), 'person', 'Writer') + '</div></div>') : '') +
          (m.st.length ? ('<div class="credit-block"><h4>Studios</h4><div class="person-links">' + personButtons(m.st, 'studio', 'Studio') + '</div></div>') : '') +
        '</div>' +
        '<div>' +
          '<h3 class="fg-label" style="margin:0 0 12px;">6 Closest Matches To ' + esc(m.t) + '</h3>' +
          '<div class="similar-strip">' + simHtml + '</div>' +
        '</div>' +
      '</div>';

    detailModal.hidden = false;
  }

  /* ---------- Quick Rate & "What You Liked" Modal ---------- */
  function openRateModal(movieId, presetRating) {
    var m = catalog.byId[Number(movieId)];
    if (!m) return;
    var existing = store.getSeen(m.id);

    rateDraft.movieId = m.id;
    rateDraft.rating = typeof presetRating === 'number' ? presetRating : (existing ? existing.r : 4.5);
    rateDraft.likes = new Set(existing ? (existing.likes || []) : []);
    rateDraft.dislikes = new Set(existing ? (existing.dislikes || []) : []);

    rmPoster.src = m.p || '';
    rmPoster.alt = m.t;
    rmTitle.textContent = m.t;
    rmMeta.textContent = m.y + (m.directors[0] ? (' · Dir. ' + m.directors[0]) : '') + ' · IMDb ' + m.ir.toFixed(1);
    rmNote.value = existing ? (existing.note || '') : '';
    rmRemove.hidden = !existing;

    renderRateModalControls();
    rateModal.hidden = false;
  }

  function renderRateModalControls() {
    rmScoreReadout.textContent = rateDraft.rating.toFixed(1) + ' ★';
    var vals = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0];
    rmStars.innerHTML = vals.map(function (v) {
      return '<button type="button" class="star-pill' + (v === rateDraft.rating ? ' active' : '') + '" data-pick-star="' + v + '">' + v.toFixed(1) + '★</button>';
    }).join('');

    rmAspects.innerHTML = MOVIE.ASPECTS.map(function (a) {
      var cls = 'chip';
      var prefix = '';
      if (rateDraft.likes.has(a.id)) { cls += ' inc'; prefix = '+ '; }
      else if (rateDraft.dislikes.has(a.id)) { cls += ' exc'; prefix = '− '; }
      return '<button type="button" class="' + cls + '" data-rate-asp="' + esc(a.id) + '">' + prefix + esc(a.label) + '</button>';
    }).join('');
  }

  /* ---------- Typeahead Dropdown Renderers ---------- */
  function renderOmniResults(q) {
    if (!q.trim()) {
      omniDropdown.hidden = true;
      return;
    }
    var res = engine.searchCatalog(catalog, q, { maxMovies: 6, maxEntities: 5 });
    if (!res.movies.length && !res.entities.length) {
      omniDropdown.innerHTML = '<div class="dd-section-label">No matches found for "' + esc(q) + '"</div>';
      omniDropdown.hidden = false;
      return;
    }
    var html = '';
    if (res.movies.length) {
      html += '<div class="dd-section-label">Movies</div>';
      html += res.movies.map(function (m) {
        return (
          '<div class="dd-item" data-open-detail="' + m.id + '">' +
            '<img class="dd-thumb" src="' + esc(m.p) + '" alt="">' +
            '<div class="dd-copy">' +
              '<span class="dd-title">' + esc(m.t) + ' (' + esc(m.y) + ')</span>' +
              '<span class="dd-sub">★ ' + m.ir.toFixed(1) + ' · ' + esc(m.genres.slice(0, 2).join(', ')) + (m.directors[0] ? (' · ' + esc(m.directors[0])) : '') + '</span>' +
            '</div>' +
            '<div class="dd-quick-actions">' +
              '<button type="button" class="dd-mini-btn" data-open-rate="' + m.id + '">Rate</button>' +
              '<button type="button" class="dd-mini-btn" data-add-seed="' + m.id + '">Similar</button>' +
            '</div>' +
          '</div>'
        );
      }).join('');
    }
    if (res.entities.length) {
      html += '<div class="dd-section-label">Directors, Actors, Composers &amp; Studios</div>';
      html += res.entities.map(function (e) {
        return (
          '<button type="button" class="dd-item" data-pick-entity-type="' + esc(e.type) + '" data-pick-entity-id="' + e.id + '" data-pick-entity-role="' + esc(e.role) + '">' +
            '<div class="dd-copy">' +
              '<span class="dd-title">' + esc(e.name) + '</span>' +
              '<span class="dd-sub">' + e.count + ' film' + (e.count === 1 ? '' : 's') + ' in archive</span>' +
            '</div>' +
            '<span class="dd-entity-badge">' + esc(e.role) + '</span>' +
          '</button>'
        );
      }).join('');
    }
    omniDropdown.innerHTML = html;
    omniDropdown.hidden = false;
  }

  function renderMovieTypeahead(menuEl, q, actionAttr) {
    if (!q.trim()) { menuEl.hidden = true; return; }
    var res = engine.searchCatalog(catalog, q, { maxMovies: 7, maxEntities: 0 });
    if (!res.movies.length) {
      menuEl.innerHTML = '<div class="dd-section-label">No matching films</div>';
      menuEl.hidden = false;
      return;
    }
    menuEl.innerHTML = res.movies.map(function (m) {
      return (
        '<button type="button" class="dd-item" data-' + actionAttr + '="' + m.id + '">' +
          '<img class="dd-thumb" src="' + esc(m.p) + '" alt="">' +
          '<div class="dd-copy">' +
            '<span class="dd-title">' + esc(m.t) + ' (' + esc(m.y) + ')</span>' +
            '<span class="dd-sub">★ ' + m.ir.toFixed(1) + ' · ' + esc(m.directors[0] || m.genres[0] || '') + '</span>' +
          '</div>' +
        '</button>'
      );
    }).join('');
    menuEl.hidden = false;
  }

  function renderPeopleTypeahead(q) {
    if (!q.trim()) { peopleMenu.hidden = true; return; }
    var res = engine.searchCatalog(catalog, q, { maxMovies: 0, maxEntities: 8 });
    if (!res.entities.length) {
      peopleMenu.innerHTML = '<div class="dd-section-label">No matching person or studio</div>';
      peopleMenu.hidden = false;
      return;
    }
    peopleMenu.innerHTML = res.entities.map(function (e) {
      return (
        '<button type="button" class="dd-item" data-pick-entity-type="' + esc(e.type) + '" data-pick-entity-id="' + e.id + '" data-pick-entity-role="' + esc(e.role) + '">' +
          '<div class="dd-copy">' +
            '<span class="dd-title">' + esc(e.name) + '</span>' +
            '<span class="dd-sub">' + e.count + ' films</span>' +
          '</div>' +
          '<span class="dd-entity-badge">' + esc(e.role) + '</span>' +
        '</button>'
      );
    }).join('');
    peopleMenu.hidden = false;
  }

  /* ---------- Event Delegation & Controls ---------- */
  document.addEventListener('click', function (e) {
    /* Close open search menus when clicking outside */
    if (!omniDropdown.hidden && !document.getElementById('omni-search-wrap').contains(e.target)) {
      omniDropdown.hidden = true;
    }
    if (!seedMenu.hidden && !seedInput.parentElement.contains(e.target)) seedMenu.hidden = true;
    if (!peopleMenu.hidden && !peopleInput.parentElement.contains(e.target)) peopleMenu.hidden = true;
    if (!profileAddMenu.hidden && !profileAddInput.parentElement.contains(e.target)) profileAddMenu.hidden = true;

    /* Quick Calibration Star */
    var calStar = e.target.closest('[data-cal-rate]');
    if (calStar) {
      var cid = Number(calStar.dataset.calRate);
      var st = Number(calStar.dataset.stars);
      store.setSeen(cid, st, [], [], '');
      showToast('Rated "' + catalog.byId[cid].t + '" ' + st + '★ — recommendations updated');
      return;
    }

    /* Quick Rate button */
    var rateBtn = e.target.closest('[data-open-rate]');
    if (rateBtn) {
      e.stopPropagation();
      omniDropdown.hidden = true;
      profileAddMenu.hidden = true;
      profileAddInput.value = '';
      openRateModal(Number(rateBtn.dataset.openRate));
      return;
    }

    /* Add Seed button */
    var seedBtn = e.target.closest('[data-add-seed]');
    if (seedBtn) {
      e.stopPropagation();
      omniDropdown.hidden = true;
      seedMenu.hidden = true;
      seedInput.value = '';
      detailModal.hidden = true;
      addSeedMovie(Number(seedBtn.dataset.addSeed));
      return;
    }

    /* Remove Seed token */
    var rmSeed = e.target.closest('[data-rm-seed]');
    if (rmSeed) {
      var sid = Number(rmSeed.dataset.rmSeed);
      filters.seeds = filters.seeds.filter(function (x) { return x !== sid; });
      syncFilterUi();
      renderDiscover();
      return;
    }

    /* Remove Person token */
    var rmPerson = e.target.closest('[data-rm-person]');
    if (rmPerson) {
      filters.people.splice(Number(rmPerson.dataset.rmPerson), 1);
      syncFilterUi();
      renderDiscover();
      return;
    }

    /* Pick Person or Studio entity (from search, detail modal, or typeahead) */
    var entBtn = e.target.closest('[data-pick-entity-id]');
    if (entBtn) {
      e.stopPropagation();
      var etype = entBtn.dataset.pickEntityType;
      var eid = Number(entBtn.dataset.pickEntityId);
      var erole = entBtn.dataset.pickEntityRole || 'Crew';
      var ename = etype === 'studio' ? catalog.studios[eid] : catalog.people[eid];
      omniDropdown.hidden = true;
      peopleMenu.hidden = true;
      peopleInput.value = '';
      detailModal.hidden = true;
      addPersonFilter({ type: etype, id: eid, name: ename, role: erole });
      return;
    }

    /* Jump from Profile DNA person / genre chip */
    var jpBtn = e.target.closest('[data-jump-person]');
    if (jpBtn) {
      var pid = Number(jpBtn.dataset.jumpPerson);
      addPersonFilter({ type: 'person', id: pid, name: catalog.people[pid], role: 'Favorite' });
      return;
    }
    var qgBtn = e.target.closest('[data-quick-genre]');
    if (qgBtn) {
      var gid = Number(qgBtn.dataset.quickGenre);
      if (filters.includeGenres.indexOf(gid) < 0) filters.includeGenres.push(gid);
      syncFilterUi();
      setView('discover');
      return;
    }

    /* Toggle Watchlist */
    var wlBtn = e.target.closest('[data-toggle-wl]');
    if (wlBtn) {
      e.stopPropagation();
      var wid = Number(wlBtn.dataset.toggleWl);
      var added = store.toggleWatchlist(wid);
      showToast(added ? ('Added "' + catalog.byId[wid].t + '" to Watchlist') : 'Removed from Watchlist');
      if (!detailModal.hidden) openDetailModal(wid);
      return;
    }

    /* Dismiss ("Not Interested") */
    var disBtn = e.target.closest('[data-dismiss]');
    if (disBtn) {
      e.stopPropagation();
      var did = Number(disBtn.dataset.dismiss);
      store.dismiss(did);
      showToast('Hidden "' + catalog.byId[did].t + '" — updating picks');
      return;
    }

    /* Remove Seen */
    var rmSeen = e.target.closest('[data-rm-seen]');
    if (rmSeen) {
      store.removeSeen(Number(rmSeen.dataset.rmSeen));
      showToast('Removed from watched list');
      return;
    }

    /* Open Detail Modal */
    var detBtn = e.target.closest('[data-open-detail]');
    if (detBtn) {
      omniDropdown.hidden = true;
      openDetailModal(Number(detBtn.dataset.openDetail));
      return;
    }
  });

  /* Nav tabs */
  navTabs.addEventListener('click', function (e) {
    var tab = e.target.closest('[data-view]');
    if (tab) setView(tab.dataset.view);
  });
  document.getElementById('brand-home').addEventListener('click', function (e) {
    e.preventDefault();
    setView('discover');
  });

  /* Search inputs */
  omniSearch.addEventListener('input', function () { renderOmniResults(omniSearch.value); });
  omniSearch.addEventListener('focus', function () { if (omniSearch.value.trim()) renderOmniResults(omniSearch.value); });

  seedInput.addEventListener('input', function () { renderMovieTypeahead(seedMenu, seedInput.value, 'add-seed'); });
  peopleInput.addEventListener('input', function () { renderPeopleTypeahead(peopleInput.value); });
  profileAddInput.addEventListener('input', function () { renderMovieTypeahead(profileAddMenu, profileAddInput.value, 'open-rate'); });

  /* Tri-state Genres: neutral -> include -> exclude -> neutral */
  genreChips.addEventListener('click', function (e) {
    var b = e.target.closest('[data-gid]');
    if (!b) return;
    var gid = Number(b.dataset.gid);
    var iIdx = filters.includeGenres.indexOf(gid);
    var eIdx = filters.excludeGenres.indexOf(gid);
    if (iIdx < 0 && eIdx < 0) {
      filters.includeGenres.push(gid);
    } else if (iIdx >= 0) {
      filters.includeGenres.splice(iIdx, 1);
      filters.excludeGenres.push(gid);
    } else {
      filters.excludeGenres.splice(eIdx, 1);
    }
    syncFilterUi();
    renderDiscover();
  });

  /* Moods */
  moodChips.addEventListener('click', function (e) {
    var b = e.target.closest('[data-mood]');
    if (!b) return;
    var slug = b.dataset.mood;
    var idx = filters.moods.indexOf(slug);
    if (idx >= 0) filters.moods.splice(idx, 1);
    else filters.moods.push(slug);
    syncFilterUi();
    renderDiscover();
  });

  /* Desired Craft Aspects */
  aspectChips.addEventListener('click', function (e) {
    var b = e.target.closest('[data-asp]');
    if (!b) return;
    var key = b.dataset.asp;
    var idx = filters.desiredAspects.indexOf(key);
    if (idx >= 0) filters.desiredAspects.splice(idx, 1);
    else filters.desiredAspects.push(key);
    syncFilterUi();
    renderDiscover();
  });

  /* Rating, MPAA, Era, Runtime, Language, Discovery, Toggles */
  minRatingSlider.addEventListener('input', function () {
    filters.minRating = Number(minRatingSlider.value) || 0;
    syncFilterUi();
    renderDiscover();
  });

  mpaaChips.addEventListener('click', function (e) {
    var b = e.target.closest('[data-mpaa]');
    if (!b) return;
    var v = b.dataset.mpaa;
    var idx = filters.mpaa.indexOf(v);
    if (idx >= 0) filters.mpaa.splice(idx, 1);
    else filters.mpaa.push(v);
    syncFilterUi();
    renderDiscover();
  });

  eraPresets.addEventListener('click', function (e) {
    var b = e.target.closest('[data-era]');
    if (!b) return;
    var parts = b.dataset.era.split(',');
    filters.yearMin = Number(parts[0]);
    filters.yearMax = Number(parts[1]);
    syncFilterUi();
    renderDiscover();
  });

  function onYearInput() {
    var lo = Math.max(1920, Math.min(2026, Number(yearMinIn.value) || 1920));
    var hi = Math.max(1920, Math.min(2026, Number(yearMaxIn.value) || 2026));
    if (lo > hi) { var tmp = lo; lo = hi; hi = tmp; }
    filters.yearMin = lo;
    filters.yearMax = hi;
    syncFilterUi();
    renderDiscover();
  }
  yearMinIn.addEventListener('change', onYearInput);
  yearMaxIn.addEventListener('change', onYearInput);

  runtimeSeg.addEventListener('click', function (e) {
    var b = e.target.closest('[data-rt]');
    if (!b) return;
    filters.runtime = b.dataset.rt;
    syncFilterUi();
    renderDiscover();
  });

  langSelect.addEventListener('change', function () {
    filters.language = langSelect.value;
    syncFilterUi();
    renderDiscover();
  });

  discoverySlider.addEventListener('input', function () {
    filters.discovery = Number(discoverySlider.value);
    syncFilterUi();
    renderDiscover();
  });

  toggleWlOnly.addEventListener('change', function () {
    filters.watchlistOnly = toggleWlOnly.checked;
    syncFilterUi();
    renderDiscover();
  });

  toggleIncludeSeen.addEventListener('change', function () {
    filters.includeSeen = toggleIncludeSeen.checked;
    syncFilterUi();
    renderDiscover();
  });

  function resetAllFilters() {
    filters = createDefaultFilters();
    recLimit = 37;
    syncFilterUi();
    renderDiscover();
  }
  btnResetFilters.addEventListener('click', resetAllFilters);
  btnEmptyReset.addEventListener('click', resetAllFilters);

  /* Mobile filter rail toggle */
  btnMobileFilters.addEventListener('click', function () { filterRail.classList.add('mobile-open'); });
  btnCloseRail.addEventListener('click', function () { filterRail.classList.remove('mobile-open'); });

  btnHideCal.addEventListener('click', function () {
    calDismissed = true;
    calBar.hidden = true;
  });

  btnRecMore.addEventListener('click', function () {
    recLimit += 36;
    renderDiscover();
  });

  btnSurprisePick.addEventListener('click', function () {
    if (!lastRecOutput || !lastRecOutput.results.length) return;
    var pool = lastRecOutput.results.slice(0, Math.min(20, lastRecOutput.results.length));
    var pick = pool[Math.floor(Math.random() * pool.length)];
    openDetailModal(pick.movie.id);
  });

  /* Watchlist rank button */
  btnRankWatchlist.addEventListener('click', function () {
    filters.watchlistOnly = true;
    syncFilterUi();
    setView('discover');
    showToast('Ranking your Watchlist for tonight');
  });

  /* Profile actions */
  profileSort.addEventListener('change', renderProfileView);
  btnExportProfile.addEventListener('click', function () {
    var blob = new Blob([store.exportJson()], { type: 'application/json' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'movie-taste-profile.json';
    a.click();
    showToast('Exported your Cinema DNA profile');
  });
  inputImportProfile.addEventListener('change', function () {
    var file = inputImportProfile.files && inputImportProfile.files[0];
    if (!file) return;
    var fr = new FileReader();
    fr.onload = function () {
      try {
        store.importJson(fr.result);
        showToast('Imported your movie profile!');
      } catch (err) {
        showToast('Could not read profile JSON');
      }
    };
    fr.readAsText(file);
    inputImportProfile.value = '';
  });
  btnClearDismissed.addEventListener('click', function () {
    store.clearDismissed();
    showToast('Restored all dismissed movies');
  });

  /* Browse controls */
  browseSearch.addEventListener('input', function () { browseShown = 48; renderBrowseView(); });
  browseGenre.addEventListener('change', function () { browseShown = 48; renderBrowseView(); });
  browseSort.addEventListener('change', function () { browseShown = 48; renderBrowseView(); });
  btnBrowseMore.addEventListener('click', function () { browseShown += 48; renderBrowseView(); });

  /* Detail & Rate Modal Controls */
  dmClose.addEventListener('click', function () { detailModal.hidden = true; });
  detailModal.addEventListener('click', function (e) { if (e.target === detailModal) detailModal.hidden = true; });

  rmClose.addEventListener('click', function () { rateModal.hidden = true; });
  rateModal.addEventListener('click', function (e) { if (e.target === rateModal) rateModal.hidden = true; });

  rmStars.addEventListener('click', function (e) {
    var b = e.target.closest('[data-pick-star]');
    if (!b) return;
    rateDraft.rating = Number(b.dataset.pickStar);
    renderRateModalControls();
  });

  /* Tri-state aspect picker inside Rate modal: neutral -> liked -> disliked -> neutral */
  rmAspects.addEventListener('click', function (e) {
    var b = e.target.closest('[data-rate-asp]');
    if (!b) return;
    var key = b.dataset.rateAsp;
    if (!rateDraft.likes.has(key) && !rateDraft.dislikes.has(key)) {
      rateDraft.likes.add(key);
    } else if (rateDraft.likes.has(key)) {
      rateDraft.likes.delete(key);
      rateDraft.dislikes.add(key);
    } else {
      rateDraft.dislikes.delete(key);
    }
    renderRateModalControls();
  });

  rmSave.addEventListener('click', function () {
    if (rateDraft.movieId < 0) return;
    var m = catalog.byId[rateDraft.movieId];
    store.setSeen(
      rateDraft.movieId,
      rateDraft.rating,
      Array.from(rateDraft.likes),
      Array.from(rateDraft.dislikes),
      rmNote.value
    );
    rateModal.hidden = true;
    if (!detailModal.hidden) openDetailModal(rateDraft.movieId);
    showToast('Saved "' + m.t + '" (' + rateDraft.rating.toFixed(1) + '★) — recommendations updated');
  });

  rmRemove.addEventListener('click', function () {
    if (rateDraft.movieId < 0) return;
    store.removeSeen(rateDraft.movieId);
    rateModal.hidden = true;
    showToast('Removed from watched list');
  });

  /* Global keyboard shortcuts */
  window.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      if (!rateModal.hidden) { rateModal.hidden = true; return; }
      if (!detailModal.hidden) { detailModal.hidden = true; return; }
      if (!omniDropdown.hidden) { omniDropdown.hidden = true; return; }
      filterRail.classList.remove('mobile-open');
      return;
    }
    if (e.key === '/' && (!e.target || (e.target.tagName !== 'INPUT' && e.target.tagName !== 'TEXTAREA' && e.target.tagName !== 'SELECT'))) {
      e.preventDefault();
      omniSearch.focus();
    }
  });

  /* React to any store change immediately */
  store.subscribe(function () {
    syncCounts();
    if (activeView === 'discover') renderDiscover();
    else if (activeView === 'profile') renderProfileView();
    else if (activeView === 'watchlist') renderWatchlistView();
    else if (activeView === 'browse') renderBrowseView();
  });

  /* ---------- Bootstrap Catalog ---------- */
  async function boot() {
    try {
      bootLoaderText.textContent = 'Loading 5,300+ films & Cinema DNA…';
      var res = await fetch('data/movies.json?v=1');
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var raw = await res.json();

      bootLoaderText.textContent = 'Indexing directors, actors, composers & keywords…';
      catalog = engine.hydrateCatalog(raw);
      catalogMeta.textContent = catalog.count.toLocaleString() + ' films · 1920–2026';

      buildFilterControls();
      syncCounts();
      syncFilterUi();
      renderDiscover();

      bootLoader.classList.add('done');

      /* Clean debug handle for automated end-to-end verification */
      window.__movie = {
        getCatalogCount: function () { return catalog ? catalog.count : 0; },
        getLastOutput: function () { return lastRecOutput; },
        getFilters: function () { return filters; },
        getStore: function () { return store; },
        findMovieId: function (title) {
          var q = title.toLowerCase();
          var m = catalog.movies.find(function (x) { return x.t.toLowerCase() === q; });
          return m ? m.id : -1;
        },
        setView: setView,
        openDetail: openDetailModal,
        openRate: openRateModal
      };
    } catch (err) {
      bootLoaderText.textContent = 'Could not load cinema archive: ' + (err.message || err);
    }
  }

  boot();
})();
