// Anubhav frontend: vanilla JS, no build step.
// No speech, translation or other AI APIs are used here: Param 2 Embedding (server side) is the only model.
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} },
  };

  const ICON = {
    back: '<path d="M15 5l-7 7 7 7"/>',
    home: '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    chair: '<path d="M7 3v9h10V3M5 12h14M7 12v9M17 12v9"/>',
    feather: '<path d="M20 4C10 4 6 10 6 18M6 18l4-4M14 8l-4 4"/>',
    phoneoff: '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M3 3l18 18"/>',
    pin: '<path d="M12 21s-7-6.5-7-12a7 7 0 0 1 14 0c0 5.5-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
    flex: '<path d="M4 12a8 8 0 0 1 14-5M20 12a8 8 0 0 1-14 5M18 3v4h-4M6 21v-4h4"/>',
    warn: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.5"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
    call: '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/>',
    star: '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.5 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
    starfill: '<path fill="currentColor" d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.5 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
    check: '<path d="M4 12l5 5L20 6"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    dot: '<circle cx="12" cy="12" r="2.5"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    link: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  };
  const icon = (n) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[n]}</svg>`;
  const TAG_ICON = { part_time: "clock", flexible_hours: "flex", work_from_home: "home", seated: "chair", low_physical: "feather", no_smartphone: "phoneoff", near_home: "pin" };
  const CITIES = ["Bengaluru", "Mumbai", "Pune", "Delhi", "Gurugram", "Noida", "Chennai", "Kolkata", "Hyderabad", "Lucknow", "Jaipur", "Mysuru", "Ahmedabad", "Kochi", "Nagpur", "Coimbatore"];

  let lang = store.get("lang", null) || "en";
  let scale = store.get("scale", 1);
  let lastQuery = store.get("lastQuery", { text: "", prefs: {} });
  let lastResults = null;
  let me = null; // signed-in user (optional); null = guest
  const T = (k, vars) => {
    let s = (I18N[lang] && I18N[lang][k]) ?? I18N.en[k] ?? k;
    if (vars) for (const [a, b] of Object.entries(vars)) s = s.replace(`{${a}}`, b);
    return s;
  };
  const tagLabel = (t) => (I18N[lang]?.tags?.[t]) || I18N.en.tags[t] || t;

  function applyScale() { document.documentElement.style.setProperty("--scale", scale); store.set("scale", scale); }
  Site.onLang((l) => { lang = l; route(); });

  async function api(path, body) {
    const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
    if (!r.ok) { let d = ""; try { d = (await r.json()).detail; } catch {} const e = new Error(d || r.statusText); e.status = r.status; throw e; }
    return r.json();
  }
  function status(msg) { const s = $("#status"); if (!msg) { s.hidden = true; return; } s.hidden = false; s.textContent = msg; }

  // ---------- routing ----------
  const SCREENS = ["welcome", "about", "results", "browse", "detail", "saved", "employer", "how", "signin", "account"];
  const NAV = [["about", "nav_find"], ["saved", "saved_link"], ["employer", "for_employers"]];
  const NAV_KEY = { about: "find", results: "find", detail: "find", browse: "browse", saved: "saved", employer: "employer", signin: "account", account: "account" };
  function renderNav(active) {
    Site.setUser(me ? me.name : null);
    Site.setActive(NAV_KEY[active] || null);
  }
  function show(name) {
    for (const s of SCREENS) $(`#s-${s}`).hidden = s !== name;
    document.documentElement.lang = lang;
    renderNav(name);
    window.scrollTo(0, 0);
    $("#main").focus({ preventScroll: true });
  }
  function route() {
    const [name, arg] = location.hash.replace(/^#/, "").split("/");
    const r = { welcome: renderAbout, about: renderAbout, results: renderResults, browse: renderBrowse, job: renderDetail, saved: renderSaved, employer: renderEmployer, how: renderHow, signin: renderSignin, account: renderAccount }[name] || renderAbout;
    r(arg);
  }
  window.addEventListener("hashchange", route);
  const backBtn = (to) => `<a class="btn btn-back" href="${to || "javascript:history.back()"}">${icon("back")} ${esc(T("back"))}</a>`;
  const stepsBar = (n) => `<ol class="steps-bar">${["st1", "st2", "st3"].map((k, i) => `<li ${i + 1 === n ? 'aria-current="step"' : ""} class="${i + 1 < n ? "done" : ""}"><span class="num" aria-hidden="true">${i + 1 < n ? icon("check") : i + 1}</span><span>${esc(T(k))}</span></li>`).join("")}</ol>`;
  const langChip = (l) => `<span class="chip lang lang-${l}" lang="${l}">${esc(LANG_NAMES[l] || l)}</span>`;

  // signature element: your words <-> the job's words
  function highlight(a, b) {
    const words = new Set(b.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter((w) => w.length > 3));
    return esc(a).replace(/[\p{L}\p{M}\p{N}]+/gu, (w) => words.has(w.toLowerCase()) ? `<mark>${w}</mark>` : w);
  }
  function pairsHTML(pairs, youLang, jobLang) {
    return `<ul class="pairs">${pairs.map((p) => `<li class="pair">
      <p class="you"><span class="sr-only">${esc(T("your_words"))}: </span><span lang="${youLang || ""}">“${esc(p.you_said)}”</span></p>
      <p class="job">${icon("check")}<span><span class="who">${esc(T("job_asks"))}:</span> <span lang="${jobLang}">${esc(p.job_needs)}</span></span></p>
    </li>`).join("")}</ul>`;
  }

  // ---------- 1. welcome ----------
  const PREVIEW = {
    title: "Railway retiree for ticket and parcel counter audit", city: "Kolkata", pay: "₹16,000/month",
    pairs: [
      { you_said: "मैंने 30 साल स्टेशन पर स्टाफ और टिकट का हिसाब संभाला", job_needs: "Train counter staff on railway rules" },
      { you_said: "हर शिफ्ट में 25-30 लोगों का स्टाफ, उनकी ड्यूटी रोस्टर और रोज़ की नकदी का मिलान", job_needs: "Audit daily cash and booking registers" },
    ],
  };
  function renderWelcome() {
    const [h1, ...rest] = T("tagline").split(/(?<=[.।])\s+/);
    $("#s-welcome").innerHTML = `
      <div class="welcome">
        <div>
          <h1>${esc(h1)}</h1>
          <p class="lede">${esc(rest.join(" "))}</p>
          <h2>${esc(T("choose_lang"))}</h2>
          <div class="lang-grid">${LANGS.map((l) => `<button data-l="${l.code}"><span lang="${l.code}">${esc(l.name)}</span>${l.code !== "en" ? `<span class="en">${{ hi: "Hindi", kn: "Kannada", ta: "Tamil", mr: "Marathi", bn: "Bengali" }[l.code] || ""}</span>` : ""}</button>`).join("")}</div>
        </div>
        <div class="preview" data-ui aria-label="${esc(T("preview_cap"))}">
          <p class="cap">${esc(T("preview_cap"))}</p>
          <div class="head" style="display:grid;gap:6px;margin-bottom:16px">
            <div class="chips">${langChip("en")}<span class="chip tag">${icon("clock")} ${esc(tagLabel("part_time"))}</span><span class="chip tag">${icon("chair")} ${esc(tagLabel("seated"))}</span></div>
            <h3 lang="en">${esc(PREVIEW.title)}</h3>
            <div class="facts"><span><span class="pay">${PREVIEW.pay}</span> · ${PREVIEW.city}</span></div>
          </div>
          ${pairsHTML(PREVIEW.pairs, "hi", "en")}
        </div>
      </div>`;
    $("#s-welcome").querySelectorAll("[data-l]").forEach((b) => b.onclick = () => { lang = b.dataset.l; store.set("lang", lang); location.hash = "#about"; });
    show("welcome");
  }

  // ---------- 2. about ----------
  let examples = [];
  async function renderAbout() {
    if (me && me.profile?.story && !lastQuery.text) lastQuery = { text: me.profile.story, prefs: me.profile.prefs || {} };
    const p = lastQuery.prefs || {};
    const tg = (k, ic) => `<button type="button" class="toggle" data-k="${k}" aria-pressed="${!!p[k]}">${icon(ic)}<span>${esc(T(k))}</span><span class="tick" aria-hidden="true">${icon("check")}</span></button>`;
    $("#s-about").innerHTML = `
      <div class="flow">
        ${stepsBar(1)}
        <h1>${esc(T("about_title"))}</h1>
        <section class="panel">
          <h2>${esc(T("s_story_h"))}</h2>
          <label class="lead-label" for="story">${esc(T("about_prompt"))}</label>
          <textarea id="story" rows="7">${esc(lastQuery.text)}</textarea>
          <div class="ex-row"><span class="hint">${esc(T("examples"))}</span><div class="ex-chips" id="ex"></div></div>
        </section>
        <section class="panel">
          <h2>${esc(T("s_prefs_h"))}</h2>
          <div class="toggles" role="group" aria-label="${esc(T("s_prefs_h"))}">${tg("part_time", "clock")}${tg("seated", "chair")}${tg("wfh", "home")}</div>
          <label class="big" for="city" style="margin-top:22px">${esc(T("city"))}</label>
          <div class="combo">
            <input type="text" id="city" value="${esc(p.city || "")}" placeholder="${esc(T("any_city"))}" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="city-list">
            <ul id="city-list" class="combo-list" role="listbox" hidden></ul>
          </div>
        </section>
        <button class="btn-primary go" id="go">${icon("search")} ${esc(T("find"))}</button>
      </div>`;
    $("#s-about").querySelectorAll(".toggle").forEach((b) => b.onclick = () => b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true"));
    $("#go").onclick = doSearch;
    cityCombo($("#city"), $("#city-list"));
    show("about");
    try { examples = await api(`/api/examples?lang=${lang}`); } catch { examples = []; }
    $("#ex").innerHTML = examples.map((e, i) => `<button type="button" data-i="${i}">${langChip(e.language)}<span lang="${e.language}">${esc(e.story.split(/[.।,]/)[0].slice(0, 48).replace(/\s+\S*$/, ""))}…</span></button>`).join("");
    $("#ex").querySelectorAll("button").forEach((b) => b.onclick = () => { $("#story").value = examples[+b.dataset.i].story; $("#story").focus(); });
  }

  // city picker: type, then tap one of at most 6 suggestions (the native dropdown is unreadable on some screens)
  function cityCombo(input, list) {
    let opts = [], active = -1;
    const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); active = -1; };
    const pick = (c) => { input.value = c; close(); };
    const paint = () => {
      list.innerHTML = opts.map((c, i) => `<li role="option" id="city-o${i}" aria-selected="${i === active}">${esc(c)}</li>`).join("");
      list.querySelectorAll("li").forEach((li, i) => li.onmousedown = (e) => { e.preventDefault(); pick(opts[i]); });
      input.setAttribute("aria-activedescendant", active >= 0 ? `city-o${active}` : "");
    };
    const open = () => {
      const q = input.value.trim().toLowerCase();
      opts = CITIES.filter((c) => c.toLowerCase().startsWith(q)).concat(CITIES.filter((c) => !c.toLowerCase().startsWith(q) && c.toLowerCase().includes(q))).slice(0, 6);
      if (q && opts.length === 1 && opts[0].toLowerCase() === q) opts = [];
      list.hidden = !opts.length; input.setAttribute("aria-expanded", String(!!opts.length)); active = -1; paint();
    };
    input.oninput = open; input.onfocus = open; input.onblur = () => setTimeout(close, 120);
    input.onkeydown = (e) => {
      if (list.hidden) return;
      if (e.key === "ArrowDown") { active = (active + 1) % opts.length; paint(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { active = (active - 1 + opts.length) % opts.length; paint(); e.preventDefault(); }
      else if (e.key === "Enter" && active >= 0) { pick(opts[active]); e.preventDefault(); }
      else if (e.key === "Escape") close();
    };
  }

  async function doSearch() {
    const text = $("#story").value.trim();
    if (!text) { status(T("empty_text")); $("#story").focus(); return; }
    const typed = $("#city").value.trim();
    const prefs = { city: CITIES.find((c) => c.toLowerCase() === typed.toLowerCase()) || typed || null };
    $("#s-about").querySelectorAll(".toggle").forEach((b) => prefs[b.dataset.k] = b.getAttribute("aria-pressed") === "true");
    lastQuery = { text, prefs }; store.set("lastQuery", lastQuery);
    status(T("searching")); $("#go").disabled = true;
    try {
      lastResults = await api("/api/search", { text, lang_ui: lang, prefs, k: 12 });
      if (me && me.role !== "employer") me.profile = { story: text, prefs, lang };
      status(null); location.hash = "#results";
    } catch (e) {
      status(e.status === 503 ? T("waking") : e.status === 409 ? T("offline") : e.message);
    } finally { const g = $("#go"); if (g) g.disabled = false; }
  }

  // ---------- 3. results ----------
  const saved = () => me ? Object.fromEntries((me.saved || []).map((j) => [j.id, j])) : store.get("saved", {});
  const saveLabel = (on) => `${icon(on ? "starfill" : "star")} ${esc(on ? T("saved") : T("save"))}`;
  function toggleSave(job, btn) {
    const s = saved();
    const slim = { ...job }; delete slim.scores;
    if (s[job.id]) delete s[job.id]; else s[job.id] = slim;
    if (me) {
      me.saved = Object.values(s);
      (s[job.id] ? api("/api/me/saved", { job: slim }) : fetch(`/api/me/saved/${job.id}`, { method: "DELETE" })).catch(() => {});
    } else store.set("saved", s);
    btn.innerHTML = saveLabel(!!s[job.id]);
    btn.setAttribute("aria-pressed", !!s[job.id]);
  }
  const tagChips = (tags) => `<div class="chips">${tags.map((t) => `<span class="chip tag">${icon(TAG_ICON[t] || "dot")} ${esc(tagLabel(t))}</span>`).join("")}</div>`;
  const phoneFor = (j) => "+91" + (9000000000 + (parseInt(j.id.slice(1), 10) * 7919) % 99999999);
  // the script of what the person wrote decides which language their words are tagged with
  function scriptLang(t) {
    const tests = [["hi", /[ऀ-ॿ]/], ["bn", /[ঀ-৿]/], ["gu", /[઀-૿]/], ["ta", /[஀-௿]/], ["te", /[ఀ-౿]/], ["kn", /[ಀ-೿]/], ["ml", /[ഀ-ൿ]/]];
    for (const [l, re] of tests) if (re.test(t)) return l === "hi" && lang === "mr" ? "mr" : l;
    return "en";
  }
  const queryLang = () => scriptLang(lastQuery.text || "");

  function jobCard(j, opts) {
    const browse = opts && opts.browse;
    const isSaved = !!saved()[j.id];
    const ev = j.evidence || [];
    return `<article class="card" aria-labelledby="t-${j.id}">
      <div class="chips">${langChip(j.language)}${(j.tags || []).slice(0, 3).map((t) => `<span class="chip tag">${icon(TAG_ICON[t] || "dot")} ${esc(tagLabel(t))}</span>`).join("")}</div>
      <h3 id="t-${j.id}" lang="${j.language}"><a href="#job/${j.id}">${esc(j.title)}</a></h3>
      <p class="sub"><span lang="${j.language}">${esc(j.employer)}</span> <span class="dot-sep" aria-hidden="true">·</span> ${icon("pin")} ${esc(j.city)}</p>
      <p class="money"><span class="pay" lang="${j.language}">${esc(j.pay_text)}</span> <span class="dim" lang="${j.language}">${esc(j.hours_text)}</span></p>
      ${j.age_biased ? `<div class="note">${icon("info")}<div>${esc(T("age"))}${j.age_phrase ? ` <span lang="${j.language}">“${esc(j.age_phrase)}”</span>` : ""}</div></div>` : ""}
      ${ev.length ? `<div class="why"><h4>${esc(T("why"))}</h4>${pairsHTML(ev.slice(0, 1), queryLang(), j.language)}
        ${ev.length > 1 ? `<a class="more" href="#job/${j.id}">${esc(T("more_reasons", { n: ev.length - 1 }).replace(ev.length === 2 && lang === "en" ? "reasons" : "\u0000", "reason"))} ${icon("arrow")}</a>` : ""}</div>`
        : browse ? "" : `<p class="hint">${esc(T("general_fit"))}</p>`}
      <div class="actions">
        <a class="btn btn-call" href="tel:${phoneFor(j)}">${icon("call")} ${esc(T("call"))}</a>
        <button class="btn-quiet save" data-id="${j.id}" aria-pressed="${isSaved}">${saveLabel(isSaved)}</button>
        <a class="btn btn-plain" href="#job/${j.id}">${esc(T("details"))}</a>
      </div>
    </article>`;
  }
  function scamRow(j) {
    return `<article class="scam-row" aria-labelledby="t-${j.id}">
      <div class="chips">${langChip(j.language)}</div>
      <h3 id="t-${j.id}" lang="${j.language}">${esc(j.title)}</h3>
      <p class="sub" lang="${j.language}">${esc(j.city)} · ${esc(j.pay_text)}</p>
      <p class="reason">${icon("warn")} <span>${esc((j.scam_reasons || []).join("; ") || T("scam"))}</span></p>
      <a class="btn btn-plain" href="#job/${j.id}">${esc(T("details"))}</a>
    </article>`;
  }
  function bindCards(root, list) {
    root.querySelectorAll("button.save").forEach((b) => b.onclick = () => toggleSave(list.find((j) => j.id === b.dataset.id), b));
  }

  const FIRST = 6;
  function renderResults() {
    if (!lastResults) { location.hash = "#about"; return; }
    const res = lastResults.results;
    const good = res.filter((j) => !j.scam), scams = res.filter((j) => j.scam);
    const ql = queryLang();
    const other = good.filter((j) => j.language !== ql).length;
    const pf = lastQuery.prefs || {};
    const prefChips = [pf.part_time && T("part_time"), pf.seated && T("seated"), pf.wfh && T("wfh"), pf.city || T("any_place")].filter(Boolean);
    const story = lastQuery.text || "";
    $("#s-results").innerHTML = `${stepsBar(2)}
      <div class="results">
        <aside class="summary">
          <h2>${esc(T("searched_with"))}</h2>
          <p class="quote" lang="${ql}">${esc(story.length > 200 ? story.slice(0, 200) + "…" : story)}</p>
          <div class="chips">${prefChips.map((c) => `<span class="chip tag">${esc(c)}</span>`).join("")}</div>
          <a class="btn btn-quiet" href="#about" style="width:100%;margin-top:18px">${icon("edit")} ${esc(T("change"))}</a>
        </aside>
        <div class="list">
          <h1>${esc(T("found", { n: good.length }))}</h1>
          ${other ? `<p class="finding">${esc(T("finding_other", { n: other }))}</p>` : ""}
          <div class="cards">${good.map((j, i) => i < FIRST ? jobCard(j) : `<div class="later" hidden>${jobCard(j)}</div>`).join("")}</div>
          ${good.length > FIRST ? `<button class="btn-quiet more-btn" id="more">${esc(T("show_more", { n: good.length - FIRST }))}</button>` : ""}
          ${scams.length ? `<section class="scams" aria-labelledby="scam-h">
            <h2 id="scam-h">${icon("warn")} ${esc(T("scam_h"))}</h2>
            <p>${esc(T("scam_sub"))}</p>
            ${scams.map(scamRow).join("")}
          </section>` : ""}
        </div>
      </div>`;
    const m = $("#more");
    if (m) m.onclick = () => { $("#s-results").querySelectorAll(".later").forEach((x) => x.hidden = false); m.remove(); };
    bindCards($("#s-results"), res);
    show("results");
  }

  // ---------- browse: every job, plain filters (no model call) ----------
  let allJobs = null, bShown = 20;
  const bf = { q: "", lang: "", city: "", tags: [] };
  const BROWSE_TAGS = [["part_time", "clock"], ["seated", "chair"], ["work_from_home", "home"], ["no_smartphone", "phoneoff"]];
  async function renderBrowse() {
    $("#s-browse").innerHTML = `<p class="hint">${esc(T("searching"))}</p>`;
    show("browse");
    if (!allJobs) { try { allJobs = await api("/api/jobs"); } catch (e) { $("#s-browse").innerHTML = `<p>${esc(e.message)}</p>`; return; } }
    const langs = [...new Set(allJobs.map((j) => j.language))];
    $("#s-browse").innerHTML = `
      <div class="results">
        <aside class="summary filters" aria-label="Filters">
          <label class="big" for="bq">${esc(T("word"))}</label>
          <input type="text" id="bq" value="${esc(bf.q)}" placeholder="GST, tuition, tailoring…">
          <label class="big" for="bcity">${esc(T("city"))}</label>
          <div class="combo"><input type="text" id="bcity" value="${esc(bf.city)}" placeholder="${esc(T("any_city"))}" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="bcity-list"><ul id="bcity-list" class="combo-list" role="listbox" hidden></ul></div>
          <p class="big">${esc(T("s_prefs_h"))}</p>
          <div class="toggles col">${BROWSE_TAGS.map(([t, ic]) => `<button type="button" class="toggle" data-tag="${t}" aria-pressed="${bf.tags.includes(t)}">${icon(ic)}<span>${esc(tagLabel(t))}</span><span class="tick" aria-hidden="true">${icon("check")}</span></button>`).join("")}</div>
          <p class="big">${esc(T("lang_h"))}</p>
          <div class="ex-chips">${["", ...langs].map((l) => `<button type="button" class="lang-pick" data-l="${l}" aria-pressed="${bf.lang === l}">${l ? `<span lang="${l}">${esc(LANG_NAMES[l] || l)}</span>` : esc(T("any_lang"))}</button>`).join("")}</div>
          <button class="btn-quiet" id="bclear" style="width:100%;margin-top:20px">${esc(T("clear"))}</button>
        </aside>
        <div class="list">
          <h1>${esc(T("browse_title"))}</h1>
          <p class="finding">${esc(T("browse_lead"))}</p>
          <a class="btn btn-primary" href="#about" style="margin-bottom:28px">${icon("search")} ${esc(T("find_for_me"))}</a>
          <div id="blist"></div>
        </div>
      </div>`;
    const upd = () => { bShown = 20; paintBrowse(); };
    let t = null;
    $("#bq").oninput = (e) => { bf.q = e.target.value; clearTimeout(t); t = setTimeout(upd, 250); };
    const bc = $("#bcity");
    cityCombo(bc, $("#bcity-list"));
    bc.addEventListener("input", () => { bf.city = bc.value; clearTimeout(t); t = setTimeout(upd, 250); });
    $("#bcity-list").addEventListener("mousedown", () => setTimeout(() => { bf.city = bc.value; upd(); }, 0));
    $("#s-browse").querySelectorAll("[data-tag]").forEach((b) => b.onclick = () => {
      const on = b.getAttribute("aria-pressed") !== "true"; b.setAttribute("aria-pressed", on);
      bf.tags = on ? [...bf.tags, b.dataset.tag] : bf.tags.filter((x) => x !== b.dataset.tag); upd();
    });
    $("#s-browse").querySelectorAll(".lang-pick").forEach((b) => b.onclick = () => {
      bf.lang = b.dataset.l; $("#s-browse").querySelectorAll(".lang-pick").forEach((x) => x.setAttribute("aria-pressed", x === b)); upd();
    });
    $("#bclear").onclick = () => { Object.assign(bf, { q: "", lang: "", city: "", tags: [] }); renderBrowse(); };
    paintBrowse();
  }
  function paintBrowse() {
    const q = bf.q.trim().toLowerCase(), city = bf.city.trim().toLowerCase();
    const hit = allJobs.filter((j) => (!bf.lang || j.language === bf.lang)
      && (!city || (j.city || "").toLowerCase().includes(city))
      && bf.tags.every((t) => (j.tags || []).includes(t))
      && (!q || `${j.title} ${j.employer} ${j.description} ${j.city}`.toLowerCase().includes(q)));
    const good = hit.filter((j) => !j.scam), scams = hit.filter((j) => j.scam);
    $("#blist").innerHTML = `<p class="count" aria-live="polite"><b>${esc(T("n_jobs", { n: good.length }))}</b></p>
      ${good.length ? `<div class="cards">${good.slice(0, bShown).map((j) => jobCard(j, { browse: true })).join("")}</div>` : `<div class="panel"><p>${esc(T("no_jobs"))}</p></div>`}
      ${good.length > bShown ? `<button class="btn-quiet more-btn" id="bmore">${esc(T("show_more", { n: Math.min(20, good.length - bShown) }))}</button>` : ""}
      ${scams.length ? `<section class="scams"><h2>${icon("warn")} ${esc(T("scam_h"))}</h2><p>${esc(T("scam_sub"))}</p>${scams.map(scamRow).join("")}</section>` : ""}`;
    const m = $("#bmore"); if (m) m.onclick = () => { bShown += 20; paintBrowse(); };
    bindCards($("#blist"), hit);
  }

  // ---------- 4. detail ----------
  async function renderDetail(id) {
    show("detail");
    let j = lastResults?.results.find((x) => x.id === id);
    let full;
    try { full = await api(`/api/jobs/${id}`); } catch { full = j || saved()[id]; }
    if (!full) { $("#s-detail").innerHTML = backBtn(); return; }
    j = { ...full, ...(j || {}) };
    const hitIdx = new Map((j.evidence || []).map((p) => [p.req_index, p]));
    $("#s-detail").innerHTML = `${lastResults?.results.some((x) => x.id === id) ? stepsBar(3) : ""}${backBtn()}
      <div class="detail">
        <div class="panel">
          ${j.scam ? `<div class="warn" role="alert" style="margin-bottom:18px">${icon("warn")}<div>${esc(T("scam"))}</div></div>` : ""}
          <div class="chips">${langChip(j.language)}</div>
          <h1 lang="${j.language}" style="margin-top:10px">${esc(j.title)}</h1>
          <p lang="${j.language}">${esc(j.description)}</p>
          ${(j.evidence || []).length ? `<h2 style="margin-top:24px">${esc(T("why"))}</h2>${pairsHTML(j.evidence, queryLang(), j.language)}` : ""}
          <h2 style="margin-top:24px">${esc(T("requirements"))}</h2>
          <ul class="req-list">${j.requirements.map((r, i) => {
            const h = hitIdx.get(i);
            return `<li class="${h ? "hit" : ""}">${icon(h ? "check" : "dot")}<span lang="${j.language}">${esc(r)}</span>${h ? `<small>${esc(T("matched_req"))}: “${esc(h.you_said)}”</small>` : ""}</li>`;
          }).join("")}</ul>
        </div>
        <div class="panel">
          <div class="facts" style="gap:6px">
            <span lang="${j.language}" style="font-weight:600">${esc(j.employer)}</span>
            <span>${icon("pin")} ${esc(j.city)}${j.state && j.state !== "—" ? `, ${esc(j.state)}` : ""}</span>
            <span class="pay" lang="${j.language}" style="font-size:1.4rem">${esc(j.pay_text)}</span>
            <span class="dim" lang="${j.language}">${esc(j.hours_text)}</span>
          </div>
          ${tagChips(j.tags || [])}
          ${j.age_biased ? `<div class="note" style="margin-top:14px">${icon("info")}<div>${esc(T("age"))}</div></div>` : ""}
          <div class="actions" style="margin-top:18px">
            ${j.scam ? "" : `<a class="btn btn-call" href="tel:${phoneFor(j)}">${icon("call")} ${esc(T("call"))}</a>`}
            <button class="btn-quiet save" data-id="${j.id}" aria-pressed="${!!saved()[j.id]}">${saveLabel(!!saved()[j.id])}</button>
          </div>
          <p class="hint" style="margin-top:18px">${esc(T("safety"))}</p>
          ${j.scores ? `<details class="debug"><summary>${esc(T("how_matched"))}</summary><table>
            <tr><td>Cosine similarity (Param 2)</td><td>${j.scores.raw_cosine.toFixed(3)}</td></tr>
            <tr><td>Minus the "matches everyone" correction</td><td>−${j.scores.hub_prior.toFixed(3)}</td></tr>
            <tr><td>Preference bonus</td><td>+${j.scores.bonus.toFixed(2)}</td></tr>
            <tr><td>Age-bias penalty</td><td>${j.age_biased ? "−0.15" : "0"}</td></tr>
            <tr><td>Scam penalty</td><td>${j.scam ? "−0.30" : "0"}</td></tr>
            <tr><td><b>Final score</b></td><td><b>${j.scores.final.toFixed(3)}</b></td></tr>
            ${(j.evidence || []).map((p) => `<tr><td>Evidence pair similarity</td><td>${p.sim.toFixed(3)}</td></tr>`).join("")}
          </table><p class="hint">${lastResults?.model_calls ? `${lastResults.model_calls} Param 2 call(s)` : "Answered from cache, no new Param 2 call"} · ${lastResults?.latency_ms ?? "–"} ms</p></details>` : ""}
        </div>
      </div>`;
    bindCards($("#s-detail"), [j]);
  }

  // ---------- 5. saved ----------
  function renderSaved() {
    const list = Object.values(saved());
    $("#s-saved").innerHTML = `<h1>${esc(T("saved_title"))}</h1>
      ${list.length ? `<div class="cards">${list.map((j) => jobCard(j, 0)).join("")}</div>` : `<div class="panel"><p>${esc(T("saved_empty"))}</p><a class="btn btn-primary" href="#about">${icon("search")} ${esc(T("find"))}</a></div>`}`;
    bindCards($("#s-saved"), list);
    show("saved");
  }

  // ---------- 6. employer ----------
  const EMP_EXAMPLE = "Need young energetic candidates below 30 for accounts work in our Pune office. Tally and GST filing, 4 hours a day, desk job.";
  const AVATAR = ["#FCE3DE:#7A2618", "#E6F4D7:#2F5212", "#D5F3F3:#0B4D52", "#DCF1FF:#0A3A80", "#FBE4EC:#7A1A3E"];
  let empTimer = null;
  function renderEmployer() {
    $("#s-employer").innerHTML = `
      <h1>Post a job</h1>
      <div class="two">
        <div class="panel">
          <label class="big" for="jobtext">Describe the work, in any language</label>
          <textarea id="jobtext" rows="8"></textarea>
          <p class="hint" style="margin-top:10px">Anubhav checks the posting as you type and shows experienced people who could do it.</p>
          <div class="examples"><button id="empex"><span>${esc(EMP_EXAMPLE)}</span></button></div>
        </div>
        <div class="panel" id="emp-out" aria-live="polite"><h2>What we notice</h2><p class="hint">Start typing, or tap the example.</p></div>
      </div>`;
    const ta = $("#jobtext");
    ta.oninput = () => { clearTimeout(empTimer); empTimer = setTimeout(analyze, 800); };
    $("#empex").onclick = () => { ta.value = EMP_EXAMPLE; analyze(); };
    show("employer");
  }
  async function analyze() {
    const text = $("#jobtext").value.trim(); const out = $("#emp-out");
    if (text.length < 15) return;
    out.innerHTML = `<h2>What we notice</h2><p class="hint">Checking…</p>`;
    let r;
    try { r = await api("/api/employer/analyze", { job_text: text }); } catch (e) { out.innerHTML = `<h2>What we notice</h2><p>${esc(e.status === 409 ? "This demo is offline. Please use the example posting." : e.message)}</p>`; return; }
    out.innerHTML = `<h2>What we notice</h2>
      ${r.age_biased ? `<div class="warn">${icon("warn")}<div>Age-biased wording: “${esc(r.age_phrase || "asks for younger applicants")}”<span class="why-flag">${esc(r.age_suggestion)}</span></div></div>` : `<div class="ok">${icon("check")} No age-biased wording found.</div>`}
      ${r.scam ? `<div class="warn" style="margin-top:10px">${icon("warn")}<div>This reads like a job scam<span class="why-flag">${esc(r.scam_reasons.join("; ") || "similar to known scam postings")}. Genuine employers never charge applicants.</span></div></div>` : ""}
      <h2 style="margin-top:22px;font-size:1rem">Senior-friendly features found</h2>
      ${r.tags.length ? tagChips(r.tags) : `<p class="hint">None yet. Mention the hours, sitting, or work from home.</p>`}
      <h2 style="margin-top:22px;font-size:1rem">People who could do this</h2>
      ${r.profiles.map((p, i) => { const [bg, ink] = AVATAR[i % AVATAR.length].split(":"); return `<div class="person">
        <div class="who"><span class="avatar" style="background:${bg};color:${ink}" aria-hidden="true">${esc(p.name.trim()[0])}</span>${esc(p.name)}, ${p.age} · ${esc(p.city)} ${langChip(p.language)}</div>
        <p lang="${p.language}" style="margin:0">${esc(p.story.slice(0, 220))}${p.story.length > 220 ? "…" : ""}</p></div>`; }).join("")}
      <h2 style="margin-top:26px">Publish this job</h2>
      ${me?.role === "employer" ? `
        <p class="hint">Published jobs are checked the same way and seniors can find them straight away.</p>
        <label class="big" for="pj-title">Job title</label><input type="text" id="pj-title">
        <div class="two" style="gap:12px;margin-top:12px">
          <div><label class="big" for="pj-city">City</label><input type="text" id="pj-city" value="${esc(me.city || "")}"></div>
          <div><label class="big" for="pj-pay">Pay</label><input type="text" id="pj-pay" placeholder="₹10,000/month"></div>
        </div>
        <label class="big" for="pj-hours" style="margin-top:12px">Hours</label><input type="text" id="pj-hours" placeholder="Mon–Fri, 10 am – 2 pm">
        <button class="btn-primary" id="pj-go" style="width:100%;margin-top:18px">Publish job</button>
        <div id="pj-out" aria-live="polite"></div>`
      : `<p>${me ? "Publishing needs an employer account." : "Create a free employer account to publish this job."}</p>
         <a class="btn btn-primary" href="#signin" style="width:100%">${esc(me ? T("sign_out") : T("create_account"))}</a>`}`;
    const go = $("#pj-go");
    if (go) go.onclick = publishJob;
  }
  async function publishJob() {
    const out = $("#pj-out");
    const body = { title: $("#pj-title").value, description: $("#jobtext").value, city: $("#pj-city").value, pay_text: $("#pj-pay").value, hours_text: $("#pj-hours").value };
    $("#pj-go").disabled = true;
    try {
      const r = await api("/api/employer/jobs", body);
      me.posted = [...(me.posted || []), r.job];
      out.innerHTML = `<div class="ok" style="margin-top:14px">${icon("check")}<div>Published. Seniors can now find “${esc(r.job.title)}”. <a href="#job/${r.job.id}">See it</a></div></div>`;
    } catch (e) { out.innerHTML = `<div class="warn" style="margin-top:14px">${icon("warn")}<div>${esc(e.message)}</div></div>`; }
    finally { $("#pj-go").disabled = false; }
  }

  // ---------- sign in / create account (optional) ----------
  let signMode = "create";
  function renderSignin() {
    if (me) { location.hash = "#account"; return; }
    const create = signMode === "create";
    $("#s-signin").innerHTML = `
      <h1>${esc(create ? T("create_account") : T("sign_in"))}</h1>
      <div class="two">
        <form class="panel" id="authf" novalidate>
          ${create ? `<label class="big" for="a-name">${esc(T("your_name"))}</label><input type="text" id="a-name" autocomplete="name" required>` : ""}
          <label class="big" for="a-phone" style="margin-top:14px">${esc(T("phone"))}</label>
          <input type="text" id="a-phone" inputmode="numeric" autocomplete="tel" placeholder="98765 43210" required>
          <label class="big" for="a-pin" style="margin-top:14px">${esc(T("pin"))}</label>
          <input type="text" id="a-pin" inputmode="numeric" maxlength="4" autocomplete="${create ? "new-password" : "current-password"}" style="-webkit-text-security:disc;letter-spacing:.4em" aria-describedby="pin-hint" required>
          ${create ? `<p class="hint" id="pin-hint" style="margin-top:6px">${esc(T("pin_hint"))}</p>
            <div class="prefs" role="radiogroup" aria-label="Account type" style="margin-top:10px">
              <button type="button" class="switch" role="radio" data-role="seeker" aria-checked="true"><span>${esc(T("i_seek"))}</span><span class="track" aria-hidden="true"></span></button>
              <button type="button" class="switch" role="radio" data-role="employer" aria-checked="false"><span>${esc(T("i_hire"))}</span><span class="track" aria-hidden="true"></span></button>
            </div>` : ""}
          ${create ? `<p class="hint" style="margin-top:14px">By creating an account you agree to the <a href="/terms.html">terms of use</a> and <a href="/privacy.html">privacy policy</a>.</p>` : ""}
          <div id="a-err" role="alert"></div>
          <button class="btn-primary" type="submit" style="width:100%;margin-top:16px">${esc(create ? T("create_account") : T("sign_in"))}</button>
          <p style="margin-top:16px">${esc(create ? T("have_account") : T("no_account"))} <a href="#signin" id="a-switch">${esc(create ? T("sign_in") : T("create_account"))}</a></p>
        </form>
        <div class="panel">
          <h2>${esc(T("account_why"))}</h2>
          <a class="btn btn-quiet" href="#about" style="width:100%;margin-top:8px">${esc(T("continue_guest"))}</a>
        </div>
      </div>`;
    $("#s-signin").querySelectorAll("[data-role]").forEach((b) => b.onclick = () => $("#s-signin").querySelectorAll("[data-role]").forEach((x) => x.setAttribute("aria-checked", x === b)));
    $("#a-switch").onclick = (e) => { e.preventDefault(); signMode = create ? "login" : "create"; renderSignin(); };
    $("#authf").onsubmit = async (e) => {
      e.preventDefault();
      const body = { phone: $("#a-phone").value, pin: $("#a-pin").value };
      if (create) { body.name = $("#a-name").value; body.role = $("#s-signin [data-role][aria-checked=true]").dataset.role; }
      try {
        const r = await api(create ? "/api/auth/register" : "/api/auth/login", body);
        setMe(r);
        // carry guest saved jobs into the new account
        const local = Object.values(store.get("saved", {}));
        for (const j of local) { await api("/api/me/saved", { job: j }).catch(() => {}); }
        if (local.length) { me.saved = [...local, ...(me.saved || []).filter((x) => !local.some((l) => l.id === x.id))]; store.set("saved", {}); }
        location.hash = me.role === "employer" ? "#employer" : "#account";
      } catch (err) { $("#a-err").innerHTML = `<div class="warn" style="margin-top:14px">${icon("warn")}<div>${esc(err.message)}</div></div>`; }
    };
    show("signin");
  }
  function setMe(r) { me = r && r.user ? { ...r.user, profile: r.profile, saved: r.saved || [], posted: r.posted || [] } : null; }

  function renderAccount() {
    if (!me) { location.hash = "#signin"; return; }
    const story = me.profile?.story;
    $("#s-account").innerHTML = `
      <h1>${esc(T("welcome_back", { name: me.name }))}</h1>
      <div class="two">
        <div class="panel">
          ${me.role === "employer" ? `<h2>Your published jobs</h2>
            ${(me.posted || []).length ? (me.posted || []).map((j) => `<div class="person"><div class="who">${langChip(j.language)} <a href="#job/${j.id}">${esc(j.title)}</a></div><span class="hint">${esc(j.city)} · ${esc(j.pay_text)}</span></div>`).join("") : `<p class="hint">None yet.</p>`}
            <a class="btn btn-primary" href="#employer" style="width:100%;margin-top:16px">Post a job</a>`
          : `<h2>${esc(T("my_story"))}</h2>
            ${story ? `<p lang="${esc(me.profile.lang || "")}" style="white-space:pre-wrap">${esc(story)}</p>` : `<p class="hint">${esc(T("no_story"))}</p>`}
            <a class="btn btn-primary" href="#about" style="width:100%;margin-top:12px">${icon("search")} ${esc(story ? T("find_again") : T("find"))}</a>`}
        </div>
        <div class="panel">
          <h2>${esc(T("saved_title"))}</h2>
          ${(me.saved || []).length ? me.saved.map((j) => `<div class="person"><div class="who">${langChip(j.language)} <a href="#job/${j.id}" lang="${j.language}">${esc(j.title)}</a></div><span class="hint">${esc(j.city)}</span></div>`).join("") : `<p class="hint">${esc(T("saved_empty"))}</p>`}
          <p class="hint" style="margin-top:18px">${esc(me.phone_masked)}</p>
          <button class="btn-quiet" id="signout" style="width:100%">${esc(T("sign_out"))}</button>
          <button class="btn-quiet" id="delacct" style="width:100%;margin-top:10px">Delete my account</button>
        </div>
      </div>`;
    $("#delacct").onclick = async () => {
      if (!confirm("Delete your account, your story and your saved jobs? This cannot be undone.")) return;
      await fetch("/api/me", { method: "DELETE" }).catch(() => {}); me = null; lastQuery = { text: "", prefs: {} }; store.set("lastQuery", lastQuery); location.hash = "#welcome";
    };
    $("#signout").onclick = async () => { await api("/api/auth/logout", {}).catch(() => {}); me = null; lastQuery = { text: "", prefs: {} }; store.set("lastQuery", lastQuery); location.hash = "#welcome"; };
    show("account");
  }

  // ---------- 7. how it works ----------
  async function renderHow() {
    let ev = null; try { ev = await api("/api/eval-summary"); } catch {}
    const row = (n) => ev?.retrieval?.[n];
    const bm = row("BM25 (keyword)"), p2 = row("Param 2 · 1024-d");
    $("#s-how").innerHTML = `
      <h1>How Anubhav works</h1>
      <div class="two">
        <div class="panel">
          <h2>One model, no chatbot</h2>
          <p>Every AI step is a call to <b>Param 2 Embedding</b> (BharatGen, 1.4 billion parameters). It turns any text, in 22 Indian languages or English, into a list of numbers that captures its meaning. Everything else is plain arithmetic and simple rules.</p>
          <ol class="steps">
            <li><b>You write your story</b> in your own words and language.</li>
            <li><b>Param 2 turns it into numbers</b>: one call.</li>
            <li><b>We compare those numbers</b> with ${ev?.n_jobs || 222} jobs written in 9 languages, prepared in advance.</li>
            <li><b>Each job is checked</b> against example sentences for part-time, sitting, work from home, scams and age limits.</li>
            <li><b>"Why this fits you"</b>: your sentences (one more call) are matched to each job's requirements.</li>
          </ol>
        </div>
        <div class="panel">
          ${ev && bm && p2 ? `<h2>Tested on ${ev.n_queries} questions in ${Object.keys(ev.languages).length} languages</h2>
            <p>When the job is written in a different language from the question, keyword search finds the right job in its top five <b>${Math.round(bm.cross_lingual["recall@5"] * 100)}%</b> of the time. Anubhav finds it <b>${Math.round(p2.cross_lingual["recall@5"] * 100)}%</b> of the time.</p>
            <table class="metrics"><tr><th>Recall in the top 5</th><th class="num">Keyword search</th><th class="num">Anubhav</th></tr>
              <tr><td>All questions</td><td class="num">${bm.all["recall@5"].toFixed(2)}</td><td class="num">${p2.all["recall@5"].toFixed(2)}</td></tr>
              <tr><td>Different language</td><td class="num">${bm.cross_lingual["recall@5"].toFixed(2)}</td><td class="num">${p2.cross_lingual["recall@5"].toFixed(2)}</td></tr>
              <tr><td>No shared words</td><td class="num">${bm.no_keyword_overlap["recall@5"].toFixed(2)}</td><td class="num">${p2.no_keyword_overlap["recall@5"].toFixed(2)}</td></tr></table>
            <p class="hint" style="margin-top:14px">Scam shield: ${ev.classifiers.per_class.scam.tp} of ${ev.classifiers.per_class.scam.tp + ev.classifiers.per_class.scam.fn} sample scams caught, ${ev.classifiers.per_class.scam.fp} false alarms. Full results are in the project's evaluation folder.</p>` : "<p>Evaluation results are not available.</p>"}
          <p class="hint" id="calls"></p>
        </div>
      </div>`;
    show("how");
    try { const s = await api("/api/stats"); $("#calls").textContent = `This server: ${s.model_calls} Param 2 calls so far, ${s.cache_hits} answers from cache, mode: ${s.backend}.`; } catch {}
  }

  // ---------- boot ----------
  (async function boot() {
    for (let i = 0; i < 120; i++) {
      try { const h = await api("/api/health"); if (h.ready) { status(null); break; } status(h.error ? h.error : T("waking")); } catch { status(T("waking")); }
      await new Promise((r) => setTimeout(r, 2000));
    }
  })();
  api("/api/me").then((r) => { setMe(r); }).catch(() => {}).finally(route);
})();
