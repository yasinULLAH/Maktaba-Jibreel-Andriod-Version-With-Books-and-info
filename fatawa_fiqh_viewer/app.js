'use strict';

(function () {
  const INDEX = window.FATAWA_INDEX || { stats: {}, categories: [], books: [] };
  const BOOKS = INDEX.books || [];
  const BOOK_BY_ID = new Map(BOOKS.map(function (b) { return [String(b.id), b]; }));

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
      .replace(/ى/g, 'ي')
      .replace(/ة/g, 'ه')
      .replace(/ؤ/g, 'و')
      .replace(/ئ/g, 'ي')
      .replace(/\s+/g, ' ')
      .trim();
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
      else if (ch === 'ى') ch = 'ي';
      else if (ch === 'ة') ch = 'ه';
      else if (ch === 'ؤ') ch = 'و';
      else if (ch === 'ئ') ch = 'ي';
      else ch = ch.toLowerCase();
      if (/\s/.test(ch)) {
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
    var nq = norm(query);
    if (!nq) return esc(str);
    var nm = normWithMap(str);
    var nt = nm.text;
    var ranges = [];
    var pos = 0;
    while (true) {
      var idx = nt.indexOf(nq, pos);
      if (idx === -1) break;
      var start = nm.map[idx];
      var endMap = idx + nq.length - 1;
      var end = endMap < nm.map.length ? nm.map[endMap] + 1 : str.length;
      ranges.push([start, end]);
      pos = idx + nq.length;
      if (ranges.length >= 120) break;
    }
    if (!ranges.length) return esc(str);
    var html = '';
    var cursor = 0;
    for (var r = 0; r < ranges.length; r++) {
      var a = ranges[r][0], b = ranges[r][1];
      if (a < cursor) continue;
      html += esc(str.slice(cursor, a)) + '<mark>' + esc(str.slice(a, b)) + '</mark>';
      cursor = b;
    }
    html += esc(str.slice(cursor));
    return html;
  }

  function makeSnippet(text, nq, radius) {
    radius = radius || 95;
    var nm = normWithMap(text);
    var nt = nm.text;
    var nqN = norm(nq);
    var idx = nt.indexOf(nqN);
    if (idx === -1) idx = 0;
    var start = nm.map[Math.max(0, idx - radius)] || 0;
    var endIdx = Math.min(nm.map.length - 1, idx + nqN.length + radius);
    var end = nm.map[endIdx] != null ? nm.map[endIdx] + 1 : text.length;
    var piece = (start > 0 ? '… ' : '') + text.slice(start, end) + (end < text.length ? ' …' : '');
    return markAll(piece, nq);
  }

  // ---------- storage ----------
  function readLS(key, fallback) {
    try { var v = localStorage.getItem(key); return v ? JSON.parse(v) : fallback; } catch (e) { return fallback; }
  }
  function writeLS(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) {}
  }

  const DEFAULT_SETTINGS = { theme: 'system', readerFont: 'nastaliq', fontSize: 22, lineHeight: 2, perPage: 24, readerMode: 'single' };
  let settings = Object.assign({}, DEFAULT_SETTINGS, readLS('mjb-settings', {}));
  let favorites = new Set(readLS('mjb-favorites', []));
  let bookmarks = readLS('mjb-bookmarks', []);
  if (!Array.isArray(bookmarks)) bookmarks = [];
  let recent = readLS('mjb-recent', []);
  if (!Array.isArray(recent)) recent = [];
  let progress = readLS('mjb-progress', {});
  if (!progress || typeof progress !== 'object') progress = {};

  function applySettings() {
    document.body.dataset.readerFont = settings.readerFont || 'nastaliq';
    document.documentElement.style.setProperty('--reader-size', Number(settings.fontSize || 22) + 'px');
    document.documentElement.style.setProperty('--reader-line', String(settings.lineHeight || 2));
    applyTheme();
  }
  function applyTheme() {
    var t = settings.theme || 'system';
    var dark = t === 'dark' || (t === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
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
        if (settings.theme === 'system') applyTheme();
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
        s.src = 'data/books/' + encodeURIComponent(id) + '.js';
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

  // ---------- reusable HTML ----------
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
      matches: null, qa: null, qaLimit: 60, sideFilter: '', tocFilter: '', pageFilter: ''
    },
    deep: { running: false, cancel: false, query: '', nq: '', done: 0, total: BOOKS.length, hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: false },
    searchQuery: ''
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
      home: 'Home', library: 'Library', categories: 'Categories', search: 'Search',
      saved: 'Saved', stats: 'Statistics', tools: 'Tools', settings: 'Settings'
    };
    document.title = (titles[route.name] || 'Book') + ' — Fatawa & Fiqh Library';

    if (route.name === 'home') { renderHome(); }
    else if (route.name === 'library') { renderLibrary(route); }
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
            '<p class="sub" style="margin-top:8px">Each of the ' + nf(s.books) + ' records is a <b>book</b> from the Maktaba Jibreel library: metadata, table of contents, and page text. The JSON does <b>not</b> store separate question and answer fields. Inside the Fatawa books, Urdu passages marked <b>سوال</b> and <b>جواب</b> are part of the page text; open a book and use the <b>Q&amp;A</b> tab in the reader to preview them.</p>' +
            '<div class="meta-chips" style="margin-top:12px"><span class="chip">فتاوی · 409 books</span><span class="chip">فقہ اور اصول فقہ · 404 books</span><span class="chip">Language: Urdu (ur)</span><span class="chip">Source: local .mjbz library</span></div>' +
          '</div>' +
          '<div class="panel">' +
            '<h2>' + icon('tools') + ' Quick tools</h2>' +
            '<div class="stack" style="margin-top:10px">' +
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
      if (nq) {
        var hay = norm([b.id, b.title, b.author, b.publisher, b.category, b.pdf_filename].join(' '));
        if (hay.indexOf(nq) === -1) return false;
      }
      return true;
    });
    var sort = f.sort || 'id';
    out.sort(function (a, b) {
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
      state.deep = { running: false, cancel: false, query: q, nq: norm(q), done: 0, total: BOOKS.length, hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: false };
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
  }

  function renderMetaSearch(q) {
    var titleEl = $('#meta-title'), subEl = $('#meta-sub'), countEl = $('#meta-count'), box = $('#meta-results');
    if (!titleEl || !box) return;
    if (!q) {
      titleEl.textContent = 'Start searching';
      if (subEl) subEl.textContent = 'Type a book title, author, publisher, category or book ID above.';
      if (countEl) countEl.textContent = '';
      box.innerHTML = '<div class="empty"><b>Search the Fatawa &amp; Fiqh library</b>Metadata search is instant. Use “Search inside all book texts” to scan every page for a word or phrase.</div>';
      return;
    }
    var nq = norm(q);
    var matches = BOOKS.filter(function (b) {
      var hay = norm([b.id, b.title, b.author, b.publisher, b.category, b.pdf_filename].join(' '));
      return hay.indexOf(nq) !== -1;
    });
    titleEl.textContent = 'Books matching “' + q + '”';
    if (subEl) subEl.textContent = 'Matched on title, author, publisher, category, PDF name or book ID.';
    if (countEl) countEl.textContent = matches.length + ' book' + (matches.length === 1 ? '' : 's');
    if (!matches.length) {
      box.innerHTML = '<div class="empty"><b>No metadata matches</b>Try fewer words, or run the full text search below.</div>';
      return;
    }
    var shown = matches.slice(0, 80);
    box.innerHTML = shown.map(function (b) { return compactBookRow(b, q); }).join('') +
      (matches.length > shown.length ? '<div class="muted" style="padding:8px 2px">Showing first ' + shown.length + ' of ' + matches.length + ' matches. Add more words to narrow the list.</div>' : '');
  }

  function renderDeepArea() {
    var area = $('#deep-area');
    if (!area) return;
    var d = state.deep;
    if (!d.query) { area.innerHTML = ''; return; }
    if (d.running) {
      var pct = d.total ? Math.round((d.done / d.total) * 100) : 0;
      area.innerHTML = '<div class="progress-box">' +
        '<div class="row" style="justify-content:space-between"><b>Scanning book texts…</b><span class="muted" id="deep-progress-text">' + d.done + ' / ' + d.total + ' books · ' + d.hits.length + ' matches</span></div>' +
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
      box.innerHTML = '<div class="empty"><b>No full-text matches' + (d.running ? ' yet' : '') + '</b>' + (d.running ? 'Results will appear here when the scan finishes.' : 'No page contains “' + esc(d.query) + '”. Check the spelling or try a shorter word.') + '</div>';
      return;
    }
    box.innerHTML = '<div class="section-head"><h2>Page text results</h2><span class="result-count">' + hits.length + ' match' + (hits.length === 1 ? '' : 'es') + ' in ' + d.booksHit.size + ' book' + (d.booksHit.size === 1 ? '' : 's') + '</span></div>' +
      '<div class="result-list">' + hits.map(function (h) {
        return '<a class="result-item" href="#/book/' + encodeURIComponent(h.id) + '?page=' + encodeURIComponent(h.page) + '">' +
          '<h3>' + esc(h.title) + '</h3>' +
          '<div class="res-meta"><span class="badge green">Page ' + esc(h.page) + '</span><span class="muted">' + esc(h.author || '') + '</span></div>' +
          '<div class="snippet">' + h.snippetHtml + '</div>' +
          '</a>';
      }).join('') + '</div>';
  }

  async function startDeepSearch() {
    var q = (state.searchQuery || '').trim();
    if (!q) { toast('Type a search word first.', 'error'); return; }
    var nq = norm(q);
    if (nq.length < 2) { toast('Type at least 2 characters for full text search.', 'error'); return; }
    if (state.deep.running) return;
    var d = state.deep = {
      running: true, cancel: false, query: q, nq: nq, done: 0, total: BOOKS.length,
      hits: [], booksHit: new Set(), limitHit: false, cancelled: false, elapsed: 0, hasRun: true,
      startedAt: Date.now()
    };
    renderDeepArea();
    renderDeepResults();
    for (var i = 0; i < BOOKS.length; i++) {
      if (d.cancel) break;
      if (d.hits.length >= 300) { d.limitHit = true; break; }
      var meta = BOOKS[i];
      try {
        var book = await loadBook(meta.id, { cache: false });
        if (d.cancel) break;
        var pages = book.pages || [];
        for (var p = 0; p < pages.length; p++) {
          var text = cleanText(pages[p].text);
          if (!text) continue;
          if (norm(text).indexOf(nq) !== -1) {
            d.booksHit.add(meta.id);
            d.hits.push({
              id: meta.id, title: book.title || meta.title, author: book.author || meta.author,
              page: pages[p].page, snippetHtml: makeSnippet(text, q, 95)
            });
            if (d.hits.length >= 300) { d.limitHit = true; break; }
          }
        }
      } catch (err) {
        // Skip a failed book file and continue.
      }
      d.done = i + 1;
      if (i % 4 === 0 || i === BOOKS.length - 1) {
        updateDeepProgress();
        if (d.hits.length && i % 20 === 0) renderDeepResults();
        await new Promise(function (r) { setTimeout(r, 0); });
      }
    }
    d.done = Math.min(d.done || 0, d.total);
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
    if (fill) fill.style.width = (d.total ? Math.round((d.done / d.total) * 100) : 0) + '%';
    if (txt) txt.textContent = d.done + ' / ' + d.total + ' books · ' + d.hits.length + ' matches';
  }

  // ---------- BOOK READER ----------
  async function renderBook(route, seq) {
    var id = String(route.id || '');
    var meta = BOOK_BY_ID.get(id);
    if (!meta) {
      $('#view').innerHTML = '<div class="wrap"><div class="empty"><b>Book not found</b>This book ID is not in the dataset. <a class="btn btn-sm" href="#/library">Back to library</a></div></div>';
      return;
    }
    $('#view').innerHTML = '<div class="wrap"><div class="loading"><span class="spinner"></span> Loading book…</div></div>';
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
    var nq = norm(q);
    var matches = [];
    var total = 0;
    (book.pages || []).forEach(function (p, i) {
      var text = cleanText(p.text);
      var nt = norm(text);
      var count = 0, pos = 0;
      while ((pos = nt.indexOf(nq, pos)) !== -1) { count++; pos += nq.length; if (count > 500) break; }
      if (count) {
        total += count;
        matches.push({ index: i, page: p.page, count: count, snippet: makeSnippet(text, q, 80) });
      }
    });
    r.matches = matches;
    if (summary) {
      summary.innerHTML = '<div class="search-summary"><div><b>' + nf(total) + '</b> match' + (total === 1 ? '' : 'es') + ' in ' + nf(matches.length) + ' page' + (matches.length === 1 ? '' : 's') + ' for “' + esc(q) + '”' +
        '<div class="search-hits">' + matches.slice(0, 40).map(function (h) {
          return '<button type="button" class="search-hit" data-act="goto-hit" data-index="' + h.index + '"><span class="hit-pg">Page ' + esc(h.page) + ' · ' + h.count + ' match' + (h.count === 1 ? '' : 'es') + '</span>' + h.snippet + '</button>';
        }).join('') + (matches.length > 40 ? '<div class="muted" style="padding:4px">Showing first 40 pages with matches. Use the arrow keys or TOC to browse.</div>' : '') + '</div></div>' +
        '<button class="btn btn-sm" type="button" data-act="clear-book-search">' + icon('close') + ' Clear</button></div>';
    }
    renderReaderContent();
  }

  function extractQA(book) {
    return getQA(book);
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
        '<div class="page-head"><div><h1>Settings &amp; about</h1><p>Change the theme, reading font and page size. All settings stay in this browser.</p></div></div>' +
        '<div class="stack">' +
          '<div class="panel">' +
            '<h2>' + icon('settings') + ' Appearance &amp; reading</h2>' +
            '<div class="setting-row"><label>Theme<small>Light, dark or follow your device</small></label><div class="seg">' +
              '<button type="button" class="' + (settings.theme === 'light' ? 'on' : '') + '" data-act="set-theme" data-value="light">Light</button>' +
              '<button type="button" class="' + (settings.theme === 'dark' ? 'on' : '') + '" data-act="set-theme" data-value="dark">Dark</button>' +
              '<button type="button" class="' + (settings.theme === 'system' ? 'on' : '') + '" data-act="set-theme" data-value="system">System</button>' +
            '</div></div>' +
            '<div class="setting-row"><label>Reading font<small>Urdu Nastaliq, Naskh, or interface font</small></label><div class="seg">' +
              '<button type="button" class="' + (settings.readerFont === 'nastaliq' ? 'on' : '') + '" data-act="set-reader-font" data-value="nastaliq">Nastaliq</button>' +
              '<button type="button" class="' + (settings.readerFont === 'naskh' ? 'on' : '') + '" data-act="set-reader-font" data-value="naskh">Naskh</button>' +
              '<button type="button" class="' + (settings.readerFont === 'system' ? 'on' : '') + '" data-act="set-reader-font" data-value="system">System</button>' +
            '</div></div>' +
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
      settings.readerFont = el.dataset.value;
      saveSettings();
      $$('[data-act="set-reader-font"]').forEach(function (b) { b.classList.toggle('on', b.dataset.value === settings.readerFont); });
      toast('Reading font updated.', 'ok');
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
