/* RECOMMEND — Main Interactive UI Controller (v4: Connected Movies · Shows · Books · Games + US Streaming)
   Connects data/movies.json (v4), js/store.js, and js/recommender.js to deliver four
   dedicated sections (Movies, Shows, Books, Games + All Four blend) with tiered US streaming
   availability (Free -> Included with Subscription -> Rent/Buy) and shared Taste DNA. */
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

  var STREAM_FILTER_OPTIONS = [
    { key: '__FREE__',    label: 'Free to Watch', isFree: true },
    { key: 'Netflix',     label: 'Netflix' },
    { key: 'Max',         label: 'Max' },
    { key: 'Prime Video', label: 'Prime Video' },
    { key: 'Disney+',     label: 'Disney+' },
    { key: 'Hulu',        label: 'Hulu' },
    { key: 'Apple TV+',   label: 'Apple TV+' },
    { key: 'Paramount+',  label: 'Paramount+' },
    { key: 'Peacock',     label: 'Peacock' },
    { key: 'Crunchyroll', label: 'Crunchyroll' },
    { key: 'Tubi',        label: 'Tubi', isFree: true },
    { key: 'Pluto TV',    label: 'Pluto TV', isFree: true },
    { key: 'Kanopy',      label: 'Kanopy', isFree: true }
  ];

  var GAME_ONLY_GENRES = new Set(['RPG', 'Roguelike', 'Strategy', 'Platformer', 'Shooter', 'Puzzle', 'Simulation']);
  var NON_GAME_GENRES = new Set(['Documentary', 'Non-Fiction', 'Young Adult']);

  var BOOK_ASPECT_SHORT = {
    acting: 'Characters',
    directing: 'Prose',
    visuals: 'Imagery',
    score: 'Lyricism'
  };

  var BOOK_ASPECT_FULL = {
    acting: 'Characters & Depth',
    directing: 'Prose & Craft',
    visuals: 'Imagery & Setting',
    score: 'Rhythm & Lyricism'
  };

  var GAME_ASPECT_SHORT = {
    acting: 'Characters',
    directing: 'Gameplay',
    visuals: 'Art Style',
    score: 'Soundtrack',
    tension: 'Challenge',
    dialogue: 'Choices'
  };

  var GAME_ASPECT_FULL = {
    story: 'Story & Lore',
    acting: 'Characters & Voice',
    directing: 'Gameplay & Mechanics',
    visuals: 'Visuals & Art Style',
    score: 'Music & Soundtrack',
    tension: 'Challenge & Pacing',
    world: 'World & Exploration',
    dialogue: 'Dialogue & Player Choice'
  };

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

  var profileSwitcher = document.getElementById('profile-switcher');
  var btnProfileMenu = document.getElementById('btn-profile-menu');
  var profileMenu = document.getElementById('profile-menu');
  var activeProfileAvatar = document.getElementById('active-profile-avatar');
  var activeProfileName = document.getElementById('active-profile-name');
  var profileList = document.getElementById('profile-list');
  var newProfileInput = document.getElementById('new-profile-input');
  var btnCreateProfile = document.getElementById('btn-create-profile');
  var btnCopyProfileLink = document.getElementById('btn-copy-profile-link');
  var btnShufflePicks = document.getElementById('btn-shuffle-picks');

  var mediumTabs = document.getElementById('medium-tabs');
  var secCountMovie = document.getElementById('sec-count-movie');
  var secCountTv = document.getElementById('sec-count-tv');
  var secCountBook = document.getElementById('sec-count-book');
  var secCountGame = document.getElementById('sec-count-game');
  var crossMediaPulse = document.getElementById('cross-media-pulse');
  var crossPulseText = document.getElementById('cross-pulse-text');

  var filterRail = document.getElementById('filter-rail');
  var btnMobileFilters = document.getElementById('btn-mobile-filters');
  var btnCloseRail = document.getElementById('btn-close-rail');
  var mobileFilterBadge = document.getElementById('mobile-filter-badge');
  var mobileMatchCount = document.getElementById('mobile-match-count');
  var railActiveSummary = document.getElementById('rail-active-summary');
  var btnResetFilters = document.getElementById('btn-reset-filters');

  var formatSeg = document.getElementById('format-seg');
  var tvFiltersBlock = document.getElementById('tv-filters-block');
  var seasonsSeg = document.getElementById('seasons-seg');
  var toggleFinishedOnly = document.getElementById('toggle-finished-only');
  var bookFiltersBlock = document.getElementById('book-filters-block');
  var bookSeriesSeg = document.getElementById('book-series-seg');
  var bookCatSeg = document.getElementById('book-cat-seg');
  var gameFiltersBlock = document.getElementById('game-filters-block');
  var gamePlatformSeg = document.getElementById('game-platform-seg');
  var gameModeSeg = document.getElementById('game-mode-seg');
  var streamFiltersBlock = document.getElementById('stream-filters-block');
  var streamChips = document.getElementById('stream-chips');
  var quickFormatSeg = document.getElementById('quick-format-seg');

  var seedInput = document.getElementById('seed-input');
  var seedMenu = document.getElementById('seed-menu');
  var seedTokens = document.getElementById('seed-tokens');

  var peopleLabel = document.getElementById('people-label');
  var peopleInput = document.getElementById('people-input');
  var peopleMenu = document.getElementById('people-menu');
  var peopleTokens = document.getElementById('people-tokens');

  var genreChips = document.getElementById('genre-chips');
  var moodChips = document.getElementById('mood-chips');
  var aspectChips = document.getElementById('aspect-chips');

  var minRatingLabel = document.getElementById('min-rating-label');
  var minRatingSlider = document.getElementById('min-rating-slider');
  var minRatingVal = document.getElementById('min-rating-val');
  var mpaaBlock = document.getElementById('mpaa-block');
  var mpaaChips = document.getElementById('mpaa-chips');
  var eraLabel = document.getElementById('era-label');
  var eraPresets = document.getElementById('era-presets');
  var eraVal = document.getElementById('era-val');
  var yearMinIn = document.getElementById('year-min');
  var yearMaxIn = document.getElementById('year-max');
  var runtimeLabel = document.getElementById('runtime-label');
  var runtimeSeg = document.getElementById('runtime-seg');
  var rtBtnShort = document.getElementById('rt-btn-short');
  var rtBtnStd = document.getElementById('rt-btn-std');
  var rtBtnEpic = document.getElementById('rt-btn-epic');
  var langBlock = document.getElementById('lang-block');
  var langSelect = document.getElementById('lang-select');
  var discoverySlider = document.getElementById('discovery-slider');
  var discoveryVal = document.getElementById('discovery-val');
  var toggleCrossMedia = document.getElementById('toggle-cross-media');
  var toggleWlOnly = document.getElementById('toggle-wl-only');
  var toggleIncludeSeen = document.getElementById('toggle-include-seen');

  var calBar = document.getElementById('calibration-bar');
  var calStrip = document.getElementById('cal-strip');
  var btnHideCal = document.getElementById('btn-hide-cal');
  var spotlightWrap = document.getElementById('spotlight-wrap');
  var resultsHeading = document.getElementById('results-heading');
  var resultsStats = document.getElementById('results-stats');
  var btnResultsShuffle = document.getElementById('btn-results-shuffle');
  var btnSurprisePick = document.getElementById('btn-surprise-pick');
  var recGrid = document.getElementById('rec-grid');
  var recMoreWrap = document.getElementById('rec-more-wrap');
  var btnRecMore = document.getElementById('btn-rec-more');
  var recEmpty = document.getElementById('rec-empty');
  var btnEmptyReset = document.getElementById('btn-empty-reset');

  var profileViewHeading = document.getElementById('profile-view-heading');
  var btnProfileShareLink = document.getElementById('btn-profile-share-link');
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
  var browseFormat = document.getElementById('browse-format');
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
  var rmEyebrow = document.getElementById('rm-eyebrow');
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

  function createDefaultFilters(keepFormat) {
    return {
      format: keepFormat || 'movie', /* 'movie' | 'tv' | 'book' | 'game' | 'all' */
      seasons: 'any',                /* 'any' | 'mini' | 'short' | 'long' */
      finishedOnly: false,
      bookSeries: 'any',             /* 'any' | 'standalone' | 'series' */
      bookCategory: 'any',           /* 'any' | 'fiction' | 'nonfiction' */
      gamePlatform: 'any',           /* 'any' | 'pc' | 'ps' | 'xbox' | 'switch' */
      gameMode: 'any',               /* 'any' | 'solo' | 'coop' | 'mp' */
      streamServices: [],            /* array of canonical provider names / '__FREE__' */
      crossMedia: true,              /* Pull taste across Movies, Shows, Books & Games! */
      seeds: [],
      people: [],
      includeGenres: [],
      excludeGenres: [],
      moods: [],
      desiredAspects: [],
      minRating: 0,
      mpaa: [],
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

  function formatRatingShort(m) {
    return m.isBook ? m.ir.toFixed(2) : m.ir.toFixed(1);
  }

  function formatYearSpan(m) {
    if (m.isGame) return String(m.y || '');
    if (m.isBook) return m.y <= 1800 ? 'Classic' : String(m.y || '');
    if (!m.isTv) return String(m.y || '');
    if (m.tvKind === 2) {
      return (m.endYear && m.endYear > m.y) ? (m.y + '–' + m.endYear) : String(m.y || '');
    }
    if (m.runStatus === 'R') return m.y + '–';
    if (m.endYear && m.endYear > m.y) return m.y + '–' + m.endYear;
    return String(m.y || '');
  }

  function formatCardMeta(m) {
    if (m.isGame) {
      var gParts = [formatYearSpan(m)];
      if (m.rt) gParts.push('~' + m.rt + 'h');
      if (m.directors[0]) gParts.push(m.directors[0]);
      return esc(gParts.join(' · '));
    }
    if (m.isBook) {
      var bParts = [formatYearSpan(m)];
      if (m.pages) bParts.push(m.pages + 'p');
      if (m.directors[0]) bParts.push(m.directors[0]);
      return esc(bParts.join(' · '));
    }
    if (!m.isTv) {
      return esc(m.y) + (m.rt ? (' · ' + formatRuntime(m.rt)) : '') + (m.mpaa !== 'NR' ? (' · ' + esc(m.mpaa)) : '');
    }
    var parts = [formatYearSpan(m)];
    if (m.tvKind === 2) {
      parts.push(m.episodes ? ('Mini · ' + m.episodes + ' ep') : 'Miniseries');
    } else if (m.seasons) {
      parts.push(m.seasons + (m.seasons === 1 ? ' Season' : ' Seasons'));
    } else if (m.episodes) {
      parts.push(m.episodes + ' eps');
    }
    if (m.rt) parts.push(m.rt + 'm/ep');
    return esc(parts.join(' · '));
  }

  function mediaBadgeHtml(m) {
    if (m.isGame) {
      return '<span class="card-badge-tv game">GAME</span>';
    }
    if (m.isBook) {
      return '<span class="card-badge-tv book">' + (m.isNonFiction ? 'BOOK · NF' : 'BOOK') + '</span>';
    }
    if (m.isTv) {
      if (m.tvKind === 2) return '<span class="card-badge-tv mini">MINI</span>';
      if (m.seasons) return '<span class="card-badge-tv">TV · ' + m.seasons + 'S</span>';
      return '<span class="card-badge-tv">TV</span>';
    }
    return '';
  }

  function inlineMediaPillHtml(m) {
    if (m.isGame) return '<span class="dd-tv-pill game">GAME</span>';
    if (m.isBook) return '<span class="dd-tv-pill book">BOOK</span>';
    if (m.isTv) return '<span class="dd-tv-pill">' + (m.tvKind === 2 ? 'MINI' : 'TV') + '</span>';
    return '';
  }

  function tvStatusInfo(m) {
    if (!m.isTv) return null;
    if (m.tvKind === 2) return { label: 'Miniseries', cls: 'status-ended' };
    if (m.runStatus === 'R') return { label: 'Running', cls: 'status-running' };
    if (m.runStatus === 'E') return { label: 'Ended', cls: 'status-ended' };
    return null;
  }

  function externalBookUrl(m) {
    if (m.tc && m.tc.indexOf('gr_') === 0) {
      return 'https://www.goodreads.com/book/show/' + encodeURIComponent(m.tc.slice(3));
    }
    if (m.tc && m.tc.indexOf('ol_') === 0) {
      return 'https://openlibrary.org/works/' + encodeURIComponent(m.tc.slice(3));
    }
    return 'https://www.goodreads.com/search?q=' + encodeURIComponent(m.t + (m.directors[0] ? (' ' + m.directors[0]) : ''));
  }

  function externalGameUrl(m) {
    if (m.tc && m.tc.indexOf('st_') === 0) {
      return { url: 'https://store.steampowered.com/app/' + encodeURIComponent(m.tc.slice(3)) + '/', label: 'Steam Store ↗' };
    }
    return { url: 'https://en.wikipedia.org/wiki/Special:Search?search=' + encodeURIComponent(m.t + ' video game'), label: 'Game Info ↗' };
  }

  function providerWatchUrl(prov, m) {
    var q = encodeURIComponent(m.t);
    var map = {
      'Netflix': 'https://www.netflix.com/search?q=' + q,
      'Max': 'https://play.max.com/search?q=' + q,
      'Prime Video': 'https://www.amazon.com/s?k=' + q + '&i=instant-video',
      'Disney+': 'https://www.disneyplus.com/search?q=' + q,
      'Hulu': 'https://www.hulu.com/search?q=' + q,
      'Apple TV+': 'https://tv.apple.com/search?term=' + q,
      'Apple TV': 'https://tv.apple.com/search?term=' + q,
      'Paramount+': 'https://www.paramountplus.com/search/?q=' + q,
      'Peacock': 'https://www.peacocktv.com/watch/search?q=' + q,
      'Crunchyroll': 'https://www.crunchyroll.com/search?q=' + q,
      'Tubi': 'https://tubitv.com/search/' + q,
      'Pluto TV': 'https://pluto.tv/us/search/details/' + q,
      'Plex': 'https://watch.plex.tv/search?q=' + q,
      'Roku Channel': 'https://therokuchannel.roku.com/search/' + q,
      'YouTube Free': 'https://www.youtube.com/results?search_query=' + q + '+full+movie',
      'YouTube / Google Play': 'https://www.youtube.com/results?search_query=' + q + '+movie',
      'Kanopy': 'https://www.kanopy.com/en/search?query=' + q,
      'Hoopla': 'https://www.hoopladigital.com/search?q=' + q,
      'Fandango': 'https://athome.fandango.com/content/browse/search?searchString=' + q,
      'Fandango Free': 'https://athome.fandango.com/content/browse/search?searchString=' + q,
      'Criterion': 'https://www.criterionchannel.com/search?q=' + q,
      'MUBI': 'https://mubi.com/en/search?query=' + q,
      'Shudder': 'https://www.shudder.com/search?q=' + q,
      'AMC+': 'https://www.amcplus.com/search?q=' + q,
      'MGM+': 'https://www.mgmplus.com/search?q=' + q,
      'Starz': 'https://www.starz.com/us/en/search?q=' + q,
      'BritBox': 'https://www.britbox.com/us/search?q=' + q,
      'Microsoft': 'https://www.microsoft.com/en-us/search/shop/movies?q=' + q
    };
    if (map[prov]) return map[prov];
    if (m.jw) return 'https://www.justwatch.com/us/' + m.jw;
    return 'https://www.justwatch.com/us/search?q=' + q;
  }

  /* Compact priority badges directly on grid cards:
     Movies/Shows -> Priority 1: FREE -> Priority 2: Included w/ Sub -> Priority 3: Buy/Rent (only if neither free nor sub!)
     Games -> Platform pills (PC, PS, Xbox, Switch) */
  function renderCardWatchHtml(m) {
    if (m.isGame) {
      if (!m.platformsShort || !m.platformsShort.length) return '';
      var pPills = m.platformsShort.slice(0, 4).map(function (pl) {
        return '<span class="cw-pill plat">' + esc(pl) + '</span>';
      }).join('');
      return '<div class="card-watch">' + pPills + '</div>';
    }
    if (!m.isMovie && !m.isTv) return '';
    var pills = [];
    if (m.streamFree && m.streamFree.length) {
      pills.push('<span class="cw-pill free" title="Free to watch on ' + esc(m.streamFree.join(', ')) + '">Free · ' + esc(m.streamFree[0]) + '</span>');
      if (m.streamSub && m.streamSub.length) {
        pills.push('<span class="cw-pill sub" title="Included with ' + esc(m.streamSub.join(', ')) + '">' + esc(m.streamSub[0]) + '</span>');
      } else if (m.streamFree.length > 1) {
        pills.push('<span class="cw-pill free">' + esc(m.streamFree[1]) + '</span>');
      }
    } else if (m.streamSub && m.streamSub.length) {
      pills.push('<span class="cw-pill sub" title="Included with ' + esc(m.streamSub[0]) + '">' + esc(m.streamSub[0]) + '</span>');
      if (m.streamSub.length > 1) {
        pills.push('<span class="cw-pill sub" title="Included with ' + esc(m.streamSub[1]) + '">' + esc(m.streamSub[1]) + '</span>');
      }
      if (m.streamSub.length > 2) {
        pills.push('<span class="cw-pill buy">+' + (m.streamSub.length - 2) + '</span>');
      }
    } else if (m.streamBuy && m.streamBuy.length) {
      var pr = m.streamPrice ? (' ' + m.streamPrice) : '';
      pills.push('<span class="cw-pill buy" title="Available to rent or buy on ' + esc(m.streamBuy.join(', ')) + '">Buy/Rent · ' + esc(m.streamBuy[0]) + esc(pr) + '</span>');
    }
    if (!pills.length) return '';
    return '<div class="card-watch">' + pills.join('') + '</div>';
  }

  /* Rich tiered Where-to-Watch bar inside #1 Spotlight (Free -> Included with Sub -> Buy/Rent always shown clearly!) */
  function renderSpotlightWatchHtml(m) {
    if (!m.isMovie && !m.isTv) return '';
    var hasF = m.streamFree && m.streamFree.length > 0;
    var hasS = m.streamSub && m.streamSub.length > 0;
    var hasB = m.streamBuy && m.streamBuy.length > 0;
    if (!hasF && !hasS && !hasB) return '';

    var rows = '';
    if (hasF || hasS) {
      rows += '<div class="sw-row">';
      if (hasF) {
        rows += '<span class="sw-tier free">Free</span>';
        rows += m.streamFree.slice(0, 3).map(function (p) {
          return '<a class="sw-link free" href="' + esc(providerWatchUrl(p, m)) + '" target="_blank" rel="noopener">' + esc(p) + '</a>';
        }).join('');
      }
      if (hasS) {
        rows += '<span class="sw-tier sub">Included</span>';
        rows += m.streamSub.slice(0, 4).map(function (p) {
          return '<a class="sw-link sub" href="' + esc(providerWatchUrl(p, m)) + '" target="_blank" rel="noopener">' + esc(p) + '</a>';
        }).join('');
      }
      rows += '</div>';
    }
    if (hasB) {
      rows += '<div class="sw-row buy-row">';
      rows += '<span class="sw-tier buy">Buy / Rent</span>';
      rows += m.streamBuy.slice(0, 3).map(function (p) {
        return '<a class="sw-link buy" href="' + esc(providerWatchUrl(p, m)) + '" target="_blank" rel="noopener">' + esc(p) + '</a>';
      }).join('');
      if (m.streamPrice) rows += '<span class="sw-price">from ' + esc(m.streamPrice) + '</span>';
      rows += '</div>';
    }
    return '<div class="spot-watch-bar">' + rows + '</div>';
  }

  /* Full organized Where-to-Watch (US) panel in Detail Modal */
  function renderDetailWatchHtml(m) {
    if (!m.isMovie && !m.isTv) return '';
    var hasF = m.streamFree && m.streamFree.length > 0;
    var hasS = m.streamSub && m.streamSub.length > 0;
    var hasB = m.streamBuy && m.streamBuy.length > 0;
    if (!hasF && !hasS && !hasB && !m.jw) return '';

    var jwUrl = m.jw
      ? ('https://www.justwatch.com/us/' + m.jw)
      : ('https://www.justwatch.com/us/search?q=' + encodeURIComponent(m.t));

    var rows = '';
    if (hasF) {
      rows +=
        '<div class="wp-tier-row">' +
          '<span class="wp-tier-lbl free">Free to Watch</span>' +
          '<div class="wp-pills">' +
            m.streamFree.map(function (p) {
              return '<a class="sw-link free" href="' + esc(providerWatchUrl(p, m)) + '" target="_blank" rel="noopener">' + esc(p) + ' ↗</a>';
            }).join('') +
          '</div>' +
        '</div>';
    }
    if (hasS) {
      rows +=
        '<div class="wp-tier-row">' +
          '<span class="wp-tier-lbl sub">Included w/ Sub</span>' +
          '<div class="wp-pills">' +
            m.streamSub.map(function (p) {
              return '<a class="sw-link sub" href="' + esc(providerWatchUrl(p, m)) + '" target="_blank" rel="noopener">' + esc(p) + ' ↗</a>';
            }).join('') +
          '</div>' +
        '</div>';
    }
    if (hasB) {
      rows +=
        '<div class="wp-tier-row">' +
          '<span class="wp-tier-lbl buy">Rent / Buy' + (m.streamPrice ? (' · ' + esc(m.streamPrice)) : '') + '</span>' +
          '<div class="wp-pills">' +
            m.streamBuy.map(function (p) {
              return '<a class="sw-link buy" href="' + esc(providerWatchUrl(p, m)) + '" target="_blank" rel="noopener">' + esc(p) + ' ↗</a>';
            }).join('') +
          '</div>' +
        '</div>';
    }
    if (!rows) {
      rows = '<span class="fg-hint">Check current US theater &amp; streaming release listings on JustWatch.</span>';
    }

    return (
      '<div class="watch-panel">' +
        '<div class="wp-head">' +
          '<h3 class="fg-label" style="margin:0;">Where to Watch (US)</h3>' +
          '<a class="wp-jw-link" href="' + esc(jwUrl) + '" target="_blank" rel="noopener">All US offers on JustWatch ↗</a>' +
        '</div>' +
        rows +
      '</div>'
    );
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
        '<div class="poster-fallback" style="display:none;"><span>' + esc(m.t) + '</span><small>' + esc(formatYearSpan(m)) + '</small></div>';
    }
    return '<div class="poster-fallback"><span>' + esc(m.t) + '</span><small>' + esc(formatYearSpan(m)) + '</small></div>';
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

  function syncProfileUi() {
    var active = store.getActiveProfile();
    var initial = (active.name || 'M').trim().charAt(0).toUpperCase() || 'M';
    if (activeProfileAvatar) activeProfileAvatar.textContent = initial;
    if (activeProfileName) activeProfileName.textContent = active.name;
    if (profileViewHeading) {
      profileViewHeading.textContent = active.name === 'My Profile'
        ? 'My Cross-Media Taste DNA'
        : (active.name + ' — Cross-Media Taste DNA');
    }
    if (!profileList) return;
    var list = store.listProfiles();
    profileList.innerHTML = list.map(function (p) {
      var av = (p.name || 'P').trim().charAt(0).toUpperCase() || 'P';
      return (
        '<div class="prof-row' + (p.isActive ? ' active' : '') + '">' +
          '<button type="button" class="prof-select-btn" data-switch-profile="' + esc(p.id) + '">' +
            '<span class="prof-avatar">' + esc(av) + '</span>' +
            '<span class="prof-row-info">' +
              '<span class="prof-row-name">' + esc(p.name) + '</span>' +
              '<span class="prof-row-meta">' + p.seenCount + ' rated · ' + p.watchlistCount + ' saved</span>' +
            '</span>' +
          '</button>' +
          '<div class="prof-row-actions">' +
            '<button type="button" class="prof-icon-btn" data-rename-profile="' + esc(p.id) + '" title="Rename ' + esc(p.name) + '">✎</button>' +
            (list.length > 1 ? '<button type="button" class="prof-icon-btn danger" data-delete-profile="' + esc(p.id) + '" title="Delete ' + esc(p.name) + '">×</button>' : '') +
          '</div>' +
        '</div>'
      );
    }).join('');
  }

  function copyPersonalLink() {
    var hash = store.encodeShareHash();
    var shareUrl = window.location.origin + window.location.pathname + hash;
    var active = store.getActiveProfile();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(shareUrl).then(function () {
        showToast('Copied personal link for "' + active.name + '"!');
      }).catch(function () {
        window.prompt('Copy your personal Recommend link:', shareUrl);
      });
    } else {
      window.prompt('Copy your personal Recommend link:', shareUrl);
    }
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
    if (streamChips) {
      streamChips.innerHTML = STREAM_FILTER_OPTIONS.map(function (opt) {
        return '<button type="button" class="chip' + (opt.isFree ? ' free-chip' : '') + '" data-stream="' + esc(opt.key) + '">' + esc(opt.label) + '</button>';
      }).join('');
    }

    genreChips.innerHTML = catalog.genres.map(function (g, id) {
      return '<button type="button" class="chip" data-gid="' + id + '" data-gname="' + esc(g) + '">' + esc(g) + '</button>';
    }).join('');

    moodChips.innerHTML = MOOD_META.map(function (mm) {
      return '<button type="button" class="chip" data-mood="' + esc(mm.slug) + '">' + esc(mm.label) + '</button>';
    }).join('');

    aspectChips.innerHTML = MOVIE.ASPECTS.map(function (a) {
      return '<button type="button" class="chip" data-asp="' + esc(a.id) + '">' + esc(a.short) + '</button>';
    }).join('');

    browseGenre.innerHTML = '<option value="">All Genres</option>' + catalog.genres.map(function (g, id) {
      return '<option value="' + id + '">' + esc(g) + '</option>';
    }).join('');
  }

  function countActiveFilters() {
    var n = 0;
    if (filters.seasons !== 'any') n++;
    if (filters.finishedOnly) n++;
    if (filters.bookSeries !== 'any') n++;
    if (filters.bookCategory !== 'any') n++;
    if (filters.gamePlatform !== 'any') n++;
    if (filters.gameMode !== 'any') n++;
    n += (filters.streamServices || []).length;
    n += filters.seeds.length + filters.people.length + filters.includeGenres.length + filters.excludeGenres.length;
    n += filters.moods.length + filters.desiredAspects.length + filters.mpaa.length;
    if (filters.minRating > 0) n++;
    if (filters.yearMin > 1920 || filters.yearMax < 2026) n++;
    if (filters.runtime !== 'any') n++;
    if (filters.language !== 'any') n++;
    if (filters.watchlistOnly) n++;
    if (filters.includeSeen) n++;
    if (!filters.crossMedia) n++;
    return n;
  }

  function syncFilterUi() {
    var activeN = countActiveFilters();
    railActiveSummary.textContent = activeN > 0 ? (activeN + ' active filter' + (activeN === 1 ? '' : 's')) : 'All criteria open';
    mobileFilterBadge.hidden = activeN === 0;

    var fmt = filters.format;
    var isTvMode = fmt === 'tv';
    var isBookMode = fmt === 'book';
    var isGameMode = fmt === 'game';
    var isScreenMode = fmt === 'movie' || fmt === 'tv' || fmt === 'all';

    /* Sync ALL 3 section switchers (top Medium Deck, rail Format Seg, quick Results Bar) */
    if (mediumTabs) {
      mediumTabs.querySelectorAll('.medium-tab').forEach(function (el) {
        var on = el.dataset.fmt === fmt;
        el.classList.toggle('active', on);
        el.setAttribute('aria-selected', on ? 'true' : 'false');
      });
    }
    formatSeg.querySelectorAll('.pill-btn').forEach(function (el) {
      el.classList.toggle('active', el.dataset.fmt === fmt);
    });
    if (quickFormatSeg) {
      quickFormatSeg.querySelectorAll('.qf-btn').forEach(function (el) {
        el.classList.toggle('active', el.dataset.fmt === fmt);
      });
    }

    /* Medium-specific filter panels */
    tvFiltersBlock.hidden = !isTvMode;
    seasonsSeg.querySelectorAll('.pill-btn').forEach(function (el) {
      el.classList.toggle('active', el.dataset.sn === filters.seasons);
    });
    toggleFinishedOnly.checked = !!filters.finishedOnly;

    bookFiltersBlock.hidden = !isBookMode;
    bookSeriesSeg.querySelectorAll('.pill-btn').forEach(function (el) {
      el.classList.toggle('active', el.dataset.bs === filters.bookSeries);
    });
    bookCatSeg.querySelectorAll('.pill-btn').forEach(function (el) {
      el.classList.toggle('active', el.dataset.bc === filters.bookCategory);
    });

    if (gameFiltersBlock) {
      gameFiltersBlock.hidden = !isGameMode;
      gamePlatformSeg.querySelectorAll('.pill-btn').forEach(function (el) {
        el.classList.toggle('active', el.dataset.pf === filters.gamePlatform);
      });
      gameModeSeg.querySelectorAll('.pill-btn').forEach(function (el) {
        el.classList.toggle('active', el.dataset.gm === filters.gameMode);
      });
    }

    /* Streaming Service Filter Block (only relevant for Movies, Shows & All) */
    if (streamFiltersBlock) {
      streamFiltersBlock.hidden = !isScreenMode;
      var stSet = new Set(filters.streamServices || []);
      streamChips.querySelectorAll('.chip').forEach(function (el) {
        el.classList.toggle('inc', stSet.has(el.dataset.stream));
      });
    }

    /* Adaptive labels per active section */
    if (isGameMode) {
      peopleLabel.textContent = 'Developers, Creators & Publishers';
      peopleInput.placeholder = 'FromSoftware, Nintendo, Valve, Hideo Kojima, Supergiant…';
      eraLabel.textContent = 'Release Era';
      runtimeLabel.textContent = 'Playtime Length';
      rtBtnShort.textContent = '<12h';
      rtBtnStd.textContent = '12–40h';
      rtBtnEpic.textContent = '40h+';
      minRatingLabel.textContent = 'Minimum Game Rating';
      minRatingSlider.min = '0';
      minRatingSlider.max = '9.0';
      minRatingSlider.step = '0.5';
      mpaaBlock.hidden = true;
      langBlock.hidden = true;
    } else if (isBookMode) {
      peopleLabel.textContent = 'Authors & Publishers';
      peopleInput.placeholder = 'Andy Weir, Sanderson, R.F. Kuang, Tor, Penguin…';
      eraLabel.textContent = 'Publication Era';
      runtimeLabel.textContent = 'Book Length';
      rtBtnShort.textContent = '<260p';
      rtBtnStd.textContent = '260–450p';
      rtBtnEpic.textContent = '450p+';
      minRatingLabel.textContent = 'Minimum Book Rating';
      minRatingSlider.min = '0';
      minRatingSlider.max = '4.5';
      minRatingSlider.step = '0.1';
      mpaaBlock.hidden = true;
      langBlock.hidden = true;
    } else if (isTvMode) {
      peopleLabel.textContent = 'Creators, Actors & Networks';
      peopleInput.placeholder = 'Vince Gilligan, HBO, Apple TV+, Netflix, FX…';
      eraLabel.textContent = 'Release Era';
      runtimeLabel.textContent = 'Episode Length';
      rtBtnShort.textContent = '≤35m';
      rtBtnStd.textContent = '36–55m';
      rtBtnEpic.textContent = '55m+';
      minRatingLabel.textContent = 'Minimum IMDb Rating';
      minRatingSlider.min = '0';
      minRatingSlider.max = '8.5';
      minRatingSlider.step = '0.5';
      mpaaBlock.hidden = false;
      langBlock.hidden = false;
    } else {
      peopleLabel.textContent = fmt === 'all' ? 'Directors, Authors, Developers & Studios' : 'Directors, Actors & Studios';
      peopleInput.placeholder = fmt === 'all' ? 'Nolan, Sanderson, FromSoftware, HBO, A24…' : 'Christopher Nolan, Hans Zimmer, A24, Margot Robbie…';
      eraLabel.textContent = 'Release Era';
      runtimeLabel.textContent = 'Runtime';
      rtBtnShort.textContent = '<100m';
      rtBtnStd.textContent = '100–135m';
      rtBtnEpic.textContent = '135m+';
      minRatingLabel.textContent = 'Minimum IMDb Rating';
      minRatingSlider.min = '0';
      minRatingSlider.max = '8.5';
      minRatingSlider.step = '0.5';
      mpaaBlock.hidden = false;
      langBlock.hidden = false;
    }

    /* Relabel shared Craft Aspect chips nicely for Books & Games */
    aspectChips.querySelectorAll('.chip').forEach(function (el) {
      var k = el.dataset.asp;
      var base = MOVIE.ASPECTS.find(function (a) { return a.id === k; });
      if (!base) return;
      if (isGameMode && GAME_ASPECT_SHORT[k]) el.textContent = GAME_ASPECT_SHORT[k];
      else if (isBookMode && BOOK_ASPECT_SHORT[k]) el.textContent = BOOK_ASPECT_SHORT[k];
      else el.textContent = base.short;
    });

    /* Seed tokens */
    seedTokens.innerHTML = filters.seeds.map(function (id) {
      var m = catalog.byId[id];
      if (!m) return '';
      var tag = m.isGame ? 'Game' : (m.isBook ? 'Book' : (m.isTv ? 'Show' : 'Film'));
      return '<span class="token"><span class="token-role">' + tag + '</span><span>' + esc(m.t) + '</span><button type="button" class="token-x" data-rm-seed="' + id + '" aria-label="Remove ' + esc(m.t) + '">×</button></span>';
    }).join('');

    /* People / Author / Developer / Studio / Network / Publisher tokens */
    peopleTokens.innerHTML = filters.people.map(function (p, idx) {
      return '<span class="token"><span class="token-role">' + esc(p.role || 'Crew') + '</span><span>' + esc(p.name) + '</span><button type="button" class="token-x" data-rm-person="' + idx + '" aria-label="Remove ' + esc(p.name) + '">×</button></span>';
    }).join('');

    /* Genres (keep game-only genres cleanly scoped to Games/All so Movies/Shows/Books stay uncluttered!) */
    var incSet = new Set(filters.includeGenres);
    var excSet = new Set(filters.excludeGenres);
    genreChips.querySelectorAll('.chip').forEach(function (el) {
      var gid = Number(el.dataset.gid);
      var gname = el.dataset.gname || '';
      var hideChip = false;
      if (!isGameMode && fmt !== 'all' && GAME_ONLY_GENRES.has(gname)) hideChip = true;
      if (isGameMode && NON_GAME_GENRES.has(gname)) hideChip = true;
      el.hidden = hideChip && !incSet.has(gid) && !excSet.has(gid);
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
    if (filters.minRating > 0) {
      minRatingVal.textContent = isBookMode ? (filters.minRating.toFixed(1) + '★+') : (filters.minRating.toFixed(1) + '+');
    } else {
      minRatingVal.textContent = 'Any';
    }

    var mpSet = new Set(filters.mpaa);
    mpaaChips.querySelectorAll('.pill-btn').forEach(function (el) {
      el.classList.toggle('active', mpSet.has(el.dataset.mpaa));
    });

    yearMinIn.value = String(filters.yearMin);
    yearMaxIn.value = String(filters.yearMax);
    eraVal.textContent = (isBookMode && filters.yearMin <= 1920) ? ('All – ' + filters.yearMax) : (filters.yearMin + ' – ' + filters.yearMax);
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

    toggleCrossMedia.checked = filters.crossMedia !== false;
    toggleWlOnly.checked = !!filters.watchlistOnly;
    toggleIncludeSeen.checked = !!filters.includeSeen;
  }

  function setFormatFilter(fmt) {
    if (!fmt || filters.format === fmt) return;
    var wasBook = filters.format === 'book';
    var nowBook = fmt === 'book';
    var nowGame = fmt === 'game';
    filters.format = fmt;
    if (fmt !== 'tv') {
      filters.seasons = 'any';
      filters.finishedOnly = false;
    }
    if (fmt !== 'book') {
      filters.bookSeries = 'any';
      filters.bookCategory = 'any';
    }
    if (fmt !== 'game') {
      filters.gamePlatform = 'any';
      filters.gameMode = 'any';
    }
    if (nowBook || nowGame) {
      filters.streamServices = [];
      filters.mpaa = [];
      filters.language = 'any';
    }
    if (wasBook !== nowBook) {
      filters.minRating = 0;
    }
    recLimit = 37;
    syncFilterUi();
    renderDiscover();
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
    var targetLbl = filters.format === 'all' ? 'all 4 sections' : (filters.format === 'game' ? 'Games' : (filters.format === 'book' ? 'Books' : (filters.format === 'tv' ? 'Shows' : 'Movies')));
    showToast('Matching titles like "' + catalog.byId[id].t + '" across ' + targetLbl);
  }

  function addPersonFilter(entity) {
    var exists = filters.people.some(function (p) { return p.type === entity.type && p.id === entity.id; });
    if (!exists) {
      filters.people.push({ type: entity.type, id: entity.id, name: entity.name, role: entity.role });
    }
    if ((entity.role === 'Developer' || entity.role === 'Game Publisher') && filters.format !== 'game' && filters.format !== 'all') {
      filters.format = 'game';
    } else if ((entity.role === 'Author' || entity.role === 'Publisher') && filters.format !== 'book' && filters.format !== 'all') {
      filters.format = 'book';
    } else if (entity.role === 'Network' && (filters.format === 'book' || filters.format === 'game')) {
      filters.format = 'tv';
    }
    syncFilterUi();
    if (activeView !== 'discover') setView('discover');
    else renderDiscover();
    showToast('Filtered by ' + entity.name);
  }

  /* ---------- Render Calibration Strip (Section-aware + 4-Way Cross-Media) ---------- */
  function renderCalibration() {
    var seenCnt = store.getCounts().seen;
    if (calDismissed || seenCnt >= 5 || !catalog.starterIds.length) {
      calBar.hidden = true;
      return;
    }
    calBar.hidden = false;

    var seed = store.getProfileSeed();
    function seededSort(ids) {
      return ids.slice().sort(function (a, b) {
        return engine.hashMix(seed, a) - engine.hashMix(seed, b);
      });
    }
    var ordered = [];
    var used = new Set();
    if (filters.format !== 'all' && catalog.starterIdsByMedia && catalog.starterIdsByMedia[filters.format]) {
      seededSort(catalog.starterIdsByMedia[filters.format]).forEach(function (id) {
        if (!store.isSeen(id) && !used.has(id) && ordered.length < 6) { ordered.push(id); used.add(id); }
      });
    }
    seededSort(catalog.starterIds).forEach(function (id) {
      if (!store.isSeen(id) && !used.has(id)) { ordered.push(id); used.add(id); }
    });
    var unseenStarters = ordered.slice(0, 12);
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
      var tagHtml = m.isGame
        ? '<span class="cal-tv-tag game">GAME</span>'
        : (m.isBook
          ? '<span class="cal-tv-tag book">BOOK</span>'
          : (m.isTv ? ('<span class="cal-tv-tag">' + (m.tvKind === 2 ? 'MINI' : 'TV') + '</span>') : ''));
      return (
        '<div class="cal-card">' +
          '<button type="button" class="cal-poster-btn" data-open-rate="' + id + '" title="Rate & tag what you liked about ' + esc(m.t) + '">' +
            posterHtml(m) +
            tagHtml +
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
    var defaultCredit = m.isGame
      ? (m.directors[0] || m.studios[0] || '')
      : (m.isBook
        ? (m.series || m.directors[0] || '')
        : (m.isTv ? (m.studios[0] || m.directors[0] || '') : (m.directors[0] || '')));
    var reason = (item.reasons && item.reasons[0]) ? item.reasons[0].text : (m.genres.slice(0, 2).join(' · ') + (defaultCredit ? (' · ' + defaultCredit) : ''));
    var wl = store.isWatchlisted(m.id);
    var seenRec = store.getSeen(m.id);
    var rateLbl = seenRec ? (seenRec.r + '★') : (m.isGame ? 'Played' : (m.isBook ? 'Read' : 'Seen'));

    return (
      '<article class="movie-card" data-mid="' + m.id + '">' +
        '<div class="poster-box" data-open-detail="' + m.id + '">' +
          posterHtml(m) +
          (matchPct ? ('<span class="card-badge-tl">' + matchPct + '%</span>') : '') +
          '<span class="card-badge-tr">★ ' + formatRatingShort(m) + '</span>' +
          mediaBadgeHtml(m) +
        '</div>' +
        '<div class="card-body">' +
          '<h3 class="card-title" data-open-detail="' + m.id + '">' + esc(m.t) + '</h3>' +
          '<div class="card-meta">' + formatCardMeta(m) + '</div>' +
          renderCardWatchHtml(m) +
          '<div class="card-reason">' + esc(reason) + '</div>' +
          '<div class="card-actions">' +
            '<button type="button" class="card-act-btn" data-open-rate="' + m.id + '">' + rateLbl + '</button>' +
            '<button type="button" class="card-act-btn' + (wl ? ' active-wl' : '') + '" data-toggle-wl="' + m.id + '">' + (wl ? 'Saved' : '+ List') + '</button>' +
            (!opts.hideDismiss ? '<button type="button" class="card-act-btn icon-only" data-add-seed="' + m.id + '" title="Find titles similar to ' + esc(m.t) + '">≈</button>' : '') +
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
    if (m.isGame) {
      if (m.directors.length) creditsParts.push('<strong>Developer / Creator:</strong> ' + esc(m.directors.join(', ')));
      if (m.studios.length) creditsParts.push('<strong>Publisher:</strong> ' + esc(m.studios.join(', ')));
      if (m.platforms.length) creditsParts.push('<strong>Platforms:</strong> ' + esc(m.platforms.join(' · ')));
    } else if (m.isBook) {
      if (m.directors.length) creditsParts.push('<strong>Author:</strong> ' + esc(m.directors.join(', ')));
      if (m.series) creditsParts.push('<strong>Series:</strong> ' + esc(m.series));
      if (m.studios.length) creditsParts.push('<strong>Publisher:</strong> ' + esc(m.studios[0]));
    } else {
      if (m.directors.length) {
        creditsParts.push('<strong>' + (m.isTv ? 'Created by:' : 'Director:') + '</strong> ' + esc(m.directors.slice(0, 3).join(', ')));
      }
      if (m.cast.length) creditsParts.push('<strong>Cast:</strong> ' + esc(m.cast.slice(0, 4).join(', ')));
      if (m.isTv && m.studios.length) {
        creditsParts.push('<strong>Network:</strong> ' + esc(m.studios.slice(0, 2).join(', ')));
      } else if (m.composers.length) {
        creditsParts.push('<strong>Score:</strong> ' + esc(m.composers.join(', ')));
      }
    }

    var statusInfo = tvStatusInfo(m);
    var topPillsHtml = '';
    if (m.isGame) {
      topPillsHtml += '<span class="spot-format-pill game">Video Game</span>';
      if (m.playModes && m.playModes.length) {
        topPillsHtml += '<span class="spot-format-pill status-ended">' + esc(m.playModes.join(' · ')) + '</span>';
      }
    } else if (m.isBook) {
      topPillsHtml += '<span class="spot-format-pill book">Book</span>';
      topPillsHtml += '<span class="spot-format-pill status-ended">' + (m.isNonFiction ? 'Non-Fiction' : 'Fiction') + '</span>';
    } else if (m.isTv) {
      topPillsHtml += '<span class="spot-format-pill">' + (m.tvKind === 2 ? 'Miniseries' : 'TV Series') + '</span>';
      if (statusInfo && m.tvKind !== 2) {
        topPillsHtml += '<span class="spot-format-pill ' + statusInfo.cls + '">' + esc(statusInfo.label) + '</span>';
      }
    }

    var metaExtraHtml = '';
    if (m.isGame) {
      if (m.rt) metaExtraHtml += '<span>· ~' + m.rt + ' hrs</span>';
      if (m.steamPct) metaExtraHtml += '<span class="meta-pill">' + m.steamPct + '% Steam Positive</span>';
    } else if (m.isBook) {
      if (m.pages) metaExtraHtml += '<span>· ' + m.pages + ' pages</span>';
      if (m.series) metaExtraHtml += '<span class="meta-pill">' + esc(m.series) + '</span>';
    } else if (m.isTv) {
      if (m.tvKind === 2) {
        metaExtraHtml += '<span>· Miniseries' + (m.episodes ? (' (' + m.episodes + ' eps)') : '') + '</span>';
      } else if (m.seasons) {
        metaExtraHtml += '<span>· ' + m.seasons + (m.seasons === 1 ? ' Season' : ' Seasons') + (m.episodes ? (' (' + m.episodes + ' eps)') : '') + '</span>';
      }
      if (m.rt) metaExtraHtml += '<span>· ' + m.rt + 'm/ep</span>';
    } else {
      if (m.rt) metaExtraHtml += '<span>· ' + formatRuntime(m.rt) + '</span>';
    }

    var ratingChip = m.isGame
      ? ('<span class="imdb-chip">★ ' + m.ir.toFixed(1) + ' (' + formatVotes(m.iv) + ' reviews)</span>')
      : (m.isBook
        ? ('<span class="imdb-chip">★ ' + m.ir.toFixed(2) + ' (' + formatVotes(m.iv) + ' ratings)</span>')
        : ('<span class="imdb-chip">IMDb ' + m.ir.toFixed(1) + ' (' + formatVotes(m.iv) + ')</span>'));

    var eyebrowTxt = filters.watchlistOnly
      ? '#1 Pick From Your Saved List'
      : (m.isGame ? '#1 Next Game For You' : (m.isBook ? '#1 Next Read For You' : '#1 Next Watch For You'));

    var inspectLbl = m.isGame ? 'Inspect Game' : (m.isBook ? 'Inspect Book' : (m.isTv ? 'Inspect Show' : 'Inspect Film'));
    var rateActionLbl = seenRec ? ('Rated ' + seenRec.r + '★ · Edit') : (m.isGame ? 'Mark Played & Rate' : (m.isBook ? 'Mark Read & Rate' : 'Mark Seen & Rate'));
    var wlActionLbl = wl ? '✓ On Saved List' : (m.isGame ? '+ Want to Play' : (m.isBook ? '+ Want to Read' : '+ Want to Watch'));

    spotlightWrap.innerHTML =
      '<article class="spotlight" data-mid="' + m.id + '">' +
        '<div class="spot-backdrop" style="' + bgStyle + '"></div>' +
        '<div class="spot-vignette"></div>' +
        '<div class="spot-body">' +
          '<div class="spot-poster-wrap" data-open-detail="' + m.id + '">' + posterHtml(m) + '</div>' +
          '<div class="spot-copy">' +
            '<div class="spot-top-row">' +
              '<span class="eyebrow">' + eyebrowTxt + '</span>' +
              '<span class="match-badge">' + top.matchPct + '% Match</span>' +
              topPillsHtml +
            '</div>' +
            '<h2 class="spot-title" data-open-detail="' + m.id + '">' + esc(m.t) + '</h2>' +
            (m.tl ? ('<p class="spot-tagline">“' + esc(m.tl) + '”</p>') : '') +
            '<div class="meta-strip">' +
              '<span>' + esc(formatYearSpan(m)) + '</span>' +
              metaExtraHtml +
              (!m.isBook && !m.isGame && m.mpaa !== 'NR' ? ('<span class="meta-pill">' + esc(m.mpaa) + '</span>') : '') +
              ratingChip +
              (m.mc ? ('<span class="meta-pill">Metacritic ' + m.mc + '</span>') : '') +
              '<span>· ' + esc(m.genres.slice(0, 3).join(', ')) + '</span>' +
            '</div>' +
            '<p class="spot-overview">' + esc(cleanOverview(m.ov)) + '</p>' +
            (creditsParts.length ? ('<div class="spot-credits">' + creditsParts.join(' &nbsp;·&nbsp; ') + '</div>') : '') +
            renderSpotlightWatchHtml(m) +
            '<div class="reason-row">' + reasonsHtml + '</div>' +
            '<div class="breakdown-grid">' + bdHtml + '</div>' +
            '<div class="spot-actions">' +
              '<button type="button" class="btn btn-primary" data-open-detail="' + m.id + '">' + inspectLbl + '</button>' +
              '<button type="button" class="btn btn-subtle" data-open-rate="' + m.id + '">' + rateActionLbl + '</button>' +
              '<button type="button" class="btn btn-subtle' + (wl ? ' active-wl' : '') + '" data-toggle-wl="' + m.id + '">' + wlActionLbl + '</button>' +
              '<button type="button" class="btn btn-ghost" data-add-seed="' + m.id + '">More Like This</button>' +
              '<button type="button" class="btn btn-ghost danger" data-dismiss="' + m.id + '">Not Interested</button>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</article>';
  }

  function updateCrossPulse(ts) {
    if (!crossPulseText) return;
    if (ts.seenCount === 0) {
      crossPulseText.textContent = 'Connected taste engine · Movies, Shows, Books & Games all learn from each other';
      return;
    }
    if (!filters.crossMedia && filters.format !== 'all') {
      crossPulseText.textContent = 'Single-section mode · Enable cross-media pull in Fine-Tune to blend all 4';
      return;
    }
    var parts = [];
    if (ts.seenMovies) parts.push(ts.seenMovies + (ts.seenMovies === 1 ? ' Movie' : ' Movies'));
    if (ts.seenShows) parts.push(ts.seenShows + (ts.seenShows === 1 ? ' Show' : ' Shows'));
    if (ts.seenBooks) parts.push(ts.seenBooks + (ts.seenBooks === 1 ? ' Book' : ' Books'));
    if (ts.seenGames) parts.push(ts.seenGames + (ts.seenGames === 1 ? ' Game' : ' Games'));
    crossPulseText.textContent = 'Pulling taste from ' + parts.join(' · ');
  }

  function renderDiscover() {
    if (!catalog) return;
    renderCalibration();

    var effFilters = Object.assign({}, filters, { profileSeed: store.getProfileSeed() });
    var out = engine.recommend(catalog, store.getData(), effFilters, recLimit);
    lastRecOutput = out;
    updateCrossPulse(out.tasteSummary);

    var unit = filters.format === 'game' ? 'games' : (filters.format === 'book' ? 'books' : (filters.format === 'tv' ? 'shows' : (filters.format === 'movie' ? 'movies' : 'titles')));
    var countTxt = out.totalMatched.toLocaleString() + ' matching ' + unit + ' · ' + out.elapsedMs + 'ms';
    resultsStats.textContent = countTxt;
    mobileMatchCount.textContent = out.totalMatched.toLocaleString() + ' matches';

    if (filters.watchlistOnly) {
      resultsHeading.textContent = 'Ranked From Your Saved List';
    } else if (filters.seeds.length > 0) {
      var names = filters.seeds.slice(0, 2).map(function (id) { return catalog.byId[id].t; }).join(' + ');
      resultsHeading.textContent = (filters.format === 'game' ? 'Games Like ' : (filters.format === 'book' ? 'Books Like ' : (filters.format === 'tv' ? 'Shows Like ' : (filters.format === 'movie' ? 'Movies Like ' : 'Matches Like ')))) + names;
    } else if (out.hasPersonalSignals) {
      resultsHeading.textContent = filters.format === 'game'
        ? 'Video Games Tailored For Your Taste'
        : (filters.format === 'book'
          ? 'Books Tailored For Your Taste'
          : (filters.format === 'tv' ? 'Shows Tailored For Your Taste' : (filters.format === 'movie' ? 'Movies Tailored For Your Taste' : 'Movies, Shows, Books & Games For You')));
    } else {
      resultsHeading.textContent = filters.format === 'game'
        ? 'Top Acclaimed Video Games'
        : (filters.format === 'book'
          ? 'Top Acclaimed Books'
          : (filters.format === 'tv' ? 'Top Acclaimed Shows' : (filters.format === 'movie' ? 'Top Acclaimed Movies' : 'Top Acclaimed Across All Four')));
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

  /* ---------- Render My Ratings & Cross-Media Taste DNA View ---------- */
  function renderProfileView() {
    if (!catalog) return;
    var out = engine.recommend(catalog, store.getData(), createDefaultFilters('all'), 10);
    var ts = out.tasteSummary;
    var data = store.getData();

    var aspectMax = Math.max(0.5, ts.topAspects.length ? Math.abs(ts.topAspects[0].val) : 1);
    var aspBars = ts.topAspects.slice(0, 5).map(function (a) {
      var pct = Math.max(12, Math.min(100, Math.round((Math.max(0, a.val) / aspectMax) * 100)));
      return '<div class="dna-bar-row"><span>' + esc(a.label) + '</span><div class="bd-track"><div class="bd-fill" style="width:' + pct + '%"></div></div></div>';
    }).join('');

    var genChips = ts.topGenres.length
      ? ts.topGenres.map(function (g) {
          return '<button type="button" class="person-link" data-quick-genre="' + g.id + '">' + esc(g.name) + '</button>';
        }).join('')
      : '<span class="fg-hint">Rate 2+ movies, shows, books, or games to reveal your top genres.</span>';

    var pplChips = ts.topPeople.length
      ? ts.topPeople.map(function (p) {
          return '<button type="button" class="person-link" data-jump-person="' + p.id + '">' + esc(p.name) + '</button>';
        }).join('')
      : '<span class="fg-hint">Rate titles &amp; tag aspects to surface your favorite directors, authors, developers &amp; cast.</span>';

    dnaPanel.innerHTML =
      '<div class="dna-card">' +
        '<h3>Cross-Media Taste Profile</h3>' +
        '<div class="dna-big-stats">' +
          '<div><div class="dna-stat-num">' + ts.seenMovies + '</div><div class="dna-stat-lbl">Movies</div></div>' +
          '<div><div class="dna-stat-num">' + ts.seenShows + '</div><div class="dna-stat-lbl">Shows</div></div>' +
          '<div><div class="dna-stat-num">' + ts.seenBooks + '</div><div class="dna-stat-lbl">Books</div></div>' +
          '<div><div class="dna-stat-num">' + ts.seenGames + '</div><div class="dna-stat-lbl">Games</div></div>' +
          '<div><div class="dna-stat-num">' + (ts.seenCount ? (ts.avgRating.toFixed(1) + '★') : '—') + '</div><div class="dna-stat-lbl">Avg</div></div>' +
        '</div>' +
        '<div class="person-links">' + genChips + '</div>' +
      '</div>' +
      '<div class="dna-card">' +
        '<h3>Shared Craft DNA Learned</h3>' +
        (ts.seenCount ? ('<div class="dna-bars">' + aspBars + '</div>') : '<span class="fg-hint">Tag what you loved (Story, Worldbuilding, Twists, Gameplay/Prose…) when rating any title.</span>') +
      '</div>' +
      '<div class="dna-card">' +
        '<h3>Top Creators, Authors &amp; Studios</h3>' +
        '<div class="person-links">' + pplChips + '</div>' +
      '</div>';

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
      seenList.innerHTML = '<div class="empty-state" style="grid-column:1/-1;"><h3>No rated titles logged yet</h3><p>Log movies, TV shows, books, or video games above — every rating sharpens recommendations across all four sections.</p></div>';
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
              '<span class="seen-title" data-open-detail="' + m.id + '">' + esc(m.t) + inlineMediaPillHtml(m) + ' <small style="color:var(--ink-muted);font-weight:500;">(' + esc(formatYearSpan(m)) + ')</small></span>' +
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

  /* ---------- Render Saved List View ---------- */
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
    var fmt = browseFormat ? browseFormat.value : 'all';
    var gid = browseGenre.value === '' ? -1 : Number(browseGenre.value);
    var sortBy = browseSort.value;

    var list = catalog.movies.filter(function (m) {
      if (fmt === 'movie' && !m.isMovie) return false;
      if (fmt === 'tv' && !m.isTv) return false;
      if (fmt === 'book' && !m.isBook) return false;
      if (fmt === 'game' && !m.isGame) return false;
      if (gid >= 0 && !m.gSet.has(gid)) return false;
      if (q && m.searchTitle.indexOf(q) < 0 && m.searchPeople.indexOf(q) < 0) return false;
      return true;
    });

    if (sortBy === 'imdb') list.sort(function (a, b) { return (b.ir10 - a.ir10) || (b.iv - a.iv); });
    else if (sortBy === 'votes') list.sort(function (a, b) { return b.iv - a.iv; });
    else if (sortBy === 'newest') list.sort(function (a, b) { return (b.y - a.y) || (b.iv - a.iv); });
    else if (sortBy === 'gems') {
      list = list.filter(function (m) { return m.iv < 180000 && m.ir10 >= 7.3; });
      list.sort(function (a, b) { return (b.ir10 - a.ir10) || (a.iv - b.iv); });
    } else if (sortBy === 'short') {
      list = list.filter(function (m) {
        if (m.isGame) return m.rt > 0 && m.rt <= 12;
        if (m.isBook) return m.pages > 0 && m.pages <= 280;
        if (m.isTv) return m.rt > 0 && m.rt <= 38;
        return m.rt >= 60 && m.rt <= 105;
      });
      list.sort(function (a, b) { return b.bq - a.bq; });
    } else {
      list.sort(function (a, b) { return b.bq - a.bq; });
    }

    var noun = fmt === 'game' ? 'video games' : (fmt === 'book' ? 'books' : (fmt === 'tv' ? 'shows' : (fmt === 'movie' ? 'movies' : 'movies, shows, books & games')));
    browseSub.textContent = list.length.toLocaleString() + ' ' + noun + ' matching archive view · sorted by ' + browseSort.options[browseSort.selectedIndex].text;
    var slice = list.slice(0, browseShown);
    browseGrid.innerHTML = slice.map(function (m) {
      return renderMovieCard({ movie: m, reasons: [] }, { hideDismiss: true });
    }).join('');
    browseMoreWrap.hidden = slice.length >= list.length;
  }

  /* ---------- Detail Modal (with Where to Watch (US) + 4-Way Cross-Media Adaptations!) ---------- */
  function openDetailModal(movieId) {
    var m = catalog.byId[Number(movieId)];
    if (!m) return;
    var wl = store.isWatchlisted(m.id);
    var seenRec = store.getSeen(m.id);
    var linked = engine.getLinkedCrossMedia(catalog, m.id);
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
      var ak = engine.ASPECT_KEYS[ai];
      var lbl = (m.isGame && GAME_ASPECT_SHORT[ak])
        ? GAME_ASPECT_SHORT[ak]
        : ((m.isBook && BOOK_ASPECT_SHORT[ak]) ? BOOK_ASPECT_SHORT[ak] : engine.ASPECT_LABELS[ak]);
      craftTop.push({ label: lbl, pct: Math.round(m.asp[ai] * 100) });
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

    var watchHtml = renderDetailWatchHtml(m);

    var adaptHtml = '';
    if (linked.length) {
      adaptHtml =
        '<div>' +
          '<h3 class="fg-label" style="margin:0 0 10px;">Also In Movies, Shows, Books &amp; Games</h3>' +
          '<div class="adapt-strip">' +
            linked.map(function (item) {
              var o = item.movie;
              var tag = o.isGame ? 'Game' : (o.isBook ? 'Book' : (o.isTv ? 'Show' : 'Movie'));
              return (
                '<button type="button" class="adapt-card" data-open-detail="' + o.id + '">' +
                  '<img src="' + esc(o.p) + '" alt="' + esc(o.t) + '" loading="lazy">' +
                  '<div class="adapt-copy">' +
                    '<span class="adapt-rel">' + esc(item.relation) + '</span>' +
                    '<span class="adapt-title">' + esc(o.t) + '</span>' +
                    '<span class="adapt-meta">' + tag + ' · ' + esc(formatYearSpan(o)) + ' · ★ ' + formatRatingShort(o) + '</span>' +
                  '</div>' +
                '</button>'
              );
            }).join('') +
          '</div>' +
        '</div>';
    }

    var simHtml = sim.map(function (s) {
      var sm = s.movie;
      var mTag = sm.isGame ? ' · GAME' : (sm.isBook ? ' · BOOK' : (sm.isTv ? ' · TV' : (m.media !== sm.media ? ' · FILM' : '')));
      return (
        '<button type="button" class="sim-card" data-open-detail="' + sm.id + '">' +
          '<img src="' + esc(sm.p) + '" alt="' + esc(sm.t) + '" loading="lazy">' +
          '<span class="sim-title">' + esc(sm.t) + '</span>' +
          '<span class="sim-sub">' + s.matchPct + '% · ★ ' + formatRatingShort(sm) + mTag + '</span>' +
        '</button>'
      );
    }).join('');

    var langName = LANG_NAMES[m.lang] || m.lang.toUpperCase();
    var statusInfo = tvStatusInfo(m);
    var topPills = '';
    if (m.isGame) {
      topPills = '<div class="spot-top-row"><span class="spot-format-pill game">Video Game</span>' +
        (m.playModes && m.playModes.length ? ('<span class="spot-format-pill status-ended">' + esc(m.playModes.join(' · ')) + '</span>') : '') + '</div>';
    } else if (m.isBook) {
      topPills = '<div class="spot-top-row"><span class="spot-format-pill book">Book</span><span class="spot-format-pill status-ended">' + (m.isNonFiction ? 'Non-Fiction' : 'Fiction') + '</span></div>';
    } else if (m.isTv) {
      topPills = '<div class="spot-top-row"><span class="spot-format-pill">' + (m.tvKind === 2 ? 'Miniseries' : 'TV Series') + '</span>' +
        (statusInfo && m.tvKind !== 2 ? ('<span class="spot-format-pill ' + statusInfo.cls + '">' + esc(statusInfo.label) + '</span>') : '') + '</div>';
    }

    var metaExtra = '';
    if (m.isGame) {
      if (m.rt) metaExtra += '<span>· ~' + m.rt + ' hrs</span>';
      if (m.steamPct) metaExtra += '<span class="meta-pill">' + m.steamPct + '% Steam Positive</span>';
    } else if (m.isBook) {
      if (m.pages) metaExtra += '<span>· ' + m.pages + ' pages</span>';
      if (m.series) metaExtra += '<span class="meta-pill">' + esc(m.series) + '</span>';
    } else if (m.isTv) {
      if (m.tvKind === 2) {
        metaExtra += '<span>· Miniseries' + (m.episodes ? (' (' + m.episodes + ' eps)') : '') + '</span>';
      } else if (m.seasons) {
        metaExtra += '<span>· ' + m.seasons + (m.seasons === 1 ? ' Season' : ' Seasons') + (m.episodes ? (' (' + m.episodes + ' eps)') : '') + '</span>';
      }
      if (m.rt) metaExtra += '<span>· ' + m.rt + 'm/ep</span>';
    } else if (m.rt) {
      metaExtra += '<span>· ' + formatRuntime(m.rt) + '</span>';
    }

    var ratingChip = m.isGame
      ? ('<span class="imdb-chip">★ ' + m.ir.toFixed(1) + ' (' + formatVotes(m.iv) + ' reviews)</span>')
      : (m.isBook
        ? ('<span class="imdb-chip">★ ' + m.ir.toFixed(2) + ' (' + formatVotes(m.iv) + ' ratings)</span>')
        : ('<span class="imdb-chip">IMDb ' + m.ir.toFixed(1) + ' (' + formatVotes(m.iv) + ')</span>'));

    var extLinkHtml = '';
    if (m.isGame) {
      var gu = externalGameUrl(m);
      extLinkHtml = '<a class="btn btn-ghost" href="' + esc(gu.url) + '" target="_blank" rel="noopener">' + esc(gu.label) + '</a>';
    } else if (m.isBook) {
      extLinkHtml = '<a class="btn btn-ghost" href="' + esc(externalBookUrl(m)) + '" target="_blank" rel="noopener">Goodreads ↗</a>';
    } else if (m.tc) {
      extLinkHtml = '<a class="btn btn-ghost" href="https://www.imdb.com/title/' + esc(m.tc) + '/" target="_blank" rel="noopener">IMDb ↗</a>';
    }

    var dnaTitle = m.isGame ? 'Game Craft & Gameplay DNA' : (m.isBook ? 'Book Craft DNA' : (m.isTv ? 'Series Craft DNA' : 'Film Craft DNA'));
    var dirHeading = m.isGame ? 'Developer / Creator (click to filter)' : (m.isBook ? 'Author (click to filter)' : (m.isTv ? 'Created / Directed By (click to filter)' : 'Directed By (click to filter)'));
    var dirRole = m.isGame ? 'Developer' : (m.isBook ? 'Author' : (m.isTv ? 'Creator' : 'Director'));
    var stHeading = m.isGame ? 'Publisher' : (m.isBook ? 'Publisher' : (m.isTv ? 'Network / Studio' : 'Studios'));
    var stRole = m.isGame ? 'Game Publisher' : (m.isBook ? 'Publisher' : (m.isTv ? 'Network' : 'Studio'));
    var rateCta = seenRec ? ('Your Rating: ' + seenRec.r + '★ · Edit') : (m.isGame ? 'Mark Played & Rate' : (m.isBook ? 'Mark Read & Rate' : 'Mark Seen & Rate'));
    var wlCta = wl ? '✓ On Saved List' : (m.isGame ? '+ Want to Play' : (m.isBook ? '+ Want to Read' : '+ Want to Watch'));

    var gamePlatformsBlock = '';
    if (m.isGame && m.platforms && m.platforms.length) {
      gamePlatformsBlock =
        '<div class="reason-row">' +
          m.platforms.map(function (pl) { return '<span class="cw-pill plat">' + esc(pl) + '</span>'; }).join('') +
        '</div>';
    }

    dmContent.innerHTML =
      '<div class="dm-hero">' +
        '<div class="spot-backdrop" style="' + bgStyle + '"></div>' +
        '<div class="spot-vignette"></div>' +
        '<div class="dm-grid">' +
          '<img class="dm-poster" src="' + esc(m.p) + '" alt="' + esc(m.t) + '">' +
          '<div class="spot-copy">' +
            topPills +
            '<h2 class="spot-title" id="dm-title">' + esc(m.t) + '</h2>' +
            (m.tl ? ('<p class="spot-tagline">“' + esc(m.tl) + '”</p>') : '') +
            '<div class="meta-strip">' +
              '<span>' + esc(formatYearSpan(m)) + '</span>' +
              metaExtra +
              (!m.isBook && !m.isGame && m.mpaa !== 'NR' ? ('<span class="meta-pill">' + esc(m.mpaa) + '</span>') : '') +
              (!m.isGame ? ('<span>· ' + esc(langName) + '</span>') : '') +
              ratingChip +
              (m.mc ? ('<span class="meta-pill">Metacritic ' + m.mc + '</span>') : '') +
            '</div>' +
            gamePlatformsBlock +
            '<div class="reason-row">' +
              m.genres.map(function (g) { return '<span class="reason-chip">' + esc(g) + '</span>'; }).join('') +
            '</div>' +
            '<p class="spot-overview">' + esc(cleanOverview(m.ov)) + '</p>' +
            '<div class="spot-actions">' +
              '<button type="button" class="btn btn-primary" data-open-rate="' + m.id + '">' + rateCta + '</button>' +
              '<button type="button" class="btn btn-subtle' + (wl ? ' active-wl' : '') + '" data-toggle-wl="' + m.id + '">' + wlCta + '</button>' +
              '<button type="button" class="btn btn-subtle" data-add-seed="' + m.id + '">Find Similar</button>' +
              extLinkHtml +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div>' +
      '<div class="dm-body">' +
        watchHtml +
        adaptHtml +
        '<div>' +
          '<h3 class="fg-label" style="margin:0 0 10px;">' + dnaTitle + '</h3>' +
          '<div class="breakdown-grid" style="grid-template-columns:repeat(auto-fit,minmax(130px,1fr));">' + craftHtml + '</div>' +
        '</div>' +
        '<div class="credits-grid">' +
          (m.d.length ? ('<div class="credit-block"><h4>' + dirHeading + '</h4><div class="person-links">' + personButtons(m.d, 'person', dirRole) + '</div></div>') : '') +
          (m.c.length ? ('<div class="credit-block"><h4>Starring</h4><div class="person-links">' + personButtons(m.c.slice(0, 6), 'person', 'Actor') + '</div></div>') : '') +
          (m.cp.length ? ('<div class="credit-block"><h4>Music &amp; Score</h4><div class="person-links">' + personButtons(m.cp, 'person', 'Composer') + '</div></div>') : '') +
          (m.dp.length ? ('<div class="credit-block"><h4>Cinematography</h4><div class="person-links">' + personButtons(m.dp, 'person', 'Cinematographer') + '</div></div>') : '') +
          (m.w.length ? ('<div class="credit-block"><h4>Written By</h4><div class="person-links">' + personButtons(m.w.slice(0, 3), 'person', 'Writer') + '</div></div>') : '') +
          (m.st.length ? ('<div class="credit-block"><h4>' + stHeading + '</h4><div class="person-links">' + personButtons(m.st, 'studio', stRole) + '</div></div>') : '') +
        '</div>' +
        '<div>' +
          '<h3 class="fg-label" style="margin:0 0 12px;">6 Closest Matches Across Movies, Shows, Books &amp; Games</h3>' +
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

    if (rmEyebrow) {
      rmEyebrow.textContent = m.isGame
        ? 'Log & Rate Video Game'
        : (m.isBook
          ? 'Log & Rate Book'
          : (m.isTv ? (m.tvKind === 2 ? 'Log & Rate Miniseries' : 'Log & Rate Show') : 'Log & Rate Movie'));
    }
    rmPoster.src = m.p || '';
    rmPoster.alt = m.t;
    rmTitle.textContent = m.t;
    if (m.isGame) {
      var gParts = [formatYearSpan(m)];
      if (m.directors[0]) gParts.push(m.directors[0]);
      if (m.platformsShort.length) gParts.push(m.platformsShort.join('/'));
      gParts.push('★ ' + m.ir.toFixed(1));
      rmMeta.textContent = gParts.join(' · ');
    } else if (m.isBook) {
      var bParts = [formatYearSpan(m)];
      if (m.directors[0]) bParts.push(m.directors[0]);
      if (m.pages) bParts.push(m.pages + 'p');
      bParts.push('★ ' + m.ir.toFixed(2));
      rmMeta.textContent = bParts.join(' · ');
    } else if (m.isTv) {
      var parts = [formatYearSpan(m)];
      if (m.seasons) parts.push(m.seasons + (m.seasons === 1 ? ' Season' : ' Seasons'));
      if (m.studios[0]) parts.push(m.studios[0]);
      parts.push('IMDb ' + m.ir.toFixed(1));
      rmMeta.textContent = parts.join(' · ');
    } else {
      rmMeta.textContent = m.y + (m.directors[0] ? (' · Dir. ' + m.directors[0]) : '') + ' · IMDb ' + m.ir.toFixed(1);
    }
    rmNote.value = existing ? (existing.note || '') : '';
    rmRemove.hidden = !existing;

    renderRateModalControls(m.media);
    rateModal.hidden = false;
  }

  function renderRateModalControls(mediaKind) {
    if (typeof mediaKind !== 'string' && rateDraft.movieId >= 0 && catalog && catalog.byId[rateDraft.movieId]) {
      mediaKind = catalog.byId[rateDraft.movieId].media;
    }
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
      var lbl = a.label;
      if (mediaKind === 'game' && GAME_ASPECT_FULL[a.id]) lbl = GAME_ASPECT_FULL[a.id];
      else if (mediaKind === 'book' && BOOK_ASPECT_FULL[a.id]) lbl = BOOK_ASPECT_FULL[a.id];
      return '<button type="button" class="' + cls + '" data-rate-asp="' + esc(a.id) + '">' + prefix + esc(lbl) + '</button>';
    }).join('');
  }

  /* ---------- Typeahead Dropdown Renderers ---------- */
  function renderOmniResults(q) {
    if (!q.trim()) {
      omniDropdown.hidden = true;
      return;
    }
    var res = engine.searchCatalog(catalog, q, { maxMovies: 8, maxEntities: 5 });
    if (!res.movies.length && !res.entities.length) {
      omniDropdown.innerHTML = '<div class="dd-section-label">No matches found for "' + esc(q) + '"</div>';
      omniDropdown.hidden = false;
      return;
    }
    var html = '';
    if (res.movies.length) {
      html += '<div class="dd-section-label">Movies, Shows, Books &amp; Games</div>';
      html += res.movies.map(function (m) {
        var extra = m.isGame
          ? (m.directors[0] || m.platformsShort.join('/') || '')
          : (m.isBook
            ? (m.directors[0] || '')
            : (m.isTv ? (m.studios[0] || m.directors[0] || '') : (m.directors[0] || '')));
        return (
          '<div class="dd-item" data-open-detail="' + m.id + '">' +
            '<img class="dd-thumb" src="' + esc(m.p) + '" alt="">' +
            '<div class="dd-copy">' +
              '<span class="dd-title">' + esc(m.t) + inlineMediaPillHtml(m) + ' (' + esc(formatYearSpan(m)) + ')</span>' +
              '<span class="dd-sub">★ ' + formatRatingShort(m) + ' · ' + esc(m.genres.slice(0, 2).join(', ')) + (extra ? (' · ' + esc(extra)) : '') + '</span>' +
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
      html += '<div class="dd-section-label">Directors, Authors, Developers, Cast &amp; Studios</div>';
      html += res.entities.map(function (e) {
        return (
          '<button type="button" class="dd-item" data-pick-entity-type="' + esc(e.type) + '" data-pick-entity-id="' + e.id + '" data-pick-entity-role="' + esc(e.role) + '">' +
            '<div class="dd-copy">' +
              '<span class="dd-title">' + esc(e.name) + '</span>' +
              '<span class="dd-sub">' + e.count + ' title' + (e.count === 1 ? '' : 's') + ' in archive</span>' +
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
    var res = engine.searchCatalog(catalog, q, { maxMovies: 8, maxEntities: 0 });
    if (!res.movies.length) {
      menuEl.innerHTML = '<div class="dd-section-label">No matching titles</div>';
      menuEl.hidden = false;
      return;
    }
    menuEl.innerHTML = res.movies.map(function (m) {
      var extra = m.isGame
        ? (m.directors[0] || m.platformsShort.join('/') || m.genres[0] || '')
        : (m.isBook
          ? (m.directors[0] || m.genres[0] || '')
          : (m.isTv ? (m.studios[0] || m.directors[0] || m.genres[0] || '') : (m.directors[0] || m.genres[0] || '')));
      return (
        '<button type="button" class="dd-item" data-' + actionAttr + '="' + m.id + '">' +
          '<img class="dd-thumb" src="' + esc(m.p) + '" alt="">' +
          '<div class="dd-copy">' +
            '<span class="dd-title">' + esc(m.t) + inlineMediaPillHtml(m) + ' (' + esc(formatYearSpan(m)) + ')</span>' +
            '<span class="dd-sub">★ ' + formatRatingShort(m) + ' · ' + esc(extra) + '</span>' +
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
      peopleMenu.innerHTML = '<div class="dd-section-label">No matching person, author, developer, studio, or network</div>';
      peopleMenu.hidden = false;
      return;
    }
    peopleMenu.innerHTML = res.entities.map(function (e) {
      return (
        '<button type="button" class="dd-item" data-pick-entity-type="' + esc(e.type) + '" data-pick-entity-id="' + e.id + '" data-pick-entity-role="' + esc(e.role) + '">' +
          '<div class="dd-copy">' +
            '<span class="dd-title">' + esc(e.name) + '</span>' +
            '<span class="dd-sub">' + e.count + ' title' + (e.count === 1 ? '' : 's') + '</span>' +
          '</div>' +
          '<span class="dd-entity-badge">' + esc(e.role) + '</span>' +
        '</button>'
      );
    }).join('');
    peopleMenu.hidden = false;
  }

  /* ---------- Event Delegation & Controls ---------- */
  document.addEventListener('click', function (e) {
    if (!omniDropdown.hidden && !document.getElementById('omni-search-wrap').contains(e.target)) {
      omniDropdown.hidden = true;
    }
    if (profileMenu && !profileMenu.hidden && profileSwitcher && !profileSwitcher.contains(e.target)) {
      profileMenu.hidden = true;
      btnProfileMenu.setAttribute('aria-expanded', 'false');
    }
    if (!seedMenu.hidden && !seedInput.parentElement.contains(e.target)) seedMenu.hidden = true;
    if (!peopleMenu.hidden && !peopleInput.parentElement.contains(e.target)) peopleMenu.hidden = true;
    if (!profileAddMenu.hidden && !profileAddInput.parentElement.contains(e.target)) profileAddMenu.hidden = true;

    /* Switch / Rename / Delete Profile */
    var swProf = e.target.closest('[data-switch-profile]');
    if (swProf) {
      var pid = swProf.dataset.switchProfile;
      if (store.switchProfile(pid)) {
        calDismissed = false;
        showToast('Switched to "' + store.getActiveProfile().name + '"');
      }
      profileMenu.hidden = true;
      btnProfileMenu.setAttribute('aria-expanded', 'false');
      return;
    }
    var rnProf = e.target.closest('[data-rename-profile]');
    if (rnProf) {
      e.stopPropagation();
      var rpid = rnProf.dataset.renameProfile;
      var cur = store.listProfiles().find(function (x) { return x.id === rpid; });
      var nextName = window.prompt('Rename profile:', cur ? cur.name : '');
      if (nextName && nextName.trim()) {
        store.renameProfile(rpid, nextName.trim());
        showToast('Renamed profile to "' + nextName.trim() + '"');
      }
      return;
    }
    var delProf = e.target.closest('[data-delete-profile]');
    if (delProf) {
      e.stopPropagation();
      var dpid = delProf.dataset.deleteProfile;
      store.deleteProfile(dpid);
      calDismissed = false;
      showToast('Deleted profile — active: "' + store.getActiveProfile().name + '"');
      return;
    }

    /* Quick Calibration Star */
    var calStar = e.target.closest('[data-cal-rate]');
    if (calStar) {
      var cid = Number(calStar.dataset.calRate);
      var st = Number(calStar.dataset.stars);
      store.setSeen(cid, st, [], [], '');
      showToast('Rated "' + catalog.byId[cid].t + '" ' + st + '★ — updated all 4 sections');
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

    /* Pick Person, Author, Studio, Network or Publisher */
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

    /* Toggle Saved List */
    var wlBtn = e.target.closest('[data-toggle-wl]');
    if (wlBtn) {
      e.stopPropagation();
      var wid = Number(wlBtn.dataset.toggleWl);
      var added = store.toggleWatchlist(wid);
      showToast(added ? ('Saved "' + catalog.byId[wid].t + '" to your list') : 'Removed from Saved List');
      if (!detailModal.hidden) openDetailModal(wid);
      return;
    }

    /* Dismiss */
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
      showToast('Removed rating');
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
  if (crossMediaPulse) {
    crossMediaPulse.addEventListener('click', function () {
      setView('profile');
    });
  }

  /* 4-Section Switchers (top Medium Deck + rail + quick results bar) */
  if (mediumTabs) {
    mediumTabs.addEventListener('click', function (e) {
      var b = e.target.closest('[data-fmt]');
      if (b) setFormatFilter(b.dataset.fmt);
    });
  }
  formatSeg.addEventListener('click', function (e) {
    var b = e.target.closest('[data-fmt]');
    if (b) setFormatFilter(b.dataset.fmt);
  });
  if (quickFormatSeg) {
    quickFormatSeg.addEventListener('click', function (e) {
      var b = e.target.closest('[data-fmt]');
      if (b) setFormatFilter(b.dataset.fmt);
    });
  }

  /* TV, Book, Game & Streaming Service sub-filters */
  seasonsSeg.addEventListener('click', function (e) {
    var b = e.target.closest('[data-sn]');
    if (!b) return;
    filters.seasons = b.dataset.sn;
    syncFilterUi();
    renderDiscover();
  });
  toggleFinishedOnly.addEventListener('change', function () {
    filters.finishedOnly = toggleFinishedOnly.checked;
    syncFilterUi();
    renderDiscover();
  });
  bookSeriesSeg.addEventListener('click', function (e) {
    var b = e.target.closest('[data-bs]');
    if (!b) return;
    filters.bookSeries = b.dataset.bs;
    syncFilterUi();
    renderDiscover();
  });
  bookCatSeg.addEventListener('click', function (e) {
    var b = e.target.closest('[data-bc]');
    if (!b) return;
    filters.bookCategory = b.dataset.bc;
    syncFilterUi();
    renderDiscover();
  });
  if (gamePlatformSeg) {
    gamePlatformSeg.addEventListener('click', function (e) {
      var b = e.target.closest('[data-pf]');
      if (!b) return;
      filters.gamePlatform = b.dataset.pf;
      syncFilterUi();
      renderDiscover();
    });
  }
  if (gameModeSeg) {
    gameModeSeg.addEventListener('click', function (e) {
      var b = e.target.closest('[data-gm]');
      if (!b) return;
      filters.gameMode = b.dataset.gm;
      syncFilterUi();
      renderDiscover();
    });
  }
  if (streamChips) {
    streamChips.addEventListener('click', function (e) {
      var b = e.target.closest('[data-stream]');
      if (!b) return;
      var svc = b.dataset.stream;
      var idx = filters.streamServices.indexOf(svc);
      if (idx >= 0) filters.streamServices.splice(idx, 1);
      else filters.streamServices.push(svc);
      syncFilterUi();
      renderDiscover();
    });
  }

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
    var lo = Math.max(1800, Math.min(2026, Number(yearMinIn.value) || 1920));
    var hi = Math.max(1800, Math.min(2026, Number(yearMaxIn.value) || 2026));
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

  toggleCrossMedia.addEventListener('change', function () {
    filters.crossMedia = toggleCrossMedia.checked;
    syncFilterUi();
    renderDiscover();
  });

  toggleWlOnly.addEventListener('change', function () {
    filters.watchlistOnly = toggleWlOnly.checked;
    if (filters.watchlistOnly) filters.format = 'all';
    syncFilterUi();
    renderDiscover();
  });

  toggleIncludeSeen.addEventListener('change', function () {
    filters.includeSeen = toggleIncludeSeen.checked;
    syncFilterUi();
    renderDiscover();
  });

  function resetAllFilters() {
    filters = createDefaultFilters(filters.format);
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

  /* Saved List rank button */
  btnRankWatchlist.addEventListener('click', function () {
    filters.watchlistOnly = true;
    filters.format = 'all';
    syncFilterUi();
    setView('discover');
    showToast('Ranking your Saved List across Movies, Shows, Books & Games');
  });

  /* Profile actions */
  profileSort.addEventListener('change', renderProfileView);
  btnExportProfile.addEventListener('click', function () {
    var blob = new Blob([store.exportJson()], { type: 'application/json' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'recommend-profile.json';
    a.click();
    showToast('Exported your Cross-Media Taste DNA profile');
  });
  inputImportProfile.addEventListener('change', function () {
    var file = inputImportProfile.files && inputImportProfile.files[0];
    if (!file) return;
    var fr = new FileReader();
    fr.onload = function () {
      try {
        store.importJson(fr.result);
        showToast('Imported your Taste DNA profile!');
      } catch (err) {
        showToast('Could not read profile JSON');
      }
    };
    fr.readAsText(file);
    inputImportProfile.value = '';
  });
  btnClearDismissed.addEventListener('click', function () {
    store.clearDismissed();
    showToast('Restored all dismissed titles');
  });

  /* Browse controls */
  browseSearch.addEventListener('input', function () { browseShown = 48; renderBrowseView(); });
  if (browseFormat) browseFormat.addEventListener('change', function () { browseShown = 48; renderBrowseView(); });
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
    showToast('Saved "' + m.t + '" (' + rateDraft.rating.toFixed(1) + '★) — updated all 4 sections');
  });

  rmRemove.addEventListener('click', function () {
    if (rateDraft.movieId < 0) return;
    store.removeSeen(rateDraft.movieId);
    rateModal.hidden = true;
    showToast('Removed rating');
  });

  /* Profile Switcher menu controls */
  if (btnProfileMenu) {
    btnProfileMenu.addEventListener('click', function () {
      var open = profileMenu.hidden;
      profileMenu.hidden = !open;
      btnProfileMenu.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) syncProfileUi();
    });
  }
  function createNewPersonProfile() {
    var nm = newProfileInput ? newProfileInput.value.trim() : '';
    var rec = store.createProfile(nm);
    if (newProfileInput) newProfileInput.value = '';
    calDismissed = false;
    filters = createDefaultFilters(filters.format);
    syncFilterUi();
    renderDiscover();
    if (profileMenu) profileMenu.hidden = true;
    if (btnProfileMenu) btnProfileMenu.setAttribute('aria-expanded', 'false');
    showToast('Created fresh unique profile "' + rec.name + '"!');
  }
  if (btnCreateProfile) btnCreateProfile.addEventListener('click', createNewPersonProfile);
  if (newProfileInput) {
    newProfileInput.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); createNewPersonProfile(); }
    });
  }
  if (btnCopyProfileLink) btnCopyProfileLink.addEventListener('click', copyPersonalLink);
  if (btnProfileShareLink) btnProfileShareLink.addEventListener('click', copyPersonalLink);
  function triggerShuffle() {
    store.rerollSeed();
    if (profileMenu) profileMenu.hidden = true;
    if (btnProfileMenu) btnProfileMenu.setAttribute('aria-expanded', 'false');
    showToast('Rolled a fresh unique lineup for "' + store.getActiveProfile().name + '"');
  }
  if (btnShufflePicks) btnShufflePicks.addEventListener('click', triggerShuffle);
  if (btnResultsShuffle) btnResultsShuffle.addEventListener('click', triggerShuffle);

  /* Global keyboard shortcuts */
  window.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      if (!rateModal.hidden) { rateModal.hidden = true; return; }
      if (!detailModal.hidden) { detailModal.hidden = true; return; }
      if (profileMenu && !profileMenu.hidden) { profileMenu.hidden = true; btnProfileMenu.setAttribute('aria-expanded', 'false'); return; }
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
    syncProfileUi();
    if (activeView === 'discover') renderDiscover();
    else if (activeView === 'profile') renderProfileView();
    else if (activeView === 'watchlist') renderWatchlistView();
    else if (activeView === 'browse') renderBrowseView();
  });

  /* ---------- Bootstrap Catalog ---------- */
  async function boot() {
    try {
      bootLoaderText.textContent = 'Loading movies, shows, books & games archive…';
      var res = await fetch('data/movies.json?v=5');
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var raw = await res.json();

      bootLoaderText.textContent = 'Indexing streaming availability, games, creators & adaptation links…';
      catalog = engine.hydrateCatalog(raw);
      store.bindCatalog(catalog);

      /* Import shared personal link (#p=...) cleanly into its own separate profile slot */
      function tryImportShareHash() {
        if (!window.location.hash || window.location.hash.indexOf('#p=') !== 0) return null;
        var imported = store.importFromShareHash(window.location.hash);
        if (imported && window.history && window.history.replaceState) {
          window.history.replaceState(null, '', window.location.pathname + window.location.search);
        }
        return imported;
      }
      var importedShared = tryImportShareHash();
      window.addEventListener('hashchange', function () {
        var imp = tryImportShareHash();
        if (imp) {
          calDismissed = false;
          showToast('Loaded "' + imp.name + '" into its own profile!');
        }
      });

      catalogMeta.textContent = catalog.movieCount.toLocaleString() + ' movies · ' + catalog.showCount.toLocaleString() + ' shows · ' + catalog.bookCount.toLocaleString() + ' books · ' + catalog.gameCount.toLocaleString() + ' games';
      if (secCountMovie) secCountMovie.textContent = catalog.movieCount.toLocaleString();
      if (secCountTv) secCountTv.textContent = catalog.showCount.toLocaleString();
      if (secCountBook) secCountBook.textContent = catalog.bookCount.toLocaleString();
      if (secCountGame) secCountGame.textContent = catalog.gameCount.toLocaleString();

      buildFilterControls();
      syncCounts();
      syncProfileUi();
      syncFilterUi();
      renderDiscover();

      bootLoader.classList.add('done');
      if (importedShared) {
        showToast('Loaded "' + importedShared.name + '" into its own profile!');
      }

      /* Clean debug handle for automated end-to-end verification */
      window.__movie = {
        getCatalogCount: function () { return catalog ? catalog.count : 0; },
        getMovieCount: function () { return catalog ? catalog.movieCount : 0; },
        getShowCount: function () { return catalog ? catalog.showCount : 0; },
        getBookCount: function () { return catalog ? catalog.bookCount : 0; },
        getGameCount: function () { return catalog ? catalog.gameCount : 0; },
        getLastOutput: function () { return lastRecOutput; },
        getFilters: function () { return filters; },
        getStore: function () { return store; },
        getActiveProfile: function () { return store.getActiveProfile(); },
        createProfile: function (name) { return store.createProfile(name); },
        switchProfile: function (id) { return store.switchProfile(id); },
        rerollSeed: function () { return store.rerollSeed(); },
        setFormat: setFormatFilter,
        findMovieId: function (title, mediaOrIsTv) {
          var q = title.toLowerCase();
          var m = catalog.movies.find(function (x) {
            if (x.t.toLowerCase() !== q) return false;
            if (typeof mediaOrIsTv === 'string') return x.media === mediaOrIsTv;
            if (typeof mediaOrIsTv === 'boolean') return x.isTv === mediaOrIsTv;
            return true;
          });
          return m ? m.id : -1;
        },
        setView: setView,
        openDetail: openDetailModal,
        openRate: openRateModal
      };
    } catch (err) {
      bootLoaderText.textContent = 'Could not load archive: ' + (err.message || err);
    }
  }

  boot();
})();
