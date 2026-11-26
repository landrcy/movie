/* MOVIE — Persistent User Taste Profile Store (v2: stable IMDb ID persistence across catalog expansions)
   Manages:
   - Seen movies & TV shows with 0.5★–5.0★ half-star ratings + per-title "What you liked / disliked" aspect tags
   - Watchlist ("Want to See") — doubles as both a saved list AND a gentle taste-intent signal
   - Dismissed ("Not Interested") — excludes titles & supplies a mild negative cluster signal
   - Persists under stable IMDb tconst IDs so adding new movies/shows never shifts user ratings */
window.MOVIE = window.MOVIE || {};

(function () {
  'use strict';

  var STORAGE_KEY_V2 = 'landrcy_movie_profile_v2';
  var STORAGE_KEY_V1 = 'landrcy_movie_profile_v1';

  /* 12 craft & feel dimensions users can check for ANY movie or TV show they rate */
  var ASPECTS = [
    { id: 'story',     label: 'Story & Plot',          short: 'Story' },
    { id: 'twists',    label: 'Mind-Bending / Twists', short: 'Twists' },
    { id: 'acting',    label: 'Acting & Cast',         short: 'Acting' },
    { id: 'directing', label: 'Directing',             short: 'Directing' },
    { id: 'visuals',   label: 'Cinematography',        short: 'Visuals' },
    { id: 'score',     label: 'Music & Score',         short: 'Score' },
    { id: 'tension',   label: 'Pacing & Tension',      short: 'Tension' },
    { id: 'humor',     label: 'Humor & Wit',           short: 'Humor' },
    { id: 'emotion',   label: 'Emotional Depth',       short: 'Emotion' },
    { id: 'world',     label: 'Worldbuilding',         short: 'World' },
    { id: 'vibe',      label: 'Atmosphere & Vibe',     short: 'Vibe' },
    { id: 'dialogue',  label: 'Sharp Dialogue',        short: 'Dialogue' }
  ];

  function defaultData() {
    return {
      version: 2,
      /* Runtime maps keyed by catalog numeric id (string) for fast engine lookups */
      seen: {},
      watchlist: [],
      dismissed: {}
    };
  }

  function createStore() {
    var data = defaultData();
    var listeners = [];
    var boundCatalog = null;
    var pendingRaw = null;

    function resolveTcToId(key) {
      if (!boundCatalog) return null;
      var s = String(key || '');
      if (s.indexOf('tt') === 0) {
        var m = boundCatalog.byTc.get(s);
        return m ? m.id : null;
      }
      var num = Number(s);
      return (!isNaN(num) && boundCatalog.byId[num]) ? num : null;
    }

    function idToStableKey(id) {
      if (boundCatalog && boundCatalog.byId[Number(id)] && boundCatalog.byId[Number(id)].tc) {
        return boundCatalog.byId[Number(id)].tc;
      }
      return String(id);
    }

    function hydrateParsed(parsed) {
      var next = defaultData();
      if (!parsed || typeof parsed !== 'object') return next;
      if (parsed.seen && typeof parsed.seen === 'object') {
        Object.keys(parsed.seen).forEach(function (k) {
          var id = boundCatalog ? resolveTcToId(k) : (isNaN(Number(k)) ? null : Number(k));
          if (id !== null) next.seen[String(id)] = parsed.seen[k];
        });
      }
      if (Array.isArray(parsed.watchlist)) {
        var wlSeen = new Set();
        parsed.watchlist.forEach(function (k) {
          var id = boundCatalog ? resolveTcToId(k) : (isNaN(Number(k)) ? null : Number(k));
          if (id !== null && !wlSeen.has(id)) {
            wlSeen.add(id);
            next.watchlist.push(id);
          }
        });
      }
      if (parsed.dismissed && typeof parsed.dismissed === 'object') {
        Object.keys(parsed.dismissed).forEach(function (k) {
          var id = boundCatalog ? resolveTcToId(k) : (isNaN(Number(k)) ? null : Number(k));
          if (id !== null) next.dismissed[String(id)] = parsed.dismissed[k];
        });
      }
      return next;
    }

    function serializeStable() {
      var out = { version: 2, seen: {}, watchlist: [], dismissed: {} };
      Object.keys(data.seen).forEach(function (idStr) {
        out.seen[idToStableKey(idStr)] = data.seen[idStr];
      });
      data.watchlist.forEach(function (id) {
        out.watchlist.push(idToStableKey(id));
      });
      Object.keys(data.dismissed).forEach(function (idStr) {
        out.dismissed[idToStableKey(idStr)] = data.dismissed[idStr];
      });
      return out;
    }

    function load() {
      try {
        var raw = localStorage.getItem(STORAGE_KEY_V2) || localStorage.getItem(STORAGE_KEY_V1);
        if (!raw) return;
        pendingRaw = JSON.parse(raw);
        if (boundCatalog) {
          data = hydrateParsed(pendingRaw);
          pendingRaw = null;
        }
      } catch (e) {}
    }

    function bindCatalog(catalog) {
      boundCatalog = catalog;
      if (pendingRaw) {
        data = hydrateParsed(pendingRaw);
        pendingRaw = null;
        try {
          localStorage.setItem(STORAGE_KEY_V2, JSON.stringify(serializeStable()));
        } catch (e) {}
      }
    }

    function save() {
      try {
        localStorage.setItem(STORAGE_KEY_V2, JSON.stringify(serializeStable()));
      } catch (e) {}
      for (var i = 0; i < listeners.length; i++) {
        try { listeners[i](data); } catch (err) {}
      }
    }

    function subscribe(fn) {
      listeners.push(fn);
      return function () {
        var idx = listeners.indexOf(fn);
        if (idx >= 0) listeners.splice(idx, 1);
      };
    }

    function getSeen(id) {
      return data.seen[String(id)] || null;
    }

    function isSeen(id) {
      return !!data.seen[String(id)];
    }

    function setSeen(id, rating, likes, dislikes, note) {
      var key = String(id);
      var prev = data.seen[key] || {};
      var r = Math.max(0.5, Math.min(5.0, Math.round((Number(rating) || 4.0) * 2) / 2));
      data.seen[key] = {
        r: r,
        likes: Array.isArray(likes) ? likes.slice() : (prev.likes || []),
        dislikes: Array.isArray(dislikes) ? dislikes.slice() : (prev.dislikes || []),
        note: typeof note === 'string' ? note.trim().slice(0, 240) : (prev.note || ''),
        ts: Date.now()
      };
      var wIdx = data.watchlist.indexOf(Number(id));
      if (wIdx >= 0) data.watchlist.splice(wIdx, 1);
      delete data.dismissed[key];
      save();
    }

    function removeSeen(id) {
      delete data.seen[String(id)];
      save();
    }

    function isWatchlisted(id) {
      return data.watchlist.indexOf(Number(id)) >= 0;
    }

    function toggleWatchlist(id) {
      var num = Number(id);
      var idx = data.watchlist.indexOf(num);
      if (idx >= 0) {
        data.watchlist.splice(idx, 1);
      } else {
        data.watchlist.unshift(num);
        delete data.dismissed[String(id)];
      }
      save();
      return idx < 0;
    }

    function dismiss(id) {
      var key = String(id);
      data.dismissed[key] = Date.now();
      var wIdx = data.watchlist.indexOf(Number(id));
      if (wIdx >= 0) data.watchlist.splice(wIdx, 1);
      save();
    }

    function undismiss(id) {
      delete data.dismissed[String(id)];
      save();
    }

    function isDismissed(id) {
      return !!data.dismissed[String(id)];
    }

    function clearDismissed() {
      data.dismissed = {};
      save();
    }

    function resetAll() {
      data = defaultData();
      save();
    }

    function exportJson() {
      return JSON.stringify(serializeStable(), null, 2);
    }

    function importJson(text) {
      var parsed = JSON.parse(text);
      if (!parsed || typeof parsed !== 'object') throw new Error('Invalid profile file');
      data = hydrateParsed(parsed);
      save();
    }

    function getCounts() {
      return {
        seen: Object.keys(data.seen).length,
        watchlist: data.watchlist.length,
        dismissed: Object.keys(data.dismissed).length
      };
    }

    load();

    return {
      ASPECTS: ASPECTS,
      bindCatalog: bindCatalog,
      getData: function () { return data; },
      subscribe: subscribe,
      getSeen: getSeen,
      isSeen: isSeen,
      setSeen: setSeen,
      removeSeen: removeSeen,
      isWatchlisted: isWatchlisted,
      toggleWatchlist: toggleWatchlist,
      dismiss: dismiss,
      undismiss: undismiss,
      isDismissed: isDismissed,
      clearDismissed: clearDismissed,
      resetAll: resetAll,
      exportJson: exportJson,
      importJson: importJson,
      getCounts: getCounts
    };
  }

  window.MOVIE.ASPECTS = ASPECTS;
  window.MOVIE.createStore = createStore;
})();
