/* MOVIE — Persistent User Taste Profile Store
   Manages:
   - Seen films with 0.5★–5.0★ half-star ratings + per-film "What you liked / disliked" aspect tags
   - Watchlist ("Want to See") — doubles as both a saved list AND a gentle taste-intent signal
   - Dismissed ("Not Interested") — excludes films & supplies a mild negative cluster signal
   - Active filter & taste-seed state + clean JSON export/import backup */
window.MOVIE = window.MOVIE || {};

(function () {
  'use strict';

  var STORAGE_KEY = 'landrcy_movie_profile_v1';

  /* 12 craft & feel dimensions users can check for ANY movie they rate */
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
      version: 1,
      /* Map of movieId (string) -> { r: 0.5..5.0, likes: [aspectId...], dislikes: [aspectId...], note: '', ts: epochMs } */
      seen: {},
      /* Array of movieId (number) */
      watchlist: [],
      /* Map of movieId (string) -> epochMs */
      dismissed: {}
    };
  }

  function createStore() {
    var data = defaultData();
    var listeners = [];

    function load() {
      try {
        var raw = localStorage.getItem(STORAGE_KEY);
        if (!raw) return;
        var parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object') {
          data.seen = (parsed.seen && typeof parsed.seen === 'object') ? parsed.seen : {};
          data.watchlist = Array.isArray(parsed.watchlist) ? parsed.watchlist : [];
          data.dismissed = (parsed.dismissed && typeof parsed.dismissed === 'object') ? parsed.dismissed : {};
        }
      } catch (e) {}
    }

    function save() {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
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
      /* Remove from watchlist & dismissed once marked seen */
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
      return JSON.stringify(data, null, 2);
    }

    function importJson(text) {
      var parsed = JSON.parse(text);
      if (!parsed || typeof parsed !== 'object') throw new Error('Invalid profile file');
      data = {
        version: 1,
        seen: (parsed.seen && typeof parsed.seen === 'object') ? parsed.seen : {},
        watchlist: Array.isArray(parsed.watchlist) ? parsed.watchlist.map(Number).filter(function (n) { return !isNaN(n); }) : [],
        dismissed: (parsed.dismissed && typeof parsed.dismissed === 'object') ? parsed.dismissed : {}
      };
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
