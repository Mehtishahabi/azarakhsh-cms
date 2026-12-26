/* Public site interactions. Vanilla JS, deferred, progressive enhancement. */
(function () {
  "use strict";
  document.documentElement.classList.remove("no-js");
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var isMobile = function () { return window.matchMedia("(max-width: 767px)").matches; };

  /* ---------- Responsive + lazy video: sources live in data-src until needed */
  function pickSrc(v) { return (isMobile() && v.dataset.srcMobile) || v.dataset.src; }
  var videoReady = false;
  setTimeout(function () { videoReady = true; document.querySelectorAll("video[data-src]").forEach(function (v) { if (!v.closest("[data-key-visual], [data-loop-video], .n3-video, .n3-banner-carousel") && v.getBoundingClientRect().top < innerHeight && v.getBoundingClientRect().bottom > 0) { if (v.dataset.autoplay === "1") playVideo(v); else loadVideo(v); } }); }, 5000);
  function loadVideo(v) {
    if (!videoReady) return;
    if (v.dataset.loaded) return;
    var src = pickSrc(v);
    if (!src) return;
    v.src = src; v.dataset.loaded = "1";
    v.load();
  }
  function playVideo(v) {
    if (!v || !videoReady || v.dataset.autoplay !== "1" || reduceMotion) return;
    loadVideo(v);
    var p = v.play(); if (p && p.catch) p.catch(function () {});
  }
  var videoObserver = "IntersectionObserver" in window ? new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      var v = e.target;
      if (e.isIntersecting) { if (!v.closest(".slide") || v.closest(".slide.is-active")) { playVideo(v); if (v.dataset.autoplay !== "1") loadVideo(v); } }
      else if (!v.paused) v.pause();
    });
  }, { rootMargin: "200px 0px" }) : null;
  document.querySelectorAll("video[data-src]").forEach(function (v) {
    if (v.closest("[data-key-visual], [data-loop-video], .n3-video, .n3-banner-carousel")) return;
    videoObserver ? videoObserver.observe(v) : loadVideo(v);
  });
  document.addEventListener("visibilitychange", function () {
    document.querySelectorAll("video[data-loaded]").forEach(function (v) { if (document.hidden) v.pause(); });
  });

  /* ---------- Reveal on scroll */
  var revealEls = document.querySelectorAll("[data-animate]");
  if (reduceMotion || !("IntersectionObserver" in window)) revealEls.forEach(function (el) { el.classList.add("in-view"); });
  else {
    var ro = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("in-view"); ro.unobserve(e.target); } });
    }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    revealEls.forEach(function (el) { ro.observe(el); });
  }
  document.querySelectorAll(".stagger").forEach(function (g) { Array.prototype.forEach.call(g.children, function (c, i) { c.style.setProperty("--i", i); }); });

  /* ---------- Header: transparent over hero, hide on scroll down */
  var header = document.querySelector("[data-header]");
  if (header) {
    var lastY = 0;
    var onScroll = function () {
      var y = window.scrollY;
      header.classList.toggle("is-scrolled", y > 30);
      lastY = y;
    };
    window.addEventListener("scroll", onScroll, { passive: true }); onScroll();
  }

  /* ---------- Search modal (blurred backdrop, Escape / backdrop / close button) */
  var searchBtn = document.querySelector("[data-search-toggle]"), searchModal = document.getElementById("site-search");
  function setSearch(open) {
    if (!searchModal || open === !searchModal.hasAttribute("hidden")) return;
    searchModal.toggleAttribute("hidden", !open);
    document.body.classList.toggle("search-open", open);
    if (searchBtn) searchBtn.setAttribute("aria-expanded", String(open));
    if (open) searchModal.querySelector("input").focus(); else if (searchBtn) searchBtn.focus();
  }
  if (searchBtn && searchModal) {
    searchBtn.addEventListener("click", function () { setSearch(searchModal.hasAttribute("hidden")); });
    searchModal.querySelectorAll("[data-search-close]").forEach(function (b) { b.addEventListener("click", function () { setSearch(false); }); });
  }
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    setSearch(false);
    document.querySelectorAll(".main-nav li.open").forEach(function (li) { li.classList.remove("open"); });
    closeDrawer();
  });

  /* ---------- Mobile drawer with focus handling */
  var drawer = document.getElementById("mobile-drawer"), opener = null;
  function closeDrawer() { if (!drawer || !drawer.classList.contains("open")) return; drawer.classList.remove("open"); drawer.setAttribute("aria-hidden", "true"); document.body.style.overflow = ""; if (opener) opener.focus(); }
  document.querySelectorAll("[data-drawer-open]").forEach(function (b) {
    b.addEventListener("click", function () { opener = b; drawer.classList.add("open"); drawer.setAttribute("aria-hidden", "false"); document.body.style.overflow = "hidden"; drawer.querySelector("[data-drawer-close]").focus(); });
  });
  if (drawer) drawer.querySelectorAll("[data-drawer-close]").forEach(function (b) { b.addEventListener("click", closeDrawer); });

  /* ---------- Slider engine (image + video, tabs, dots, arrows, autoplay, swipe, keyboard) */
  document.querySelectorAll("[data-slider]").forEach(function (root) {
    var slides = root.querySelectorAll(".slide"); if (!slides.length) return;
    var tabs = root.querySelectorAll("[data-goto]");
    var cfg = { autoplay: root.dataset.autoplay === "1" && !reduceMotion, loop: root.dataset.loop === "1" };
    var idx = 0, timer = null, paused = !cfg.autoplay;
    var pauseBtn = root.querySelector("[data-pause]");
    function current() { return slides[idx]; }
    function duration() { return parseInt(current().dataset.duration || "6000", 10); }
    function go(i, user) {
      if (i < 0) i = cfg.loop ? slides.length - 1 : 0;
      if (i >= slides.length) { if (!cfg.loop) { stop(); return; } i = 0; }
      var prevVideo = current().querySelector("video"); if (prevVideo) prevVideo.pause();
      slides[idx].classList.remove("is-active"); slides[idx].setAttribute("aria-hidden", "true");
      idx = i;
      slides[idx].classList.add("is-active"); slides[idx].setAttribute("aria-hidden", "false");
      tabs.forEach(function (t, n) { var on = n === idx; t.setAttribute(t.getAttribute("role") === "tab" ? "aria-selected" : "aria-current", on); var p = t.querySelector(".progress"); if (p) { p.style.transition = "none"; p.style.width = "0"; } });
      var v = current().querySelector("video");
      if (v) { loadVideo(v); v.currentTime = 0; if (!paused || v.dataset.autoplay === "1") playVideo(v); }
      // preload next slide's video lazily
      var next = slides[(idx + 1) % slides.length].querySelector("video"); if (next) next.preload = "metadata";
      if (user) restart(); else schedule();
    }
    function schedule() {
      clearTimeout(timer); if (paused) return;
      var d = duration(); var t = tabs[idx] && tabs[idx].querySelector(".progress");
      if (t) { requestAnimationFrame(function () { t.style.transition = "width " + d + "ms linear"; t.style.width = "100%"; }); }
      var v = current().querySelector("video");
      if (v && v.dataset.loop !== "1" && v.dataset.autoplay === "1") { v.onended = function () { go(idx + 1); }; return; }
      timer = setTimeout(function () { go(idx + 1); }, d);
    }
    function restart() { schedule(); }
    function stop() { paused = true; clearTimeout(timer); if (pauseBtn) { pauseBtn.setAttribute("aria-pressed", "true"); pauseBtn.querySelector(".lbl-pause").hidden = true; pauseBtn.querySelector(".lbl-play").hidden = false; } }
    function start() { paused = false; if (pauseBtn) { pauseBtn.setAttribute("aria-pressed", "false"); pauseBtn.querySelector(".lbl-pause").hidden = false; pauseBtn.querySelector(".lbl-play").hidden = true; } schedule(); }
    tabs.forEach(function (t) { t.addEventListener("click", function () { go(parseInt(t.dataset.goto, 10), true); }); });
    var prev = root.querySelector("[data-prev]"), nextBtn = root.querySelector("[data-next]");
    if (prev) prev.addEventListener("click", function () { go(idx - 1, true); });
    if (nextBtn) nextBtn.addEventListener("click", function () { go(idx + 1, true); });
    if (pauseBtn) pauseBtn.addEventListener("click", function () { paused ? start() : stop(); });
    root.addEventListener("keydown", function (e) { if (e.key === "ArrowLeft") go(idx + 1, true); if (e.key === "ArrowRight") go(idx - 1, true); });
    var x0 = null;
    root.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    root.addEventListener("touchend", function (e) { if (x0 === null) return; var dx = e.changedTouches[0].clientX - x0; if (Math.abs(dx) > 50) go(idx + (dx > 0 ? 1 : -1), true); x0 = null; });
    root.addEventListener("focusin", function () { if (!paused) clearTimeout(timer); });
    if (pauseBtn && !cfg.autoplay) stop();
    go(0);
  });

  /* ---------- Carousels */
  document.querySelectorAll("[data-carousel]").forEach(function (c) {
    var track = c.querySelector(".carousel-track"), prev = c.querySelector("[data-prev]"), next = c.querySelector("[data-next]");
    if (!track) return;
    function step() { var item = track.children[0]; return item ? item.getBoundingClientRect().width + 24 : 300; }
    function update() {
      var max = track.scrollWidth - track.clientWidth - 2, pos = Math.abs(track.scrollLeft);
      if (prev) prev.disabled = pos <= 2; if (next) next.disabled = pos >= max;
    }
    // RTL: scrolling "forward" moves to negative scrollLeft
    if (next) next.addEventListener("click", function () { track.scrollBy({ left: -step(), behavior: reduceMotion ? "auto" : "smooth" }); });
    if (prev) prev.addEventListener("click", function () { track.scrollBy({ left: step(), behavior: reduceMotion ? "auto" : "smooth" }); });
    track.addEventListener("scroll", update, { passive: true }); window.addEventListener("resize", update); update();
  });

  /* ---------- Tabs (product showcase) */
  document.querySelectorAll("[data-tabs]").forEach(function (root) {
    var btns = root.querySelectorAll("[role=tab]"), panels = root.querySelectorAll("[role=tabpanel]");
    function select(i, focus) {
      btns.forEach(function (b, n) { b.setAttribute("aria-selected", n === i); b.tabIndex = n === i ? 0 : -1; });
      panels.forEach(function (p, n) { p.hidden = n !== i; if (n === i) p.querySelectorAll("video[data-src]").forEach(function (v) { if (videoObserver) { videoObserver.unobserve(v); videoObserver.observe(v); } }); });
      if (focus) btns[i].focus();
    }
    btns.forEach(function (b, i) {
      b.addEventListener("click", function () { select(i); });
      b.addEventListener("keydown", function (e) {
        if (e.key === "ArrowLeft") select((i + 1) % btns.length, true);
        if (e.key === "ArrowRight") select((i - 1 + btns.length) % btns.length, true);
      });
    });
  });

  /* ---------- Toast messages auto-dismiss */
  document.querySelectorAll(".messages .alert").forEach(function (m) { setTimeout(function () { m.style.transition = "opacity .4s"; m.style.opacity = "0"; setTimeout(function () { m.remove(); }, 450); }, 7000); });

  /* ---------- Share: copy link */
  document.querySelectorAll("[data-copy]").forEach(function (b) {
    b.addEventListener("click", function () { if (navigator.clipboard) navigator.clipboard.writeText(b.dataset.copy).then(function () { (b.querySelector("span") || b).textContent = "کپی شد"; }); });
  });

  /* ---------- Product viewer: thumbnails switch the stage */
  document.querySelectorAll(".pd-viewer").forEach(function (v) {
    var items = v.querySelectorAll(".pd-stage__item"), thumbs = v.querySelectorAll("[data-thumb]");
    thumbs.forEach(function (t) {
      t.addEventListener("click", function () {
        var i = +t.dataset.thumb;
        items.forEach(function (it, k) { it.classList.toggle("is-active", k === i); });
        thumbs.forEach(function (x) { x.classList.toggle("is-active", x === t); });
      });
    });
  });

  /* ---------- Lightbox for any [data-lightbox] inside a [data-lightbox-group] */
  var lb = null, lbItems = [], lbIndex = 0, lbLast = null;
  function lbBuild() {
    lb = document.createElement("div");
    lb.className = "lightbox"; lb.setAttribute("role", "dialog"); lb.setAttribute("aria-modal", "true"); lb.setAttribute("aria-label", "نمایش تصویر");
    lb.innerHTML = '<div class="lightbox__stage"></div>' +
      '<button type="button" class="lightbox__btn lightbox__close" aria-label="بستن">&#10005;</button>' +
      '<button type="button" class="lightbox__btn lightbox__prev" aria-label="قبلی">&#8250;</button>' +
      '<button type="button" class="lightbox__btn lightbox__next" aria-label="بعدی">&#8249;</button>' +
      '<div class="lightbox__count" aria-live="polite"></div>';
    document.body.appendChild(lb);
    lb.querySelector(".lightbox__close").addEventListener("click", lbClose);
    lb.querySelector(".lightbox__prev").addEventListener("click", function () { lbShow(lbIndex - 1); });
    lb.querySelector(".lightbox__next").addEventListener("click", function () { lbShow(lbIndex + 1); });
    lb.addEventListener("click", function (e) { if (e.target === lb) lbClose(); });
    var x0 = null;
    lb.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    lb.addEventListener("touchend", function (e) {
      if (x0 === null) return;
      var dx = e.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(dx) > 50) lbShow(lbIndex + (dx > 0 ? 1 : -1)); // RTL: swipe right = next
    });
  }
  function lbShow(i) {
    var n = lbItems.length; lbIndex = (i + n) % n;
    var it = lbItems[lbIndex], stage = lb.querySelector(".lightbox__stage");
    stage.innerHTML = "";
    var el;
    if (it.dataset.kind === "video") {
      el = document.createElement("video"); el.controls = true; el.autoplay = true; el.playsInline = true; el.src = it.dataset.src;
      if (it.dataset.poster) el.poster = it.dataset.poster;
    } else {
      el = document.createElement("img"); el.src = it.dataset.src; el.alt = (it.querySelector("img") || {}).alt || "";
    }
    stage.appendChild(el);
    lb.querySelector(".lightbox__count").textContent = (lbIndex + 1).toLocaleString("fa-IR") + " / " + n.toLocaleString("fa-IR");
    lb.querySelectorAll(".lightbox__prev, .lightbox__next").forEach(function (b) { b.hidden = n < 2; });
  }
  function lbOpen(group, start) {
    if (!lb) lbBuild();
    lbItems = Array.prototype.slice.call(group.querySelectorAll("[data-lightbox]"));
    lbLast = document.activeElement;
    lbShow(start);
    lb.classList.add("open"); document.body.classList.add("lightbox-open");
    lb.querySelector(".lightbox__close").focus();
  }
  function lbClose() {
    if (!lb) return;
    lb.classList.remove("open"); document.body.classList.remove("lightbox-open");
    lb.querySelector(".lightbox__stage").innerHTML = "";
    if (lbLast) lbLast.focus();
  }
  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-lightbox]");
    if (!t) return;
    var group = t.closest("[data-lightbox-group]") || t.parentNode;
    e.preventDefault();
    lbOpen(group, Array.prototype.indexOf.call(group.querySelectorAll("[data-lightbox]"), t));
  });
  document.addEventListener("keydown", function (e) {
    if (!lb || !lb.classList.contains("open")) return;
    if (e.key === "Escape") lbClose();
    else if (e.key === "ArrowLeft") lbShow(lbIndex + 1); // RTL reading order
    else if (e.key === "ArrowRight") lbShow(lbIndex - 1);
  });

  /* ---------- Mixed Persian/Latin content: each block takes its own direction */
  document.querySelectorAll("[data-auto-dir]").forEach(function (root) {
    root.querySelectorAll("p, li, ul, ol, h2, h3, h4, h5, h6, blockquote, figcaption, td, th").forEach(function (el) { if (!el.hasAttribute("dir")) el.setAttribute("dir", "auto"); });
  });

  /* ---------- Article TOC: highlight the heading in view */
  var tocLinks = document.querySelectorAll(".post-toc a[href^='#']");
  if (tocLinks.length && "IntersectionObserver" in window) {
    var byId = {};
    tocLinks.forEach(function (a) { byId[decodeURIComponent(a.hash.slice(1))] = a; });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        tocLinks.forEach(function (a) { a.classList.remove("is-current"); });
        var a = byId[e.target.id]; if (a) a.classList.add("is-current");
      });
    }, { rootMargin: "-20% 0px -70% 0px" });
    Object.keys(byId).forEach(function (id) { var h = document.getElementById(id); if (h) io.observe(h); });
  }
})();
