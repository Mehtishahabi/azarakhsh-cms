/* «هورشید سینمایی» — progressive enhancement only: without this file every section is readable and
   every poster is visible. Touches only data-cine-* / .cine-* elements, so it is safe next to other themes. */
(function () {
  "use strict";
  if (window.__cineInit) return;
  window.__cineInit = true;
  var root = document.documentElement;
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  var mobileQ = window.matchMedia("(max-width: 767px)");
  var hasIO = "IntersectionObserver" in window;

  /* ---------- reveal on scroll (short, soft; disabled for reduced motion) */
  if (!reduce.matches && hasIO) {
    root.classList.add("cine-motion");
    var ro = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("is-in"); ro.unobserve(e.target); } });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    document.querySelectorAll("[data-cine-reveal]").forEach(function (el) { ro.observe(el); });
  }

  /* ---------- videos: poster first; sources attached only when the frame is close to the viewport */
  function sourceFor(v) {
    if (mobileQ.matches) {
      if (v.dataset.srcMobile) return v.dataset.srcMobile;
      if (v.dataset.noMobile === "1") return ""; // admin chose an image for phones
    }
    return v.dataset.src || "";
  }
  function setToggle(frame, playing) {
    var t = frame.querySelector("[data-cine-toggle]");
    var v = frame.querySelector("video[data-cine-video]");
    if (!t || (v && v.dataset.failed)) return; // broken video: poster only, no dead play button
    t.hidden = false;
    t.setAttribute("aria-pressed", playing ? "false" : "true");
    t.querySelector(".i-pause").hidden = !playing;
    t.querySelector(".i-play").hidden = playing;
  }
  function fallback(v) {
    var frame = v.closest(".cine-media");
    frame.classList.remove("is-playing");
    v.dataset.failed = "1";
    var t = frame.querySelector("[data-cine-toggle]");
    if (t) t.hidden = true;
  }
  function attach(v) {
    if (v.dataset.attached) return true;
    var src = sourceFor(v);
    if (!src) return false;
    v.dataset.attached = "1";
    v.muted = true; v.playsInline = true; v.loop = v.dataset.loop === "1";
    v.addEventListener("error", function () { fallback(v); }, { once: true });
    v.addEventListener("playing", function () { v.closest(".cine-media").classList.add("is-playing"); setToggle(v.closest(".cine-media"), true); });
    v.addEventListener("pause", function () { setToggle(v.closest(".cine-media"), false); });
    v.preload = "auto";
    v.src = src;
    return true;
  }
  function play(v) {
    if (v.dataset.failed || !attach(v)) return;
    var p = v.play();
    if (p && p.catch) p.catch(function () { if (v.error) fallback(v); else setToggle(v.closest(".cine-media"), false); }); // autoplay blocked: poster stays, user can press play
  }

  var videos = document.querySelectorAll("video[data-cine-video]");
  var vo = hasIO ? new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      var v = e.target;
      if (e.isIntersecting) {
        if (v.dataset.autoplay === "1" && !v.dataset.userPaused) play(v);
        else if (attach(v)) setToggle(v.closest(".cine-media"), false);
      } else if (!v.paused) { v.dataset.autoPaused = "1"; v.pause(); }
    });
  }, { rootMargin: "250px 0px" }) : null;

  videos.forEach(function (v) {
    var frame = v.closest(".cine-media");
    var toggle = frame.querySelector("[data-cine-toggle]");
    if (toggle) {
      toggle.addEventListener("click", function () {
        if (v.paused) { delete v.dataset.userPaused; play(v); }
        else { v.dataset.userPaused = "1"; v.pause(); }
      });
    }
    if (reduce.matches) { if (attach(v) && toggle) setToggle(frame, false); return; } // poster shown; playing is opt-in
    if (v.dataset.eager === "1" && v.dataset.autoplay === "1") play(v);
    if (vo) vo.observe(v);
    else if (v.dataset.autoplay === "1") play(v);
  });
  document.addEventListener("visibilitychange", function () {
    if (document.hidden) videos.forEach(function (v) { if (!v.paused) v.pause(); });
  });

  /* ---------- desktop sub-menus: click / keyboard (hover is CSS) */
  document.querySelectorAll("[data-cine-sub]").forEach(function (btn) {
    var item = btn.closest(".cine-nav__item");
    btn.addEventListener("click", function () {
      var open = !item.classList.contains("is-open");
      document.querySelectorAll(".cine-nav__item.is-open").forEach(function (o) { o.classList.remove("is-open"); o.querySelector("[data-cine-sub]").setAttribute("aria-expanded", "false"); });
      item.classList.toggle("is-open", open);
      btn.setAttribute("aria-expanded", String(open));
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    document.querySelectorAll(".cine-nav__item.is-open").forEach(function (o) { o.classList.remove("is-open"); var b = o.querySelector("[data-cine-sub]"); b.setAttribute("aria-expanded", "false"); b.focus(); });
  });
  document.addEventListener("click", function (e) {
    if (!e.target.closest(".cine-nav__item")) document.querySelectorAll(".cine-nav__item.is-open").forEach(function (o) { o.classList.remove("is-open"); o.querySelector("[data-cine-sub]").setAttribute("aria-expanded", "false"); });
  });

  /* ---------- full-screen menu (no-JS fallback: #cine-menu :target) */
  var menu = document.querySelector("[data-cine-menu]");
  var menuOpeners = document.querySelectorAll("[data-cine-menu-open]");
  var lastOpener = null;
  function setMenu(open) {
    if (!menu) return;
    menu.classList.toggle("is-open", open);
    root.classList.toggle("cine-menu-open", open);
    menuOpeners.forEach(function (b) { b.setAttribute("aria-expanded", String(open)); });
    if (open) { var f = menu.querySelector(".cine-menu__link, [data-cine-menu-close]"); if (f) f.focus(); }
    else if (lastOpener) lastOpener.focus();
  }
  menuOpeners.forEach(function (b) { b.addEventListener("click", function (e) { e.preventDefault(); lastOpener = b; setMenu(true); }); });
  document.querySelectorAll("[data-cine-menu-close]").forEach(function (b) { b.addEventListener("click", function (e) { e.preventDefault(); setMenu(false); }); });
  if (menu) menu.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { setMenu(false); return; }
    if (e.key !== "Tab") return;
    var f = menu.querySelectorAll("a[href], button, input"), first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  /* ---------- dismissible notice (remembered per section + version) */
  document.querySelectorAll("[data-cine-notice]").forEach(function (n) {
    var key = "cine-notice:" + n.dataset.cineNotice;
    try { if (localStorage.getItem(key)) { n.hidden = true; return; } } catch (e) {}
    var c = n.querySelector("[data-cine-notice-close]");
    if (c) c.addEventListener("click", function () { n.hidden = true; try { localStorage.setItem(key, "1"); } catch (e) {} });
  });

  /* ---------- hover video (model cards, menu cards): still image first, video only on intent */
  var canHover = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  document.querySelectorAll("[data-cine-hover]").forEach(function (card) {
    var v = card.querySelector("video[data-src]");
    if (!v || reduce.matches) return;
    function start() { if (!v.src) v.src = v.dataset.src; var p = v.play(); if (p && p.catch) p.catch(function () {}); card.classList.add("is-hover-playing"); }
    function stop() { v.pause(); card.classList.remove("is-hover-playing"); }
    if (canHover) {
      card.addEventListener("mouseenter", start); card.addEventListener("mouseleave", stop);
      card.addEventListener("focusin", start); card.addEventListener("focusout", stop);
    } else if (hasIO) {
      new IntersectionObserver(function (es) { es.forEach(function (e) { (e.intersectionRatio > .6 ? start : stop)(); }); }, { threshold: [0, .6] }).observe(card);
    }
  });

  /* ---------- smooth, weighted page scroll (desktop wheel only; native on touch, keyboard and reduced motion) */
  if (document.body.classList.contains("theme-cine") && canHover && !reduce.matches) {
    var target = window.scrollY, current = window.scrollY, raf = null, ease = 0.085;
    var maxY = function () { return document.documentElement.scrollHeight - window.innerHeight; };
    var scrollsItself = function (el, dy) {
      for (; el && el !== document.body; el = el.parentElement) {
        var st = getComputedStyle(el), oy = st.overflowY;
        if ((oy === "auto" || oy === "scroll") && el.scrollHeight > el.clientHeight + 1) {
          if ((dy > 0 && el.scrollTop + el.clientHeight < el.scrollHeight - 1) || (dy < 0 && el.scrollTop > 0)) return true;
        }
      }
      return false;
    };
    var tick = function () {
      current += (target - current) * ease;
      if (Math.abs(target - current) < 0.5) { current = target; window.scrollTo(0, current); raf = null; return; }
      window.scrollTo(0, current);
      raf = requestAnimationFrame(tick);
    };
    window.addEventListener("wheel", function (e) {
      if (e.ctrlKey || e.defaultPrevented || root.classList.contains("cine-menu-open") || Math.abs(e.deltaX) > Math.abs(e.deltaY) || scrollsItself(e.target, e.deltaY)) return;
      e.preventDefault();
      if (!raf) current = target = window.scrollY;
      target = Math.max(0, Math.min(maxY(), target + e.deltaY * (e.deltaMode === 1 ? 40 : 1)));
      if (!raf) raf = requestAnimationFrame(tick);
    }, { passive: false });
    window.addEventListener("scroll", function () { if (!raf) current = target = window.scrollY; }, { passive: true });
    root.classList.add("cine-smooth");
  }
})();
