/* RECOMMEND — Multi-Profile Persistent Taste Store (v3)
   Each person gets their own isolated profile with:
   - Unique personal discovery seed (so every new person/profile gets a distinct curated starting lineup)
   - Seen/Read Movies, Shows & Books with 0.5★–5.0★ half-star ratings + per-title liked/disliked aspects
   - Saved List (Watchlist / Reading List) & Dismissed titles
   - Persists under stable IMDb (`tt…`) & Book (`gr_…`/`ol_…`) IDs in localStorage (`landrcy_recommend_profiles_v3`)
   - Seamless multi-person switching on the same device + compact shareable `#p=…` profile links */
window.MOVIE = window.MOVIE || {};

(function () {
  'use strict';

  var STORAGE_KEY_V3 = 'landrcy_recommend_profiles_v3';
  var STORAGE_KEY_V2 = 'landrcy_movie_profile_v2';
  var STORAGE_KEY_V1 = 'landrcy_movie_profile_v1';

  /* 12 shared craft & feel dimensions across Movies, Shows, and Books */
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

  function genSeed() {
    if (window.crypto && window.crypto.getRandomValues) {
      var arr = new Uint32Array(1);
      window.crypto.getRandomValues(arr);
      return (arr[0] % 2147483640) + 1;
    }
    return Math.floor(Math.random() * 2147483640) + 1;
  }

  function genProfileId() {
    return 'p_' + Date.now().toString(36) + '_' + Math.floor(Math.random() * 1e6).toString(36);
  }

  function defaultRuntimeData() {
    return {
      version: 3,
      seen: {},       /* numeric catalogId (string) -> { r, likes, dislikes, note, ts } */
      watchlist: [],  /* [numeric catalogId...] */
      dismissed: {}   /* numeric catalogId (string) -> timestamp */
    };
  }

  function defaultStableRecord(id, name, seed) {
    return {
      id: id || genProfileId(),
      name: (name || 'My Profile').trim().slice(0, 28) || 'My Profile',
      seed: seed || genSeed(),
      seen: {},
      watchlist: [],
      dismissed: {},
      updatedAt: Date.now()
    };
  }

  function encodeBase64Url(str) {
    var bytes = new TextEncoder().encode(str);
    var bin = '';
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }

  function decodeBase64Url(b64) {
    var pad = b64.replace(/-/g, '+').replace(/_/g, '/');
    while (pad.length % 4) pad += '=';
    var bin = atob(pad);
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder().decode(bytes);
  }

  function createStore() {
    var vault = {
      version: 3,
      activeId: '',
      profiles: {}
    };
    var data = defaultRuntimeData();
    var listeners = [];
    var boundCatalog = null;

    function resolveTcToId(key) {
      if (!boundCatalog) return null;
      var s = String(key || '');
      if (boundCatalog.byTc.has(s)) {
        return boundCatalog.byTc.get(s).id;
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

    function hydrateProfileToRuntime(prof) {
      var next = defaultRuntimeData();
      if (!prof || typeof prof !== 'object') return next;
      if (prof.seen && typeof prof.seen === 'object') {
        Object.keys(prof.seen).forEach(function (k) {
          var id = boundCatalog ? resolveTcToId(k) : (isNaN(Number(k)) ? null : Number(k));
          if (id !== null) next.seen[String(id)] = prof.seen[k];
        });
      }
      if (Array.isArray(prof.watchlist)) {
        var wlSeen = new Set();
        prof.watchlist.forEach(function (k) {
          var id = boundCatalog ? resolveTcToId(k) : (isNaN(Number(k)) ? null : Number(k));
          if (id !== null && !wlSeen.has(id)) {
            wlSeen.add(id);
            next.watchlist.push(id);
          }
        });
      }
      if (prof.dismissed && typeof prof.dismissed === 'object') {
        Object.keys(prof.dismissed).forEach(function (k) {
          var id = boundCatalog ? resolveTcToId(k) : (isNaN(Number(k)) ? null : Number(k));
          if (id !== null) next.dismissed[String(id)] = prof.dismissed[k];
        });
      }
      return next;
    }

    function syncRuntimeIntoActiveStable() {
      var active = vault.profiles[vault.activeId];
      if (!active) return;
      var seenStable = {};
      Object.keys(data.seen).forEach(function (idStr) {
        seenStable[idToStableKey(idStr)] = data.seen[idStr];
      });
      var wlStable = data.watchlist.map(function (id) { return idToStableKey(id); });
      var disStable = {};
      Object.keys(data.dismissed).forEach(function (idStr) {
        disStable[idToStableKey(idStr)] = data.dismissed[idStr];
      });
      active.seen = seenStable;
      active.watchlist = wlStable;
      active.dismissed = disStable;
      active.updatedAt = Date.now();
    }

    function persistVault() {
      try {
        localStorage.setItem(STORAGE_KEY_V3, JSON.stringify(vault));
        /* Keep v2 mirror updated for active profile compatibility */
        var active = vault.profiles[vault.activeId];
        if (active) {
          localStorage.setItem(STORAGE_KEY_V2, JSON.stringify({
            version: 2,
            seen: active.seen,
            watchlist: active.watchlist,
            dismissed: active.dismissed
          }));
        }
      } catch (e) {}
    }

    function notify() {
      for (var i = 0; i < listeners.length; i++) {
        try { listeners[i](data); } catch (err) {}
      }
    }

    function save() {
      syncRuntimeIntoActiveStable();
      persistVault();
      notify();
    }

    function load() {
      try {
        var rawV3 = localStorage.getItem(STORAGE_KEY_V3);
        if (rawV3) {
          var parsedV3 = JSON.parse(rawV3);
          if (parsedV3 && parsedV3.profiles && Object.keys(parsedV3.profiles).length > 0) {
            vault = parsedV3;
            if (!vault.activeId || !vault.profiles[vault.activeId]) {
              vault.activeId = Object.keys(vault.profiles)[0];
            }
            /* Ensure every profile has a valid unique seed */
            Object.keys(vault.profiles).forEach(function (pid) {
              if (!vault.profiles[pid].seed) vault.profiles[pid].seed = genSeed();
              if (!vault.profiles[pid].name) vault.profiles[pid].name = 'My Profile';
            });
            return;
          }
        }
        /* Migrate from v2 / v1 smoothly */
        var rawLegacy = localStorage.getItem(STORAGE_KEY_V2) || localStorage.getItem(STORAGE_KEY_V1);
        var p0 = defaultStableRecord('p_main', 'My Profile', genSeed());
        if (rawLegacy) {
          var leg = JSON.parse(rawLegacy);
          if (leg && typeof leg === 'object') {
            p0.seen = leg.seen || {};
            p0.watchlist = Array.isArray(leg.watchlist) ? leg.watchlist : [];
            p0.dismissed = leg.dismissed || {};
          }
        }
        vault.activeId = p0.id;
        vault.profiles[p0.id] = p0;
        persistVault();
      } catch (e) {
        var fallback = defaultStableRecord('p_main', 'My Profile', genSeed());
        vault.activeId = fallback.id;
        vault.profiles[fallback.id] = fallback;
      }
    }

    function bindCatalog(catalog) {
      boundCatalog = catalog;
      var active = vault.profiles[vault.activeId];
      data = hydrateProfileToRuntime(active);
      /* Re-normalize any legacy numeric keys into stable tt/gr/ol keys right away */
      syncRuntimeIntoActiveStable();
      persistVault();
    }

    function subscribe(fn) {
      listeners.push(fn);
      return function () {
        var idx = listeners.indexOf(fn);
        if (idx >= 0) listeners.splice(idx, 1);
      };
    }

    function getActiveProfile() {
      var p = vault.profiles[vault.activeId];
      return p ? { id: p.id, name: p.name, seed: p.seed } : { id: 'p_main', name: 'My Profile', seed: 1 };
    }

    function getProfileSeed() {
      var p = vault.profiles[vault.activeId];
      return (p && p.seed) ? p.seed : 1;
    }

    function listProfiles() {
      return Object.keys(vault.profiles).map(function (pid) {
        var p = vault.profiles[pid];
        return {
          id: p.id,
          name: p.name,
          seed: p.seed,
          seenCount: p.seen ? Object.keys(p.seen).length : 0,
          watchlistCount: Array.isArray(p.watchlist) ? p.watchlist.length : 0,
          isActive: pid === vault.activeId
        };
      });
    }

    function switchProfile(pid) {
      if (!vault.profiles[pid] || pid === vault.activeId) return false;
      syncRuntimeIntoActiveStable();
      vault.activeId = pid;
      data = hydrateProfileToRuntime(vault.profiles[pid]);
      persistVault();
      notify();
      return true;
    }

    function createProfile(name) {
      syncRuntimeIntoActiveStable();
      var clean = (name || '').trim().slice(0, 28);
      if (!clean) {
        clean = 'Person ' + (Object.keys(vault.profiles).length + 1);
      }
      var rec = defaultStableRecord(genProfileId(), clean, genSeed());
      vault.profiles[rec.id] = rec;
      vault.activeId = rec.id;
      data = defaultRuntimeData();
      persistVault();
      notify();
      return rec;
    }

    function renameProfile(pid, newName) {
      var p = vault.profiles[pid];
      if (!p) return false;
      var clean = (newName || '').trim().slice(0, 28);
      if (!clean) return false;
      p.name = clean;
      p.updatedAt = Date.now();
      persistVault();
      notify();
      return true;
    }

    function deleteProfile(pid) {
      if (!vault.profiles[pid]) return false;
      delete vault.profiles[pid];
      var remaining = Object.keys(vault.profiles);
      if (!remaining.length) {
        var fresh = defaultStableRecord(genProfileId(), 'My Profile', genSeed());
        vault.profiles[fresh.id] = fresh;
        vault.activeId = fresh.id;
      } else if (vault.activeId === pid) {
        vault.activeId = remaining[0];
      }
      data = hydrateProfileToRuntime(vault.profiles[vault.activeId]);
      persistVault();
      notify();
      return true;
    }

    function rerollSeed() {
      var p = vault.profiles[vault.activeId];
      if (!p) return 1;
      var nextSeed = genSeed();
      if (nextSeed === p.seed) nextSeed = (nextSeed + 7919) % 2147483640 + 1;
      p.seed = nextSeed;
      persistVault();
      notify();
      return nextSeed;
    }

    function encodeShareHash() {
      syncRuntimeIntoActiveStable();
      var p = vault.profiles[vault.activeId];
      if (!p) return '';
      /* Compact array payload: [name, seed, [[tc, r, likes, dislikes]...], [wlTc...]] */
      var seenArr = Object.keys(p.seen || {}).slice(0, 80).map(function (tc) {
        var r = p.seen[tc];
        var row = [tc, r.r];
        if ((r.likes && r.likes.length) || (r.dislikes && r.dislikes.length)) {
          row.push(r.likes || []);
          if (r.dislikes && r.dislikes.length) row.push(r.dislikes);
        }
        return row;
      });
      var wlArr = (p.watchlist || []).slice(0, 40);
      var payload = { n: p.name, s: p.seed, r: seenArr, w: wlArr };
      return '#p=' + encodeBase64Url(JSON.stringify(payload));
    }

    function importFromShareHash(hashStr) {
      if (!hashStr || hashStr.indexOf('#p=') !== 0) return null;
      try {
        var raw = decodeBase64Url(hashStr.slice(3));
        var obj = JSON.parse(raw);
        if (!obj || typeof obj !== 'object') return null;
        var baseName = (typeof obj.n === 'string' && obj.n.trim()) ? obj.n.trim().slice(0, 24) : 'Shared';
        var label = baseName + ' (Shared)';
        /* Avoid duplicate shared profile clones if user reloads the same share URL */
        var existingId = null;
        Object.keys(vault.profiles).forEach(function (pid) {
          if (vault.profiles[pid].seed === obj.s && vault.profiles[pid].name === label) existingId = pid;
        });
        var rec = existingId ? vault.profiles[existingId] : defaultStableRecord(genProfileId(), label, Number(obj.s) || genSeed());
        rec.seen = {};
        if (Array.isArray(obj.r)) {
          obj.r.forEach(function (row) {
            if (!Array.isArray(row) || !row[0]) return;
            rec.seen[String(row[0])] = {
              r: Number(row[1]) || 4.0,
              likes: Array.isArray(row[2]) ? row[2] : [],
              dislikes: Array.isArray(row[3]) ? row[3] : [],
              note: '',
              ts: Date.now()
            };
          });
        }
        rec.watchlist = Array.isArray(obj.w) ? obj.w.map(String) : [];
        rec.dismissed = {};
        vault.profiles[rec.id] = rec;
        vault.activeId = rec.id;
        data = hydrateProfileToRuntime(rec);
        persistVault();
        notify();
        return rec;
      } catch (e) {
        return null;
      }
    }

    function getSeen(id) { return data.seen[String(id)] || null; }
    function isSeen(id) { return !!data.seen[String(id)]; }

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

    function isWatchlisted(id) { return data.watchlist.indexOf(Number(id)) >= 0; }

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

    function isDismissed(id) { return !!data.dismissed[String(id)]; }

    function clearDismissed() {
      data.dismissed = {};
      save();
    }

    function resetAll() {
      data = defaultRuntimeData();
      save();
    }

    function exportJson() {
      syncRuntimeIntoActiveStable();
      var active = vault.profiles[vault.activeId];
      return JSON.stringify({
        version: 3,
        name: active ? active.name : 'My Profile',
        seed: active ? active.seed : 1,
        seen: active ? active.seen : {},
        watchlist: active ? active.watchlist : [],
        dismissed: active ? active.dismissed : {}
      }, null, 2);
    }

    function importJson(text) {
      var parsed = JSON.parse(text);
      if (!parsed || typeof parsed !== 'object') throw new Error('Invalid profile file');
      data = hydrateProfileToRuntime(parsed);
      if (parsed.name && vault.profiles[vault.activeId]) {
        vault.profiles[vault.activeId].name = String(parsed.name).trim().slice(0, 28) || vault.profiles[vault.activeId].name;
      }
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
      getActiveProfile: getActiveProfile,
      getProfileSeed: getProfileSeed,
      listProfiles: listProfiles,
      switchProfile: switchProfile,
      createProfile: createProfile,
      renameProfile: renameProfile,
      deleteProfile: deleteProfile,
      rerollSeed: rerollSeed,
      encodeShareHash: encodeShareHash,
      importFromShareHash: importFromShareHash,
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
