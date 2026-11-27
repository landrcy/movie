/* RECOMMEND — Multi-Signal Hybrid 4-Media Recommendation Engine (Movies · Shows · Books · Games)
   Combines:
   1. TF-IDF Semantic Keyword + Synopsis Vector Cosine Similarity
   2. 12-Dimension Craft & Aspect DNA Matching (steered directly by "What you liked" tags!)
   3. Creative Collaboration Graph (Directors, Authors, Game Developers/Creators, Cast, Networks, Studios, Publishers)
   4. Pairwise Nearest-Loved-Title & Active-Seed Similarity across all 4 sections
   5. Curated Mood/Vibe Alignment + Genre Include/Exclude + US Streaming Service Filtering (Free / Included)
   6. Bayesian Rating Quality + Continuous Crowd-Pleaser <-> Hidden Gem Discovery Dial
   7. Saved List Intent Signal & Night-Pick Mode
   8. MMR Diversity Re-ranking + Truthful Per-Title Match Explanations
   Runs 100% locally in-browser in ~12–22ms across 14,500+ titles. */
window.MOVIE = window.MOVIE || {};

(function () {
  'use strict';

  var ASPECT_KEYS = ['story', 'twists', 'acting', 'directing', 'visuals', 'score', 'tension', 'humor', 'emotion', 'world', 'vibe', 'dialogue'];
  var ASPECT_LABELS = {
    story: 'Story',
    twists: 'Twists',
    acting: 'Acting',
    directing: 'Directing',
    visuals: 'Visuals',
    score: 'Score',
    tension: 'Tension',
    humor: 'Humor',
    emotion: 'Emotion',
    world: 'Worldbuilding',
    vibe: 'Atmosphere',
    dialogue: 'Dialogue'
  };

  /* Platform & Play Mode bitmasks matching tools/add_games_and_streaming.py */
  var PF_BITS = [
    { bit: 1,  key: 'pc',     label: 'PC',          short: 'PC' },
    { bit: 2,  key: 'ps',     label: 'PlayStation', short: 'PS' },
    { bit: 4,  key: 'xbox',   label: 'Xbox',        short: 'Xbox' },
    { bit: 8,  key: 'switch', label: 'Switch',      short: 'Switch' },
    { bit: 16, key: 'mobile', label: 'Mobile',      short: 'Mobile' }
  ];
  var GM_BITS = [
    { bit: 1, key: 'solo', label: 'Solo' },
    { bit: 2, key: 'coop', label: 'Co-op' },
    { bit: 4, key: 'mp',   label: 'Multiplayer' }
  ];

  /* Which 12-dim aspects map to each curated mood pill */
  var MOOD_ASPECT_BOOST = {
    'mind-bending':  [1, 10, 0],     /* twists, vibe, story */
    'slow-burn':     [10, 6, 3],     /* vibe, tension, directing */
    'feel-good':     [8, 7, 2],      /* emotion, humor, acting */
    'adrenaline':    [6, 4, 9],      /* tension, visuals, world */
    'dark-gritty':   [6, 10, 2],     /* tension, vibe, acting */
    'witty':         [7, 11, 0],     /* humor, dialogue, story */
    'visual-feast':  [4, 9, 5],      /* visuals, world, score */
    'tearjerker':    [8, 2, 5],      /* emotion, acting, score */
    'cozy':          [8, 7, 10],     /* emotion, humor, vibe */
    'whodunit':      [1, 0, 11],     /* twists, story, dialogue */
    'arthouse':      [10, 3, 4],     /* vibe, directing, visuals */
    'epic':          [9, 5, 4]       /* world, score, visuals */
  };

  function expandPoster(p) {
    if (!p) return '';
    if (p.indexOf('http') === 0) return p;
    return 'https://image.tmdb.org/t/p/w342' + p;
  }

  function expandBackdrop(bg) {
    if (!bg) return '';
    if (bg.indexOf('http') === 0) return bg;
    return 'https://image.tmdb.org/t/p/w780' + bg;
  }

  function normStr(s) {
    return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }

  /* Fast deterministic 0..1 mixer so every person / profile gets a unique curated ordering */
  function hashMix(seed, id) {
    var x = ((seed | 0) ^ Math.imul((id + 1) | 0, 2654435761)) >>> 0;
    x = Math.imul(x ^ (x >>> 16), 2246822507) >>> 0;
    x = Math.imul(x ^ (x >>> 13), 3266489909) >>> 0;
    return ((x ^ (x >>> 16)) >>> 0) / 4294967296;
  }

  function decodePlatforms(mask) {
    var out = [];
    for (var i = 0; i < PF_BITS.length; i++) {
      if (mask & PF_BITS[i].bit) out.push(PF_BITS[i].label);
    }
    return out;
  }

  function decodePlatformsShort(mask) {
    var out = [];
    for (var i = 0; i < PF_BITS.length; i++) {
      if (mask & PF_BITS[i].bit) out.push(PF_BITS[i].short);
    }
    return out;
  }

  function decodePlayModes(mask) {
    var out = [];
    for (var i = 0; i < GM_BITS.length; i++) {
      if (mask & GM_BITS[i].bit) out.push(GM_BITS[i].label);
    }
    return out;
  }

  /**
   * Unpacks compact string-interned data/movies.json (v4) into fast indexed runtime catalog.
   */
  function hydrateCatalog(raw) {
    var dict = raw.dict;
    var genres = dict.genres || [];
    var people = dict.people || [];
    var studios = dict.studios || [];
    var keywords = dict.keywords || [];
    var moods = dict.moods || [];
    var kwIdf = dict.kwIdf || [];
    var providers = dict.providers || [];

    var n = raw.movies.length;
    var movies = new Array(n);
    var byId = new Array(n);
    var byTc = new Map();
    var movieCount = 0;
    var showCount = 0;
    var bookCount = 0;
    var gameCount = 0;

    var TV_NETWORKS = new Set([
      'HBO', 'Netflix', 'Apple TV+', 'FX', 'AMC', 'Prime Video', 'Hulu', 'BBC',
      'Disney+', 'Paramount+', 'Peacock', 'Showtime', 'Starz', 'Adult Swim',
      'Comedy Central', 'Cartoon Network', 'NBC', 'CBS', 'ABC', 'FOX', 'The CW',
      'Syfy', 'USA Network', 'TNT', 'Channel 4', 'ITV', 'Sky Atlantic', 'Crunchyroll',
      'NHK', 'tvN', 'Anime'
    ]);

    /* Track person & studio prominence for fast smart autocomplete */
    var personScore = new Float32Array(people.length);
    var personRole = new Uint8Array(people.length); /* 1=dir/creator, 2=actor, 3=composer, 4=writer, 5=cinematographer, 6=author, 7=developer */
    var personHasBook = new Uint8Array(people.length);
    var personHasScreen = new Uint8Array(people.length);
    var personHasGame = new Uint8Array(people.length);
    var personCount = new Int32Array(people.length);
    var studioCount = new Int32Array(studios.length);
    var studioScore = new Float32Array(studios.length);
    var studioHasBook = new Uint8Array(studios.length);
    var studioHasScreen = new Uint8Array(studios.length);
    var studioHasGame = new Uint8Array(studios.length);

    for (var i = 0; i < n; i++) {
      var r = raw.movies[i];
      var mt = r.mt || (r.tv ? r.tv : 0); /* 0=movie, 1=tv series, 2=miniseries, 3=book, 4=game */
      var isTv = (mt === 1 || mt === 2);
      var isBook = (mt === 3);
      var isGame = (mt === 4);
      var isMovie = (mt === 0);
      var media = isGame ? 'game' : (isBook ? 'book' : (isTv ? 'tv' : 'movie'));
      if (isGame) gameCount++;
      else if (isBook) bookCount++;
      else if (isTv) showCount++;
      else movieCount++;

      var kw = r.kw || [];
      var kwMap = new Map();
      var kwNormSq = 0;
      for (var k = 0; k < kw.length; k++) {
        var kid = kw[k];
        var w = kwIdf[kid] || 1.5;
        var w2 = w * (k < 6 ? 1.15 : 0.92);
        kwMap.set(kid, w2);
        kwNormSq += w2 * w2;
      }

      var aspArr = new Float32Array(12);
      var rawAsp = r.asp || [];
      var aspNormSq = 0;
      for (var a = 0; a < 12; a++) {
        var v = (rawAsp[a] || 30) / 100.0;
        aspArr[a] = v;
        aspNormSq += v * v;
      }

      var dirNames = (r.d || []).map(function (id) { return people[id]; });
      var castNames = (r.c || []).map(function (id) { return people[id]; });
      var writerNames = (r.w || []).map(function (id) { return people[id]; });
      var compNames = (r.cp || []).map(function (id) { return people[id]; });
      var dopNames = (r.dp || []).map(function (id) { return people[id]; });
      var studioNames = (r.st || []).map(function (id) { return studios[id]; });
      var genreNames = (r.g || []).map(function (id) { return genres[id]; });
      var moodNames = (r.md || []).map(function (id) { return moods[id]; });

      var rawIr = r.ir || 0;
      /* Map 5-star book ratings onto comparable 10-point scale; Movies, Shows & Games are already 10-point! */
      var ir10 = isBook
        ? Math.max(4.0, Math.min(9.5, (rawIr - 3.0) * 3.0 + 4.6))
        : rawIr;

      var popWeight = Math.log10((r.iv || 1000) + 10) * (ir10 || 6.5);
      var dIds = r.d || [];
      for (var di = 0; di < dIds.length; di++) {
        var dp = dIds[di];
        personCount[dp]++;
        personScore[dp] += popWeight * 1.8;
        if (isGame) {
          personHasGame[dp] = 1;
          if (!personRole[dp]) personRole[dp] = 7;
        } else if (isBook) {
          personHasBook[dp] = 1;
          if (!personRole[dp]) personRole[dp] = 6;
        } else {
          personHasScreen[dp] = 1;
          personRole[dp] = 1;
        }
      }
      var cIds = r.c || [];
      for (var ci = 0; ci < cIds.length; ci++) {
        var cp = cIds[ci];
        personCount[cp]++;
        personScore[cp] += popWeight * (ci < 2 ? 1.2 : 0.7);
        personHasScreen[cp] = 1;
        if (!personRole[cp]) personRole[cp] = 2;
      }
      var cpIds = r.cp || [];
      for (var cpi = 0; cpi < cpIds.length; cpi++) {
        var cpid = cpIds[cpi];
        personCount[cpid]++;
        personScore[cpid] += popWeight * 1.1;
        personHasScreen[cpid] = 1;
        if (!personRole[cpid]) personRole[cpid] = 3;
      }
      var wIds = r.w || [];
      for (var wi = 0; wi < wIds.length; wi++) {
        var wid = wIds[wi];
        personCount[wid]++;
        personScore[wid] += popWeight * 0.9;
        personHasScreen[wid] = 1;
        if (!personRole[wid]) personRole[wid] = 4;
      }
      var dpIds = r.dp || [];
      for (var dpi = 0; dpi < dpIds.length; dpi++) {
        var dpid = dpIds[dpi];
        personCount[dpid]++;
        personScore[dpid] += popWeight * 0.8;
        personHasScreen[dpid] = 1;
        if (!personRole[dpid]) personRole[dpid] = 5;
      }
      var stIds = r.st || [];
      for (var si = 0; si < stIds.length; si++) {
        var sid = stIds[si];
        studioCount[sid]++;
        studioScore[sid] += popWeight;
        if (isGame) studioHasGame[sid] = 1;
        else if (isBook) studioHasBook[sid] = 1;
        else studioHasScreen[sid] = 1;
      }

      /* Unpack tiered US streaming availability (`wv`: [freeIds, subIds, buyIds, priceStr]) */
      var wv = r.wv || null;
      var streamFree = [];
      var streamSub = [];
      var streamBuy = [];
      var streamPrice = '';
      var streamFreeSubSet = null;
      if (wv && Array.isArray(wv)) {
        var fArr = wv[0] || [];
        var sArr = wv[1] || [];
        var bArr = wv[2] || [];
        streamPrice = wv[3] || '';
        for (var fi = 0; fi < fArr.length; fi++) {
          if (providers[fArr[fi]]) streamFree.push(providers[fArr[fi]]);
        }
        for (var si3 = 0; si3 < sArr.length; si3++) {
          if (providers[sArr[si3]]) streamSub.push(providers[sArr[si3]]);
        }
        for (var bi = 0; bi < bArr.length; bi++) {
          if (providers[bArr[bi]]) streamBuy.push(providers[bArr[bi]]);
        }
        if (streamFree.length || streamSub.length) {
          streamFreeSubSet = new Set(streamFree.concat(streamSub));
        }
      }

      var pfMask = r.pf || 0;
      var gmMask = r.gm || 0;
      var relIds = r.rel || [];
      var m = {
        id: i,
        tc: r.tc || '',
        mt: mt,
        media: media,
        isMovie: isMovie,
        isTv: isTv,
        isBook: isBook,
        isGame: isGame,
        tvKind: isTv ? mt : 0,
        seasons: r.sn || 0,
        episodes: r.ep || 0,
        endYear: r.ey || 0,
        runStatus: r.rs || '',
        pages: r.pg || 0,
        series: r.sr || '',
        isNonFiction: !!r.nf,
        pfMask: pfMask,
        platforms: isGame ? decodePlatforms(pfMask) : [],
        platformsShort: isGame ? decodePlatformsShort(pfMask) : [],
        gmMask: gmMask,
        playModes: isGame ? decodePlayModes(gmMask) : [],
        steamPct: r.sp || 0,
        streamFree: streamFree,
        streamSub: streamSub,
        streamBuy: streamBuy,
        streamPrice: streamPrice,
        streamFreeSubSet: streamFreeSubSet,
        hasFreeStream: streamFree.length > 0,
        hasSubStream: streamSub.length > 0,
        hasBuyStream: streamBuy.length > 0,
        jw: r.jw || '',
        rel: relIds,
        relSet: new Set(relIds),
        t: r.t,
        y: r.y || 0,
        rt: r.rt || 0,
        ir: rawIr,
        ir10: ir10,
        iv: r.iv || 0,
        tr: r.tr || 0,
        mc: r.mc || 0,
        bq: r.bq || 0.5,
        mpaa: r.mp || 'NR',
        lang: r.lg || 'en',
        g: r.g || [],
        gSet: new Set(r.g || []),
        genres: genreNames,
        d: dIds,
        w: wIds,
        c: cIds,
        cp: cpIds,
        dp: dpIds,
        st: stIds,
        directors: dirNames,
        writers: writerNames,
        cast: castNames,
        composers: compNames,
        dops: dopNames,
        studios: studioNames,
        kw: kw,
        kwMap: kwMap,
        kwNorm: Math.sqrt(kwNormSq) || 1,
        md: r.md || [],
        mdSet: new Set(r.md || []),
        moods: moodNames,
        asp: aspArr,
        aspNorm: Math.sqrt(aspNormSq) || 1,
        p: expandPoster(r.p),
        bg: expandBackdrop(r.bg),
        ov: r.ov || '',
        tl: r.tl || '',
        searchTitle: normStr(r.t + (r.sr ? (' ' + r.sr) : '')),
        searchYear: String(r.y || ''),
        searchPeople: normStr(dirNames.concat(castNames, compNames, writerNames, studioNames).join(' '))
      };
      movies[i] = m;
      byId[i] = m;
      if (m.tc) byTc.set(m.tc, m);
    }

    var ROLE_NAMES = ['', 'Director / Creator', 'Actor', 'Composer', 'Writer', 'Cinematographer', 'Author', 'Developer'];
    var peopleIndex = [];
    for (var pi = 0; pi < people.length; pi++) {
      if (personCount[pi] > 0) {
        var rLbl = ROLE_NAMES[personRole[pi]] || 'Crew';
        if (personHasGame[pi] && (personHasBook[pi] || personHasScreen[pi])) rLbl = 'Cross-Media Creator';
        else if (personHasGame[pi]) rLbl = 'Developer';
        else if (personHasBook[pi] && personHasScreen[pi]) rLbl = 'Author & Writer';
        else if (personHasBook[pi]) rLbl = 'Author';
        peopleIndex.push({
          id: pi,
          type: 'person',
          name: people[pi],
          norm: normStr(people[pi]),
          role: rLbl,
          count: personCount[pi],
          score: personScore[pi]
        });
      }
    }
    peopleIndex.sort(function (a, b) { return b.score - a.score; });

    var studioIndex = [];
    for (var sti = 0; sti < studios.length; sti++) {
      if (studioCount[sti] >= 3) {
        var stRole = 'Studio';
        if (TV_NETWORKS.has(studios[sti])) stRole = 'Network';
        else if (studioHasGame[sti] && !studioHasScreen[sti] && !studioHasBook[sti]) stRole = 'Game Publisher';
        else if (studioHasBook[sti] && !studioHasScreen[sti] && !studioHasGame[sti]) stRole = 'Publisher';
        studioIndex.push({
          id: sti,
          type: 'studio',
          name: studios[sti],
          norm: normStr(studios[sti]),
          role: stRole,
          count: studioCount[sti],
          score: studioScore[sti]
        });
      }
    }
    studioIndex.sort(function (a, b) { return b.score - a.score; });

    var starterIds = raw.starterIds || [];
    var starterIdsByMedia = { movie: [], tv: [], book: [], game: [] };
    for (var si2 = 0; si2 < starterIds.length; si2++) {
      var sm = byId[starterIds[si2]];
      if (sm && starterIdsByMedia[sm.media]) starterIdsByMedia[sm.media].push(sm.id);
    }

    return {
      version: raw.version,
      count: n,
      movieCount: movieCount,
      showCount: showCount,
      bookCount: bookCount,
      gameCount: gameCount,
      movies: movies,
      byId: byId,
      byTc: byTc,
      genres: genres,
      people: people,
      studios: studios,
      keywords: keywords,
      moods: moods,
      kwIdf: kwIdf,
      providers: providers,
      peopleIndex: peopleIndex,
      studioIndex: studioIndex,
      starterIds: starterIds,
      starterIdsByMedia: starterIdsByMedia
    };
  }

  function addMapWeight(map, key, delta) {
    map.set(key, (map.get(key) || 0) + delta);
  }

  function mediaLabel(m) {
    if (!m) return 'Title';
    if (m.isGame) return 'Game';
    if (m.isBook) return 'Book';
    if (m.isTv) return m.tvKind === 2 ? 'Miniseries' : 'Show';
    return 'Film';
  }

  function adaptationReasonText(source, target) {
    if (source.isGame && target.isMovie) return 'Film adaptation of ' + source.t;
    if (source.isGame && target.isTv) return 'TV adaptation of ' + source.t;
    if (source.isGame && target.isBook) return 'Book universe behind ' + source.t;
    if (source.isBook && target.isGame) return 'Video game in the ' + source.t + ' world';
    if ((source.isMovie || source.isTv) && target.isGame) return 'Game in the ' + source.t + ' universe';
    if (source.isBook && target.isMovie) return 'Film adaptation of ' + source.t;
    if (source.isBook && target.isTv) return 'TV adaptation of ' + source.t;
    if (source.isMovie && target.isBook) return 'Book behind ' + source.t;
    if (source.isTv && target.isBook) return 'Source book for ' + source.t;
    return 'Same universe as ' + source.t;
  }

  /**
   * Pairwise similarity between any two titles across Movies, Shows & Books (0..1),
   * optionally steered by the user's liked aspect tags on the reference title!
   */
  function pairwiseMovieSim(a, b, likeSet) {
    /* 1. Keyword TF-IDF cosine */
    var dot = 0;
    a.kwMap.forEach(function (wa, kid) {
      var wb = b.kwMap.get(kid);
      if (wb) dot += wa * wb;
    });
    var kwSim = dot / (a.kwNorm * b.kwNorm);

    /* 2. Genre Jaccard */
    var gInter = 0;
    for (var i = 0; i < a.g.length; i++) {
      if (b.gSet.has(a.g[i])) gInter++;
    }
    var gUnion = a.g.length + b.g.length - gInter;
    var genSim = gUnion > 0 ? (gInter / gUnion) : 0;

    /* 3. Aspect DNA similarity (weighted toward user's liked aspects if specified!) */
    var aspDot = 0, aN = 0, bN = 0;
    for (var j = 0; j < 12; j++) {
      var aw = (likeSet && likeSet.has(ASPECT_KEYS[j])) ? 2.4 : 1.0;
      var va = a.asp[j] * aw;
      var vb = b.asp[j] * aw;
      aspDot += va * vb;
      aN += va * va;
      bN += vb * vb;
    }
    var aspSim = aspDot / (Math.sqrt(aN * bN) || 1);

    /* 4. Mood overlap */
    var mInter = 0;
    for (var mi = 0; mi < a.md.length; mi++) {
      if (b.mdSet.has(a.md[mi])) mInter++;
    }
    var mUnion = a.md.length + b.md.length - mInter;
    var moodSim = mUnion > 0 ? (mInter / mUnion) : 0;

    /* 5. Creative graph overlap (director/author/creator, writer, composer, cinematographer, lead cast) */
    var pplBonus = 0;
    var wantScore = likeSet && likeSet.has('score');
    var wantVis = likeSet && likeSet.has('visuals');
    var wantDir = likeSet && (likeSet.has('directing') || likeSet.has('vibe'));
    var wantAct = likeSet && likeSet.has('acting');

    for (var di = 0; di < a.d.length; di++) {
      var did = a.d[di];
      if (b.d.indexOf(did) >= 0) pplBonus += wantDir ? 0.30 : 0.22;
      else if (b.w.indexOf(did) >= 0) pplBonus += 0.24; /* Author -> Screenwriter cross-media match! */
    }
    for (var wi = 0; wi < a.w.length; wi++) {
      var wid = a.w[wi];
      if (b.d.indexOf(wid) >= 0) pplBonus += 0.24; /* Screenwriter -> Book Author cross-media match! */
      else if (b.w.indexOf(wid) >= 0) pplBonus += 0.12;
    }
    for (var cpi = 0; cpi < a.cp.length; cpi++) {
      if (b.cp.indexOf(a.cp[cpi]) >= 0) pplBonus += wantScore ? 0.24 : 0.10;
    }
    for (var dpi = 0; dpi < a.dp.length; dpi++) {
      if (b.dp.indexOf(a.dp[dpi]) >= 0) pplBonus += wantVis ? 0.22 : 0.08;
    }
    var castHits = 0;
    for (var ci = 0; ci < Math.min(4, a.c.length); ci++) {
      if (b.c.indexOf(a.c[ci]) >= 0) castHits++;
    }
    if (castHits > 0) pplBonus += Math.min(0.18, castHits * (wantAct ? 0.11 : 0.05));

    /* Direct cross-media adaptation / companion bonus! */
    var relBonus = (a.relSet && a.relSet.has(b.id)) ? 0.36 : 0;

    /* Era proximity & gentle same-medium coherence */
    var ay = Math.max(1920, a.y || 2000);
    var by = Math.max(1920, b.y || 2000);
    var eraSim = Math.max(0, 1 - Math.abs(ay - by) / 48.0);
    var fmtSim = (a.media === b.media) ? 0.03 : 0;

    return Math.min(1.0,
      kwSim * 0.34 +
      genSim * 0.20 +
      aspSim * 0.18 +
      moodSim * 0.12 +
      Math.min(0.38, pplBonus) * 0.45 +
      eraSim * 0.03 +
      fmtSim +
      relBonus
    );
  }

  /**
   * Build the live multi-signal Cross-Media Taste Model from seen Movies, Shows & Books,
   * per-title liked/disliked aspects, watchlist intent, dismissed items, and active seed titles.
   */
  function buildTasteModel(catalog, profile, filters) {
    var kwWeights = new Map();
    var genreWeights = new Float32Array(catalog.genres.length);
    var moodWeights = new Float32Array(catalog.moods.length);
    var aspectWeights = new Float32Array(12);
    var personWeights = new Map();
    var studioWeights = new Map();
    var crossMediaLinks = new Map(); /* targetId -> { source, rating, isSeed, weight } */

    var lovedRefs = []; /* High-rated seen titles + active seeds for pairwise explainability */
    var seenEntries = Object.keys(profile.seen || {});
    var hasPersonalSignals = false;
    var crossMediaEnabled = !filters || filters.crossMedia !== false;
    var targetFmt = (filters && filters.format) || 'all';

    /* Compute user's personal mean rating so a generous rater (avg 4.4) vs strict rater (avg 3.2) both calibrate! */
    var ratingSum = 0;
    var seenByMedia = { movie: 0, tv: 0, book: 0, game: 0 };
    for (var ri = 0; ri < seenEntries.length; ri++) {
      var sm0 = catalog.byId[Number(seenEntries[ri])];
      if (sm0 && seenByMedia[sm0.media] !== undefined) seenByMedia[sm0.media]++;
      ratingSum += (profile.seen[seenEntries[ri]].r || 3.5);
    }
    var userMean = seenEntries.length >= 4 ? Math.max(2.6, Math.min(3.8, ratingSum / seenEntries.length - 0.35)) : 3.1;

    function ingestMovie(m, valence, likes, dislikes, isSeed, trueRating) {
      if (!m || Math.abs(valence) < 0.02) return;
      var likeSet = new Set(likes || []);
      var dislikeSet = new Set(dislikes || []);
      var hasSpecificLikes = likeSet.size > 0;

      /* Dynamic aspect-steered signal multipliers! */
      var kwMult = (likeSet.has('story') || likeSet.has('twists') || likeSet.has('world') || likeSet.has('vibe')) ? 1.55 : 1.0;
      var dirMult = (likeSet.has('directing') || likeSet.has('vibe')) ? 2.15 : (hasSpecificLikes ? 0.95 : 1.15);
      var wrMult = (likeSet.has('story') || likeSet.has('dialogue') || likeSet.has('twists')) ? 2.10 : 0.85;
      var compMult = likeSet.has('score') ? 3.10 : (hasSpecificLikes ? 0.55 : 0.75);
      var dopMult = likeSet.has('visuals') ? 2.85 : (hasSpecificLikes ? 0.50 : 0.65);
      var castMult = likeSet.has('acting') ? 2.25 : (hasSpecificLikes ? 0.55 : 0.80);
      var stMult = (likeSet.has('vibe') || likeSet.has('world') || likeSet.has('visuals')) ? 1.35 : 0.75;

      if (dislikeSet.has('acting')) castMult *= 0.2;
      if (dislikeSet.has('directing')) dirMult *= 0.2;
      if (dislikeSet.has('score')) compMult *= 0.2;

      /* 1. Keywords TF-IDF */
      m.kwMap.forEach(function (w, kid) {
        addMapWeight(kwWeights, kid, valence * w * kwMult);
      });

      /* 2. Genres & Moods */
      for (var gi = 0; gi < m.g.length; gi++) {
        genreWeights[m.g[gi]] += valence * (1.0 / Math.max(1.2, Math.sqrt(m.g.length)));
      }
      for (var mi = 0; mi < m.md.length; mi++) {
        moodWeights[m.md[mi]] += valence * 0.95;
      }

      /* 3. 12-dim Craft Aspects */
      for (var ai = 0; ai < 12; ai++) {
        var key = ASPECT_KEYS[ai];
        var base = (m.asp[ai] - 0.35) * valence;
        if (likeSet.has(key)) {
          aspectWeights[ai] += Math.abs(valence) * 1.45 + Math.max(0, m.asp[ai]) * 0.75;
        } else if (dislikeSet.has(key)) {
          aspectWeights[ai] -= 0.95;
        } else {
          aspectWeights[ai] += base * 0.45;
        }
      }

      /* 4. Creative Graph (directors, authors, developers, creators, writers, composers, cast, studios/networks/publishers) */
      var pplVal = valence > 0 ? valence : (valence * 0.45);
      for (var di = 0; di < m.d.length; di++) addMapWeight(personWeights, m.d[di], pplVal * 1.25 * dirMult);
      for (var wi = 0; wi < m.w.length; wi++) addMapWeight(personWeights, m.w[wi], pplVal * 0.85 * wrMult);
      for (var cpi = 0; cpi < m.cp.length; cpi++) addMapWeight(personWeights, m.cp[cpi], pplVal * 0.72 * compMult);
      for (var dpi = 0; dpi < m.dp.length; dpi++) addMapWeight(personWeights, m.dp[dpi], pplVal * 0.65 * dopMult);
      for (var ci = 0; ci < Math.min(5, m.c.length); ci++) {
        var decay = 1.0 / (1.0 + ci * 0.48);
        addMapWeight(personWeights, m.c[ci], pplVal * 0.58 * decay * castMult);
      }
      for (var si = 0; si < m.st.length; si++) {
        addMapWeight(studioWeights, m.st[si], pplVal * 0.42 * stMult);
      }

      /* 5. Propagate direct Cross-Media Adaptation & Companion Links! */
      if (valence >= 0.38 && m.rel && m.rel.length > 0) {
        var relW = isSeed ? 1.25 : Math.min(1.0, valence);
        for (var rli = 0; rli < m.rel.length; rli++) {
          var targetId = m.rel[rli];
          var prev = crossMediaLinks.get(targetId);
          if (!prev || relW > prev.weight) {
            crossMediaLinks.set(targetId, {
              source: m,
              rating: trueRating || 5.0,
              isSeed: !!isSeed,
              weight: relW
            });
          }
        }
      }

      if (valence >= 0.42) {
        lovedRefs.push({
          movie: m,
          valence: valence,
          likes: likes || [],
          likeSet: likeSet,
          isSeed: !!isSeed,
          rating: trueRating || (isSeed ? 5.0 : Math.min(5, Math.max(3.5, Math.round((userMean + valence * 1.9) * 2) / 2)))
        });
      }
    }

    /* Ingest seen Movies, Shows, Books & Games (cross-media pulls from all 4 sections by default!) */
    for (var i = 0; i < seenEntries.length; i++) {
      var id = Number(seenEntries[i]);
      var rec = profile.seen[seenEntries[i]];
      var m = catalog.byId[id];
      if (!m || !rec) continue;
      if (!crossMediaEnabled && targetFmt !== 'all' && m.media !== targetFmt) continue;
      hasPersonalSignals = true;
      var r = rec.r || 3.5;
      var val;
      if (r >= userMean) {
        val = (r - userMean) / Math.max(0.8, 5.0 - userMean);
        val = Math.pow(val, 0.85);
      } else {
        val = -Math.pow((userMean - r) / Math.max(0.8, userMean - 0.5), 0.9) * 0.95;
      }
      /* Same-medium ratings carry 1.0x weight; cross-media ratings carry strong 0.82x weight so all 4 sections pull meaningfully from each other! */
      var crossMult = (targetFmt !== 'all' && m.media !== targetFmt) ? 0.82 : 1.0;
      ingestMovie(m, val * crossMult, rec.likes, rec.dislikes, false, r);
    }

    /* Ingest active "Looking for something like..." seed titles (works seamlessly across Movies, Shows, Books & Games!) */
    var seeds = (filters && filters.seeds) || [];
    for (var s = 0; s < seeds.length; s++) {
      var sm = catalog.byId[seeds[s]];
      if (!sm) continue;
      hasPersonalSignals = true;
      ingestMovie(sm, 1.35, filters.desiredAspects || [], [], true, 5.0);
    }

    /* Ingest Saved List / Watchlist as gentle positive taste signal */
    if (!(filters && filters.watchlistOnly)) {
      var wl = profile.watchlist || [];
      for (var w = 0; w < wl.length; w++) {
        var wm = catalog.byId[wl[w]];
        if (!wm) continue;
        if (!crossMediaEnabled && targetFmt !== 'all' && wm.media !== targetFmt) continue;
        hasPersonalSignals = true;
        ingestMovie(wm, 0.30, [], [], false, 4.5);
      }
    }

    /* Ingest Dismissed titles as mild negative signal */
    var disKeys = Object.keys(profile.dismissed || {});
    for (var dk = 0; dk < disKeys.length; dk++) {
      var dm = catalog.byId[Number(disKeys[dk])];
      if (dm) ingestMovie(dm, -0.22, [], [], false, 2.0);
    }

    /* Boost explicitly desired aspect pills from the Filter Console */
    var desiredAsp = (filters && filters.desiredAspects) || [];
    for (var da = 0; da < desiredAsp.length; da++) {
      var aIdx = ASPECT_KEYS.indexOf(desiredAsp[da]);
      if (aIdx >= 0) {
        aspectWeights[aIdx] += 1.6;
        hasPersonalSignals = true;
      }
    }

    /* Normalize TF-IDF vector norm & Aspect norm */
    var kwNormSq = 0;
    kwWeights.forEach(function (v) { kwNormSq += v * v; });
    var kwNorm = Math.sqrt(kwNormSq) || 1;

    var maxAbsGenre = 1;
    for (var g0 = 0; g0 < genreWeights.length; g0++) {
      if (Math.abs(genreWeights[g0]) > maxAbsGenre) maxAbsGenre = Math.abs(genreWeights[g0]);
    }
    var maxAbsMood = 1;
    for (var m0 = 0; m0 < moodWeights.length; m0++) {
      if (Math.abs(moodWeights[m0]) > maxAbsMood) maxAbsMood = Math.abs(moodWeights[m0]);
    }
    var aspNormSq = 0;
    for (var a0 = 0; a0 < 12; a0++) aspNormSq += aspectWeights[a0] * aspectWeights[a0];
    var aspNorm = Math.sqrt(aspNormSq) || 1;

    /* Keep top 16 highest-valence refs (prioritizing active seeds + diverse media) */
    lovedRefs.sort(function (a, b) { return (b.isSeed ? 2 : 0) + b.valence - ((a.isSeed ? 2 : 0) + a.valence); });
    if (lovedRefs.length > 16) lovedRefs = lovedRefs.slice(0, 16);

    return {
      hasPersonalSignals: hasPersonalSignals,
      seenCount: seenEntries.length,
      seenByMedia: seenByMedia,
      crossMediaEnabled: crossMediaEnabled,
      crossMediaLinks: crossMediaLinks,
      kwWeights: kwWeights,
      kwNorm: kwNorm,
      genreWeights: genreWeights,
      maxAbsGenre: maxAbsGenre,
      moodWeights: moodWeights,
      maxAbsMood: maxAbsMood,
      aspectWeights: aspectWeights,
      aspNorm: aspNorm,
      personWeights: personWeights,
      studioWeights: studioWeights,
      lovedRefs: lovedRefs
    };
  }

  /**
   * Main recommendation entry point: scores, filters, explains, and diversifies top titles across Movies, Shows, Books & Games!
   */
  function recommend(catalog, profile, filters, limit) {
    filters = filters || {};
    limit = limit || 36;
    var t0 = performance.now();

    var model = buildTasteModel(catalog, profile, filters);
    var seedSet = new Set(filters.seeds || []);
    var wlSet = new Set(profile.watchlist || []);
    var incGenres = new Set(filters.includeGenres || []);
    var excGenres = new Set(filters.excludeGenres || []);
    var selMoods = new Set(filters.moods || []);
    var selMpaa = new Set(filters.mpaa || []);
    var selStreams = Array.isArray(filters.streamServices) ? filters.streamServices : [];
    var hasStreamFilter = selStreams.length > 0;
    var reqPeople = filters.people || []; /* array of { type: 'person'|'studio', id, name } */
    var reqPersonIds = new Set();
    var reqStudioIds = new Set();
    for (var rp = 0; rp < reqPeople.length; rp++) {
      if (reqPeople[rp].type === 'studio') reqStudioIds.add(reqPeople[rp].id);
      else reqPersonIds.add(reqPeople[rp].id);
    }
    var hasReqEntities = (reqPersonIds.size + reqStudioIds.size) > 0;
    var minRating = Number(filters.minRating) || 0;
    var yearMin = Number(filters.yearMin) || 1920;
    var yearMax = Number(filters.yearMax) || 2026;
    var formatFilter = filters.format || 'movie'; /* 'movie' | 'tv' | 'book' | 'game' | 'all' */
    var seasonsFilter = filters.seasons || 'any'; /* 'any' | 'mini' | 'short' | 'long' */
    var finishedOnly = !!filters.finishedOnly;
    var bookSeries = filters.bookSeries || 'any'; /* 'any' | 'standalone' | 'series' */
    var bookCategory = filters.bookCategory || 'any'; /* 'any' | 'fiction' | 'nonfiction' */
    var gamePlatform = filters.gamePlatform || 'any'; /* 'any' | 'pc' | 'ps' | 'xbox' | 'switch' */
    var gameMode = filters.gameMode || 'any'; /* 'any' | 'solo' | 'coop' | 'mp' */
    var runtimeMode = filters.runtime || 'any';
    var langFilter = filters.language || 'any';
    var discovery = typeof filters.discovery === 'number' ? filters.discovery : 45; /* 0..100 */
    var watchlistOnly = !!filters.watchlistOnly;
    var includeSeen = !!filters.includeSeen;
    var profileSeed = Number(filters.profileSeed) || 0;
    var queryNorm = normStr(filters.quickSearch || '').trim();

    var pfReqBit = 0;
    if (gamePlatform === 'pc') pfReqBit = 1;
    else if (gamePlatform === 'ps') pfReqBit = 2;
    else if (gamePlatform === 'xbox') pfReqBit = 4;
    else if (gamePlatform === 'switch') pfReqBit = 8;
    else if (gamePlatform === 'mobile') pfReqBit = 16;

    var gmReqBit = 0;
    if (gameMode === 'solo') gmReqBit = 1;
    else if (gameMode === 'coop') gmReqBit = 2;
    else if (gameMode === 'mp') gmReqBit = 4;

    /* Mood ID indices for fast check */
    var selMoodIds = [];
    selMoods.forEach(function (slug) {
      var idx = catalog.moods.indexOf(slug);
      if (idx >= 0) selMoodIds.push(idx);
    });

    var candidates = [];
    var movies = catalog.movies;

    for (var i = 0; i < movies.length; i++) {
      var m = movies[i];

      /* 1. Hard Exclusions & User Constraints */
      if (formatFilter === 'movie' && !m.isMovie) continue;
      if (formatFilter === 'tv' && !m.isTv) continue;
      if (formatFilter === 'book' && !m.isBook) continue;
      if (formatFilter === 'game' && !m.isGame) continue;

      if (watchlistOnly && !wlSet.has(m.id)) continue;
      if (!includeSeen && !watchlistOnly && profile.seen && profile.seen[String(m.id)]) continue;
      if (profile.dismissed && profile.dismissed[String(m.id)]) continue;
      if (seedSet.has(m.id)) continue;

      /* Streaming Service Filter (strictly Free or Included with Subscription — NEVER Rent/Buy-only!) */
      var matchedStreamLabel = '';
      if (hasStreamFilter && (m.isMovie || m.isTv)) {
        var streamHit = false;
        for (var ss = 0; ss < selStreams.length; ss++) {
          var wantSvc = selStreams[ss];
          if (wantSvc === '__FREE__') {
            if (m.hasFreeStream) {
              streamHit = true;
              matchedStreamLabel = 'Free on ' + m.streamFree[0];
              break;
            }
          } else if (m.streamFreeSubSet && m.streamFreeSubSet.has(wantSvc)) {
            streamHit = true;
            var isFreeOnSvc = m.streamFree.indexOf(wantSvc) >= 0;
            matchedStreamLabel = (isFreeOnSvc ? 'Free on ' : 'Included on ') + wantSvc;
            break;
          }
        }
        if (!streamHit) continue;
      }

      /* Minimum rating: native 5-star for Books section, 10-point comparable for Movies/Shows/Games/All */
      if (minRating > 0) {
        if (formatFilter === 'book') {
          if (m.ir < minRating) continue;
        } else {
          if (m.ir10 < minRating) continue;
        }
      }

      /* Release / Publication Era (allow pre-1920 classic books whenever yearMin <= 1920!) */
      if (m.y) {
        var effMin = (m.isBook && yearMin <= 1920) ? 1400 : yearMin;
        if (m.y < effMin || m.y > yearMax) continue;
      }

      /* Medium-specific length & structure filters */
      if (m.isGame) {
        if (pfReqBit && !(m.pfMask & pfReqBit)) continue;
        if (gmReqBit && !(m.gmMask & gmReqBit)) continue;
        if (runtimeMode === 'short' && (m.rt <= 0 || m.rt > 12)) continue;
        if (runtimeMode === 'standard' && (m.rt < 11 || m.rt > 42)) continue;
        if (runtimeMode === 'epic' && m.rt < 40) continue;
      } else if (m.isBook) {
        if (bookSeries === 'standalone' && m.series) continue;
        if (bookSeries === 'series' && !m.series) continue;
        if (bookCategory === 'fiction' && m.isNonFiction) continue;
        if (bookCategory === 'nonfiction' && !m.isNonFiction) continue;
        if (runtimeMode === 'short' && (m.pages <= 0 || m.pages > 260)) continue;
        if (runtimeMode === 'standard' && (m.pages < 250 || m.pages > 460)) continue;
        if (runtimeMode === 'epic' && m.pages < 450) continue;
      } else if (m.isTv) {
        if (finishedOnly && m.runStatus === 'R') continue;
        if (seasonsFilter === 'mini' && m.tvKind !== 2 && m.seasons > 1) continue;
        if (seasonsFilter === 'short' && (m.seasons < 2 || m.seasons > 4)) continue;
        if (seasonsFilter === 'long' && m.seasons < 5) continue;
        if (runtimeMode === 'short' && (m.rt <= 0 || m.rt > 35)) continue;
        if (runtimeMode === 'standard' && (m.rt < 34 || m.rt > 56)) continue;
        if (runtimeMode === 'epic' && m.rt < 55) continue;
      } else {
        if (runtimeMode === 'short' && (m.rt <= 0 || m.rt > 100)) continue;
        if (runtimeMode === 'standard' && (m.rt < 98 || m.rt > 138)) continue;
        if (runtimeMode === 'epic' && m.rt < 135) continue;
      }

      if (selMpaa.size > 0 && !m.isBook && !m.isGame && !selMpaa.has(m.mpaa)) continue;

      if (!m.isBook && !m.isGame) {
        if (langFilter === 'en' && m.lang !== 'en') continue;
        else if (langFilter === 'intl' && m.lang === 'en') continue;
        else if (langFilter !== 'any' && langFilter !== 'en' && langFilter !== 'intl' && m.lang !== langFilter) continue;
      }

      /* Excluded genres */
      if (excGenres.size > 0) {
        var blocked = false;
        for (var eg = 0; eg < m.g.length; eg++) {
          if (excGenres.has(m.g[eg])) { blocked = true; break; }
        }
        if (blocked) continue;
      }

      /* Included genres: must match at least 1 included genre */
      var incGenreHits = 0;
      if (incGenres.size > 0) {
        for (var ig = 0; ig < m.g.length; ig++) {
          if (incGenres.has(m.g[ig])) incGenreHits++;
        }
        if (incGenreHits === 0) continue;
      }

      /* Required people / studios / networks / publishers / game developers */
      var matchedEntities = [];
      if (hasReqEntities) {
        var dirRoleLabel = m.isGame ? 'Developed by' : (m.isBook ? 'Written by' : (m.isTv ? 'Created by' : 'Directed by'));
        var stRoleLabel = (m.isBook || m.isGame) ? 'Published by' : (m.isTv ? 'On' : 'Studio');
        for (var di = 0; di < m.d.length; di++) if (reqPersonIds.has(m.d[di])) matchedEntities.push({ role: dirRoleLabel, name: catalog.people[m.d[di]], w: 1.5 });
        for (var ci = 0; ci < m.c.length; ci++) if (reqPersonIds.has(m.c[ci])) matchedEntities.push({ role: 'Starring', name: catalog.people[m.c[ci]], w: 1.2 });
        for (var wi = 0; wi < m.w.length; wi++) if (reqPersonIds.has(m.w[wi])) matchedEntities.push({ role: 'Written by', name: catalog.people[m.w[wi]], w: 1.2 });
        for (var cpi = 0; cpi < m.cp.length; cpi++) if (reqPersonIds.has(m.cp[cpi])) matchedEntities.push({ role: 'Scored by', name: catalog.people[m.cp[cpi]], w: 1.2 });
        for (var dpi = 0; dpi < m.dp.length; dpi++) if (reqPersonIds.has(m.dp[dpi])) matchedEntities.push({ role: 'Shot by', name: catalog.people[m.dp[dpi]], w: 1.1 });
        for (var si = 0; si < m.st.length; si++) if (reqStudioIds.has(m.st[si])) matchedEntities.push({ role: stRoleLabel, name: catalog.studios[m.st[si]], w: 1.0 });
        if (matchedEntities.length === 0) continue;
      }

      if (queryNorm) {
        if (m.searchTitle.indexOf(queryNorm) < 0 && m.searchPeople.indexOf(queryNorm) < 0) continue;
      }

      /* 2. Multi-Signal Scoring */
      /* (A) Semantic TF-IDF Keyword Cosine (-1..+1) */
      var kwDot = 0;
      if (model.hasPersonalSignals) {
        m.kwMap.forEach(function (w, kid) {
          var uw = model.kwWeights.get(kid);
          if (uw) kwDot += w * uw;
        });
      }
      var kwScore = model.hasPersonalSignals ? (kwDot / (m.kwNorm * model.kwNorm)) : 0;

      /* (B) 12-Dim Craft & Aspect DNA Alignment (-1..+1) */
      var aspScore = 0;
      if (model.hasPersonalSignals) {
        var ad = 0;
        for (var a = 0; a < 12; a++) ad += m.asp[a] * model.aspectWeights[a];
        aspScore = ad / (m.aspNorm * model.aspNorm);
      }

      /* (C) Genre Affinity (-1..+1) + explicit multi-genre match bonus */
      var genScore = 0;
      if (model.hasPersonalSignals && m.g.length > 0) {
        var gs = 0;
        for (var g1 = 0; g1 < m.g.length; g1++) gs += model.genreWeights[m.g[g1]];
        genScore = (gs / m.g.length) / model.maxAbsGenre;
      }
      var explicitGenreBoost = incGenres.size > 0 ? (incGenreHits / incGenres.size) * 0.24 : 0;

      /* (D) Creative Collaboration Graph */
      var pplRaw = 0;
      var topPersonMatch = null;
      if (model.hasPersonalSignals) {
        var dRole = m.isGame ? 'Developed by' : (m.isBook ? 'Written by' : (m.isTv ? 'Created by' : 'Directed by'));
        for (var d2 = 0; d2 < m.d.length; d2++) {
          var wd = model.personWeights.get(m.d[d2]) || 0;
          if (wd) {
            pplRaw += wd * 1.15;
            if (wd > 0.35 && (!topPersonMatch || wd * 1.15 > topPersonMatch.w)) {
              topPersonMatch = { role: dRole, name: catalog.people[m.d[d2]], w: wd * 1.15 };
            }
          }
        }
        for (var cp2 = 0; cp2 < m.cp.length; cp2++) {
          var wcp = model.personWeights.get(m.cp[cp2]) || 0;
          if (wcp) {
            pplRaw += wcp * 0.85;
            if (wcp > 0.45 && (!topPersonMatch || wcp * 0.85 > topPersonMatch.w)) {
              topPersonMatch = { role: 'Scored by', name: catalog.people[m.cp[cp2]], w: wcp * 0.85 };
            }
          }
        }
        for (var dp2 = 0; dp2 < m.dp.length; dp2++) {
          var wdp = model.personWeights.get(m.dp[dp2]) || 0;
          if (wdp) {
            pplRaw += wdp * 0.80;
            if (wdp > 0.45 && (!topPersonMatch || wdp * 0.80 > topPersonMatch.w)) {
              topPersonMatch = { role: 'Cinematography by', name: catalog.people[m.dp[dp2]], w: wdp * 0.80 };
            }
          }
        }
        for (var w2 = 0; w2 < m.w.length; w2++) {
          var ww = model.personWeights.get(m.w[w2]) || 0;
          if (ww) {
            pplRaw += ww * 0.80;
            if (ww > 0.45 && (!topPersonMatch || ww * 0.80 > topPersonMatch.w)) {
              topPersonMatch = { role: 'Written by', name: catalog.people[m.w[w2]], w: ww * 0.80 };
            }
          }
        }
        for (var c2 = 0; c2 < Math.min(5, m.c.length); c2++) {
          var wc = model.personWeights.get(m.c[c2]) || 0;
          if (wc) {
            var cw = wc * (0.68 / (1 + c2 * 0.35));
            pplRaw += cw;
            if (cw > 0.35 && (!topPersonMatch || cw > topPersonMatch.w)) {
              topPersonMatch = { role: 'Starring', name: catalog.people[m.c[c2]], w: cw };
            }
          }
        }
        for (var st2 = 0; st2 < m.st.length; st2++) {
          var wst = model.studioWeights.get(m.st[st2]) || 0;
          if (wst) {
            pplRaw += wst * 0.38;
            if (wst > 0.65 && (!topPersonMatch || wst * 0.38 > topPersonMatch.w)) {
              topPersonMatch = { role: 'From', name: catalog.studios[m.st[st2]], w: wst * 0.38 };
            }
          }
        }
      }
      var pplScore = Math.tanh(pplRaw * 0.52);
      var explicitPeopleBoost = matchedEntities.length > 0 ? Math.min(0.45, 0.22 + (matchedEntities.length - 1) * 0.14) : 0;

      /* (E) Explicit Mood & Vibe Alignment */
      var moodScore = 0;
      if (selMoodIds.length > 0) {
        var mHits = 0;
        for (var smi = 0; smi < selMoodIds.length; smi++) {
          if (m.mdSet.has(selMoodIds[smi])) mHits++;
        }
        var mAsp = 0;
        selMoods.forEach(function (slug) {
          var arr = MOOD_ASPECT_BOOST[slug];
          if (arr) mAsp += (m.asp[arr[0]] + m.asp[arr[1]] * 0.7 + m.asp[arr[2]] * 0.5) / 2.2;
        });
        mAsp /= selMoods.size;
        moodScore = (mHits / selMoodIds.length) * 0.68 + mAsp * 0.32;
      } else if (model.hasPersonalSignals && m.md.length > 0) {
        var ms = 0;
        for (var m2 = 0; m2 < m.md.length; m2++) ms += model.moodWeights[m.md[m2]];
        moodScore = ((ms / m.md.length) / model.maxAbsMood) * 0.35;
      }

      /* (F) Pairwise Closest Loved Title / Active Seed Boost (works across Movies <-> Shows <-> Books <-> Games!) */
      var bestRef = null;
      var bestRefSim = 0;
      var seedSimAcc = 0;
      var seedCount = 0;
      for (var lr = 0; lr < model.lovedRefs.length; lr++) {
        var ref = model.lovedRefs[lr];
        var psim = pairwiseMovieSim(ref.movie, m, ref.likeSet);
        if (ref.isSeed) {
          seedSimAcc += psim;
          seedCount++;
        }
        var weightedSim = psim * (ref.isSeed ? 1.35 : (0.75 + ref.valence * 0.45));
        if (weightedSim > bestRefSim) {
          bestRefSim = weightedSim;
          bestRef = { ref: ref, sim: psim };
        }
      }
      var seedScore = seedCount > 0 ? (seedSimAcc / seedCount) : (bestRef ? bestRef.sim * 0.65 : 0);

      /* (F2) Direct Cross-Media Adaptation Link Boost! */
      var linkInfo = model.crossMediaLinks.get(m.id) || null;
      var crossLinkBoost = linkInfo ? (0.48 * linkInfo.weight) : 0;

      /* (G) Bayesian Quality + Continuous Crowd-Pleaser <-> Hidden Gem Discovery Dial */
      var votes = Math.max(1000, m.iv || 5000);
      var logV = Math.log10(votes);
      var popNorm = Math.max(0, Math.min(1, (logV - 3.7) / 2.6));
      var dRatio = discovery / 100.0;
      var gemCurve;
      if (dRatio <= 0.5) {
        var crowdW = (0.5 - dRatio) * 2.0;
        gemCurve = popNorm * (0.14 + crowdW * 0.55);
      } else {
        var gemW = (dRatio - 0.5) * 2.0;
        var obscurity = 1.0 - popNorm;
        var qualityGate = m.ir10 >= 7.2 ? 1.0 : (m.ir10 >= 6.7 ? 0.45 : -0.35);
        var megaDamp = votes > 350000 ? Math.min(1.0, (logV - 5.54) / 0.85) : 0;
        gemCurve = (obscurity * qualityGate * 1.15 - popNorm * 0.55 - megaDamp * 0.75) * gemW;
      }
      var effBq = (formatFilter === 'all' && (m.isTv || m.isGame)) ? Math.max(0, m.bq - 0.04) : m.bq;
      var qualScore = effBq + gemCurve;

      /* (H) Watchlist Bonus & Per-Profile Unique Discovery Spread (quality-gated so every visitor gets unique certified favorites!) */
      var wlBoost = (!watchlistOnly && wlSet.has(m.id)) ? 0.06 : 0;
      var personalSpread = 0;
      if (profileSeed > 0) {
        if (model.hasPersonalSignals) {
          personalSpread = hashMix(profileSeed, m.id) * 0.015;
        } else {
          var eliteVotes = m.isGame ? 55000 : (m.isBook ? 85000 : (m.isTv ? 45000 : 120000));
          var eliteGate = (effBq >= 0.74 && m.iv >= eliteVotes) ? 1.0
            : (effBq >= 0.62 && m.iv >= 25000 ? 0.45 : 0.08);
          personalSpread = hashMix(profileSeed, m.id) * 0.28 * eliteGate;
        }
      }

      var totalScore;
      if (model.hasPersonalSignals) {
        totalScore =
          kwScore * 1.15 +
          aspScore * 0.72 +
          genScore * 0.48 +
          pplScore * 0.68 +
          seedScore * 0.85 +
          crossLinkBoost +
          moodScore * (selMoodIds.length > 0 ? 1.05 : 0.35) +
          effBq * 0.65 +
          gemCurve * 0.95 +
          explicitGenreBoost +
          explicitPeopleBoost +
          wlBoost +
          personalSpread;
      } else {
        totalScore =
          qualScore * 1.35 +
          moodScore * (selMoodIds.length > 0 ? 1.25 : 0) +
          explicitGenreBoost * 1.2 +
          explicitPeopleBoost * 1.4 +
          (m.mc >= 75 ? 0.08 : 0) +
          wlBoost +
          personalSpread;
      }

      candidates.push({
        movie: m,
        score: totalScore,
        kwScore: kwScore,
        aspScore: aspScore,
        pplScore: pplScore,
        moodScore: moodScore,
        seedScore: seedScore,
        qualScore: qualScore,
        bestRef: bestRef,
        linkInfo: linkInfo,
        matchedStreamLabel: matchedStreamLabel,
        topPersonMatch: matchedEntities.length ? matchedEntities[0] : topPersonMatch,
        matchedEntities: matchedEntities,
        isWatchlisted: wlSet.has(m.id)
      });
    }

    candidates.sort(function (a, b) { return b.score - a.score; });

    /* 3. Gentle MMR Diversity Re-ranking in top pool */
    var poolSize = Math.min(candidates.length, Math.max(limit * 3, 90));
    var picked = [];
    var dirUsed = new Map();
    var usedIdx = new Uint8Array(poolSize);

    for (var slot = 0; slot < Math.min(limit, poolSize); slot++) {
      var bestJ = -1;
      var bestAdj = -Infinity;
      for (var j = 0; j < poolSize; j++) {
        if (usedIdx[j]) continue;
        var cand = candidates[j];
        var adj = cand.score;
        if (!hasReqEntities && cand.movie.d.length > 0) {
          var dCount = dirUsed.get(cand.movie.d[0]) || 0;
          if (dCount >= 1) adj -= dCount * 0.14;
        }
        if (adj > bestAdj) {
          bestAdj = adj;
          bestJ = j;
        }
      }
      if (bestJ < 0) break;
      usedIdx[bestJ] = 1;
      var win = candidates[bestJ];
      if (win.movie.d.length > 0) {
        var d0 = win.movie.d[0];
        dirUsed.set(d0, (dirUsed.get(d0) || 0) + 1);
      }
      picked.push(win);
    }

    /* 4. Calibrate intuitive Match % (70%–99%) & assemble truthful cross-media explanations! */
    var topScore = picked.length ? picked[0].score : 1;
    var results = picked.map(function (c, rank) {
      var m = c.movie;
      var rel = topScore > 0 ? Math.max(0, Math.min(1, c.score / Math.max(0.4, topScore))) : 0.7;
      var matchPct;
      if (model.hasPersonalSignals) {
        matchPct = Math.round(Math.max(68, Math.min(99, 64 + rel * 33 + (m.ir10 >= 8.0 ? 1.5 : 0))));
      } else {
        matchPct = Math.round(Math.max(72, Math.min(98, 66 + rel * 30)));
      }

      var reasons = [];
      if (c.matchedStreamLabel) {
        reasons.push({ kind: 'stream', text: c.matchedStreamLabel });
      }
      if (c.matchedEntities && c.matchedEntities.length > 0) {
        var me = c.matchedEntities[0];
        reasons.push({ kind: 'person', text: me.role + ' ' + me.name });
      }
      if (c.linkInfo && c.linkInfo.source) {
        reasons.push({ kind: 'cross', text: adaptationReasonText(c.linkInfo.source, m) });
      }
      if (c.bestRef && c.bestRef.sim >= 0.24) {
        var rf = c.bestRef.ref;
        var likeTags = (rf.likes || []).slice(0, 2).map(function (k) { return ASPECT_LABELS[k] || k; });
        var crossTag = (rf.movie.media !== m.media) ? (' (' + mediaLabel(rf.movie) + ')') : '';
        if (rf.isSeed) {
          reasons.push({ kind: 'seed', text: 'Similar to ' + rf.movie.t + crossTag + (likeTags.length ? (' · ' + likeTags.join(' & ')) : '') });
        } else if (!c.linkInfo || c.linkInfo.source.id !== rf.movie.id) {
          reasons.push({
            kind: rf.movie.media !== m.media ? 'cross' : 'taste',
            text: 'Because you rated ' + rf.movie.t + crossTag + ' ' + rf.rating + '★' + (likeTags.length ? (' (' + likeTags.join(', ') + ')') : '')
          });
        }
      }
      if (c.topPersonMatch && (!c.matchedEntities || !c.matchedEntities.length)) {
        reasons.push({ kind: 'person', text: c.topPersonMatch.role + ' ' + c.topPersonMatch.name });
      }
      if (selMoods.size > 0) {
        var mLabels = [];
        m.moods.forEach(function (slug) {
          if (selMoods.has(slug)) mLabels.push(slug.replace(/-/g, ' '));
        });
        if (mLabels.length) {
          reasons.push({ kind: 'mood', text: 'Fits ' + mLabels.slice(0, 2).map(function (s) { return s.replace(/\b\w/g, function (ch) { return ch.toUpperCase(); }); }).join(' · ') });
        }
      }
      var ratingText = m.isBook
        ? ('★ ' + m.ir.toFixed(2))
        : (m.isGame ? ('★ ' + m.ir.toFixed(1) + (m.mc ? (' · MC ' + m.mc) : '')) : ('IMDb ' + m.ir.toFixed(1)));
      if (discovery >= 65 && m.iv < 160000 && m.ir10 >= 7.3) {
        reasons.push({ kind: 'gem', text: 'Hidden Gem · ' + ratingText });
      } else if (reasons.length < 2 && m.ir10 >= 8.0) {
        reasons.push({ kind: 'acclaim', text: 'Critically Acclaimed · ' + ratingText });
      }
      if (c.isWatchlisted) {
        reasons.push({ kind: 'watchlist', text: 'On Your Saved List' });
      }
      if (reasons.length === 0) {
        reasons.push({ kind: 'genre', text: m.genres.slice(0, 3).join(' · ') + ' · ' + ratingText });
      }

      var topCraft = [];
      for (var ai = 0; ai < 12; ai++) {
        topCraft.push({ key: ASPECT_KEYS[ai], label: ASPECT_LABELS[ASPECT_KEYS[ai]], val: Math.round(m.asp[ai] * 100) });
      }
      topCraft.sort(function (a, b) { return b.val - a.val; });

      var bd3Label = m.isGame ? 'Studio & Creators' : (m.isBook ? 'Author & Craft' : 'Cast & Filmmakers');
      var breakdown = [
        { label: 'Theme & Plot Fit', pct: Math.round(Math.max(18, Math.min(99, 48 + c.kwScore * 65 + c.seedScore * 30 + (c.linkInfo ? 18 : 0)))) },
        { label: m.isGame ? 'Gameplay & Feel' : 'Craft & Feel', pct: Math.round(Math.max(22, Math.min(99, 50 + c.aspScore * 55 + c.moodScore * 30))) },
        { label: bd3Label, pct: Math.round(Math.max(15, Math.min(99, 36 + c.pplScore * 60 + (c.matchedEntities.length ? 35 : 0)))) },
        { label: 'Critical Acclaim', pct: Math.round(Math.max(25, Math.min(99, m.ir10 * 10.5))) }
      ];

      return {
        rank: rank + 1,
        movie: m,
        matchPct: matchPct,
        score: c.score,
        reasons: reasons.slice(0, 3),
        topCraft: topCraft.slice(0, 4),
        breakdown: breakdown,
        isWatchlisted: c.isWatchlisted
      };
    });

    return {
      results: results,
      totalMatched: candidates.length,
      elapsedMs: Math.round((performance.now() - t0) * 10) / 10,
      hasPersonalSignals: model.hasPersonalSignals,
      tasteSummary: summarizeTaste(catalog, model, profile)
    };
  }

  /**
   * Produces the user's readable Cross-Media Taste DNA summary for the "My Ratings" view & live cross-media pulse bar.
   */
  function summarizeTaste(catalog, model, profile) {
    var topGenres = [];
    for (var g = 0; g < catalog.genres.length; g++) {
      if (model.genreWeights[g] > 0.15) {
        topGenres.push({ id: g, name: catalog.genres[g], val: model.genreWeights[g] });
      }
    }
    topGenres.sort(function (a, b) { return b.val - a.val; });

    var topAspects = [];
    for (var a = 0; a < 12; a++) {
      topAspects.push({ key: ASPECT_KEYS[a], label: ASPECT_LABELS[ASPECT_KEYS[a]], val: model.aspectWeights[a] });
    }
    topAspects.sort(function (a, b) { return b.val - a.val; });

    var topPeople = [];
    model.personWeights.forEach(function (w, pid) {
      if (w > 0.55) topPeople.push({ id: pid, name: catalog.people[pid], val: w });
    });
    topPeople.sort(function (a, b) { return b.val - a.val; });

    var seenKeys = Object.keys(profile.seen || {});
    var avgRating = 0;
    var seenMovies = 0, seenShows = 0, seenBooks = 0, seenGames = 0;
    if (seenKeys.length) {
      var s = 0;
      for (var i = 0; i < seenKeys.length; i++) {
        var m = catalog.byId[Number(seenKeys[i])];
        if (m) {
          if (m.isGame) seenGames++;
          else if (m.isBook) seenBooks++;
          else if (m.isTv) seenShows++;
          else seenMovies++;
        }
        s += (profile.seen[seenKeys[i]].r || 0);
      }
      avgRating = Math.round((s / seenKeys.length) * 10) / 10;
    }

    return {
      seenCount: seenKeys.length,
      seenMovies: seenMovies,
      seenShows: seenShows,
      seenBooks: seenBooks,
      seenGames: seenGames,
      avgRating: avgRating,
      topGenres: topGenres.slice(0, 6),
      topAspects: topAspects.slice(0, 6),
      topPeople: topPeople.slice(0, 8)
    };
  }

  /**
   * Direct Cross-Media Adaptations & Companions for a given title.
   */
  function getLinkedCrossMedia(catalog, movieId) {
    var target = catalog.byId[movieId];
    if (!target || !target.rel || !target.rel.length) return [];
    return target.rel.map(function (rid) {
      var other = catalog.byId[rid];
      if (!other) return null;
      return {
        movie: other,
        relation: adaptationReasonText(target, other)
      };
    }).filter(Boolean);
  }

  /**
   * Fast nearest neighbors across Movies, Shows & Books for the Detail Modal ("More Like This").
   * Ensures at least 1–2 strong cross-media picks appear alongside same-media matches when relevant!
   */
  function findSimilarMovies(catalog, movieId, limit) {
    var target = catalog.byId[movieId];
    if (!target) return [];
    limit = limit || 6;
    var scored = [];
    var movies = catalog.movies;
    for (var i = 0; i < movies.length; i++) {
      var m = movies[i];
      if (m.id === movieId) continue;
      if (target.relSet && target.relSet.has(m.id)) continue; /* Already showcased in Adaptations strip! */
      var sim = pairwiseMovieSim(target, m, null) + m.bq * 0.08;
      scored.push({ movie: m, sim: sim });
    }
    scored.sort(function (a, b) { return b.sim - a.sim; });

    /* Blend top 4 overall + up to 2 best cross-media discoveries so users always see Books/Shows/Movies crossing over! */
    var out = [];
    var used = new Set();
    var crossCount = 0;
    for (var k = 0; k < scored.length && out.length < limit - 2; k++) {
      out.push(scored[k]);
      used.add(scored[k].movie.id);
      if (scored[k].movie.media !== target.media) crossCount++;
    }
    /* Pull up to 2 strongest cross-media matches if fewer than 2 are already included */
    for (var k2 = 0; k2 < scored.length && crossCount < 2 && out.length < limit; k2++) {
      var item = scored[k2];
      if (used.has(item.movie.id)) continue;
      if (item.movie.media !== target.media) {
        out.push(item);
        used.add(item.movie.id);
        crossCount++;
      }
    }
    for (var k3 = 0; k3 < scored.length && out.length < limit; k3++) {
      if (!used.has(scored[k3].movie.id)) {
        out.push(scored[k3]);
        used.add(scored[k3].movie.id);
      }
    }

    return out.slice(0, limit).map(function (x) {
      return {
        movie: x.movie,
        matchPct: Math.round(Math.max(70, Math.min(98, 52 + x.sim * 54)))
      };
    });
  }

  /**
   * Universal instant search across Movies, Shows, Books, Directors, Creators, Authors, Actors, Studios, Networks & Publishers!
   */
  function searchCatalog(catalog, query, opts) {
    opts = opts || {};
    var q = normStr(query || '').trim();
    if (!q) return { movies: [], entities: [] };
    var maxMovies = opts.maxMovies || 8;
    var maxEntities = opts.maxEntities || 6;

    var mHits = [];
    var movies = catalog.movies;
    for (var i = 0; i < movies.length; i++) {
      var m = movies[i];
      var sc = 0;
      if (m.searchTitle === q) sc = 200;
      else if (m.searchTitle.indexOf(q) === 0) sc = 135;
      else if (m.searchTitle.indexOf(' ' + q) >= 0) sc = 105;
      else if (m.searchTitle.indexOf(q) >= 0) sc = 78;
      else if (m.searchPeople.indexOf(q) >= 0) sc = 42;
      else continue;
      sc += Math.log10((m.iv || 1000) + 10) * 6.5 + m.ir10 * 1.4;
      mHits.push({ movie: m, sc: sc });
    }
    mHits.sort(function (a, b) { return b.sc - a.sc; });

    var eHits = [];
    var ppl = catalog.peopleIndex;
    for (var p = 0; p < ppl.length; p++) {
      var pe = ppl[p];
      var psc = 0;
      if (pe.norm === q) psc = 180;
      else if (pe.norm.indexOf(q) === 0) psc = 120;
      else if (pe.norm.indexOf(' ' + q) >= 0) psc = 96;
      else if (pe.norm.indexOf(q) >= 0) psc = 64;
      else continue;
      eHits.push({ item: pe, sc: psc + Math.log10(pe.score + 10) * 14 });
      if (eHits.length >= 60) break;
    }
    var sts = catalog.studioIndex;
    for (var st = 0; st < sts.length; st++) {
      var se = sts[st];
      var ssc = 0;
      if (se.norm === q) ssc = 170;
      else if (se.norm.indexOf(q) === 0) ssc = 115;
      else if (se.norm.indexOf(q) >= 0) ssc = 68;
      else continue;
      eHits.push({ item: se, sc: ssc + Math.log10(se.score + 10) * 12 });
    }
    eHits.sort(function (a, b) { return b.sc - a.sc; });

    return {
      movies: mHits.slice(0, maxMovies).map(function (x) { return x.movie; }),
      entities: eHits.slice(0, maxEntities).map(function (x) { return x.item; })
    };
  }

  window.MOVIE.engine = {
    ASPECT_KEYS: ASPECT_KEYS,
    ASPECT_LABELS: ASPECT_LABELS,
    hashMix: hashMix,
    hydrateCatalog: hydrateCatalog,
    recommend: recommend,
    findSimilarMovies: findSimilarMovies,
    getLinkedCrossMedia: getLinkedCrossMedia,
    searchCatalog: searchCatalog
  };
})();
