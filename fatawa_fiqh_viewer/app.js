'use strict';

(function () {
  const INDEX = window.FATAWA_INDEX || { stats: {}, categories: [], books: [] };
  const BOOKS = INDEX.books || [];
  const BOOK_BY_ID = new Map(BOOKS.map(function (b) { return [String(b.id), b]; }));
  // Base folder of app.js so the same app works from fatawa_fiqh_viewer/index.html
  // and from the repository root index.html (GitHub Pages).
  const DATA_BASE = (function () {
    var sc = document.currentScript;
    var src = sc ? (sc.getAttribute('src') || '') : '';
    var i = src.lastIndexOf('/');
    return i >= 0 ? src.slice(0, i + 1) : '';
  })();

  const $ = function (sel, root) { return (root || document).querySelector(sel); };
  const $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function nf(n) { return Number(n || 0).toLocaleString('en-US'); }
  function formatChars(n) {
    n = Number(n || 0);
    if (n >= 1e9) return (n / 1e9).toFixed(2) + 'B chars';
    if (n >= 1e6) return (n / 1e6).toFixed(2) + 'M chars';
    if (n >= 1e3) return (n / 1e3).toFixed(1) + 'K chars';
    return nf(n) + ' chars';
  }
  function formatBytes(n) {
    n = Number(n || 0);
    if (n >= 1e9) return (n / 1e9).toFixed(2) + ' GB';
    if (n >= 1e6) return (n / 1e6).toFixed(1) + ' MB';
    if (n >= 1e3) return (n / 1e3).toFixed(1) + ' KB';
    return n + ' B';
  }
  function formatDate(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
  }
  function icon(name, cls) {
    return '<svg class="ic ' + (cls || '') + '" aria-hidden="true"><use href="#i-' + name + '"/></svg>';
  }
  function isUrdu(s) { return /[\u0600-\u06FF]/.test(String(s || '')); }

  function cleanText(text) {
    return String(text == null ? '' : text)
      .replace(/\r\n?/g, '\n')
      .replace(/<\/?urh1>/gi, '\n')
      .replace(/<\/?arh1>/gi, '\n')
      .replace(/<\/?[a-zA-Z][^>]*>/g, '')
      .replace(/\n{3,}/g, '\n\n')
      .trim();
  }

  function norm(s) {
    return String(s == null ? '' : s).toLowerCase()
      .replace(/[\u064B-\u065F\u0670\u06D6-\u06ED]/g, '')
      .replace(/\u0640/g, '')
      .replace(/[أإآٱ]/g, 'ا')
      .replace(/[كک]/g, 'ک')
      .replace(/[یيىئ]/g, 'ي')
      .replace(/[ةہھه]/g, 'ه')
      .replace(/ؤ/g, 'و')
      .replace(/[٠-٩۰-۹]/g, function (ch) { var c = ch.charCodeAt(0); return String(c >= 0x06F0 ? c - 0x06F0 : c - 0x0660); })
      .replace(/[،۔؛؟!٬٫«»“”‘’()\[\]{}<>.,:;'"\-–—_\/\\|]+/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function queryTokens(q) {
    var n = norm(q);
    return n ? n.split(' ').filter(function (t) { return t.length > 0; }) : [];
  }

  function hasAllTokens(hay, tokens) {
    for (var i = 0; i < tokens.length; i++) {
      if (hay.indexOf(tokens[i]) === -1) return false;
    }
    return true;
  }

  function bookRelevance(b, tokens, nq) {
    var score = 0;
    var title = norm(b.title || '');
    var author = norm(b.author || '');
    var category = norm(b.category || '');
    var publisher = norm(b.publisher || '');
    var pdf = norm(b.pdf_filename || '');
    var id = String(b.id || '');
    var hay = norm([id, b.title, b.author, b.publisher, b.category, b.pdf_filename].join(' '));
    if (!hasAllTokens(hay, tokens)) return 0;
    if (title.indexOf(nq) !== -1) score += 80;
    if (id === nq) score += 100;
    tokens.forEach(function (t) {
      score += countToken(title, t, 6) * 8;
      score += countToken(author, t, 4) * 3;
      score += countToken(category, t, 4) * 2;
      score += countToken(publisher, t, 3) * 2;
      score += countToken(pdf, t, 3) * 1;
    });
    if (tokens.every(function (t) { return title.indexOf(t) !== -1; })) score += 40;
    if (tokens.every(function (t) { return category.indexOf(t) !== -1; })) score += 10;
    return score;
  }

  function countToken(hay, token, cap) {
    var count = 0, pos = 0;
    while (true) {
      var idx = hay.indexOf(token, pos);
      if (idx === -1) break;
      count++;
      pos = idx + token.length;
      if (cap && count >= cap) break;
    }
    return count;
  }

  // Normalize while keeping a map from each normalized char to its original index.
  function normWithMap(s) {
    var out = '';
    var map = [];
    var src = String(s == null ? '' : s);
    var lastSpace = false;
    for (var i = 0; i < src.length; i++) {
      var ch = src[i];
      var code = ch.charCodeAt(0);
      // Skip diacritics / tatweel.
      if ((code >= 0x064B && code <= 0x065F) || code === 0x0670 || (code >= 0x06D6 && code <= 0x06ED) || code === 0x0640) continue;
      if (ch === 'أ' || ch === 'إ' || ch === 'آ' || ch === 'ٱ') ch = 'ا';
      else if (ch === 'ى' || ch === 'ي' || ch === 'ئ') ch = 'ي';
      else if (ch === 'ة' || ch === 'ہ' || ch === 'ھ' || ch === 'ه') ch = 'ه';
      else if (ch === 'ك' || ch === 'ک') ch = 'ک';
      else if (ch === 'ؤ') ch = 'و';
      else ch = ch.toLowerCase();
      var dcode = ch.charCodeAt(0);
      if (dcode >= 0x0660 && dcode <= 0x0669) ch = String(dcode - 0x0660);
      else if (dcode >= 0x06F0 && dcode <= 0x06F9) ch = String(dcode - 0x06F0);
      if (/[\s،۔؛؟!٬٫«»“”‘’()\[\]{}<>.,:;'"\-–—_\/\\|]/.test(ch)) {
        if (lastSpace) continue;
        ch = ' ';
        lastSpace = true;
      } else {
        lastSpace = false;
      }
      out += ch;
      for (var j = 0; j < ch.length; j++) map.push(i);
    }
    return { text: out, map: map };
  }

  function markAll(str, query) {
    if (!query) return esc(str);
    var tokens = queryTokens(query);
    if (!tokens.length) return esc(str);
    var nm = normWithMap(str);
    var nt = nm.text;
    var ranges = [];
    var seen = {};
    tokens.forEach(function (tok) {
      var pos = 0;
      while (ranges.length < 120) {
        var idx = nt.indexOf(tok, pos);
        if (idx === -1) break;
        var start = nm.map[idx];
        var endMap = idx + tok.length - 1;
        var end = endMap < nm.map.length ? nm.map[endMap] + 1 : str.length;
        var key = start + ':' + end;
        if (!seen[key]) { seen[key] = 1; ranges.push([start, end]); }
        pos = idx + tok.length;
      }
    });
    if (!ranges.length) return esc(str);
    ranges.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
    var merged = [];
    ranges.forEach(function (r) {
      var last = merged[merged.length - 1];
      if (last && r[0] <= last[1]) { if (r[1] > last[1]) last[1] = r[1]; }
      else merged.push([r[0], r[1]]);
    });
    var html = '';
    var cursor = 0;
    for (var r = 0; r < merged.length; r++) {
      var a = merged[r][0], b = merged[r][1];
      if (a < cursor) continue;
      html += esc(str.slice(cursor, a)) + '<mark>' + esc(str.slice(a, b)) + '</mark>';
      cursor = b;
    }
    html += esc(str.slice(cursor));
    return html;
  }

  function makeSnippet(text, query, radius) {
    radius = radius || 95;
    var nm = normWithMap(text);
    var nt = nm.text;
    var nq = norm(query);
    var idx = nt.indexOf(nq);
    if (idx === -1) {
      var best = -1;
      queryTokens(query).forEach(function (tok) {
        var i = nt.indexOf(tok);
        if (i !== -1 && (best === -1 || i < best)) best = i;
      });
      idx = best === -1 ? 0 : best;
    }
    var start = nm.map[Math.max(0, idx - radius)] || 0;
    var endIdx = Math.min(nm.map.length - 1, idx + Math.max(1, nq.length) + radius);
    var end = nm.map[endIdx] != null ? nm.map[endIdx] + 1 : text.length;
    var piece = (start > 0 ? '… ' : '') + text.slice(start, end) + (end < text.length ? ' …' : '');
    return markAll(piece, query);
  }

  // ---------- storage ----------
  function readLS(key, fallback) {
    try { var v = localStorage.getItem(key); return v ? JSON.parse(v) : fallback; } catch (e) { return fallback; }
  }
  function writeLS(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) {}
  }

  const APP_FONTS = [
    { id: 'calibri', label: 'Calibri', css: '"Calibri", "Segoe UI", Tahoma, "Noto Naskh Arabic", "Noto Nastaliq Urdu", Arial, sans-serif' },
    { id: 'segoe', label: 'Segoe UI', css: '"Segoe UI", Calibri, Tahoma, "Noto Naskh Arabic", "Noto Nastaliq Urdu", Arial, sans-serif' },
    { id: 'arial', label: 'Arial', css: 'Arial, "Segoe UI", Tahoma, "Noto Naskh Arabic", "Noto Nastaliq Urdu", sans-serif' },
    { id: 'tahoma', label: 'Tahoma', css: 'Tahoma, "Segoe UI", Calibri, "Noto Naskh Arabic", "Noto Nastaliq Urdu", Arial, sans-serif' },
    { id: 'verdana', label: 'Verdana', css: 'Verdana, "Segoe UI", Tahoma, "Noto Naskh Arabic", "Noto Nastaliq Urdu", Arial, sans-serif' },
    { id: 'times', label: 'Times New Roman', css: '"Times New Roman", "Noto Naskh Arabic", "Noto Nastaliq Urdu", "Segoe UI", serif' },
    { id: 'georgia', label: 'Georgia', css: 'Georgia, "Noto Naskh Arabic", "Noto Nastaliq Urdu", "Segoe UI", serif' },
    { id: 'cambria', label: 'Cambria', css: 'Cambria, "Noto Naskh Arabic", "Noto Nastaliq Urdu", "Segoe UI", serif' },
    { id: 'consolas', label: 'Consolas', css: 'Consolas, "Courier New", "Noto Naskh Arabic", "Noto Nastaliq Urdu", monospace' },
    { id: 'nastaliq', label: 'Nastaliq (Urdu)', css: '"Noto Nastaliq Urdu", "Jameel Noori Nastaleeq", "Urdu Typesetting", "Noto Naskh Arabic", Calibri, "Segoe UI", serif' },
    { id: 'naskh', label: 'Naskh (Urdu)', css: '"Noto Naskh Arabic", "Noto Nastaliq Urdu", "Urdu Typesetting", Calibri, "Segoe UI", Tahoma, serif' }
  ];
  const DEFAULT_SETTINGS = { theme: 'light', font: 'calibri', fontSize: 22, lineHeight: 2, perPage: 24, readerMode: 'single' };
  var storedSettings = readLS('mjb-settings', {});
  if (storedSettings && typeof storedSettings === 'object') {
    if (!storedSettings.font && storedSettings.readerFont) {
      storedSettings.font = storedSettings.readerFont === 'nastaliq' ? 'nastaliq' : (storedSettings.readerFont === 'naskh' ? 'naskh' : 'calibri');
    }
    if (storedSettings.theme === 'system') storedSettings.theme = 'light';
  }
  let settings = Object.assign({}, DEFAULT_SETTINGS, storedSettings || {});
  if (!APP_FONTS.some(function (f) { return f.id === settings.font; })) settings.font = 'calibri';
  let favorites = new Set(readLS('mjb-favorites', []));
  let bookmarks = readLS('mjb-bookmarks', []);
  if (!Array.isArray(bookmarks)) bookmarks = [];
  let recent = readLS('mjb-recent', []);
  if (!Array.isArray(recent)) recent = [];
  let progress = readLS('mjb-progress', {});
  if (!progress || typeof progress !== 'object') progress = {};

  function applySettings() {
    var preset = APP_FONTS.filter(function (f) { return f.id === settings.font; })[0] || APP_FONTS[0];
    ['--font-ui', '--font-ur', '--font-naskh', '--reader-font'].forEach(function (prop) {
      document.documentElement.style.setProperty(prop, preset.css);
    });
    document.body.dataset.readerFont = preset.id;
    document.documentElement.style.setProperty('--reader-size', Number(settings.fontSize || 22) + 'px');
    document.documentElement.style.setProperty('--reader-line', String(settings.lineHeight || 2));
    applyTheme();
  }
  function applyTheme() {
    var dark = settings.theme === 'dark';
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    var btn = $('#theme-btn');
    if (btn) {
      btn.innerHTML = icon(dark ? 'sun' : 'moon');
      btn.title = dark ? 'Switch to light theme' : 'Switch to dark theme';
    }
  }
  function saveSettings() { writeLS('mjb-settings', settings); applySettings(); }
  if (window.matchMedia) {
    try {
      window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () {
        if (settings.theme === 'system') { settings.theme = 'light'; applyTheme(); }
      });
    } catch (e) {}
  }

  function saveFavorites() { writeLS('mjb-favorites', Array.from(favorites)); }
  function saveBookmarks() { writeLS('mjb-bookmarks', bookmarks); }
  function saveRecent() { writeLS('mjb-recent', recent); }
  function saveProgress() { writeLS('mjb-progress', progress); }

  function addRecent(id) {
    var meta = BOOK_BY_ID.get(String(id));
    if (!meta) return;
    recent = recent.filter(function (r) { return String(r.id) !== String(id); });
    recent.unshift({ id: meta.id, title: meta.title, ts: Date.now() });
    recent = recent.slice(0, 12);
    saveRecent();
  }

  // ---------- toast / download / copy ----------
  function toast(msg, type) {
    var wrap = $('#toasts');
    if (!wrap) return;
    var el = document.createElement('div');
    el.className = 'toast ' + (type || 'ok');
    el.textContent = msg;
    wrap.appendChild(el);
    setTimeout(function () {
      el.style.opacity = '0';
      el.style.transform = 'translateY(6px)';
      setTimeout(function () { el.remove(); }, 220);
    }, 2600);
  }
  function download(filename, content, mime) {
    var blob = new Blob([content], { type: mime || 'text/plain;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  }
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return fallbackCopy(text); });
    }
    return Promise.resolve(fallbackCopy(text));
  }
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) {}
    ta.remove();
    return ok;
  }
  function debounce(fn, ms) {
    var t;
    return function () {
      var args = arguments, ctx = this;
      clearTimeout(t);
      t = setTimeout(function () { fn.apply(ctx, args); }, ms);
    };
  }

  // ---------- book loading ----------
  const bookCache = new Map();
  const pendingLoads = new Map();
  function loadBook(id, opts) {
    id = String(id);
    opts = opts || {};
    var useCache = opts.cache !== false;
    if (useCache && bookCache.has(id)) {
      var cached = bookCache.get(id);
      bookCache.delete(id);
      bookCache.set(id, cached);
      return Promise.resolve(cached);
    }
    var p = pendingLoads.get(id);
    if (!p) {
      p = new Promise(function (resolve, reject) {
        var s = document.createElement('script');
        s.src = DATA_BASE + 'data/books/' + encodeURIComponent(id) + '.js';
        s.async = true;
        s.onload = function () {
          var cacheObj = window.__MJB_BOOK_CACHE__ || {};
          var data = cacheObj[id];
          try { delete cacheObj[id]; } catch (e) {}
          pendingLoads.delete(id);
          s.remove();
          if (data) resolve(data); else reject(new Error('Book data missing for ' + id));
        };
        s.onerror = function () {
          pendingLoads.delete(id);
          s.remove();
          reject(new Error('Could not load book file for ' + id));
        };
        document.head.appendChild(s);
      });
    }
    return p.then(function (data) {
      if (useCache) {
        bookCache.delete(id);
        bookCache.set(id, data);
        while (bookCache.size > 4) {
          var first = bookCache.keys().next().value;
          bookCache.delete(first);
        }
      }
      return data;
    });
  }

  // ---------- Q&A dataset loading ----------
  let QA_INDEX = null;
  let QA_LIST = null;
  let qaIndexPromise = null;
  const qaBookCache = new Map();
  const qaPendingLoads = new Map();

  function loadQaIndex() {
    if (QA_INDEX) return Promise.resolve(QA_INDEX);
    if (!qaIndexPromise) {
      qaIndexPromise = new Promise(function (resolve, reject) {
        var s = document.createElement('script');
        s.src = DATA_BASE + 'data/qa_index.js';
        s.async = true;
        s.onload = function () {
          s.remove();
          if (!window.FATAWA_QA_INDEX) { reject(new Error('Q&A index data is missing')); return; }
          QA_INDEX = window.FATAWA_QA_INDEX;
          QA_LIST = (QA_INDEX.entries || []).map(function (e) {
            return { id: e[0], bookId: String(e[1]), preview: e[2] || '', qPage: e[3], aPage: e[4] };
          });
          resolve(QA_INDEX);
        };
        s.onerror = function () { s.remove(); reject(new Error('Could not load Q&A index file')); };
        document.head.appendChild(s);
      });
    }
    return qaIndexPromise;
  }

  function loadQaBook(bookId, opts) {
    bookId = String(bookId);
    opts = opts || {};
    var useCache = opts.cache !== false;
    if (useCache && qaBookCache.has(bookId)) {
      var cached = qaBookCache.get(bookId);
      qaBookCache.delete(bookId);
      qaBookCache.set(bookId, cached);
      return Promise.resolve(cached);
    }
    var p = qaPendingLoads.get(bookId);
    if (!p) {
      p = new Promise(function (resolve, reject) {
        var s = document.createElement('script');
        s.src = DATA_BASE + 'data/qa/' + encodeURIComponent(bookId) + '.js';
        s.async = true;
        s.onload = function () {
          var cacheObj = window.__MJB_QA_CACHE__ || {};
          var data = cacheObj[bookId];
          try { delete cacheObj[bookId]; } catch (e) {}
          qaPendingLoads.delete(bookId);
          s.remove();
          if (data) resolve(data); else reject(new Error('Q&A data missing for book ' + bookId));
        };
        s.onerror = function () {
          qaPendingLoads.delete(bookId);
          s.remove();
          reject(new Error('Could not load Q&A file for book ' + bookId));
        };
        document.head.appendChild(s);
      });
    }
    return p.then(function (data) {
      if (useCache) {
        qaBookCache.delete(bookId);
        qaBookCache.set(bookId, data);
        while (qaBookCache.size > 3) {
          var first = qaBookCache.keys().next().value;
          qaBookCache.delete(first);
        }
      }
      return data;
    });
  }

  // ---------- reusable HTML ----------
  function loadingHtml(title, sub, opts) {
    opts = opts || {};
    return '<div class="wrap' + (opts.narrow ? ' wrap-narrow' : '') + '">' +
      '<div class="loading-card" role="status" aria-live="polite">' +
        '<div class="loading-head"><span class="spinner"></span><div>' +
          '<b>' + esc(title || 'Loading…') + '</b>' +
          (sub ? '<span class="muted">' + esc(sub) + '</span>' : '') +
        '</div></div>' +
        '<div class="progress-track loading-track"><div class="progress-fill progress-indeterminate"></div></div>' +
      '</div>' +
    '</div>';
  }

  function barsHtml(items, opts) {
    opts = opts || {};
    if (!items.length) return '<div class="empty">No data</div>';
    var max = 1;
    items.forEach(function (it) { if (it.value > max) max = it.value; });
    var limit = opts.limit || items.length;
    return '<div class="bars">' + items.slice(0, limit).map(function (it) {
      var pct = Math.max(2, Math.round((it.value / max) * 100));
      return '<div class="bar-row">' +
        '<span class="bar-label ' + (opts.urdu ? 'urdu' : '') + '" title="' + esc(it.label) + '">' + esc(it.label) + '</span>' +
        '<span class="bar-track"><span class="bar-fill" style="width:' + pct + '%"></span></span>' +
        '<span class="bar-val">' + esc(it.display || nf(it.value)) + '</span>' +
        '</div>';
    }).join('') + '</div>';
  }

  function bookCard(b) {
    var low = Number(b.text_length || 0) < 1000;
    var fav = favorites.has(String(b.id));
    return '<article class="book-card">' +
      '<a class="book-link" href="#/book/' + encodeURIComponent(b.id) + '" aria-label="Open ' + esc(b.title) + '"></a>' +
      '<div class="book-top"><h3>' + esc(b.title) + '</h3>' +
      '<button class="icon-btn fav-btn ' + (fav ? 'on' : '') + '" type="button" data-act="toggle-fav" data-id="' + esc(b.id) + '" title="' + (fav ? 'Remove from favorites' : 'Add to favorites') + '" aria-label="Toggle favorite">' + icon('star') + '</button></div>' +
      '<div class="author">' + esc(b.author || '—') + '</div>' +
      '<div class="cat" title="' + esc(b.category) + '">' + esc(b.category) + '</div>' +
      '<div class="meta">' +
        '<span class="badge ' + (low ? 'amber' : 'green') + '">' + (low ? 'Low text' : 'Text') + '</span>' +
        '<span class="chip">' + nf(b.page_count) + ' pages</span>' +
        '<span class="chip">' + nf(b.total_pages_with_text) + ' with text</span>' +
        '<span class="chip">' + nf(b.total_headings) + ' headings</span>' +
      '</div>' +
      '<div class="card-actions"><span class="muted">' + formatChars(b.text_length) + '</span>' +
      '<span class="row"><a class="btn btn-sm btn-primary" href="#/book/' + encodeURIComponent(b.id) + '">Read ' + icon('right') + '</a></span></div>' +
      '</article>';
  }

  function compactBookRow(b, query) {
    var low = Number(b.text_length || 0) < 1000;
    var titleHtml = query ? markAll(b.title, query) : esc(b.title);
    return '<a class="result-item" href="#/book/' + encodeURIComponent(b.id) + '">' +
      '<h3>' + titleHtml + '</h3>' +
      '<div class="res-meta">' +
        '<span class="badge ' + (low ? 'amber' : 'green') + '">' + (low ? 'Low text' : 'Text') + '</span>' +
        '<span class="chip">' + nf(b.page_count) + ' pages</span>' +
        '<span class="chip">' + formatChars(b.text_length) + '</span>' +
        '<span class="muted">' + esc(b.author || '') + '</span>' +
      '</div>' +
      '<div class="muted" style="direction:rtl;text-align:right;font-family:var(--font-naskh);margin-top:4px">' + esc(b.category) + '</div>' +
      '</a>';
  }

  // ---------- state ----------
  const state = {
    route: null,
    lib: { q: '', cat: '', sub: '', series: '', text: 'all', sort: 'id', page: 1 },
    reader: {
      bookId: null, data: null, index: 0, sideTab: 'toc', query: '',
      matches: null, searchShown: 40, searchTotal: 0, qa: null, qaLimit: 60, sideFilter: '', tocFilter: '', pageFilter: ''
    },
    deep: { running: false, cancel: false, query: '', nq: '', done: 0, total: BOOKS.length, hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: false, shown: 20 },
    searchQuery: '',
    metaMatches: [],
    metaLimit: 20,
    metaQuery: '',
    qa: { q: '', cat: '', book: '', sort: 'order', page: 1 },
    qaDeep: { running: false, cancel: false, query: '', nq: '', done: 0, total: 0, hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: false, shown: 20 },
    qaDetail: null
  };

  // ---------- routing ----------
  function parseRoute() {
    var raw = (location.hash || '').replace(/^#\/?/, '') || 'home';
    var qi = raw.indexOf('?');
    var pathPart = qi >= 0 ? raw.slice(0, qi) : raw;
    var queryPart = qi >= 0 ? raw.slice(qi + 1) : '';
    var parts = pathPart.split('/').filter(Boolean);
    var params;
    try { params = new URLSearchParams(queryPart); } catch (e) {
      params = { get: function () { return null; }, has: function () { return false; } };
    }
    return { name: parts[0] || 'home', id: parts[1] ? decodeURIComponent(parts[1]) : '', params: params };
  }

  var routeSeq = 0;
  function renderRoute() {
    if (state.deep.running) state.deep.cancel = true;
    if (state.qaDeep.running) state.qaDeep.cancel = true;
    var seq = ++routeSeq;
    var route = parseRoute();
    state.route = route;
    var navKey = route.name === 'book' ? 'library' : route.name;
    $$('#main-nav .nav-link').forEach(function (a) {
      a.classList.toggle('on', a.dataset.nav === navKey);
    });
    var nav = $('#main-nav');
    if (nav) nav.classList.remove('open');
    var navToggle = $('#nav-toggle');
    if (navToggle) navToggle.setAttribute('aria-expanded', 'false');
    window.scrollTo(0, 0);

    var titles = {
      home: 'Home', library: 'Library', qa: 'Q&A', categories: 'Categories', search: 'Search',
      saved: 'Saved', stats: 'Statistics', tools: 'Tools', settings: 'Settings'
    };
    document.title = (titles[route.name] || 'Book') + ' — Fatawa & Fiqh Library';

    if (route.name === 'home') { renderHome(); }
    else if (route.name === 'library') { renderLibrary(route); }
    else if (route.name === 'qa') {
      if (route.id) renderQADetail(route, seq);
      else renderQAList(route, seq);
    }
    else if (route.name === 'categories') { renderCategories(); }
    else if (route.name === 'search') { renderSearch(route); }
    else if (route.name === 'book') { renderBook(route, seq); }
    else if (route.name === 'saved') { renderSaved(); }
    else if (route.name === 'stats') { renderStats(); }
    else if (route.name === 'tools') { renderTools(); }
    else if (route.name === 'settings') { renderSettings(); }
    else { location.hash = '#/home'; }
  }

  // ---------- HOME ----------
  function renderHome() {
    var s = INDEX.stats || {};
    var cats = INDEX.categories || [];
    var catItems = cats.map(function (c) { return { label: c.name, value: c.count }; });
    var recentHtml = recent.length
      ? '<div class="result-list">' + recent.slice(0, 6).map(function (r) {
          var b = BOOK_BY_ID.get(String(r.id));
          if (!b) return '';
          return '<a class="result-item" href="#/book/' + encodeURIComponent(b.id) + '">' +
            '<h3>' + esc(b.title) + '</h3>' +
            '<div class="res-meta"><span class="chip">' + nf(b.page_count) + ' pages</span><span class="muted">' + esc(b.author || '') + '</span></div>' +
            '</a>';
        }).join('') + '</div>'
      : '<div class="empty"><b>No books opened yet</b>Open a book from the library. Your recent books will appear here.</div>';

    $('#view').innerHTML =
      '<div class="wrap">' +
        '<section class="hero">' +
          '<div class="hero-in">' +
            '<span class="eyebrow">' + icon('book') + ' Maktaba Jibreel · Fatawa &amp; Fiqh Dataset</span>' +
            '<h1>Fatawa &amp; Fiqh <b>Library</b></h1>' +
            '<p>Read and search ' + nf(s.books) + ' Urdu Fatawa and Fiqh books with ' + nf(s.total_pages_with_text) + ' text pages, ' + nf(s.total_headings) + ' TOC headings, bookmarks, Q&amp;A preview and exports. Works fully offline in your browser.</p>' +
            '<form id="hero-search" class="hero-search" role="search">' +
              icon('search') +
              '<input id="hero-q" type="search" placeholder="Search books, authors or full text… e.g. نماز، زکوٰۃ، وراثت" aria-label="Search the library" autocomplete="off">' +
              '<button type="submit">' + icon('search') + ' Search</button>' +
            '</form>' +
            '<div class="hero-actions">' +
              '<a href="#/library">' + icon('book') + ' Browse library</a>' +
              '<a href="#/qa">' + icon('qa') + ' Q&amp;A dataset</a>' +
              '<a href="#/categories">' + icon('folder') + ' Categories</a>' +
              '<a href="#/search">' + icon('search') + ' Deep text search</a>' +
              '<a href="#/saved">' + icon('bookmark') + ' Saved</a>' +
            '</div>' +
          '</div>' +
        '</section>' +
        '<div class="kpi-grid">' +
          kpi('Books', nf(s.books), nf(cats.length) + ' top categories') +
          kpi('Pages with text', nf(s.total_pages_with_text), nf(s.page_count) + ' total book pages') +
          kpi('TOC headings', nf(s.total_headings), 'Searchable inside each book') +
          kpi('Text characters', formatChars(s.total_characters).replace(' chars', ''), nf(s.text_books_1k) + ' books with 1K+ chars') +
          kpi('Low-text scans', nf(s.low_text_books), 'Image-only عکسی books') +
        '</div>' +
        '<div class="grid-2">' +
          '<div class="panel">' +
            '<div class="panel-head"><div><h2>' + icon('folder') + ' Browse by category</h2><p class="sub">Two main collections in the dataset.</p></div><a class="btn btn-sm" href="#/categories">All categories ' + icon('right') + '</a></div>' +
            barsHtml(catItems, { urdu: true }) +
            '<div class="series-list" style="margin-top:14px">' + cats.map(function (c) {
              return '<a class="series-link" href="#/library?cat=' + encodeURIComponent(c.name) + '">' + esc(c.name) + ' (' + nf(c.count) + ')</a>';
            }).join('') + '</div>' +
          '</div>' +
          '<div class="panel">' +
            '<div class="panel-head"><div><h2>' + icon('clock') + ' Recently opened</h2><p class="sub">Saved in this browser.</p></div></div>' +
            recentHtml +
          '</div>' +
        '</div>' +
        '<div class="grid-2" style="margin-top:16px">' +
          '<div class="panel">' +
            '<h2>' + icon('info') + ' About the data in this viewer</h2>' +
            '<p class="sub" style="margin-top:8px">Each of the ' + nf(s.books) + ' records is a <b>book</b> from the Maktaba Jibreel library: metadata, table of contents, and page text. The book JSON does <b>not</b> store separate question and answer fields. Inside the Fatawa books, Urdu passages marked <b>سوال</b> and <b>جواب</b> are part of the page text; open a book and use the <b>Q&amp;A</b> tab in the reader to preview them.</p>' +
            '<p class="sub" style="margin-top:8px">A separate extracted Q&amp;A dataset is also available: <b>81,181</b> question and answer pairs from <b>307</b> books. Use the <a href="#/qa"><b>Q&amp;A</b></a> section to browse, filter, search and open the source page of each pair.</p>' +
            '<div class="meta-chips" style="margin-top:12px"><span class="chip">فتاوی · 409 books</span><span class="chip">فقہ اور اصول فقہ · 404 books</span><span class="chip">Language: Urdu (ur)</span><span class="chip">Source: local .mjbz library</span></div>' +
          '</div>' +
          '<div class="panel">' +
            '<h2>' + icon('tools') + ' Quick tools</h2>' +
            '<div class="stack" style="margin-top:10px">' +
              '<a class="btn btn-soft" href="#/qa">' + icon('qa') + ' Browse the extracted Q&amp;A dataset</a>' +
              '<a class="btn btn-soft" href="#/search">' + icon('search') + ' Search inside all 813 books</a>' +
              '<a class="btn" href="#/stats">' + icon('chart') + ' View library statistics</a>' +
              '<a class="btn" href="#/tools">' + icon('download') + ' Export metadata &amp; backups</a>' +
              '<a class="btn" href="#/settings">' + icon('settings') + ' Reading settings &amp; shortcuts</a>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div>';

    var form = $('#hero-search');
    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var q = ($('#hero-q').value || '').trim();
        location.hash = q ? '#/search?q=' + encodeURIComponent(q) : '#/search';
      });
    }
  }

  function kpi(label, value, sub) {
    return '<div class="kpi"><small>' + esc(label) + '</small><b>' + esc(value) + '</b><span>' + esc(sub) + '</span></div>';
  }

  // ---------- LIBRARY ----------
  function renderLibrary(route) {
    var p = route.params;
    var hasParams = ['q', 'cat', 'sub', 'series', 'text', 'sort', 'page'].some(function (k) { return p.has(k); });
    if (hasParams) {
      state.lib.q = p.get('q') || '';
      state.lib.cat = p.get('cat') || '';
      state.lib.sub = p.get('sub') || '';
      state.lib.series = p.get('series') || '';
      state.lib.text = p.get('text') || 'all';
      state.lib.sort = p.get('sort') || 'id';
      state.lib.page = Math.max(1, parseInt(p.get('page') || '1', 10) || 1);
    }
    var cats = INDEX.categories || [];
    var subNames = [];
    var seriesNames = [];
    cats.forEach(function (c) {
      if (state.lib.cat && c.name !== state.lib.cat) return;
      c.children.forEach(function (s) {
        subNames.push(s.name);
        s.children.forEach(function (l) { seriesNames.push(l.name); });
      });
    });
    subNames = uniqSorted(subNames);
    seriesNames = uniqSorted(seriesNames);
    if (state.lib.sub && subNames.indexOf(state.lib.sub) === -1) state.lib.sub = '';
    if (state.lib.series && seriesNames.indexOf(state.lib.series) === -1) state.lib.series = '';

    $('#view').innerHTML =
      '<div class="wrap">' +
        '<div class="page-head"><div><h1>Library</h1><p>All ' + nf(BOOKS.length) + ' books. Filter by category, text quality and sort order.</p></div>' +
        '<div class="row"><button class="btn btn-sm" type="button" data-act="reset-lib">' + icon('refresh') + ' Reset filters</button></div></div>' +
        '<div class="panel" style="margin-bottom:14px">' +
          '<div class="filters">' +
            '<div class="field"><label for="lib-q">Search title, author, publisher, category or ID</label><div class="search-wrap">' + icon('search') + '<input id="lib-q" class="input" type="search" value="' + esc(state.lib.q) + '" placeholder="e.g. فتاوی محمودیہ / مفتی / 4780" autocomplete="off"></div></div>' +
            '<div class="field"><label for="lib-cat">Category</label><select id="lib-cat" class="select"><option value="">All categories</option>' + cats.map(function (c) { return '<option value="' + esc(c.name) + '"' + (state.lib.cat === c.name ? ' selected' : '') + '>' + esc(c.name) + ' (' + c.count + ')</option>'; }).join('') + '</select></div>' +
            '<div class="field"><label for="lib-sub">Sub-category</label><select id="lib-sub" class="select"></select></div>' +
            '<div class="field"><label for="lib-series">Book series</label><select id="lib-series" class="select"></select></div>' +
            '<div class="field"><label for="lib-text">Text</label><select id="lib-text" class="select">' +
              '<option value="all"' + (state.lib.text === 'all' ? ' selected' : '') + '>All books</option>' +
              '<option value="text"' + (state.lib.text === 'text' ? ' selected' : '') + '>1,000+ chars</option>' +
              '<option value="low"' + (state.lib.text === 'low' ? ' selected' : '') + '>Low-text scans</option>' +
              '<option value="pdf"' + (state.lib.text === 'pdf' ? ' selected' : '') + '>Has PDF name</option>' +
            '</select></div>' +
            '<div class="field"><label for="lib-sort">Sort by</label><select id="lib-sort" class="select">' +
              '<option value="id"' + (state.lib.sort === 'id' ? ' selected' : '') + '>Book ID</option>' +
              '<option value="title"' + (state.lib.sort === 'title' ? ' selected' : '') + '>Title</option>' +
              '<option value="author"' + (state.lib.sort === 'author' ? ' selected' : '') + '>Author</option>' +
              '<option value="pages"' + (state.lib.sort === 'pages' ? ' selected' : '') + '>Page count</option>' +
              '<option value="text_len"' + (state.lib.sort === 'text_len' ? ' selected' : '') + '>Text length</option>' +
              '<option value="headings"' + (state.lib.sort === 'headings' ? ' selected' : '') + '>TOC headings</option>' +
            '</select></div>' +
          '</div>' +
        '</div>' +
        '<div class="row" style="justify-content:space-between;margin-bottom:10px"><span id="lib-count" class="result-count"></span><span class="muted">Click a card to open the reader</span></div>' +
        '<div id="lib-results"></div>' +
        '<div id="lib-pager" class="pager"></div>' +
      '</div>';

    function fillSubSeries() {
      var subSel = $('#lib-sub'), serSel = $('#lib-series');
      if (!subSel || !serSel) return;
      var subs = [], sers = [];
      cats.forEach(function (c) {
        if (state.lib.cat && c.name !== state.lib.cat) return;
        c.children.forEach(function (s) {
          subs.push(s.name);
          if (!state.lib.sub || state.lib.sub === s.name) {
            s.children.forEach(function (l) { sers.push(l.name); });
          }
        });
      });
      subs = uniqSorted(subs);
      sers = uniqSorted(sers);
      if (state.lib.sub && subs.indexOf(state.lib.sub) === -1) state.lib.sub = '';
      if (state.lib.series && sers.indexOf(state.lib.series) === -1) state.lib.series = '';
      subSel.innerHTML = '<option value="">All sub-categories</option>' + subs.map(function (s) {
        return '<option value="' + esc(s) + '"' + (state.lib.sub === s ? ' selected' : '') + '>' + esc(s) + '</option>';
      }).join('');
      serSel.innerHTML = '<option value="">All series</option>' + sers.map(function (s) {
        return '<option value="' + esc(s) + '"' + (state.lib.series === s ? ' selected' : '') + '>' + esc(s) + '</option>';
      }).join('');
    }

    function renderResults() {
      fillSubSeries();
      var list = filterBooks(state.lib);
      var per = Number(settings.perPage) || 24;
      var totalPages = Math.max(1, Math.ceil(list.length / per));
      if (state.lib.page > totalPages) state.lib.page = totalPages;
      var start = (state.lib.page - 1) * per;
      var pageItems = list.slice(start, start + per);
      var countEl = $('#lib-count');
      if (countEl) {
        countEl.textContent = list.length
          ? 'Showing ' + (start + 1) + '–' + Math.min(start + per, list.length) + ' of ' + list.length + ' book' + (list.length === 1 ? '' : 's')
          : 'No books match these filters';
      }
      var resEl = $('#lib-results');
      if (resEl) {
        resEl.innerHTML = pageItems.length
          ? '<div class="book-grid">' + pageItems.map(bookCard).join('') + '</div>'
          : '<div class="empty"><b>No books found</b>Try a different keyword or clear the filters.</div>';
      }
      var pager = $('#lib-pager');
      if (pager) pager.innerHTML = renderPager(totalPages, state.lib.page, 'lib-page');
    }

    fillSubSeries();
    renderResults();

    var qEl = $('#lib-q');
    if (qEl) {
      qEl.addEventListener('input', debounce(function () {
        state.lib.q = qEl.value;
        state.lib.page = 1;
        renderResults();
      }, 160));
    }
    var catEl = $('#lib-cat');
    if (catEl) catEl.addEventListener('change', function () {
      state.lib.cat = catEl.value; state.lib.sub = ''; state.lib.series = ''; state.lib.page = 1; renderResults();
    });
    var subEl = $('#lib-sub');
    if (subEl) subEl.addEventListener('change', function () {
      state.lib.sub = subEl.value; state.lib.series = ''; state.lib.page = 1; renderResults();
    });
    var serEl = $('#lib-series');
    if (serEl) serEl.addEventListener('change', function () {
      state.lib.series = serEl.value; state.lib.page = 1; renderResults();
    });
    var textEl = $('#lib-text');
    if (textEl) textEl.addEventListener('change', function () { state.lib.text = textEl.value; state.lib.page = 1; renderResults(); });
    var sortEl = $('#lib-sort');
    if (sortEl) sortEl.addEventListener('change', function () { state.lib.sort = sortEl.value; state.lib.page = 1; renderResults(); });
  }

  function uniqSorted(arr) {
    var seen = {};
    return arr.filter(function (x) { if (!x || seen[x]) return false; seen[x] = true; return true; })
      .sort(function (a, b) { return a.localeCompare(b, 'ur'); });
  }

  function filterBooks(f) {
    var nq = norm(f.q || '');
    var out = BOOKS.filter(function (b) {
      if (f.cat && b.top_category !== f.cat) return false;
      if (f.sub && (b.category_path[1] || '') !== f.sub) return false;
      if (f.series && (b.category_path.slice(2).join('/') || '') !== f.series) return false;
      var len = Number(b.text_length || 0);
      if (f.text === 'text' && len < 1000) return false;
      if (f.text === 'low' && len >= 1000) return false;
      if (f.text === 'pdf' && !b.pdf_filename) return false;
      var tokens = queryTokens(f.q || '');
      if (tokens.length) {
        var hay = norm([b.id, b.title, b.author, b.publisher, b.category, b.pdf_filename].join(' '));
        if (!hasAllTokens(hay, tokens)) return false;
      }
      return true;
    });
    var sort = f.sort || 'id';
    var tokens = queryTokens(f.q || '');
    var nq = norm(f.q || '');
    out.sort(function (a, b) {
      if (tokens.length && sort === 'id') {
        var scoreDiff = bookRelevance(b, tokens, nq) - bookRelevance(a, tokens, nq);
        if (scoreDiff) return scoreDiff;
      }
      if (sort === 'title') return String(a.title).localeCompare(String(b.title), 'ur');
      if (sort === 'author') return String(a.author).localeCompare(String(b.author), 'ur') || (Number(a.id) - Number(b.id));
      if (sort === 'pages') return (b.page_count || 0) - (a.page_count || 0);
      if (sort === 'text_len') return (b.text_length || 0) - (a.text_length || 0);
      if (sort === 'headings') return (b.total_headings || 0) - (a.total_headings || 0);
      return (Number(a.id) || 0) - (Number(b.id) || 0);
    });
    return out;
  }

  function renderPager(totalPages, current, act) {
    if (totalPages <= 1) return '';
    var html = '';
    html += '<button class="btn btn-sm" type="button" data-act="' + act + '" data-page="' + (current - 1) + '"' + (current <= 1 ? ' disabled' : '') + '>' + icon('right') + ' Prev</button>';
    var pages = [];
    for (var i = 1; i <= totalPages; i++) {
      if (i === 1 || i === totalPages || Math.abs(i - current) <= 2) pages.push(i);
      else if (pages[pages.length - 1] !== '…') pages.push('…');
    }
    pages.forEach(function (p) {
      if (p === '…') html += '<span class="muted">…</span>';
      else html += '<button class="btn btn-sm' + (p === current ? ' on' : '') + '" type="button" data-act="' + act + '" data-page="' + p + '">' + p + '</button>';
    });
    html += '<button class="btn btn-sm" type="button" data-act="' + act + '" data-page="' + (current + 1) + '"' + (current >= totalPages ? ' disabled' : '') + '>Next ' + icon('left') + '</button>';
    return html;
  }

  // ---------- CATEGORIES ----------
  function renderCategories() {
    var cats = INDEX.categories || [];
    var html = '<div class="wrap">' +
      '<div class="page-head"><div><h1>Categories</h1><p>Browse the ' + nf(BOOKS.length) + ' books by category, sub-category and book series.</p></div>' +
      '<a class="btn btn-sm" href="#/library">' + icon('book') + ' Open full library</a></div>' +
      '<div class="cat-grid">' + cats.map(function (top) {
        var series = [];
        top.children.forEach(function (sub) {
          sub.children.forEach(function (leaf) {
            series.push({ sub: sub.name, name: leaf.name, count: leaf.count });
          });
        });
        return '<div class="cat-card">' +
          '<div class="cat-title"><h3>' + esc(top.name) + '</h3><span class="count">' + nf(top.count) + '</span></div>' +
          '<div class="cat-children">' + top.children.map(function (sub) {
            return '<a class="cat-child" href="#/library?cat=' + encodeURIComponent(top.name) + '&sub=' + encodeURIComponent(sub.name) + '"><span class="name">' + esc(sub.name) + '</span><span class="cnt">' + nf(sub.count) + ' books ' + icon('right') + '</span></a>';
          }).join('') + '</div>' +
          (series.length ? '<details><summary class="muted" style="cursor:pointer">' + nf(series.length) + ' book series</summary><div class="series-list">' +
            series.map(function (s) {
              return '<a class="series-link" href="#/library?cat=' + encodeURIComponent(top.name) + '&sub=' + encodeURIComponent(s.sub) + '&series=' + encodeURIComponent(s.name) + '">' + esc(s.name) + ' (' + nf(s.count) + ')</a>';
            }).join('') + '</div></details>' : '') +
          '<a class="btn btn-sm btn-soft" style="margin-top:4px" href="#/library?cat=' + encodeURIComponent(top.name) + '">Browse all ' + nf(top.count) + ' ' + icon('right') + '</a>' +
          '</div>';
      }).join('') + '</div></div>';
    $('#view').innerHTML = html;
  }

  // ---------- SEARCH ----------
  function renderSearch(route) {
    var q = (route.params.get('q') || '').trim();
    state.searchQuery = q;
    if (state.deep.query !== q && !state.deep.running) {
      state.deep = { running: false, cancel: false, query: q, nq: norm(q), done: 0, total: BOOKS.length, hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: false, shown: 20 };
      if (q) state.deep.hasRun = state.deep.hasRun || false;
    }
    $('#view').innerHTML =
      '<div class="wrap wrap-narrow">' +
        '<div class="page-head"><div><h1>Search</h1><p>Search book metadata instantly, or scan the page text of all ' + nf(BOOKS.length) + ' books.</p></div></div>' +
        '<div class="search-hero">' +
          '<form id="search-form" class="search-row" role="search">' +
            '<div class="search-wrap">' + icon('search') + '<input id="search-q" class="input" type="search" value="' + esc(q) + '" placeholder="Type an Urdu or English keyword: نماز، زکوٰۃ، وراثت، فتاوی محمودیہ…" autocomplete="off" aria-label="Search query"></div>' +
            '<button class="btn btn-primary" type="submit">' + icon('search') + ' Search library</button>' +
          '</form>' +
          '<div class="row" style="margin-top:11px">' +
            '<button class="btn btn-soft" type="button" id="deep-btn" data-act="deep-search"' + (!q ? ' disabled' : '') + '>' + icon('search') + ' Search inside all ' + nf(BOOKS.length) + ' book texts</button>' +
            '<span class="muted">Full text scan loads every book file. It usually finishes in 10–40 seconds.</span>' +
          '</div>' +
          '<div id="deep-area"></div>' +
        '</div>' +
        '<div class="row" style="justify-content:space-between;margin-bottom:10px"><div><h2 style="font-size:18px" id="meta-title"></h2><p class="muted" id="meta-sub"></p></div><span class="result-count" id="meta-count"></span></div>' +
        '<div id="meta-results" class="result-list"></div>' +
        '<div id="deep-results" style="margin-top:20px"></div>' +
      '</div>';

    var form = $('#search-form');
    if (form) form.addEventListener('submit', function (e) {
      e.preventDefault();
      var val = ($('#search-q').value || '').trim();
      location.hash = val ? '#/search?q=' + encodeURIComponent(val) : '#/search';
    });

    renderMetaSearch(q);
    renderDeepArea();
    renderDeepResults();

    var searchInput = $('#search-q');
    if (searchInput) {
      searchInput.addEventListener('input', debounce(function () {
        var val = (searchInput.value || '').trim();
        state.searchQuery = val;
        var deepBtn = $('#deep-btn');
        if (deepBtn) deepBtn.disabled = !val;
        if (!state.deep.running && state.deep.query !== val) {
          state.deep = { running: false, cancel: false, query: val, nq: norm(val), done: 0, total: BOOKS.length, hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: false, shown: 20 };
          renderDeepArea();
          renderDeepResults();
        }
        try { history.replaceState(null, '', val ? '#/search?q=' + encodeURIComponent(val) : '#/search'); } catch (e) {}
        renderMetaSearch(val);
      }, 260));
    }
  }

  function renderMetaSearch(q) {
    var titleEl = $('#meta-title'), subEl = $('#meta-sub'), countEl = $('#meta-count'), box = $('#meta-results');
    if (!titleEl || !box) return;
    if (!q) {
      titleEl.textContent = 'Start searching';
      if (subEl) subEl.textContent = 'Type a book title, author, publisher, category or book ID above.';
      if (countEl) countEl.textContent = '';
      box.innerHTML = '<div class="empty"><b>Search the Fatawa &amp; Fiqh library</b>Metadata search is instant. Use “Search inside all book texts” to scan every page for a word or phrase.</div>';
      state.metaMatches = [];
      state.metaQuery = '';
      return;
    }
    var tokens = queryTokens(q);
    var nq = norm(q);
    var matches = BOOKS.filter(function (b) {
      var hay = norm([b.id, b.title, b.author, b.publisher, b.category, b.pdf_filename].join(' '));
      return hasAllTokens(hay, tokens);
    }).map(function (b) { return { book: b, score: bookRelevance(b, tokens, nq) }; })
      .sort(function (a, b) { return b.score - a.score || Number(a.book.id) - Number(b.book.id); })
      .map(function (x) { return x.book; });
    titleEl.textContent = 'Books matching “' + q + '”';
    if (subEl) subEl.textContent = 'Ranked by title, author, category, publisher, PDF name and book ID. Metadata search is instant.';
    if (countEl) countEl.textContent = matches.length + ' book' + (matches.length === 1 ? '' : 's');
    state.metaMatches = matches;
    if (q !== state.metaQuery) state.metaLimit = 20;
    state.metaQuery = q;
    if (!matches.length) {
      box.innerHTML = '<div class="empty"><b>No metadata matches</b>Try different words, or run the full text search below.</div>';
      return;
    }
    var shown = Math.min(state.metaLimit, matches.length);
    box.innerHTML = matches.slice(0, shown).map(function (b) { return compactBookRow(b, q); }).join('') +
      (matches.length > shown ? '<div class="load-more-row" style="margin-top:10px"><button class="btn btn-sm" type="button" data-act="meta-more">Load more (' + (matches.length - shown) + ' remaining)</button></div>' : '');
  }

  function renderDeepArea() {
    var area = $('#deep-area');
    if (!area) return;
    var d = state.deep;
    if (!d.query) { area.innerHTML = ''; return; }
    if (d.running) {
      var pct = d.total ? Math.round((d.done / d.total) * 100) : 0;
      area.innerHTML = '<div class="progress-box" role="status" aria-live="polite">' +
        '<div class="row" style="justify-content:space-between"><b class="row" style="gap:8px"><span class="spinner spinner-sm"></span> Scanning book texts…</b><span class="muted" id="deep-progress-text">' + d.done + ' / ' + d.total + ' books · ' + pct + '% · ' + d.hits.length + ' matches</span></div>' +
        '<div class="progress-track"><div class="progress-fill" id="deep-progress-fill" style="width:' + pct + '%"></div></div>' +
        '<div class="row" style="justify-content:space-between"><span class="muted">Searching for “' + esc(d.query) + '”</span><button class="btn btn-sm btn-danger" type="button" data-act="deep-cancel">Cancel</button></div>' +
        '</div>';
    } else if (d.hasRun) {
      var msg = d.limitHit ? 'Stopped after ' + d.hits.length + ' matches. Add more words to narrow the search.'
        : (d.cancelled ? 'Search stopped at ' + d.done + ' of ' + d.total + ' books.' : 'Scan finished in ' + (d.elapsed / 1000).toFixed(1) + 's.');
      area.innerHTML = '<div class="muted" style="margin-top:10px">' + esc(msg) + '</div>';
    } else {
      area.innerHTML = '';
    }
  }

  function renderDeepResults() {
    var box = $('#deep-results');
    if (!box) return;
    var d = state.deep;
    if (!d.hasRun) { box.innerHTML = ''; return; }
    var hits = d.hits;
    if (!hits.length) {
      box.innerHTML = '<div class="empty"><b>No full-text matches' + (d.running ? ' yet' : '') + '</b>' + (d.running ? 'Results will appear here as the scan continues.' : 'No page contains “' + esc(d.query) + '”. Check the spelling or try a shorter word.') + '</div>';
      return;
    }
    if (!d.shown) d.shown = 20;
    var shown = Math.min(d.shown, hits.length);
    box.innerHTML = '<div class="section-head"><h2>Page text results</h2><span class="result-count">' + hits.length + ' match' + (hits.length === 1 ? '' : 'es') + ' in ' + d.booksHit.size + ' book' + (d.booksHit.size === 1 ? '' : 's') + (d.limitHit ? ' (capped at 300)' : '') + '</span></div>' +
      '<div class="result-list">' + hits.slice(0, shown).map(function (h) {
        return '<a class="result-item" href="#/book/' + encodeURIComponent(h.id) + '?page=' + encodeURIComponent(h.page) + '">' +
          '<h3>' + esc(h.title) + '</h3>' +
          '<div class="res-meta"><span class="badge green">Page ' + esc(h.page) + '</span><span class="muted">' + esc(h.author || '') + '</span></div>' +
          '<div class="snippet">' + h.snippetHtml + '</div>' +
          '</a>';
      }).join('') + (hits.length > shown ? '<div class="load-more-row" style="margin:10px 0 0"><button class="btn btn-sm" type="button" data-act="deep-more">Load more (' + (hits.length - shown) + ' remaining)</button></div>' : '') + '</div>';
  }

  async function startDeepSearch() {
    var q = (state.searchQuery || '').trim();
    if (!q) { toast('Type a search word first.', 'error'); return; }
    var tokens = queryTokens(q);
    var nq = norm(q);
    if (nq.length < 2 || !tokens.length) { toast('Type at least 2 characters for full text search.', 'error'); return; }
    if (state.deep.running) return;
    var d = state.deep = {
      running: true, cancel: false, query: q, nq: nq, done: 0, total: BOOKS.length,
      hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: true,
      shown: 20, startedAt: Date.now()
    };
    renderDeepArea();
    renderDeepResults();
    var BATCH = 4;
    for (var batchStart = 0; batchStart < BOOKS.length; batchStart += BATCH) {
      if (d.cancel) break;
      if (d.hits.length >= 300) { d.limitHit = true; break; }
      var batch = BOOKS.slice(batchStart, Math.min(batchStart + BATCH, BOOKS.length));
      var loaded = await Promise.all(batch.map(function (meta) {
        return loadBook(meta.id, { cache: false }).then(function (book) { return { meta: meta, book: book }; }).catch(function () { return null; });
      }));
      for (var j = 0; j < loaded.length; j++) {
        if (d.cancel) break;
        if (d.hits.length >= 300) { d.limitHit = true; break; }
        var item = loaded[j];
        if (!item || !item.book) { d.done++; continue; }
        var meta = item.meta;
        var book = item.book;
        var pages = book.pages || [];
        for (var p = 0; p < pages.length; p++) {
          if (d.hits.length >= 300) { d.limitHit = true; break; }
          var text = cleanText(pages[p].text);
          if (!text) continue;
          var nt = norm(text);
          if (!hasAllTokens(nt, tokens)) continue;
          var score = 0;
          if (tokens.length > 1 && nt.indexOf(nq) !== -1) score += 10;
          tokens.forEach(function (t) { score += Math.min(8, countToken(nt, t, 8)); });
          d.booksHit.add(meta.id);
          d.hits.push({
            id: meta.id, title: book.title || meta.title, author: book.author || meta.author,
            page: pages[p].page, snippetHtml: makeSnippet(text, q, 95), score: score
          });
          if (d.hits.length >= 300) { d.limitHit = true; break; }
        }
        d.done++;
      }
      if (batchStart % 8 === 0 || batchStart + BATCH >= BOOKS.length) {
        updateDeepProgress();
        if (d.hits.length && batchStart % 24 === 0) renderDeepResults();
        await new Promise(function (r) { setTimeout(r, 0); });
      }
    }
    d.done = Math.min(d.done || 0, d.total);
    d.hits.sort(function (a, b) { return (b.score || 0) - (a.score || 0) || String(a.id).localeCompare(String(b.id)) || a.page - b.page; });
    if (d.cancel) d.cancelled = true;
    d.running = false;
    d.elapsed = Date.now() - d.startedAt;
    renderDeepArea();
    renderDeepResults();
    if (!d.cancelled) toast('Full text scan complete: ' + d.hits.length + ' matches found.', 'ok');
  }

  function updateDeepProgress() {
    var d = state.deep;
    var fill = $('#deep-progress-fill');
    var txt = $('#deep-progress-text');
    var pct = d.total ? Math.round((d.done / d.total) * 100) : 0;
    if (fill) fill.style.width = pct + '%';
    if (txt) txt.textContent = d.done + ' / ' + d.total + ' books · ' + pct + '% · ' + d.hits.length + ' matches';
  }

  // ---------- BOOK READER ----------
  async function renderBook(route, seq) {
    var id = String(route.id || '');
    var meta = BOOK_BY_ID.get(id);
    if (!meta) {
      $('#view').innerHTML = '<div class="wrap"><div class="empty"><b>Book not found</b>This book ID is not in the dataset. <a class="btn btn-sm" href="#/library">Back to library</a></div></div>';
      return;
    }
    $('#view').innerHTML = loadingHtml('Loading book…', meta.title ? meta.title + ' · preparing table of contents and pages' : 'Book ' + id + ' · preparing table of contents and pages');
    var book;
    try {
      book = await loadBook(id);
    } catch (err) {
      if (seq !== routeSeq) return;
      $('#view').innerHTML = '<div class="wrap"><div class="empty"><b>Could not load this book</b>' + esc(err.message || '') + '<div style="margin-top:12px"><a class="btn btn-sm" href="#/library">Back to library</a></div></div></div>';
      return;
    }
    if (seq !== routeSeq) return;
    var r = state.reader;
    r.bookId = id;
    r.data = book;
    r.query = '';
    r.matches = null;
    r.qa = null;
    r.qaBookId = null;
    r.qaLimit = 60;
    r.qaExpanded = false;
    r.tocFilter = '';
    r.pageFilter = '';
    r.sideTab = r.sideTab || 'toc';

    var pages = book.pages || [];
    var startPage = parseInt(route.params.get('page') || '0', 10);
    if (startPage > 0) {
      r.index = findPageIndex(book, startPage);
    } else if (progress[id]) {
      r.index = findPageIndex(book, Number(progress[id]));
      if (r.index > 0) setTimeout(function () { toast('Resumed at page ' + progress[id] + '.', 'ok'); }, 350);
    } else {
      r.index = 0;
    }
    if (r.index < 0) r.index = 0;
    if (pages.length && r.index >= pages.length) r.index = pages.length - 1;
    addRecent(id);
    renderReaderShell();
    renderReaderContent();
    renderSidePanel();
    saveProgressForCurrent();
  }

  function findPageIndex(book, bookPage) {
    var pages = book.pages || [];
    if (!pages.length) return 0;
    bookPage = Number(bookPage) || 0;
    var target = Math.max(1, bookPage);
    var best = 0;
    for (var i = 0; i < pages.length; i++) {
      if (Number(pages[i].page) >= target) return i;
      best = i;
    }
    return best;
  }

  function saveProgressForCurrent() {
    var r = state.reader;
    if (!r.data) return;
    var pages = r.data.pages || [];
    if (!pages.length) return;
    var page = pages[Math.min(Math.max(r.index, 0), pages.length - 1)];
    if (page) {
      progress[String(r.bookId)] = page.page;
      saveProgress();
    }
  }

  function renderReaderShell() {
    var book = state.reader.data;
    var meta = BOOK_BY_ID.get(String(state.reader.bookId)) || {};
    var fav = favorites.has(String(book.book_id || state.reader.bookId));
    var low = Number(book.text_length || 0) < 1000;
    var chips = '<span class="badge ' + (low ? 'amber' : 'green') + '">' + (low ? 'Low text scan' : 'Full text') + '</span>' +
      '<span class="chip">' + nf(book.page_count) + ' book pages</span>' +
      '<span class="chip">' + nf(book.total_pages_with_text) + ' text pages</span>' +
      '<span class="chip">' + nf(book.total_headings) + ' headings</span>' +
      '<span class="chip">' + formatChars(book.text_length) + '</span>' +
      '<span class="chip" style="direction:rtl">' + esc(book.category || '') + '</span>' +
      (book.pdf_filename ? '<span class="chip">PDF: ' + esc(book.pdf_filename) + '</span>' : '');

    var metaBoxes =
      metaBox('Book ID', book.book_id) +
      metaBox('Author', book.author, true) +
      metaBox('Publisher', book.publisher, true) +
      metaBox('Language', book.language) +
      metaBox('Category', book.category, true) +
      metaBox('PDF file', book.pdf_filename) +
      metaBox('Book pages', nf(book.page_count)) +
      metaBox('Text pages', nf(book.total_pages_with_text)) +
      metaBox('Characters', nf(book.text_length)) +
      metaBox('Extracted', formatDate(book.extracted_at));

    $('#view').innerHTML =
      '<div class="wrap">' +
        '<div class="reader-top">' +
          '<a class="btn btn-sm back" href="#/library">' + icon('right') + ' Library</a>' +
          '<div class="reader-title">' +
            '<h1>' + esc(book.title || meta.title || '') + '</h1>' +
            '<div class="byline">' + esc(book.author || '') + (book.publisher ? ' · ' + esc(book.publisher) : '') + '</div>' +
            '<div class="meta-chips">' + chips + '</div>' +
          '</div>' +
          '<div class="reader-actions">' +
            '<button class="btn btn-icon ' + (fav ? 'on' : '') + '" id="reader-fav-btn" type="button" data-act="toggle-fav" data-id="' + esc(state.reader.bookId) + '" title="' + (fav ? 'Remove from favorites' : 'Add to favorites') + '" aria-label="Toggle favorite">' + icon('star') + '</button>' +
            '<button class="btn btn-icon" id="reader-bm-btn" type="button" data-act="toggle-bookmark" title="Bookmark this page" aria-label="Bookmark current page">' + icon('bookmark') + '</button>' +
            '<button class="btn btn-sm" type="button" data-act="copy-page" title="Copy current page text">' + icon('copy') + ' Copy page</button>' +
            '<button class="btn btn-sm" type="button" data-act="export-book" data-format="txt" title="Export book as TXT">' + icon('download') + ' TXT</button>' +
            '<button class="btn btn-sm" type="button" data-act="export-book" data-format="md" title="Export book as Markdown">' + icon('file') + ' MD</button>' +
            '<button class="btn btn-sm" type="button" data-act="export-book" data-format="json" title="Export book as JSON">' + icon('file') + ' JSON</button>' +
            '<button class="btn btn-sm" type="button" data-act="print-book" title="Print all pages">' + icon('print') + ' Print</button>' +
          '</div>' +
        '</div>' +
        '<div class="reader-layout">' +
          '<aside class="reader-side" aria-label="Book navigation">' +
            '<div class="side-tabs" role="tablist">' +
              '<button type="button" data-act="side-tab" data-tab="toc">TOC</button>' +
              '<button type="button" data-act="side-tab" data-tab="pages">Pages</button>' +
              '<button type="button" data-act="side-tab" data-tab="qa">Q&amp;A</button>' +
            '</div>' +
            '<div id="side-panel" class="side-scroll"></div>' +
          '</aside>' +
          '<div class="reader-main">' +
            '<div class="page-toolbar">' +
              '<div class="nav-group">' +
                '<button class="btn btn-icon" id="btn-prev" type="button" data-act="page-prev" title="Previous page (Right arrow)" aria-label="Previous page">' + icon('right') + '</button>' +
                '<span class="page-ind" id="page-indicator">—</span>' +
                '<button class="btn btn-icon" id="btn-next" type="button" data-act="page-next" title="Next page (Left arrow)" aria-label="Next page">' + icon('left') + '</button>' +
              '</div>' +
              '<div class="sep"></div>' +
              '<button class="btn btn-icon" type="button" data-act="font-dec" title="Smaller text" aria-label="Decrease font size">A−</button>' +
              '<span class="font-size-val" id="font-val">' + esc(settings.fontSize) + 'px</span>' +
              '<button class="btn btn-icon" type="button" data-act="font-inc" title="Larger text" aria-label="Increase font size">A+</button>' +
              '<div class="sep"></div>' +
              '<div class="search-wrap">' + icon('search') + '<input id="book-search" class="input" type="search" placeholder="Search in this book…" value="" autocomplete="off" aria-label="Search in this book"></div>' +
              '<button class="btn btn-sm ' + (settings.readerMode === 'scroll' ? 'on' : '') + '" id="mode-btn" type="button" data-act="toggle-mode" title="Switch between single page and continuous scroll">' + (settings.readerMode === 'scroll' ? 'Scroll' : 'Single') + '</button>' +
            '</div>' +
            '<div id="book-search-summary"></div>' +
            '<div id="reader-content"></div>' +
            '<div id="reader-bottom-nav" class="page-nav-bottom"></div>' +
            '<details class="card" style="margin-top:14px;padding:14px 16px">' +
              '<summary style="cursor:pointer;font-weight:700;font-size:13.5px">' + icon('info') + ' Book details</summary>' +
              '<div class="reader-meta-table">' + metaBoxes + '</div>' +
            '</details>' +
          '</div>' +
        '</div>' +
      '</div>';

    $$('.side-tabs button').forEach(function (b) {
      b.classList.toggle('on', b.dataset.tab === state.reader.sideTab);
    });
    var searchInput = $('#book-search');
    if (searchInput) {
      searchInput.addEventListener('input', debounce(function () {
        state.reader.query = searchInput.value.trim();
        runBookSearch();
      }, 320));
    }
    updateReaderButtons();
  }

  function metaBox(label, value, urdu) {
    return '<div class="meta-box"><small>' + esc(label) + '</small><b class="' + (urdu ? 'urdu' : '') + '">' + esc(value || '—') + '</b></div>';
  }

  function updateReaderButtons() {
    var r = state.reader;
    var book = r.data;
    if (!book) return;
    var pages = book.pages || [];
    var ind = $('#page-indicator');
    if (ind) {
      if (!pages.length) ind.textContent = 'No text pages';
      else ind.textContent = 'Page ' + pages[r.index].page + ' · ' + (r.index + 1) + ' / ' + pages.length;
    }
    var prev = $('#btn-prev'), next = $('#btn-next');
    if (prev) prev.disabled = !pages.length || r.index <= 0;
    if (next) next.disabled = !pages.length || r.index >= pages.length - 1;
    var bmBtn = $('#reader-bm-btn');
    if (bmBtn) {
      var currentPage = pages.length ? pages[r.index].page : null;
      var isBm = currentPage != null && bookmarks.some(function (b) { return String(b.bookId) === String(r.bookId) && String(b.page) === String(currentPage); });
      bmBtn.classList.toggle('on', isBm);
      bmBtn.title = isBm ? 'Remove bookmark from this page' : 'Bookmark this page';
    }
    var favBtn = $('#reader-fav-btn');
    if (favBtn) {
      var isFav = favorites.has(String(r.bookId));
      favBtn.classList.toggle('on', isFav);
      favBtn.title = isFav ? 'Remove from favorites' : 'Add to favorites';
    }
    var fv = $('#font-val');
    if (fv) fv.textContent = settings.fontSize + 'px';
  }

  function renderReaderContent() {
    var r = state.reader;
    var book = r.data;
    if (!book) return;
    var pages = book.pages || [];
    var content = $('#reader-content');
    if (!content) return;
    var scrollMode = settings.readerMode === 'scroll';

    if (!pages.length) {
      content.innerHTML = '<div class="empty"><b>No extracted page text</b>This book is image-only (عکسی) or its text is not present in the source database. Use the TOC tab, if available, and the book details below.</div>';
      var bottom = $('#reader-bottom-nav');
      if (bottom) bottom.innerHTML = '';
      updateReaderButtons();
      return;
    }
    if (r.index < 0) r.index = 0;
    if (r.index >= pages.length) r.index = pages.length - 1;

    if (scrollMode) {
      content.innerHTML = pages.map(function (p, i) {
        var txt = cleanText(p.text);
        return '<article class="page-card" id="pg-' + i + '" data-page-index="' + i + '">' +
          '<div class="page-head-row"><span class="page-no">Page ' + esc(p.page) + '</span><span class="muted">' + (i + 1) + ' of ' + pages.length + ' text pages</span></div>' +
          '<div class="page-text">' + (r.query ? markAll(txt, r.query) : esc(txt)) + '</div>' +
          '</article>';
      }).join('');
    } else {
      var p = pages[r.index];
      var txt = cleanText(p.text);
      content.innerHTML = '<article class="page-card" id="pg-' + r.index + '" data-page-index="' + r.index + '">' +
        '<div class="page-head-row"><span class="page-no">Page ' + esc(p.page) + '</span><span class="muted">' + (r.index + 1) + ' of ' + pages.length + ' text pages</span></div>' +
        '<div class="page-text">' + (r.query ? markAll(txt, r.query) : esc(txt)) + '</div>' +
        '</article>';
    }

    var bottom = $('#reader-bottom-nav');
    if (bottom) {
      if (scrollMode) {
        bottom.innerHTML = '';
      } else {
        bottom.innerHTML =
          '<button class="btn" type="button" data-act="page-prev"' + (r.index <= 0 ? ' disabled' : '') + '>' + icon('right') + ' Previous page</button>' +
          '<span class="muted">Use ← / → arrow keys to turn pages</span>' +
          '<button class="btn" type="button" data-act="page-next"' + (r.index >= pages.length - 1 ? ' disabled' : '') + '>Next page ' + icon('left') + '</button>';
      }
    }
    updateReaderButtons();
    markActiveToc();
  }

  function markActiveToc() {
    var r = state.reader;
    if (!r.data || r.sideTab !== 'toc') return;
    var pages = r.data.pages || [];
    if (!pages.length) return;
    var currentPage = Number(pages[r.index].page) || 0;
    var items = $$('#side-panel .toc-item');
    var activeItem = null;
    items.forEach(function (it) {
      var p = Number(it.dataset.page) || 0;
      it.classList.remove('active');
      if (p <= currentPage) activeItem = it;
    });
    if (activeItem) {
      activeItem.classList.add('active');
      // Keep the active item visible without jumping the page.
      var scroller = $('#side-panel');
      if (scroller) {
        var top = activeItem.offsetTop - scroller.offsetTop;
        if (top < scroller.scrollTop || top > scroller.scrollTop + scroller.clientHeight - 40) {
          scroller.scrollTop = Math.max(0, top - 80);
        }
      }
    }
  }

  function renderSidePanel() {
    var r = state.reader;
    var book = r.data;
    var panel = $('#side-panel');
    if (!book || !panel) return;
    $$('.side-tabs button').forEach(function (b) { b.classList.toggle('on', b.dataset.tab === r.sideTab); });

    if (r.sideTab === 'toc') {
      var toc = book.toc || [];
      panel.innerHTML =
        '<div class="search-wrap" style="margin-bottom:8px">' + icon('search') + '<input id="side-filter" class="input" style="min-height:34px;padding-top:5px;padding-bottom:5px;font-size:12.5px" type="search" placeholder="Filter headings…" value="' + esc(r.tocFilter) + '" autocomplete="off"></div>' +
        '<div id="toc-list"></div>';
      renderTocList(r.tocFilter);
      bindSideFilter('toc');
    } else if (r.sideTab === 'pages') {
      panel.innerHTML =
        '<div class="search-wrap" style="margin-bottom:8px">' + icon('search') + '<input id="side-filter" class="input" style="min-height:34px;padding-top:5px;padding-bottom:5px;font-size:12.5px" type="search" placeholder="Filter page numbers…" value="' + esc(r.pageFilter) + '" autocomplete="off"></div>' +
        '<div id="pages-list"></div>';
      renderPagesList(r.pageFilter);
      bindSideFilter('pages');
    } else {
      var qa = getQA(book);
      r.qa = qa;
      if (!r.qaLimit) r.qaLimit = 60;
      panel.innerHTML =
        '<div class="side-note">Detected from <b>سوال</b> / <b>جواب</b> markers inside the page text. These are a preview, not separate fields in the dataset.</div>' +
        (qa.length
          ? '<div class="muted" style="margin-top:8px">' + nf(qa.length) + ' Q&amp;A pair' + (qa.length === 1 ? '' : 's') + ' detected</div>' +
            '<div id="qa-list">' + renderQAList(qa.slice(0, r.qaLimit)) + '</div>' +
            (qa.length > r.qaLimit ? '<button class="btn btn-sm btn-soft" style="width:100%;margin-top:8px" type="button" data-act="qa-show-more">Show more (' + nf(Math.min(r.qaLimit + 60, qa.length)) + ' of ' + nf(qa.length) + ')</button>' : '')
          : '<div class="muted" style="margin-top:10px">No clear سوال / جواب pairs detected in this book.</div>');
    }
  }

  function bindSideFilter(kind) {
    var input = $('#side-filter');
    if (!input) return;
    input.addEventListener('input', debounce(function () {
      if (kind === 'toc') { state.reader.tocFilter = input.value; renderTocList(input.value); }
      else { state.reader.pageFilter = input.value; renderPagesList(input.value); }
    }, 140));
  }

  function renderTocList(filter) {
    var box = $('#toc-list');
    if (!box) return;
    var toc = (state.reader.data.toc) || [];
    var f = norm(filter || '');
    var items = toc.filter(function (t) { return !f || norm(t.heading + ' ' + t.page).indexOf(f) !== -1; });
    if (!toc.length) { box.innerHTML = '<div class="muted">No table of contents in this book.</div>'; return; }
    if (!items.length) { box.innerHTML = '<div class="muted">No headings match “' + esc(filter) + '”.</div>'; return; }
    box.innerHTML = items.map(function (t) {
      return '<button type="button" class="toc-item" data-act="toc-jump" data-page="' + esc(t.page) + '"><span>' + esc(t.heading) + '</span><span class="pg">' + esc(t.page) + '</span></button>';
    }).join('');
    markActiveToc();
  }

  function renderPagesList(filter) {
    var box = $('#pages-list');
    if (!box) return;
    var pages = (state.reader.data.pages) || [];
    var f = norm(filter || '');
    if (!pages.length) { box.innerHTML = '<div class="muted">No text pages in this book.</div>'; return; }
    var html = '';
    pages.forEach(function (p, i) {
      if (i > 1500) return;
      if (f && norm(String(p.page) + ' ' + String(p.page).padStart(4, '0')).indexOf(f) === -1) return;
      html += '<button type="button" class="page-item' + (i === state.reader.index ? ' active' : '') + '" data-act="goto-index" data-index="' + i + '"><span>Page ' + esc(p.page) + '</span><span>' + (i + 1) + '</span></button>';
    });
    box.innerHTML = html || '<div class="muted">No page matches that filter.</div>';
  }

  function renderQAList(list) {
    var pages = (state.reader.data.pages) || [];
    return list.map(function (item, i) {
      var qText = item.q.length > 900 ? item.q.slice(0, 900) + ' …' : item.q;
      var aText = item.a.length > 1200 ? item.a.slice(0, 1200) + ' …' : item.a;
      return '<div class="qa-card">' +
        '<div class="qa-meta"><span class="qa-label q">سوال</span><button class="btn btn-sm" type="button" data-act="toc-jump" data-page="' + esc(item.page) + '">Page ' + esc(item.page) + '</button></div>' +
        '<div class="qa-text' + (item.q.length > 900 ? ' clamp' : '') + '">' + esc(qText) + '</div>' +
        '<div class="qa-meta" style="margin-top:7px"><span class="qa-label a">جواب</span>' + (item.answerPage && String(item.answerPage) !== String(item.page) ? '<button class="btn btn-sm" type="button" data-act="toc-jump" data-page="' + esc(item.answerPage) + '">Page ' + esc(item.answerPage) + '</button>' : '') + '</div>' +
        '<div class="qa-text' + (item.a.length > 1200 ? ' clamp' : '') + '">' + esc(aText) + '</div>' +
        '</div>';
    }).join('');
  }

  function getQA(book) {
    if (state.reader.qa && state.reader.qaBookId === String(book.book_id)) return state.reader.qa;
    var results = [];
    var current = null;
    var mode = '';
    function flush() {
      if (current) {
        current.q = current.q.trim();
        current.a = current.a.trim();
        if (current.q.length >= 12 && current.a.length >= 12) results.push(current);
        current = null;
      }
    }
    var markerRe = /(سوال|سؤال|جواب|الجواب)\s*[:：؛]?/g;
    (book.pages || []).forEach(function (p) {
      var text = cleanText(p.text);
      var markers = [];
      var m;
      markerRe.lastIndex = 0;
      while ((m = markerRe.exec(text)) !== null) {
        var type = /^س/.test(m[1]) ? 'q' : 'a';
        markers.push({ type: type, start: m.index, end: markerRe.lastIndex });
      }
      if (!markers.length) {
        if (current) {
          if (mode === 'q') current.q += '\n' + text;
          else if (mode === 'a') current.a += '\n' + text;
        }
        return;
      }
      var before = text.slice(0, markers[0].start).trim();
      if (before && current) {
        if (mode === 'q') current.q += '\n' + before;
        else if (mode === 'a') current.a += '\n' + before;
      }
      for (var i = 0; i < markers.length; i++) {
        var mk = markers[i];
        var seg = text.slice(mk.end, markers[i + 1] ? markers[i + 1].start : text.length).trim();
        if (mk.type === 'q') {
          flush();
          current = { q: seg, a: '', page: p.page, answerPage: p.page };
          mode = 'q';
        } else {
          if (!current || !current.q) { mode = 'a'; continue; }
          if (!current.a) current.answerPage = p.page;
          current.a += (current.a ? '\n' : '') + seg;
          mode = 'a';
        }
      }
    });
    flush();
    state.reader.qa = results;
    state.reader.qaBookId = String(book.book_id);
    return results;
  }

  function runBookSearch() {
    var r = state.reader;
    var book = r.data;
    if (!book) return;
    var q = r.query;
    var summary = $('#book-search-summary');
    if (!q || norm(q).length < 2) {
      r.matches = null;
      if (summary) summary.innerHTML = '';
      renderReaderContent();
      return;
    }
    var tokens = queryTokens(q);
    var nq = norm(q);
    if (!tokens.length) {
      r.matches = null;
      if (summary) summary.innerHTML = '';
      renderReaderContent();
      return;
    }
    var matches = [];
    var total = 0;
    (book.pages || []).forEach(function (p, i) {
      var text = cleanText(p.text);
      var nt = norm(text);
      if (!hasAllTokens(nt, tokens)) return;
      var count = 0;
      tokens.forEach(function (t) { count += countToken(nt, t, 500); });
      if (count) {
        total += count;
        matches.push({ index: i, page: p.page, count: count, snippet: makeSnippet(text, q, 80) });
      }
    });
    matches.sort(function (a, b) { return b.count - a.count || a.index - b.index; });
    r.matches = matches;
    r.searchShown = 40;
    r.searchTotal = total;
    if (summary) {
      renderBookSearchSummary(q, total, matches, r);
    }
    renderReaderContent();
    return;
  }

  function renderBookSearchSummary(q, total, matches, r) {
    var summary = $('#book-search-summary');
    if (!summary) return;
    var shown = r.searchShown || 40;
    summary.innerHTML = '<div class="search-summary"><div><b>' + nf(total) + '</b> match' + (total === 1 ? '' : 'es') + ' in ' + nf(matches.length) + ' page' + (matches.length === 1 ? '' : 's') + ' for “' + esc(q) + '”' +
      '<div class="search-hits">' + matches.slice(0, shown).map(function (h) {
        return '<button type="button" class="search-hit" data-act="goto-hit" data-index="' + h.index + '"><span class="hit-pg">Page ' + esc(h.page) + ' · ' + h.count + ' match' + (h.count === 1 ? '' : 'es') + '</span>' + h.snippet + '</button>';
      }).join('') + (matches.length > shown ? '<div class="load-more-row" style="margin-top:8px"><button class="btn btn-sm" type="button" data-act="book-search-more">Load more (' + (matches.length - shown) + ' remaining)</button></div>' : '') + '</div></div>' +
      '<button class="btn btn-sm" type="button" data-act="clear-book-search">' + icon('close') + ' Clear</button></div>';
  }

  function extractQA(book) {
    return getQA(book);
  }

  // ---------- Q&A DATASET VIEW ----------
  function qaBookMeta(bookId) { return BOOK_BY_ID.get(String(bookId)) || null; }

  function qaPagerHtml(cur, pages) {
    if (pages <= 1) return '';
    var start = Math.max(1, cur - 2);
    var end = Math.min(pages, start + 4);
    start = Math.max(1, end - 4);
    var html = '<button type="button" class="btn btn-sm" data-act="qa-page" data-page="' + (cur - 1) + '"' + (cur <= 1 ? ' disabled' : '') + '>‹ Prev</button>';
    for (var p = start; p <= end; p++) {
      html += '<button type="button" class="btn btn-sm' + (p === cur ? ' btn-primary' : '') + '" data-act="qa-page" data-page="' + p + '">' + p + '</button>';
    }
    html += '<button type="button" class="btn btn-sm" data-act="qa-page" data-page="' + (cur + 1) + '"' + (cur >= pages ? ' disabled' : '') + '>Next ›</button>';
    return html;
  }

  function qaEntryScore(e, tokens) {
    var b = qaBookMeta(e.bookId);
    var preview = norm(e.preview || '');
    var title = norm(b ? (b.title || '') : '');
    var author = norm(b ? (b.author || '') : '');
    var category = norm(b ? (b.category || '') : '');
    var id = norm(e.id || '');
    var score = 0;
    if (preview.indexOf(norm(tokens.join(' '))) !== -1) score += 12;
    tokens.forEach(function (t) {
      score += countToken(preview, t, 8) * 5;
      score += countToken(title, t, 4) * 3;
      score += countToken(author, t, 3) * 2;
      score += countToken(category, t, 3) * 2;
      if (id.indexOf(t) !== -1) score += 4;
    });
    if (tokens.every(function (t) { return preview.indexOf(t) !== -1; })) score += 18;
    return score;
  }

  function filterQAEntries(f) {
    var tokens = queryTokens(f.q || '');
    var nq = norm(f.q || '');
    var out = [];
    for (var i = 0; i < QA_LIST.length; i++) {
      var e = QA_LIST[i];
      var b = qaBookMeta(e.bookId);
      if (f.cat && (!b || b.top_category !== f.cat)) continue;
      if (f.book && e.bookId !== String(f.book)) continue;
      if (tokens.length) {
        var hay = norm([e.id, e.preview, b ? b.title : '', b ? b.author : '', b ? b.category : ''].join(' '));
        if (!hasAllTokens(hay, tokens)) continue;
      }
      out.push({ e: e, score: tokens.length ? qaEntryScore(e, tokens) : 0 });
    }
    if (f.sort === 'book') {
      out.sort(function (a, b) {
        var ba = qaBookMeta(a.e.bookId), bb = qaBookMeta(b.e.bookId);
        var ta = ba ? String(ba.title) : '';
        var tb = bb ? String(bb.title) : '';
        return ta.localeCompare(tb, 'ur') || (Number(a.e.bookId) - Number(b.e.bookId)) || String(a.e.id).localeCompare(String(b.e.id));
      });
    } else if (tokens.length) {
      out.sort(function (a, b) { return b.score - a.score || String(a.e.id).localeCompare(String(b.e.id)); });
    }
    return out.map(function (x) { return x.e; });
  }

  function qaResultItem(e, query) {
    var b = qaBookMeta(e.bookId);
    var qHtml = query ? markAll(e.preview, query) : esc(e.preview);
    return '<a class="result-item" href="#/qa/' + encodeURIComponent(e.id) + '">' +
      '<h3 class="qa-result-q">' + qHtml + '</h3>' +
      '<div class="res-meta"><span class="badge green">Q&amp;A</span>' +
        '<span class="chip">Page ' + esc(e.qPage == null ? '?' : e.qPage) + '</span>' +
        '<span class="muted">' + esc(b ? b.title : ('Book ' + e.bookId)) + '</span>' +
        (b && b.author ? '<span class="muted">' + esc(b.author) + '</span>' : '') +
      '</div></a>';
  }

  function updateQAListResults() {
    if (!QA_LIST) return;
    var f = state.qa;
    var all = filterQAEntries(f);
    var per = Math.max(6, Number(settings.perPage) || 24);
    var pages = Math.max(1, Math.ceil(all.length / per));
    if (f.page > pages) f.page = pages;
    if (f.page < 1) f.page = 1;
    var start = (f.page - 1) * per;
    var slice = all.slice(start, start + per);
    var count = $('#qa-count');
    if (count) {
      count.innerHTML = all.length
        ? 'Showing <b>' + nf(start + 1) + '–' + nf(Math.min(start + per, all.length)) + '</b> of <b>' + nf(all.length) + '</b> Q&amp;A pairs' + (all.length !== QA_LIST.length ? ' (filtered from ' + nf(QA_LIST.length) + ')' : '')
        : 'No Q&amp;A pairs match these filters.';
    }
    var list = $('#qa-list');
    if (list) {
      list.innerHTML = slice.length
        ? slice.map(function (e) { return qaResultItem(e, f.q); }).join('')
        : '<div class="empty"><b>No Q&amp;A pairs found</b>Try a different word, category or book.</div>';
    }
    var pager = $('#qa-pager');
    if (pager) pager.innerHTML = qaPagerHtml(f.page, pages);
  }

  async function renderQAList(route, seq) {
    if (!QA_INDEX) {
      $('#view').innerHTML = loadingHtml('Loading Q&A dataset…', 'Loading the index of 81,181 question and answer pairs from 307 books. This can take a moment on first open.');
    }
    try { await loadQaIndex(); } catch (err) {
      if (seq !== routeSeq) return;
      $('#view').innerHTML = '<div class="wrap"><div class="empty"><b>Q&amp;A data is missing</b>' + esc(err.message) + '. Run <code>python build_qa_viewer_data.py</code> inside <code>fatawa_fiqh_viewer</code>, then reload.</div></div>';
      return;
    }
    if (seq !== routeSeq) return;
    var p = route.params;
    var hasParams = ['q', 'cat', 'book', 'sort', 'page'].some(function (k) { return p.has(k); });
    if (hasParams) {
      state.qa.q = p.get('q') || '';
      state.qa.cat = p.get('cat') || '';
      state.qa.book = p.get('book') || '';
      state.qa.sort = p.get('sort') || 'order';
      state.qa.page = Math.max(1, parseInt(p.get('page') || '1', 10) || 1);
    }
    var idx = QA_INDEX;
    var stats = idx.stats || {};
    var cats = stats.top_categories || [];
    var books = (idx.books || []).slice().sort(function (a, b) { return String(a.title).localeCompare(String(b.title), 'ur'); });
    if (state.qa.cat && cats.indexOf(state.qa.cat) === -1) state.qa.cat = '';
    if (state.qa.book && !books.some(function (b) { return String(b.id) === String(state.qa.book); })) state.qa.book = '';
    if (['order', 'book'].indexOf(state.qa.sort) === -1) state.qa.sort = 'order';

    $('#view').innerHTML =
      '<div class="wrap">' +
        '<div class="page-head"><div><h1>Fatawa Q&amp;A</h1><p>' + nf(stats.records) + ' extracted question and answer pairs from ' + nf(stats.books_with_qa) + ' books. Click a pair to read the full answer and open its source page.</p></div>' +
        '<div class="row"><a class="btn btn-sm" href="#/library">' + icon('book') + ' Books library</a></div></div>' +
        '<div class="panel" style="margin-bottom:14px"><div class="filters">' +
          '<div class="field"><label for="qa-q">Search questions, book title, author or Q&amp;A ID</label><div class="search-wrap">' + icon('search') + '<input id="qa-q" class="input" type="search" value="' + esc(state.qa.q) + '" placeholder="e.g. نماز، زکوٰۃ، وراثت" autocomplete="off"></div></div>' +
          '<div class="field"><label for="qa-cat">Category</label><select id="qa-cat" class="select"><option value="">All categories</option>' + cats.map(function (c) { return '<option value="' + esc(c) + '"' + (state.qa.cat === c ? ' selected' : '') + '>' + esc(c) + '</option>'; }).join('') + '</select></div>' +
          '<div class="field"><label for="qa-book">Book</label><select id="qa-book" class="select"><option value="">All books (' + nf(books.length) + ')</option>' + books.map(function (b) { return '<option value="' + esc(b.id) + '"' + (String(state.qa.book) === String(b.id) ? ' selected' : '') + '>' + esc(b.title) + ' (' + nf(b.count) + ')</option>'; }).join('') + '</select></div>' +
          '<div class="field"><label for="qa-sort">Sort by</label><select id="qa-sort" class="select">' +
            '<option value="order"' + (state.qa.sort === 'order' ? ' selected' : '') + '>Dataset order</option>' +
            '<option value="book"' + (state.qa.sort === 'book' ? ' selected' : '') + '>Book title</option>' +
          '</select></div>' +
        '</div></div>' +
        '<div class="row" style="justify-content:space-between;margin-bottom:10px"><span id="qa-count" class="result-count"></span>' +
          '<button class="btn btn-sm btn-soft" type="button" data-act="qa-deep-search">' + icon('search') + ' Search inside all Q&amp;A answers</button></div>' +
        '<div id="qa-deep-area"></div>' +
        '<div id="qa-deep-results"></div>' +
        '<div id="qa-list" class="result-list"></div>' +
        '<div id="qa-pager" class="pager"></div>' +
      '</div>';

    var qEl = $('#qa-q');
    var catEl = $('#qa-cat');
    var bookEl = $('#qa-book');
    var sortEl = $('#qa-sort');
    if (qEl) qEl.addEventListener('input', debounce(function () { state.qa.q = qEl.value; state.qa.page = 1; updateQAListResults(); }, 180));
    if (catEl) catEl.addEventListener('change', function () { state.qa.cat = catEl.value; state.qa.page = 1; updateQAListResults(); });
    if (bookEl) bookEl.addEventListener('change', function () { state.qa.book = bookEl.value; state.qa.page = 1; updateQAListResults(); });
    if (sortEl) sortEl.addEventListener('change', function () { state.qa.sort = sortEl.value; state.qa.page = 1; updateQAListResults(); });

    updateQAListResults();
    renderQADeepArea();
    renderQADeepResults();
  }

  function renderQADeepArea() {
    var area = $('#qa-deep-area');
    if (!area) return;
    var d = state.qaDeep;
    if (!d.hasRun && !d.running) { area.innerHTML = ''; return; }
    var pct = d.total ? Math.round((d.done / d.total) * 100) : 0;
    var status = d.running
      ? 'Scanning full Q&amp;A text: ' + nf(d.done) + ' / ' + nf(d.total) + ' books (' + pct + '%)'
      : (d.cancelled ? 'Search cancelled' : 'Search finished') + ' · ' + nf(d.hits.length) + ' matches' + (d.limitHit ? ' (limit 300 reached)' : '') + ' · ' + d.elapsed.toFixed(1) + 's';
    area.innerHTML = '<div class="panel" style="margin-bottom:12px" role="status" aria-live="polite">' +
      '<div class="row" style="justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">' +
        '<div><b class="row" style="gap:8px">' + (d.running ? '<span class="spinner spinner-sm"></span>' : '') + 'Deep Q&amp;A search:</b> "' + esc(d.query) + '"<div class="muted" style="margin-top:2px">' + status + '</div></div>' +
        '<div class="row">' +
          (d.running
            ? '<button class="btn btn-sm btn-danger" type="button" data-act="qa-deep-cancel">' + icon('close') + ' Cancel</button>'
            : '<button class="btn btn-sm" type="button" data-act="qa-deep-search">' + icon('search') + ' Search again</button>') +
        '</div>' +
      '</div>' +
      (d.running ? '<div class="progress-track" style="margin-top:10px"><div class="progress-fill" style="width:' + pct + '%"></div></div>' : '') +
      '</div>';
  }

  function renderQADeepResults() {
    var wrap = $('#qa-deep-results');
    if (!wrap) return;
    var d = state.qaDeep;
    if (!d.hasRun && !d.running && !d.hits.length) { wrap.innerHTML = ''; return; }
    if (!d.hits.length) {
      wrap.innerHTML = d.running ? '' : '<div class="empty" style="margin-bottom:12px"><b>No matches found</b>No question or answer matched "' + esc(d.query) + '".</div>';
      return;
    }
    var shown = d.shown || 20;
    if (!d.shown) d.shown = 20;
    shown = Math.min(d.shown, d.hits.length);
    var html = '<div class="row" style="justify-content:space-between;margin:2px 0 8px"><span class="result-count">Deep Q&amp;A results: <b>' + nf(d.hits.length) + '</b>' + (d.limitHit ? ' (capped at 300)' : '') + '</span><span class="muted">' + d.elapsed.toFixed(1) + 's</span></div><div class="result-list" style="margin-bottom:16px">';
    html += d.hits.slice(0, shown).map(function (h) {
      var b = qaBookMeta(h.bookId);
      var preview = String(h.question || '').replace(/\s+/g, ' ').trim();
      if (preview.length > 180) preview = preview.slice(0, 180).trim() + '…';
      return '<a class="result-item" href="#/qa/' + encodeURIComponent(h.id) + '">' +
        '<div class="res-meta" style="margin-bottom:4px"><span class="badge green">' + (h.where === 'answer' ? 'Match in answer' : 'Match in question') + '</span><span class="chip">Page ' + esc(h.qPage == null ? '?' : h.qPage) + '</span><span class="muted">' + esc(b ? b.title : ('Book ' + h.bookId)) + '</span></div>' +
        '<h3 class="qa-result-q">' + markAll(preview, d.query) + '</h3>' +
        (h.where === 'answer' ? '<div class="snippet">' + h.snippet + '</div>' : '') +
        '</a>';
    }).join('');
    html += '</div>';
    if (d.hits.length > shown) html += '<div class="load-more-row" style="margin:10px 0 0"><button class="btn btn-sm" type="button" data-act="qa-deep-more">Load more (' + (d.hits.length - shown) + ' remaining)</button></div>';
    wrap.innerHTML = html;
  }

  function startQADeepSearchFromButton() {
    var qEl = $('#qa-q');
    if (qEl) state.qa.q = qEl.value;
    startQADeepSearch();
  }

  async function startQADeepSearch() {
    if (state.qaDeep.running) return;
    var q = (state.qa.q || '').trim();
    if (!q) { toast('Type a word or phrase to search first.', 'error'); return; }
    var nq = norm(q);
    if (nq.length < 2) { toast('Enter at least 2 letters to search.', 'error'); return; }
    var tokens = queryTokens(q);
    if (!tokens.length) { toast('Type at least 2 letters to search.', 'error'); return; }
    var d = { running: true, cancel: false, query: q, nq: nq, done: 0, total: 0, hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: true, shown: 20, startedAt: Date.now() };
    state.qaDeep = d;
    renderQADeepArea();
    renderQADeepResults();
    var idx;
    try { idx = await loadQaIndex(); } catch (err) { d.running = false; toast(err.message, 'error'); return; }
    if (!state.route || state.route.name !== 'qa' || state.route.id) { d.running = false; return; }
    var bookIds = (idx.books || []).map(function (b) { return String(b.id); });
    d.total = bookIds.length;
    renderQADeepArea();
    renderQADeepResults();
    var BATCH = 4;
    for (var batchStart = 0; batchStart < bookIds.length; batchStart += BATCH) {
      if (d.cancel) { d.cancelled = true; break; }
      if (d.hits.length >= 300) { d.limitHit = true; break; }
      var batchIds = bookIds.slice(batchStart, Math.min(batchStart + BATCH, bookIds.length));
      var loaded = await Promise.all(batchIds.map(function (bid) {
        return loadQaBook(bid, { cache: false }).then(function (map) { return { bid: bid, map: map }; }).catch(function () { return null; });
      }));
      for (var j = 0; j < loaded.length; j++) {
        if (d.cancel) { d.cancelled = true; break; }
        if (d.hits.length >= 300) { d.limitHit = true; break; }
        var entry = loaded[j];
        if (!entry || !entry.map) { d.done++; continue; }
        var bid = entry.bid;
        var map = entry.map;
        var keys = Object.keys(map || {});
        for (var k = 0; k < keys.length; k++) {
          if (d.hits.length >= 300) { d.limitHit = true; break; }
          var rec = map[keys[k]];
          var qText = rec.question || '';
          var aText = rec.answer || '';
          var combined = norm(qText + ' ' + aText);
          if (!hasAllTokens(combined, tokens)) continue;
          var qNorm = norm(qText);
          var aNorm = norm(aText);
          var inQuestion = hasAllTokens(qNorm, tokens);
          var score = 0;
          if (inQuestion && tokens.length > 1 && qNorm.indexOf(nq) !== -1) score += 10;
          if (hasAllTokens(aNorm, tokens) && tokens.length > 1 && aNorm.indexOf(nq) !== -1) score += 4;
          tokens.forEach(function (t) {
            score += Math.min(6, countToken(qNorm, t, 6)) * 4;
            score += Math.min(4, countToken(aNorm, t, 4)) * 2;
          });
          var where = inQuestion ? 'question' : 'answer';
          var snippetText = where === 'answer' ? aText : qText;
          d.hits.push({ id: rec.id, bookId: bid, question: qText, qPage: rec.question_page, where: where, snippet: makeSnippet(snippetText, q, 90), score: score });
          d.booksHit.add(bid);
        }
        d.done++;
        d.elapsed = (Date.now() - d.startedAt) / 1000;
      }
      if (batchStart % 8 === 0 || batchStart + BATCH >= bookIds.length) {
        renderQADeepArea();
        renderQADeepResults();
        await new Promise(function (r) { setTimeout(r, 0); });
      }
    }
    d.done = Math.min(d.done || 0, d.total);
    d.hits.sort(function (a, b) { return (b.score || 0) - (a.score || 0) || String(a.id).localeCompare(String(b.id)); });
    d.running = false;
    d.elapsed = (Date.now() - d.startedAt) / 1000;
    if (state.route && state.route.name === 'qa' && !state.route.id) {
      renderQADeepArea();
      renderQADeepResults();
    }
  }

  function parseQaBookId(id) {
    var s = String(id || '');
    var p = s.lastIndexOf('-');
    return p > 0 ? s.slice(0, p) : s;
  }

  async function renderQADetail(route, seq) {
    var id = decodeURIComponent(route.id || '');
    var bookId = parseQaBookId(id);
    $('#view').innerHTML = loadingHtml('Loading Q&A pair…', 'Opening pair ' + id + ' and its source book data.', { narrow: true });
    var map;
    try { map = await loadQaBook(bookId); } catch (err) {
      if (seq !== routeSeq) return;
      $('#view').innerHTML = '<div class="wrap wrap-narrow"><div class="empty"><b>Q&amp;A data could not load</b>' + esc(err.message) + '</div><div style="margin-top:12px"><a class="btn" href="#/qa">' + icon('left') + ' Back to Q&amp;A</a></div></div>';
      return;
    }
    if (seq !== routeSeq) return;
    var rec = map && map[id];
    if (!rec) {
      $('#view').innerHTML = '<div class="wrap wrap-narrow"><div class="empty"><b>Q&amp;A pair not found</b>ID: ' + esc(id) + '</div><div style="margin-top:12px"><a class="btn" href="#/qa">' + icon('left') + ' Back to Q&amp;A</a></div></div>';
      return;
    }
    state.qaDetail = rec;
    var b = qaBookMeta(bookId) || {};
    var heading = rec.toc_heading || rec.book_title || 'Q&A pair';
    var chips = '<span class="badge green">Q&amp;A ' + esc(rec.id) + '</span>' +
      '<span class="chip">Question page ' + esc(rec.question_page == null ? '?' : rec.question_page) + '</span>' +
      '<span class="chip">Answer page ' + esc(rec.answer_page == null ? '?' : rec.answer_page) + '</span>' +
      (rec.top_category ? '<span class="chip urdu">' + esc(rec.top_category) + '</span>' : '');
    var metaRows = [
      ['Q&A ID', rec.id],
      ['Book', rec.book_title || ''],
      ['Book ID', bookId],
      ['Author', rec.author || ''],
      ['Mufti', rec.mufti || ''],
      ['Publisher', rec.publisher || ''],
      ['Category', rec.category || ''],
      ['Category path', rec.category_path || ''],
      ['TOC heading', rec.toc_heading || ''],
      ['Question page', rec.question_page],
      ['Answer page', rec.answer_page],
      ['PDF filename', rec.pdf_filename || ''],
      ['Source URL', rec.url || ''],
      ['Extracted at', rec.extracted_at || ''],
      ['Institution', rec.institution || '']
    ].filter(function (row) { return row[1] !== '' && row[1] != null; });
    var metaHtml = metaRows.map(function (row) {
      return '<li><span class="muted">' + esc(row[0]) + '</span><span class="urdu" style="direction:rtl;text-align:right">' + esc(row[1]) + '</span></li>';
    }).join('');

    $('#view').innerHTML =
      '<div class="wrap wrap-narrow">' +
        '<div class="reader-top">' +
          '<a class="btn btn-sm back" href="#/qa">' + icon('left') + ' Q&amp;A</a>' +
          '<div class="reader-title">' +
            '<h1>' + esc(heading) + '</h1>' +
            '<div class="byline">' + esc(rec.book_title || '') + (rec.author ? ' · ' + esc(rec.author) : '') + '</div>' +
            '<div class="meta-chips" style="margin-top:8px">' + chips + '</div>' +
          '</div>' +
          '<div class="reader-actions">' +
            '<button class="btn btn-sm" type="button" data-act="copy-qa">' + icon('copy') + ' Copy Q&amp;A</button>' +
            '<button class="btn btn-sm" type="button" data-act="export-qa" data-format="txt">' + icon('download') + ' TXT</button>' +
            '<button class="btn btn-sm" type="button" data-act="export-qa" data-format="json">' + icon('file') + ' JSON</button>' +
            '<a class="btn btn-sm btn-soft" href="#/book/' + encodeURIComponent(bookId) + '?page=' + encodeURIComponent(rec.question_page || 1) + '">Open source book ' + icon('right') + '</a>' +
          '</div>' +
        '</div>' +
        '<article class="panel qa-detail">' +
          '<div class="qa-detail-head"><span class="qa-label q">سوال</span><span class="muted">Question · page ' + esc(rec.question_page == null ? '?' : rec.question_page) + '</span></div>' +
          '<div class="qa-text qa-detail-text" dir="rtl">' + esc(rec.question) + '</div>' +
          '<div class="qa-divider"></div>' +
          '<div class="qa-detail-head"><span class="qa-label a">جواب</span><span class="muted">Answer · page ' + esc(rec.answer_page == null ? '?' : rec.answer_page) + '</span></div>' +
          '<div class="qa-text qa-detail-text" dir="rtl">' + esc(rec.answer) + '</div>' +
        '</article>' +
        '<details class="panel" style="margin-top:14px"><summary style="cursor:pointer;font-weight:600">Source and metadata</summary>' +
          '<ul class="list-clean" style="margin-top:8px">' + metaHtml + '</ul>' +
        '</details>' +
        '<div class="row" style="margin-top:14px;gap:8px;flex-wrap:wrap">' +
          '<a class="btn btn-sm" href="#/qa?book=' + encodeURIComponent(bookId) + '">' + icon('qa') + ' All Q&amp;A from this book</a>' +
          '<a class="btn btn-sm" href="#/qa">' + icon('left') + ' Back to Q&amp;A list</a>' +
        '</div>' +
      '</div>';
  }

  // ---------- SAVED ----------
  function renderSaved() {
    var favBooks = Array.from(favorites).map(function (id) { return BOOK_BY_ID.get(String(id)); }).filter(Boolean);
    var bmHtml = bookmarks.length
      ? bookmarks.slice().sort(function (a, b) { return (b.createdAt || 0) - (a.createdAt || 0); }).map(function (bm) {
          var b = BOOK_BY_ID.get(String(bm.bookId));
          if (!b) return '';
          return '<li><span class="urdu">' + esc(bm.title || b.title) + ' — page ' + esc(bm.page) + '</span>' +
            '<span class="row"><a class="btn btn-sm" href="#/book/' + encodeURIComponent(bm.bookId) + '?page=' + encodeURIComponent(bm.page) + '">Open</a>' +
            '<button type="button" data-act="remove-bookmark" data-id="' + esc(bm.id) + '" title="Remove bookmark" aria-label="Remove bookmark">' + icon('trash') + '</button></span></li>';
        }).join('')
      : '<li class="muted" style="justify-content:center;background:transparent">No page bookmarks yet. Open a book and press the bookmark button.</li>';

    var favHtml = favBooks.length
      ? '<div class="result-list">' + favBooks.map(function (b) { return compactBookRow(b, ''); }).join('') + '</div>'
      : '<div class="empty"><b>No favorite books</b>Press the star on any book card or in the reader to save it here.</div>';

    $('#view').innerHTML =
      '<div class="wrap">' +
        '<div class="page-head"><div><h1>Saved</h1><p>Your favorite books and page bookmarks are stored only in this browser.</p></div>' +
        '<div class="row"><button class="btn btn-sm" type="button" data-act="tool-backup">' + icon('download') + ' Export backup</button></div></div>' +
        '<div class="stack">' +
          '<div class="panel">' +
            '<div class="panel-head"><div><h2>' + icon('star') + ' Favorite books <span class="badge grey">' + favBooks.length + '</span></h2></div>' +
            (favBooks.length ? '<button class="btn btn-sm btn-danger" type="button" data-act="clear-favs">' + icon('trash') + ' Clear all</button>' : '') + '</div>' +
            favHtml +
          '</div>' +
          '<div class="panel">' +
            '<div class="panel-head"><div><h2>' + icon('bookmark') + ' Page bookmarks <span class="badge grey">' + bookmarks.length + '</span></h2></div>' +
            (bookmarks.length ? '<button class="btn btn-sm btn-danger" type="button" data-act="clear-bookmarks">' + icon('trash') + ' Clear all</button>' : '') + '</div>' +
            '<ul class="list-clean">' + bmHtml + '</ul>' +
          '</div>' +
        '</div>' +
      '</div>';
  }

  // ---------- STATS ----------
  function renderStats() {
    var s = INDEX.stats || {};
    var cats = INDEX.categories || [];
    var topItems = cats.map(function (c) { return { label: c.name, value: c.count }; });
    var subItems = [];
    var seriesItems = [];
    var authorCount = {}, pubCount = {};
    BOOKS.forEach(function (b) {
      if (b.author) authorCount[b.author] = (authorCount[b.author] || 0) + 1;
      if (b.publisher) pubCount[b.publisher] = (pubCount[b.publisher] || 0) + 1;
      if (b.category_path[1]) {
        var key = b.category_path[1];
        subItems = subItems; // filled below from category tree
      }
    });
    cats.forEach(function (c) {
      c.children.forEach(function (sub) {
        subItems.push({ label: sub.name, value: sub.count });
        sub.children.forEach(function (leaf) { seriesItems.push({ label: leaf.name, value: leaf.count }); });
      });
    });
    subItems.sort(function (a, b) { return b.value - a.value; });
    seriesItems.sort(function (a, b) { return b.value - a.value; });
    function toItems(obj) {
      return Object.keys(obj).map(function (k) { return { label: k, value: obj[k] }; }).sort(function (a, b) { return b.value - a.value; });
    }
    var topAuthors = toItems(authorCount);
    var topPubs = toItems(pubCount);
    var longest = BOOKS.slice().sort(function (a, b) { return (b.text_length || 0) - (a.text_length || 0); }).slice(0, 10);
    var mostHeadings = BOOKS.slice().sort(function (a, b) { return (b.total_headings || 0) - (a.total_headings || 0); }).slice(0, 10);
    var lang = {};
    BOOKS.forEach(function (b) { lang[b.language || 'ur'] = (lang[b.language || 'ur'] || 0) + 1; });
    var highText = BOOKS.filter(function (b) { return Number(b.text_length || 0) >= 1000; }).length;
    var lowText = BOOKS.length - highText;
    var pdfCount = BOOKS.filter(function (b) { return !!b.pdf_filename; }).length;

    function bookListItems(list, valFn) {
      return '<ul class="list-clean">' + list.map(function (b) {
        return '<li><a class="urdu" href="#/book/' + encodeURIComponent(b.id) + '" style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(b.title) + '</a><span class="cnt muted">' + esc(valFn(b)) + '</span></li>';
      }).join('') + '</ul>';
    }

    $('#view').innerHTML =
      '<div class="wrap">' +
        '<div class="page-head"><div><h1>Library statistics</h1><p>Counts calculated from all ' + nf(BOOKS.length) + ' book records in the local index.</p></div></div>' +
        '<div class="kpi-grid">' +
          kpi('Total books', nf(s.books), 'Indexed in dataset') +
          kpi('Total book pages', nf(s.page_count), nf(s.total_pages_with_text) + ' pages with text') +
          kpi('TOC headings', nf(s.total_headings), 'Across all books') +
          kpi('Text characters', formatChars(s.total_characters).replace(' chars', ''), 'Urdu page text') +
          kpi('Full-text books', nf(highText), '1,000+ characters') +
          kpi('Low-text scans', nf(lowText), 'Image-only / عکسی') +
        '</div>' +
        '<div class="stat-panels">' +
          '<div class="panel"><h2>' + icon('folder') + ' Books by top category</h2><div style="margin-top:12px">' + barsHtml(topItems, { urdu: true }) + '</div></div>' +
          '<div class="panel"><h2>' + icon('folder') + ' Books by sub-category</h2><div style="margin-top:12px">' + barsHtml(subItems, { urdu: true, limit: 12 }) + '</div></div>' +
          '<div class="panel"><h2>' + icon('book') + ' Largest book series</h2><div style="margin-top:12px">' + barsHtml(seriesItems, { urdu: true, limit: 14 }) + '</div></div>' +
          '<div class="panel"><h2>' + icon('file') + ' Text &amp; PDF coverage</h2><div style="margin-top:12px">' +
            barsHtml([
              { label: 'Books with 1,000+ text chars', value: highText, display: nf(highText) },
              { label: 'Low-text / image-only books', value: lowText, display: nf(lowText) },
              { label: 'Books with PDF filename', value: pdfCount, display: nf(pdfCount) },
              { label: 'Books with TOC headings', value: BOOKS.filter(function (b) { return b.total_headings > 0; }).length, display: nf(BOOKS.filter(function (b) { return b.total_headings > 0; }).length) }
            ]) +
            '<div class="meta-chips" style="margin-top:14px">' + Object.keys(lang).map(function (l) { return '<span class="chip">Language ' + esc(l) + ': ' + nf(lang[l]) + '</span>'; }).join('') + '</div>' +
          '</div></div>' +
          '<div class="panel"><h2>' + icon('file') + ' Top authors</h2><div style="margin-top:12px">' + barsHtml(topAuthors, { urdu: true, limit: 10 }) + '</div></div>' +
          '<div class="panel"><h2>' + icon('file') + ' Top publishers</h2><div style="margin-top:12px">' + barsHtml(topPubs, { urdu: true, limit: 10 }) + '</div></div>' +
          '<div class="panel"><h2>' + icon('book') + ' Longest books by text length</h2><div style="margin-top:12px">' + bookListItems(longest, function (b) { return formatChars(b.text_length); }) + '</div></div>' +
          '<div class="panel"><h2>' + icon('book') + ' Books with most TOC headings</h2><div style="margin-top:12px">' + bookListItems(mostHeadings, function (b) { return nf(b.total_headings) + ' headings'; }) + '</div></div>' +
        '</div>' +
      '</div>';
  }

  // ---------- TOOLS ----------
  function renderTools() {
    $('#view').innerHTML =
      '<div class="wrap">' +
        '<div class="page-head"><div><h1>Tools &amp; exports</h1><p>Export metadata, back up your saved items, and see how the dataset is built.</p></div></div>' +
        '<div class="tool-grid">' +
          '<div class="tool-card"><h3>' + icon('download') + ' Library metadata (JSON)</h3><p>All ' + nf(BOOKS.length) + ' book records with metadata only — no page text. Useful for indexes and catalogues.</p><button class="btn btn-primary" type="button" data-act="tool-meta-json">' + icon('download') + ' Export metadata JSON</button></div>' +
          '<div class="tool-card"><h3>' + icon('file') + ' Library metadata (CSV)</h3><p>Excel-friendly UTF-8 CSV of all books: ID, title, author, publisher, category, pages, headings, text length and PDF name.</p><button class="btn btn-primary" type="button" data-act="tool-meta-csv">' + icon('download') + ' Export metadata CSV</button></div>' +
          '<div class="tool-card"><h3>' + icon('bookmark') + ' Saved items backup (JSON)</h3><p>Download your favorite books and page bookmarks so you can keep them if you clear browser data.</p><button class="btn" type="button" data-act="tool-backup">' + icon('download') + ' Export saved backup</button></div>' +
          '<div class="tool-card"><h3>' + icon('copy') + ' Copy library summary</h3><p>Copy a short text summary of the dataset to the clipboard for notes or sharing.</p><button class="btn" type="button" data-act="tool-copy-summary">' + icon('copy') + ' Copy summary</button></div>' +
          '<div class="tool-card"><h3>' + icon('refresh') + ' Rebuild viewer data</h3><p>If you update the JSONL dataset, regenerate the viewer index and book files with the Python builder, then reload this page.</p><code style="display:block;background:var(--surface-2);padding:8px 10px;border-radius:8px;font-size:11.5px;white-space:pre-wrap">cd fatawa_fiqh_viewer\npython build_viewer_data.py</code></div>' +
          '<div class="tool-card"><h3>' + icon('info') + ' Dataset location</h3><p>The source dataset is in <b>fatawa_fiqh_dataset/</b> next to this viewer. Files: <b>fatawa_fiqh_books.jsonl</b> and <b>fatawa_fiqh_books.json</b> (813 books, about 936 MB total).</p><a class="btn btn-soft" href="#/settings">' + icon('settings') + ' About &amp; settings</a></div>' +
        '</div>' +
        '<div class="panel" style="margin-top:16px"><h2>' + icon('info') + ' What is and is not in this dataset</h2>' +
          '<p class="sub" style="margin-top:8px">Records store book metadata, a table of contents and the text of every non-empty page. There is no separate parsed <b>question</b> / <b>answer</b> field in the JSON. Many Fatawa books contain Urdu <b>سوال</b> and <b>جواب</b> passages inside their page text; the reader\'s <b>Q&amp;A</b> tab finds those passages as a preview. For a clean Q&amp;A dataset, the text still needs a dedicated extraction and review step.</p>' +
        '</div>' +
      '</div>';
  }

  function exportMetaJson() {
    download('fatawa_fiqh_metadata.json', JSON.stringify(BOOKS, null, 2), 'application/json;charset=utf-8');
    toast('Metadata JSON downloaded.', 'ok');
  }
  function exportMetaCsv() {
    var cols = ['id', 'title', 'author', 'publisher', 'language', 'category', 'top_category', 'page_count', 'total_headings', 'text_length', 'total_pages_with_text', 'has_text', 'pdf_filename'];
    function cell(v) { return '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"'; }
    var lines = [cols.join(',')];
    BOOKS.forEach(function (b) {
      lines.push(cols.map(function (c) { return cell(b[c]); }).join(','));
    });
    download('fatawa_fiqh_metadata.csv', '\ufeff' + lines.join('\r\n'), 'text/csv;charset=utf-8');
    toast('Metadata CSV downloaded.', 'ok');
  }
  function exportBackup() {
    var data = { exportedAt: new Date().toISOString(), favorites: Array.from(favorites), bookmarks: bookmarks, settings: settings };
    download('fatawa_fiqh_saved_backup.json', JSON.stringify(data, null, 2), 'application/json;charset=utf-8');
    toast('Saved items backup downloaded.', 'ok');
  }

  // ---------- SETTINGS ----------
  function renderSettings() {
    var s = INDEX.stats || {};
    $('#view').innerHTML =
      '<div class="wrap wrap-narrow">' +
        '<div class="page-head"><div><h1>Settings &amp; about</h1><p>Change the theme, app font and page size. All settings stay in this browser.</p></div></div>' +
        '<div class="stack">' +
          '<div class="panel">' +
            '<h2>' + icon('settings') + ' Appearance &amp; reading</h2>' +
            '<div class="setting-row"><label>Theme<small>Light or dark</small></label><div class="seg">' +
              '<button type="button" class="' + (settings.theme === 'light' ? 'on' : '') + '" data-act="set-theme" data-value="light">Light</button>' +
              '<button type="button" class="' + (settings.theme === 'dark' ? 'on' : '') + '" data-act="set-theme" data-value="dark">Dark</button>' +
            '</div></div>' +
            '<div class="setting-row"><label for="set-app-font">App font<small>Changes the font of the whole app and reader (default: Calibri)</small></label>' +
              '<select id="set-app-font" class="select" style="width:190px">' + APP_FONTS.map(function (f) { return '<option value="' + esc(f.id) + '"' + (settings.font === f.id ? ' selected' : '') + '>' + esc(f.label) + '</option>'; }).join('') + '</select></div>' +
            '<div class="setting-row"><label>Text size<small>Page text size in the reader</small></label><div class="row"><input id="set-font-size" type="range" min="16" max="36" step="1" value="' + esc(settings.fontSize) + '" aria-label="Text size"><span id="set-font-size-val" class="muted" style="min-width:40px;text-align:right">' + esc(settings.fontSize) + 'px</span></div></div>' +
            '<div class="setting-row"><label for="set-line-height">Line height<small>Spacing between lines in the reader</small></label><select id="set-line-height" class="select" style="width:120px">' +
              [1.6, 1.8, 2, 2.2, 2.5].map(function (v) { return '<option value="' + v + '"' + (Number(settings.lineHeight) === v ? ' selected' : '') + '>' + v + '</option>'; }).join('') +
            '</select></div>' +
            '<div class="setting-row"><label for="set-reader-mode">Reading layout<small>Single page or continuous scroll</small></label><select id="set-reader-mode" class="select" style="width:150px">' +
              '<option value="single"' + (settings.readerMode === 'single' ? ' selected' : '') + '>Single page</option>' +
              '<option value="scroll"' + (settings.readerMode === 'scroll' ? ' selected' : '') + '>Scroll all pages</option>' +
            '</select></div>' +
            '<div class="setting-row"><label for="set-per-page">Books per page<small>Library grid page size</small></label><select id="set-per-page" class="select" style="width:120px">' +
              [12, 24, 48, 96].map(function (v) { return '<option value="' + v + '"' + (Number(settings.perPage) === v ? ' selected' : '') + '>' + v + '</option>'; }).join('') +
            '</select></div>' +
            '<div class="row" style="margin-top:14px"><button class="btn btn-sm" type="button" data-act="reset-settings">' + icon('refresh') + ' Reset settings to defaults</button></div>' +
          '</div>' +
          '<div class="panel">' +
            '<h2>' + icon('info') + ' Keyboard shortcuts</h2>' +
            '<div class="kv" style="margin-top:12px">' +
              '<dt><kbd>←</kbd></dt><dd>Next page in the reader (RTL books)</dd>' +
              '<dt><kbd>→</kbd></dt><dd>Previous page in the reader</dd>' +
              '<dt><kbd>Esc</kbd></dt><dd>Clear book search when the search box is open</dd>' +
              '<dt><kbd>/</kbd></dt><dd>Open the search page</dd>' +
            '</div>' +
          '</div>' +
          '<div class="panel">' +
            '<h2>' + icon('book') + ' About this dataset</h2>' +
            '<div class="kv" style="margin-top:12px">' +
              '<dt>Source</dt><dd>Maktaba Jibreel local .mjbz book library</dd>' +
              '<dt>Books</dt><dd>' + nf(s.books) + ' (فتاوی 409 · فقہ اور اصول فقہ 404)</dd>' +
              '<dt>Text pages</dt><dd>' + nf(s.total_pages_with_text) + ' pages, ' + nf(s.total_characters) + ' characters</dd>' +
              '<dt>TOC headings</dt><dd>' + nf(s.total_headings) + '</dd>' +
              '<dt>Language</dt><dd>Urdu (ur)</dd>' +
              '<dt>Dataset files</dt><dd>fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl and .json</dd>' +
              '<dt>Viewer data</dt><dd>fatawa_fiqh_viewer/data/index.js + 813 book files</dd>' +
            '</div>' +
            '<p class="sub" style="margin-top:12px"><b>Q&amp;A note:</b> The JSON records are whole books with metadata, TOC and page text. Question and answer pairs are not stored as separate fields. The reader\'s Q&amp;A tab detects <b>سوال</b> / <b>جواب</b> passages in page text as a preview only.</p>' +
            '<p class="sub" style="margin-top:10px"><b>Notice:</b> Fatawa and Fiqh texts are scholarly works. Verify any ruling with a qualified scholar and the original printed book. This viewer is an offline reading tool and is not affiliated with any institution.</p>' +
          '</div>' +
        '</div>' +
      '</div>';

    var appFont = $('#set-app-font');
    if (appFont) appFont.addEventListener('change', function () {
      settings.font = appFont.value;
      saveSettings();
      var preset = APP_FONTS.filter(function (f) { return f.id === settings.font; })[0];
      toast('App font set to ' + (preset ? preset.label : 'Calibri') + '.', 'ok');
    });
    var size = $('#set-font-size');
    if (size) size.addEventListener('input', function () {
      settings.fontSize = Number(size.value);
      var val = $('#set-font-size-val');
      if (val) val.textContent = settings.fontSize + 'px';
      saveSettings();
    });
    var lh = $('#set-line-height');
    if (lh) lh.addEventListener('change', function () { settings.lineHeight = Number(lh.value); saveSettings(); });
    var rm = $('#set-reader-mode');
    if (rm) rm.addEventListener('change', function () { settings.readerMode = rm.value; saveSettings(); });
    var pp = $('#set-per-page');
    if (pp) pp.addEventListener('change', function () { settings.perPage = Number(pp.value); saveSettings(); toast('Books per page set to ' + settings.perPage + '.', 'ok'); });
  }

  // ---------- READER ACTIONS ----------
  function currentBook() { return state.reader.data; }
  function currentPage() {
    var r = state.reader;
    if (!r.data || !(r.data.pages || []).length) return null;
    return r.data.pages[Math.min(Math.max(r.index, 0), r.data.pages.length - 1)];
  }
  function goPageIndex(idx, opts) {
    var r = state.reader;
    var pages = (r.data && r.data.pages) || [];
    if (!pages.length) return;
    idx = Math.max(0, Math.min(pages.length - 1, idx));
    r.index = idx;
    saveProgressForCurrent();
    if (settings.readerMode === 'scroll') {
      renderReaderContent();
      var card = document.getElementById('pg-' + idx);
      if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } else {
      renderReaderContent();
      var content = $('#reader-content');
      if (content && !(opts && opts.keepScroll)) {
        var top = content.getBoundingClientRect().top + window.scrollY - 128;
        window.scrollTo(0, Math.max(0, top));
      }
    }
    if (state.reader.sideTab === 'pages') renderSidePanel();
  }
  function gotoBookPage(pageNo) {
    var r = state.reader;
    if (!r.data) return;
    var idx = findPageIndex(r.data, Number(pageNo) || 1);
    goPageIndex(idx);
  }
  function toggleFavorite(id) {
    id = String(id);
    if (favorites.has(id)) { favorites.delete(id); toast('Removed from favorites.', 'ok'); }
    else { favorites.add(id); toast('Added to favorites.', 'ok'); }
    saveFavorites();
    $$('[data-act="toggle-fav"][data-id="' + id.replace(/"/g, '\\"') + '"]').forEach(function (btn) {
      btn.classList.toggle('on', favorites.has(id));
      btn.title = favorites.has(id) ? 'Remove from favorites' : 'Add to favorites';
    });
    if (state.route && state.route.name === 'saved') renderSaved();
    if (state.reader.data) updateReaderButtons();
  }
  function toggleBookmark() {
    var r = state.reader;
    var book = r.data;
    var page = currentPage();
    if (!book || !page) { toast('No text page to bookmark.', 'error'); return; }
    var id = String(r.bookId);
    var existingIdx = bookmarks.findIndex(function (b) { return String(b.bookId) === id && String(b.page) === String(page.page); });
    if (existingIdx !== -1) {
      bookmarks.splice(existingIdx, 1);
      toast('Bookmark removed.', 'ok');
    } else {
      bookmarks.push({
        id: String(Date.now()) + '-' + Math.random().toString(36).slice(2, 7),
        bookId: id,
        page: page.page,
        title: book.title || '',
        createdAt: Date.now()
      });
      toast('Bookmarked page ' + page.page + '.', 'ok');
    }
    saveBookmarks();
    updateReaderButtons();
  }
  function bookAsText(book) {
    var pages = book.pages || [];
    var out = book.title + '\n' + (book.author || '') + '\n' + (book.category || '') + '\n\n';
    pages.forEach(function (p) {
      out += '=== Page ' + p.page + ' ===\n' + cleanText(p.text) + '\n\n';
    });
    return out;
  }
  function bookAsMarkdown(book) {
    var pages = book.pages || [];
    var out = '# ' + book.title + '\n\n' +
      (book.author ? '**Author:** ' + book.author + '  \n' : '') +
      (book.publisher ? '**Publisher:** ' + book.publisher + '  \n' : '') +
      (book.category ? '**Category:** ' + book.category + '  \n' : '') +
      '**Book ID:** ' + book.book_id + '  \n\n---\n\n';
    pages.forEach(function (p) {
      out += '## Page ' + p.page + '\n\n' + cleanText(p.text) + '\n\n';
    });
    return out;
  }
  function exportBook(format) {
    var book = currentBook();
    if (!book) return;
    var base = 'book_' + book.book_id;
    if (format === 'json') {
      download(base + '.json', JSON.stringify(book, null, 2), 'application/json;charset=utf-8');
    } else if (format === 'md') {
      download(base + '.md', bookAsMarkdown(book), 'text/markdown;charset=utf-8');
    } else {
      download(base + '.txt', bookAsText(book), 'text/plain;charset=utf-8');
    }
    toast('Book exported as ' + format.toUpperCase() + '.', 'ok');
  }
  function printBook() {
    var book = currentBook();
    if (!book) return;
    if (settings.readerMode !== 'scroll') {
      settings.readerMode = 'scroll';
      saveSettings();
      renderReaderContent();
      var modeBtn = $('#mode-btn');
      if (modeBtn) { modeBtn.textContent = 'Scroll'; modeBtn.classList.add('on'); }
    }
    setTimeout(function () {
      if (typeof window.print === 'function') window.print();
    }, 250);
  }

  function changeFont(delta) {
    var next = Math.max(16, Math.min(38, Number(settings.fontSize || 22) + delta));
    settings.fontSize = next;
    saveSettings();
    updateReaderButtons();
    if (state.route && state.route.name === 'settings') {
      var range = $('#set-font-size'); if (range) range.value = next;
      var val = $('#set-font-size-val'); if (val) val.textContent = next + 'px';
    }
  }
  function toggleReaderMode() {
    settings.readerMode = settings.readerMode === 'scroll' ? 'single' : 'scroll';
    saveSettings();
    var modeBtn = $('#mode-btn');
    if (modeBtn) {
      modeBtn.textContent = settings.readerMode === 'scroll' ? 'Scroll' : 'Single';
      modeBtn.classList.toggle('on', settings.readerMode === 'scroll');
    }
    renderReaderContent();
  }

  // ---------- delegated run actions ----------
  async function startDeepSearchFromButton() {
    var btn = $('#deep-btn');
    if (btn) btn.disabled = true;
    await startDeepSearch();
    if (btn) btn.disabled = false;
  }

  document.addEventListener('click', function (e) {
    var el = e.target.closest('[data-act]');
    if (!el) return;
    var act = el.dataset.act;

    if (act === 'reset-lib') {
      state.lib = { q: '', cat: '', sub: '', series: '', text: 'all', sort: 'id', page: 1 };
      renderLibrary({ name: 'library', id: '', params: new URLSearchParams() });
      return;
    }
    if (act === 'lib-page') {
      var p = parseInt(el.dataset.page, 10);
      if (p >= 1) { state.lib.page = p; renderLibrary({ name: 'library', id: '', params: new URLSearchParams() }); }
      return;
    }
    if (act === 'toggle-fav') {
      e.preventDefault(); e.stopPropagation();
      toggleFavorite(el.dataset.id);
      return;
    }
    if (act === 'qa-page') {
      var qp = parseInt(el.dataset.page, 10);
      if (qp >= 1) { state.qa.page = qp; updateQAListResults(); window.scrollTo({ top: 0, behavior: 'smooth' }); }
      return;
    }
    if (act === 'qa-deep-search') {
      startQADeepSearchFromButton();
      return;
    }
    if (act === 'qa-deep-more') {
      if (state.qaDeep) { state.qaDeep.shown = (state.qaDeep.shown || 20) + 20; renderQADeepResults(); }
      return;
    }
    if (act === 'qa-deep-cancel') {
      state.qaDeep.cancel = true;
      renderQADeepArea();
      return;
    }
    if (act === 'copy-qa') {
      var qrec = state.qaDetail;
      if (!qrec) return;
      var qtext = 'سوال:\n' + (qrec.question || '') + '\n\nجواب:\n' + (qrec.answer || '') +
        '\n\n— ' + (qrec.book_title || '') + (qrec.question_page ? '، صفحہ ' + qrec.question_page : '');
      copyText(qtext).then(function (ok) { toast(ok ? 'Q&A copied.' : 'Copy failed.', ok ? 'ok' : 'error'); });
      return;
    }
    if (act === 'export-qa') {
      var erec = state.qaDetail;
      if (!erec) return;
      var fmt = el.dataset.format || 'txt';
      if (fmt === 'json') {
        download('qa_' + erec.id + '.json', JSON.stringify(erec, null, 2), 'application/json;charset=utf-8');
      } else {
        var out = 'سوال:\n' + (erec.question || '') + '\n\nجواب:\n' + (erec.answer || '') +
          '\n\n— ' + (erec.book_title || '') + (erec.author ? ' / ' + erec.author : '') +
          '\nQuestion page: ' + (erec.question_page || '') + ' | Answer page: ' + (erec.answer_page || '') +
          '\nQ&A ID: ' + erec.id;
        download('qa_' + erec.id + '.txt', out, 'text/plain;charset=utf-8');
      }
      return;
    }
    if (act === 'meta-more') {
      state.metaLimit = (state.metaLimit || 20) + 20;
      renderMetaSearch(state.metaQuery || '');
      return;
    }
    if (act === 'deep-more') {
      if (state.deep) { state.deep.shown = (state.deep.shown || 20) + 20; renderDeepResults(); }
      return;
    }
    if (act === 'deep-search') {
      startDeepSearchFromButton();
      return;
    }
    if (act === 'deep-cancel') {
      state.deep.cancel = true;
      toast('Cancelling search…', 'ok');
      var area = $('#deep-area');
      if (area) renderDeepArea();
      return;
    }
    if (act === 'side-tab') {
      state.reader.sideTab = el.dataset.tab;
      renderSidePanel();
      return;
    }
    if (act === 'toc-jump' || act === 'goto-book-page') {
      gotoBookPage(el.dataset.page);
      return;
    }
    if (act === 'goto-index') {
      goPageIndex(parseInt(el.dataset.index, 10));
      return;
    }
    if (act === 'goto-hit') {
      goPageIndex(parseInt(el.dataset.index, 10));
      return;
    }
    if (act === 'page-prev') {
      if (settings.readerMode === 'scroll') { goPageIndex(state.reader.index - 1); }
      else { goPageIndex(state.reader.index - 1); }
      return;
    }
    if (act === 'page-next') {
      goPageIndex(state.reader.index + 1);
      return;
    }
    if (act === 'font-inc') { changeFont(2); return; }
    if (act === 'font-dec') { changeFont(-2); return; }
    if (act === 'toggle-mode') { toggleReaderMode(); return; }
    if (act === 'toggle-bookmark') { toggleBookmark(); return; }
    if (act === 'copy-page') {
      var page = currentPage();
      if (!page) { toast('No page text to copy.', 'error'); return; }
      copyText(cleanText(page.text)).then(function (ok) { toast(ok ? 'Page ' + page.page + ' copied.' : 'Copy failed.', ok ? 'ok' : 'error'); });
      return;
    }
    if (act === 'export-book') { exportBook(el.dataset.format || 'txt'); return; }
    if (act === 'print-book') { printBook(); return; }
    if (act === 'book-search-more') {
      var r = state.reader;
      if (r.matches) {
        r.searchShown = (r.searchShown || 40) + 40;
        renderBookSearchSummary(r.query, r.searchTotal || 0, r.matches, r);
      }
      return;
    }
    if (act === 'clear-book-search') {
      state.reader.query = '';
      state.reader.matches = null;
      var inp = $('#book-search'); if (inp) inp.value = '';
      var sum = $('#book-search-summary'); if (sum) sum.innerHTML = '';
      renderReaderContent();
      return;
    }
    if (act === 'qa-show-more') {
      state.reader.qaLimit = (state.reader.qaLimit || 60) + 60;
      renderSidePanel();
      return;
    }
    if (act === 'remove-bookmark') {
      bookmarks = bookmarks.filter(function (b) { return String(b.id) !== String(el.dataset.id); });
      saveBookmarks();
      renderSaved();
      toast('Bookmark removed.', 'ok');
      return;
    }
    if (act === 'clear-bookmarks') {
      if (!bookmarks.length) return;
      bookmarks = []; saveBookmarks(); renderSaved(); toast('All page bookmarks cleared.', 'ok');
      return;
    }
    if (act === 'clear-favs') {
      if (!favorites.size) return;
      favorites = new Set(); saveFavorites(); renderSaved(); toast('All favorites cleared.', 'ok');
      return;
    }
    if (act === 'tool-meta-json') { exportMetaJson(); return; }
    if (act === 'tool-meta-csv') { exportMetaCsv(); return; }
    if (act === 'tool-backup') { exportBackup(); return; }
    if (act === 'tool-copy-summary') {
      var s = INDEX.stats || {};
      var summary = 'Fatawa & Fiqh Dataset (Maktaba Jibreel)\n' +
        'Books: ' + nf(s.books) + ' (فتاوی 409, فقہ اور اصول فقہ 404)\n' +
        'Text pages: ' + nf(s.total_pages_with_text) + ' of ' + nf(s.page_count) + '\n' +
        'TOC headings: ' + nf(s.total_headings) + '\n' +
        'Text characters: ' + nf(s.total_characters) + '\n' +
        'Low-text scans: ' + nf(s.low_text_books) + '\n' +
        'Language: Urdu (ur)\n' +
        'Dataset files: fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl and .json\n' +
        'Note: records are whole books with pages and TOC; Q&A pairs are not stored as separate fields.';
      copyText(summary).then(function (ok) { toast(ok ? 'Library summary copied.' : 'Copy failed.', ok ? 'ok' : 'error'); });
      return;
    }
    if (act === 'set-theme') {
      settings.theme = el.dataset.value;
      saveSettings();
      $$('[data-act="set-theme"]').forEach(function (b) { b.classList.toggle('on', b.dataset.value === settings.theme); });
      return;
    }
    if (act === 'set-reader-font') {
      settings.font = el.dataset.value === 'system' ? 'calibri' : el.dataset.value;
      saveSettings();
      if (state.route && state.route.name === 'settings') renderSettings();
      toast('App font updated.', 'ok');
      return;
    }
    if (act === 'reset-settings') {
      settings = Object.assign({}, DEFAULT_SETTINGS);
      saveSettings();
      renderSettings();
      toast('Settings reset to defaults.', 'ok');
      return;
    }
  });

  // Theme toggle button
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('#theme-btn');
    if (btn) {
      var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      settings.theme = isDark ? 'light' : 'dark';
      saveSettings();
      if (state.route && state.route.name === 'settings') renderSettings();
    }
    var nt = e.target.closest('#nav-toggle');
    if (nt) {
      var nav = $('#main-nav');
      if (nav) {
        var open = nav.classList.toggle('open');
        nt.setAttribute('aria-expanded', open ? 'true' : 'false');
      }
    }
  });

  // Reader keyboard shortcuts
  document.addEventListener('keydown', function (e) {
    var tag = (e.target && e.target.tagName || '').toLowerCase();
    var typing = tag === 'input' || tag === 'textarea' || tag === 'select' || (e.target && e.target.isContentEditable);
    if (!typing && e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
      e.preventDefault();
      location.hash = '#/search';
      setTimeout(function () { var inp = $('#search-q'); if (inp) inp.focus(); }, 80);
      return;
    }
    if (state.route && state.route.name === 'book' && state.reader.data) {
      if (typing) {
        if (e.key === 'Escape') {
          var inp = $('#book-search');
          if (inp && inp.value) { inp.value = ''; state.reader.query = ''; state.reader.matches = null; var sum = $('#book-search-summary'); if (sum) sum.innerHTML = ''; renderReaderContent(); }
        }
        return;
      }
      if (e.key === 'ArrowLeft') { e.preventDefault(); goPageIndex(state.reader.index + 1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); goPageIndex(state.reader.index - 1); }
    }
  });

  // ---------- init ----------
  if (!window.FATAWA_INDEX || !BOOKS.length) {
    $('#view').innerHTML = '<div class="wrap"><div class="empty"><b>Viewer data is missing</b>Run <code>python fatawa_fiqh_viewer/build_viewer_data.py</code> first, then reload this page.</div></div>';
  } else {
    applySettings();
    if (!location.hash) location.hash = '#/home';
    window.addEventListener('hashchange', renderRoute);
    renderRoute();
  }
})();
