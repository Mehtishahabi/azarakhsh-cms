/* Reference-style components. Vanilla JS, progressive enhancement, reduced-motion aware. */
(function () {
  "use strict";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var mobile = function () { return window.matchMedia("(max-width: 767px)").matches; };
  function src(v) { return (mobile() && v.dataset.srcMobile) || v.dataset.src; }
  function load(v) { if (v && !v.dataset.loaded && src(v)) { v.src = src(v); v.dataset.loaded = "1"; } }
  var videoReady = false, waiting = new Set();
  setTimeout(function () { videoReady = true; waiting.forEach(function (v) { if (v.isConnected && !document.hidden) play(v); }); waiting.clear(); }, 5000);
  function play(v) { if (!v) return; if (!videoReady) { waiting.add(v); return; } load(v); var p = v.play(); if (p && p.catch) p.catch(function () {}); }
  function pause(v) { if (!v) return; waiting.delete(v); v.pause(); }
  function inView(el, cb) {
    if (!("IntersectionObserver" in window)) { cb(true); return; }
    new IntersectionObserver(function (es) { es.forEach(function (e) { cb(e.isIntersecting); }); }, { threshold: 0.25 }).observe(el);
  }
  function toggleIcons(btn, playing) {
    btn.setAttribute("aria-pressed", String(!playing));
    var a = btn.querySelector(".i-pause"), b = btn.querySelector(".i-play");
    if (a) a.hidden = !playing; if (b) b.hidden = playing;
  }

  /* ---------- Key visual: videos play one after another with cross-fade */
  document.querySelectorAll("[data-key-visual]").forEach(function (kv) {
    var vids = Array.prototype.slice.call(kv.querySelectorAll("video")), idx = 0, paused = reduce, visible = false;
    var playBtn = kv.querySelector("[data-kv-play]"), muteBtn = kv.querySelector("[data-kv-mute]"), audio = kv.querySelector("[data-kv-audio]");
    if (!vids.length) return;
    function activate(i) {
      vids[idx].classList.remove("is-active"); pause(vids[idx]);
      idx = (i + vids.length) % vids.length;
      var v = vids[idx]; v.classList.add("is-active"); v.currentTime = 0;
      if (!paused && visible) play(v);
    }
    vids.forEach(function (v) {
      v.loop = vids.length === 1;
      v.addEventListener("ended", function () { if (v === vids[idx]) activate(idx + 1); });
    });
    inView(kv, function (on) { visible = on; if (on && !paused) play(vids[idx]); else pause(vids[idx]); });
    if (playBtn) {
      toggleIcons(playBtn, !paused);
      playBtn.addEventListener("click", function () {
        paused = !paused; toggleIcons(playBtn, !paused);
        if (paused) { pause(vids[idx]); if (audio) audio.pause(); } else { play(vids[idx]); if (audio && muteBtn.getAttribute("aria-pressed") === "false") audio.play().catch(function () {}); }
      });
    }
    if (muteBtn && audio) {
      muteBtn.addEventListener("click", function () {
        var muted = muteBtn.getAttribute("aria-pressed") === "true";
        muteBtn.setAttribute("aria-pressed", String(!muted));
        muteBtn.querySelector(".i-off").hidden = muted; muteBtn.querySelector(".i-on").hidden = !muted;
        if (muted) { audio.volume = .6; audio.play().catch(function () {}); } else audio.pause();
      });
    }
  });

  /* ---------- Banner carousel: stacked cards (active / middle / bottom / hide) */
  document.querySelectorAll("[data-banner-carousel]").forEach(function (root) {
    var items = root.querySelectorAll(".n3-banner-carousel__item"), bgs = root.querySelectorAll(".n3-banner-carousel__slide"), n = items.length, cur = 0, visible = false;
    function render() {
      items.forEach(function (it, i) {
        var d = (i - cur + n) % n;
        it.classList.remove("is-active", "is-middle", "is-bottom", "is-hide");
        it.classList.add(d === 0 ? "is-active" : d === 1 ? "is-middle" : d === 2 ? "is-bottom" : "is-hide");
        it.setAttribute("aria-hidden", d === 0 ? "false" : "true");
        it.querySelectorAll("a").forEach(function (a) { a.tabIndex = d === 0 ? 0 : -1; });
      });
      bgs.forEach(function (b, i) {
        b.classList.toggle("is-active", i === cur);
        var v = b.querySelector("video"); if (v) { if (i === cur && visible && !reduce) play(v); else pause(v); }
      });
    }
    var next = root.querySelector("[data-next]"), prev = root.querySelector("[data-prev]");
    if (next) next.addEventListener("click", function () { cur = (cur + 1) % n; render(); });
    if (prev) prev.addEventListener("click", function () { cur = (cur - 1 + n) % n; render(); });
    var x0 = null;
    root.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    root.addEventListener("touchend", function (e) { if (x0 === null) return; var dx = e.changedTouches[0].clientX - x0; if (Math.abs(dx) > 50) { cur = (cur + (dx < 0 ? 1 : -1) + n) % n; render(); } x0 = null; });
    render();
    inView(root, function (on) { visible = on; render(); });
  });

  /* ---------- Loop videos (bento): play in view, alternate between the clips */
  document.querySelectorAll("[data-loop-video]").forEach(function (box) {
    var vids = Array.prototype.slice.call(box.querySelectorAll("video")), i = 0, paused = reduce, visible = false;
    var btn = box.querySelector("[data-loop-toggle]");
    vids.forEach(function (v) {
      v.loop = vids.length === 1;
      v.addEventListener("ended", function () {
        if (v !== vids[i]) return;
        v.classList.remove("is-active"); i = (i + 1) % vids.length; vids[i].classList.add("is-active"); vids[i].currentTime = 0; if (!paused && visible) play(vids[i]);
      });
    });
    inView(box, function (on) { visible = on; if (on && !paused) play(vids[i]); else pause(vids[i]); });
    if (btn) { toggleIcons(btn, !paused); btn.addEventListener("click", function (e) { e.preventDefault(); paused = !paused; toggleIcons(btn, !paused); paused ? pause(vids[i]) : play(vids[i]); }); }
  });

  /* ---------- Single background videos with toggle */
  document.querySelectorAll(".n3-video").forEach(function (wrap) {
    var v = wrap.querySelector("video"), btn = wrap.querySelector("[data-video-toggle]"), paused = reduce, visible = false;
    if (!v) return;
    inView(wrap, function (on) { visible = on; if (on && !paused && wrap.offsetParent !== null) play(v); else pause(v); });
    if (btn) { toggleIcons(btn, !paused); btn.addEventListener("click", function () { paused = !paused; toggleIcons(btn, !paused); paused ? pause(v) : play(v); }); }
  });

  /* ---------- Scroll-snap carousels with dots + arrows (RTL safe) */
  document.querySelectorAll("[data-n3-carousel]").forEach(function (c) {
    var track = c.querySelector(".n3-carousel__track"), dots = c.querySelector("[data-dots]");
    var prev = c.querySelector("[data-prev]"), next = c.querySelector("[data-next]"), slides = track.children;
    function perView() { var w = slides[0] ? slides[0].getBoundingClientRect().width : 1; return Math.max(1, Math.round(track.clientWidth / w)); }
    function pages() { return Math.max(1, slides.length - perView() + 1); }
    function current() { var w = slides[0] ? slides[0].getBoundingClientRect().width + 16 : 1; return Math.round(Math.abs(track.scrollLeft) / w); }
    function go(i) {
      var s = slides[Math.max(0, Math.min(i, slides.length - 1))];
      if (s) s.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "nearest", inline: "start" });
    }
    function build() {
      dots.innerHTML = "";
      for (var i = 0; i < pages(); i++) {
        var li = document.createElement("li"), b = document.createElement("button");
        b.type = "button"; b.setAttribute("aria-label", "اسلاید " + (i + 1)); b.dataset.i = i;
        b.addEventListener("click", function () { go(parseInt(this.dataset.i, 10)); });
        li.appendChild(b); dots.appendChild(li);
      }
      update();
    }
    function update() {
      var cur = Math.min(current(), pages() - 1);
      Array.prototype.forEach.call(dots.querySelectorAll("button"), function (b, i) { b.setAttribute("aria-current", String(i === cur)); });
      if (prev) prev.disabled = cur <= 0; if (next) next.disabled = cur >= pages() - 1;
      c.querySelector(".n3-carousel__controls").hidden = pages() <= 1;
    }
    if (prev) prev.addEventListener("click", function () { go(current() - 1); });
    if (next) next.addEventListener("click", function () { go(current() + 1); });
    var t; track.addEventListener("scroll", function () { clearTimeout(t); t = setTimeout(update, 60); }, { passive: true });
    window.addEventListener("resize", build);
    build();
  });

  /* ---------- Ingredient parallax */
  if (!reduce) {
    var layers = document.querySelectorAll("[data-parallax] [data-speed]");
    if (layers.length) {
      var ticking = false;
      var run = function () {
        layers.forEach(function (el) {
          var box = el.closest("[data-parallax]").getBoundingClientRect();
          if (box.bottom < -200 || box.top > window.innerHeight + 200) return;
          var offset = (box.top + box.height / 2 - window.innerHeight / 2) * parseFloat(el.dataset.speed || 0.1);
          offset = Math.max(-60, Math.min(60, offset));  // subtle, like the reference
          el.style.transform = "translateY(" + (-offset).toFixed(1) + "px)";
        });
        ticking = false;
      };
      window.addEventListener("scroll", function () { if (!ticking) { ticking = true; requestAnimationFrame(run); } }, { passive: true });
      run();
    }
  }

  /* ---------- Header: hide on scroll down, show on scroll up (reference behaviour) */
  var header = document.querySelector("[data-header]");
  if (header && header.dataset.sticky === "1") {
    var lastY = window.scrollY;
    window.addEventListener("scroll", function () {
      var y = window.scrollY, open = header.querySelector(".menu-main__item.open") || document.body.classList.contains("search-open");
      header.classList.toggle("is-hidden", !open && y > lastY && y > 200);
      lastY = y;
    }, { passive: true });
  }
  document.querySelectorAll(".menu-main .nav-toggle").forEach(function (b) {
    b.addEventListener("click", function () {
      var li = b.parentElement, open = !li.classList.contains("open");
      document.querySelectorAll(".menu-main__item.open").forEach(function (x) { x.classList.remove("open"); x.querySelector(".nav-toggle").setAttribute("aria-expanded", "false"); });
      li.classList.toggle("open", open); b.setAttribute("aria-expanded", String(open));
    });
  });
  document.addEventListener("click", function (e) { if (!e.target.closest(".menu-main")) document.querySelectorAll(".menu-main__item.open").forEach(function (x) { x.classList.remove("open"); }); });
})();

