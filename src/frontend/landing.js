// Anubhav landing page: entrances, the hero crossfade, the "try it" block, the moments row.
(function () {
  'use strict';
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.documentElement.classList.add('js');

  /* Entrances: stagger the parts of each section, once. */
  document.querySelectorAll('section, footer').forEach(function (sec) {
    sec.querySelectorAll('[data-reveal]').forEach(function (el, i) { el.style.setProperty('--d', i); });
  });
  var items = document.querySelectorAll('[data-reveal]');
  if (reduce || !('IntersectionObserver' in window)) {
    items.forEach(function (el) { el.classList.add('is-in'); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); }
      });
    }, { rootMargin: '0px 0px 12% 0px' });
    items.forEach(function (el) { io.observe(el); });
    // Safety net: nothing stays hidden.
    setTimeout(function () {
      items.forEach(function (el) {
        var r = el.getBoundingClientRect();
        if (r.top < innerHeight) el.classList.add('is-in');
      });
    }, 1000);
  }

  /* Hero: slow crossfade between three workplaces. */
  var stack = document.querySelector('[data-crossfade]');
  if (stack && !reduce) {
    stack.classList.add('drift');
    var imgs = stack.querySelectorAll('img');
    var idx = 0, timer = null;
    var step = function () {
      imgs[idx].classList.remove('is-on');
      idx = (idx + 1) % imgs.length;
      imgs[idx].classList.add('is-on');
    };
    var start = function () { if (!timer) timer = setInterval(step, 6000); };
    var stop = function () { clearInterval(timer); timer = null; };
    document.addEventListener('visibilitychange', function () { document.hidden ? stop() : start(); });
    start();
  }

  /* Try it: example stories from the real API. */
  var LANG_NAMES = { hi: 'हिन्दी', mr: 'मराठी', kn: 'ಕನ್ನಡ', te: 'తెలుగు', ta: 'தமிழ்', ml: 'മലയാളം', bn: 'বাংলা', gu: 'ગુજરાતી', en: 'English' };
  var TAGS = { part_time: 'Part-time', seated: 'Mostly sitting', wfh: 'Work from home', work_from_home: 'Work from home', no_smartphone: 'No smartphone needed', flexible_hours: 'Flexible hours', low_physical: 'Light work', near_home: 'Near home' };
  var storyEl = document.getElementById('story');
  var list = document.getElementById('matches');
  var status = document.getElementById('try-status');
  var picks = document.querySelectorAll('.pick');
  var fallbackHTML = list ? list.innerHTML : '';
  var fallbackStory = storyEl ? storyEl.textContent : '';
  var cache = {};

  function el(tag, cls, text, lang) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    if (lang) n.lang = lang;
    return n;
  }
  function guessLang(s) {
    if (/[ऀ-ॿ]/.test(s)) return 'hi';
    if (/[ಀ-೿]/.test(s)) return 'kn';
    if (/[஀-௿]/.test(s)) return 'ta';
    if (/[ঀ-৿]/.test(s)) return 'bn';
    if (/[ఀ-౿]/.test(s)) return 'te';
    if (/[ഀ-ൿ]/.test(s)) return 'ml';
    if (/[઀-૿]/.test(s)) return 'gu';
    return 'en';
  }
  function render(results) {
    list.innerHTML = '';
    results.slice(0, 3).forEach(function (r, i) {
      var li = el('li', 'match');
      li.style.setProperty('--i', i);
      li.appendChild(el('h3', 'match-title', r.title, r.language));
      var meta = el('p', 'match-meta');
      var chip = el('span', 'chip chip-' + r.language, LANG_NAMES[r.language] || r.language, r.language === 'en' ? null : r.language);
      meta.appendChild(chip);
      meta.appendChild(document.createTextNode(' ' + [r.city, r.pay_text].filter(Boolean).join(' · ')));
      li.appendChild(meta);
      var ev = (r.evidence || [])[0];
      if (ev) {
        var pair = el('div', 'pair');
        var you = el('p', 'pair-you');
        you.appendChild(el('span', null, '\u201C' + ev.you_said + '\u201D', guessLang(ev.you_said)));
        var job = el('p', 'pair-job');
        job.appendChild(el('span', 'pair-label', '\u2713 The job asks for: '));
        job.appendChild(el('span', null, ev.job_needs, guessLang(ev.job_needs)));
        pair.appendChild(you); pair.appendChild(job);
        li.appendChild(pair);
      }
      if (r.scam) li.appendChild(el('p', 'scam-note', 'Warning: this looks like a fake job. Never pay to get work.'));
      list.appendChild(li);
    });
  }
  function shorten(s) {
    var parts = s.match(/[^।.!?]+[।.!?]?/g) || [s];
    var out = parts.slice(0, 2).join('').trim();
    return out.length < s.trim().length ? out + ' …' : out;
  }
  function fallback() {
    storyEl.lang = 'hi';
    storyEl.textContent = fallbackStory;
    list.innerHTML = fallbackHTML;
    status.textContent = 'Showing a saved example.';
  }
  function getJSON(url, opts) {
    var ctrl = 'AbortController' in window ? new AbortController() : null;
    var t = ctrl ? setTimeout(function () { ctrl.abort(); }, 15000) : null;
    return fetch(url, Object.assign({ signal: ctrl && ctrl.signal }, opts || {})).then(function (res) {
      clearTimeout(t);
      if (!res.ok) throw new Error(res.status);
      return res.json();
    });
  }
  function run(lang) {
    picks.forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.lang === lang)); });
    list.classList.add('is-loading');
    status.textContent = 'Finding jobs…';
    var p = cache[lang] || (cache[lang] = getJSON('/api/examples?lang=' + lang).then(function (ex) {
      var story = ex && ex[0] && ex[0].story;
      if (!story) throw new Error('no example');
      return getJSON('/api/search', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: story, k: 3 })
      }).then(function (data) { return { story: story, results: data.results || [] }; });
    }));
    p.then(function (d) {
      if (!d.results.length) throw new Error('empty');
      storyEl.lang = lang;
      storyEl.textContent = shorten(d.story);
      render(d.results);
      list.classList.remove('is-loading');
      status.textContent = 'Showing ' + Math.min(3, d.results.length) + ' matching jobs.';
    }).catch(function () {
      delete cache[lang];
      list.classList.remove('is-loading');
      fallback();
    });
  }
  picks.forEach(function (b) { b.addEventListener('click', function () { run(b.dataset.lang); }); });
  if (list) run('hi');

})();
