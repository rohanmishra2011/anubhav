// One header and one footer for every page (landing, app, help, legal). No AI here.
(() => {
  const get = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch { return d; } };
  const set = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const LANG = [["en", "English", ""], ["hi", "हिन्दी", "Hindi"], ["mr", "मराठी", "Marathi"], ["kn", "ಕನ್ನಡ", "Kannada"], ["ta", "தமிழ்", "Tamil"], ["bn", "বাংলা", "Bengali"]];
  const NAV = { en: ["Find work", "Browse jobs", "Saved", "For employers", "Help", "Sign in", "Language", "Text size", "Smaller", "Bigger"],
    hi: ["काम ढूँढें", "सभी काम", "सहेजे", "नियोक्ताओं के लिए", "मदद", "साइन इन", "भाषा", "अक्षर का आकार", "छोटा", "बड़ा"],
    mr: ["काम शोधा", "सर्व कामं", "जतन केलेली", "मालकांसाठी", "मदत", "साइन इन", "भाषा", "अक्षरांचा आकार", "लहान", "मोठा"],
    kn: ["ಕೆಲಸ ಹುಡುಕಿ", "ಎಲ್ಲಾ ಕೆಲಸಗಳು", "ಉಳಿಸಿದವು", "ಉದ್ಯೋಗದಾತರಿಗೆ", "ಸಹಾಯ", "ಸೈನ್ ಇನ್", "ಭಾಷೆ", "ಅಕ್ಷರ ಗಾತ್ರ", "ಚಿಕ್ಕದು", "ದೊಡ್ಡದು"],
    ta: ["வேலை தேடு", "எல்லா வேலைகள்", "சேமித்தவை", "வேலை கொடுப்பவர்களுக்கு", "உதவி", "உள்நுழை", "மொழி", "எழுத்து அளவு", "சிறியது", "பெரியது"],
    bn: ["কাজ খুঁজুন", "সব কাজ", "সংরক্ষিত", "নিয়োগকর্তাদের জন্য", "সাহায্য", "সাইন ইন", "ভাষা", "লেখার আকার", "ছোট", "বড়"] };
  const ICON = {
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
  };
  const icon = (n) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[n]}</svg>`;
  const isApp = location.pathname.startsWith("/app");
  let lang = get("lang", null) || "en", scale = get("scale", 1), active = null, user = null;
  const listeners = [];
  const N = () => NAV[lang] || NAV.en;

  function applyScale() {
    document.documentElement.style.setProperty("--scale", scale);
    if (!isApp) document.body.style.zoom = scale; // the landing and legal pages are set in px
    set("scale", scale);
  }

  function header() {
    const n = N();
    const links = [["find", "/app#about", n[0]], ["browse", "/app#browse", n[1]], ["saved", "/app#saved", n[2]], ["employer", "/app#employer", n[3]], ["help", "/help.html", n[4]]];
    const cur = LANG.find((l) => l[0] === lang) || LANG[0];
    return `<header class="site-bar">
      <a class="site-mark" href="/" aria-label="Anubhav, home">Anubhav <span lang="hi">अनुभव</span></a>
      <nav class="site-links" aria-label="Main">${links.map(([k, h, t]) => `<a href="${h}" ${active === k ? 'aria-current="page"' : ""}>${esc(t)}</a>`).join("")}</nav>
      <div class="site-tools">
        <div class="site-pop">
          <button class="site-tool" id="site-lang-btn" aria-expanded="false" aria-controls="site-lang-panel">${icon("globe")} <span lang="${cur[0]}">${esc(cur[1])}</span></button>
          <div class="site-panel" id="site-lang-panel" hidden>
            <p class="site-panel-h">${esc(n[6])}</p>
            <div class="site-langs">${LANG.map(([c, name, en]) => `<button data-lang="${c}" aria-pressed="${c === lang}"><span lang="${c}">${esc(name)}</span>${en ? `<small>${en}</small>` : ""}</button>`).join("")}</div>
            <p class="site-panel-h">${esc(n[7])}</p>
            <div class="site-size"><button data-size="-1" aria-label="${esc(n[8])}">A−</button><button data-size="1" aria-label="${esc(n[9])}">A+</button></div>
          </div>
        </div>
        <a class="site-tool site-acct" href="/app#${user ? "account" : "signin"}" ${active === "account" ? 'aria-current="page"' : ""}>${icon("user")} ${esc(user ? user.split(" ")[0] : n[5])}</a>
      </div>
    </header>`;
  }
  function footer() {
    return `<footer class="site-foot"><div class="site-foot-in">
      <div class="site-foot-about">
        <p class="site-mark">Anubhav <span lang="hi">अनुभव</span></p>
        <p>Part-time, respectful work for India's seniors, found in their own words and their own language.</p>
        <p class="site-small">Anubhav uses one AI model, Param 2 Embedding by BharatGen. The jobs shown are sample postings made for this demo.</p>
      </div>
      <nav class="site-foot-cols" aria-label="Footer">
        <div><p class="site-foot-h">Find work</p><a href="/app#about">Find work for me</a><a href="/app#browse">Browse all jobs</a><a href="/app#saved">Saved jobs</a><a href="/app#signin">Sign in</a></div>
        <div><p class="site-foot-h">Employers</p><a href="/app#employer">Post a job</a><a href="/app#employer">Find experienced people</a></div>
        <div><p class="site-foot-h">About</p><a href="/app#how">How it works and results</a><a href="/help.html">Help and questions</a><a href="https://github.com/rohanmishra2011/anubhav">Code on GitHub</a></div>
        <div><p class="site-foot-h">Legal</p><a href="/terms.html">Terms of use</a><a href="/privacy.html">Privacy</a></div>
      </nav>
    </div>
    <p class="site-foot-note">Built for the BharatGen × IIT Bombay Techfest Embeddathon 2026.</p></footer>`;
  }

  function render() {
    const h = document.getElementById("site-header"), f = document.getElementById("site-footer");
    if (h) h.innerHTML = header();
    if (f) f.innerHTML = footer();
    const btn = document.getElementById("site-lang-btn"), panel = document.getElementById("site-lang-panel");
    if (!btn) return;
    const close = () => { panel.hidden = true; btn.setAttribute("aria-expanded", "false"); };
    btn.onclick = (e) => { e.stopPropagation(); panel.hidden = !panel.hidden; btn.setAttribute("aria-expanded", String(!panel.hidden)); };
    panel.onclick = (e) => e.stopPropagation();
    document.addEventListener("click", close, { once: true });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); }, { once: true });
    panel.querySelectorAll("[data-lang]").forEach((b) => b.onclick = () => { lang = b.dataset.lang; set("lang", lang); render(); listeners.forEach((f) => f(lang)); });
    panel.querySelectorAll("[data-size]").forEach((b) => b.onclick = () => {
      scale = Math.min(1.6, Math.max(0.8, +(scale + 0.1 * +b.dataset.size).toFixed(2))); applyScale();
    });
  }

  window.Site = {
    setActive(k) { if (k !== active) { active = k; render(); } },
    setUser(name) { if (name !== user) { user = name; render(); } },
    onLang(f) { listeners.push(f); },
    lang: () => lang,
  };
  const page = location.pathname.replace(/\/$/, "");
  active = { "/help.html": "help" }[page] || null;
  applyScale();
  render();
  if (!isApp) fetch("/api/me").then((r) => r.json()).then((r) => r.user && window.Site.setUser(r.user.name)).catch(() => {});
})();
