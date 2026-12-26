/* Dashboard interactions — vanilla JS. Every action here maps to a permission-checked backend endpoint. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  function csrf() { var m = document.cookie.match(/csrftoken=([^;]+)/); return m ? m[1] : ($("[name=csrfmiddlewaretoken]") || {}).value; }
  function el(tag, attrs, children) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") e.textContent = attrs[k];
      else if (k === "class") e.className = attrs[k];
      else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), attrs[k]);
      else if (attrs[k] !== null && attrs[k] !== undefined && attrs[k] !== false) e.setAttribute(k, attrs[k] === true ? "" : attrs[k]);
    });
    (children || []).forEach(function (c) { if (c) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }
  window.HD = { el: el, csrf: csrf };

  /* ---------- toasts */
  function toast(msg, kind) {
    var box = $(".toasts") || document.body.appendChild(el("div", { class: "toasts", role: "status", "aria-live": "polite" }));
    var t = el("div", { class: "toast " + (kind || "") }, [el("span", { text: msg }), el("button", { type: "button", "aria-label": "بستن", text: "×", onclick: function () { t.remove(); } })]);
    box.appendChild(t); setTimeout(function () { t.remove(); }, 6000);
  }
  window.HD.toast = toast;
  $$(".toasts .toast").forEach(function (t) { setTimeout(function () { t.remove(); }, 7000); });
  document.addEventListener("click", function (e) { if (e.target.matches(".toast button")) e.target.parentElement.remove(); });

  /* ---------- sidebar (mobile) */
  var sb = $(".sidebar"), mb = $(".menu-btn");
  if (mb && sb) mb.addEventListener("click", function () { var o = sb.classList.toggle("open"); mb.setAttribute("aria-expanded", o); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && sb) sb.classList.remove("open"); });

  /* ---------- confirmation for destructive forms */
  document.addEventListener("submit", function (e) {
    var f = e.target, msg = f.getAttribute("data-confirm") || (e.submitter && e.submitter.getAttribute("data-confirm"));
    if (msg && !window.confirm(msg)) { e.preventDefault(); return; }
    if (!f.hasAttribute("data-no-loading")) {
      var b = e.submitter; if (b) { setTimeout(function () { b.disabled = true; b.dataset.label = b.textContent; b.textContent = "در حال ارسال…"; }, 0); }
    }
  });

  /* ---------- tabs */
  $$("[data-tabs]").forEach(function (root) {
    var btns = $$("[role=tab]", root), panels = $$("[role=tabpanel]", root);
    btns.forEach(function (b, i) {
      b.addEventListener("click", function () {
        btns.forEach(function (x, n) { x.setAttribute("aria-selected", n === i); });
        panels.forEach(function (p, n) { p.hidden = n !== i; });
      });
    });
    // open tab containing first error
    var err = $(".has-error, .errorlist", root);
    if (err) { var p = err.closest("[role=tabpanel]"); var idx = panels.indexOf(p); if (idx > -1) btns[idx].click(); }
  });

  /* ---------- character counters + SERP preview */
  $$("[data-counter]").forEach(function (inp) {
    var max = parseInt(inp.dataset.counter, 10), c = el("span", { class: "counter" });
    inp.parentElement.querySelector("label") && inp.parentElement.querySelector("label").appendChild(c);
    function upd() { var n = inp.value.length; c.textContent = n + " / " + max; c.classList.toggle("over", n > max || (inp.name === "meta_description" && n > 0 && n < 50)); updateSerp(); }
    inp.addEventListener("input", upd); upd();
  });
  function updateSerp() {
    var s = $(".serp"); if (!s) return;
    var t = $("[name=seo_title]"), d = $("[name=meta_description]"), title = $("[name=title]") || $("[name=name]");
    $(".t", s).textContent = (t && t.value) || (title && title.value) || "عنوان صفحه";
    $(".d", s).textContent = (d && d.value) || "توضیحات متا را وارد کنید تا پیش‌نمایش نتیجه جست‌وجو کامل شود.";
  }
  updateSerp();

  /* ---------- slug suggestion */
  var slug = $("input[name=slug]"), src = $("input[name=title]") || $("input[name=name]");
  if (slug && src && !slug.value && !slug.disabled) {
    src.addEventListener("input", function () {
      if (slug.dataset.touched) return;
      slug.value = src.value.trim().toLowerCase().replace(/[^؀-ۿa-z0-9\s-]/g, "").replace(/\s+/g, "-").slice(0, 120);
    });
    slug.addEventListener("input", function () { slug.dataset.touched = "1"; });
  }

  /* ---------- Media picker modal (shared) */
  var dialog = null, pickCallback = null, pickKind = "image", pickPage = 1;
  function ensureDialog() {
    if (dialog) return dialog;
    dialog = el("dialog", { "aria-label": "انتخاب از کتابخانه رسانه" }, [
      el("div", { class: "modal-head" }, [el("strong", { text: "کتابخانه رسانه" }), el("button", { type: "button", class: "btn btn-sm", text: "بستن", onclick: function () { dialog.close(); } })]),
      el("div", { class: "modal-body" }, [
        el("div", { class: "filters" }, [
          el("input", { class: "input", type: "search", placeholder: "جست‌وجو…", "data-q": "1", oninput: debounce(function () { load(1); }, 300) }),
          el("label", { class: "btn btn-primary", text: "آپلود فایل جدید" }, [el("input", { type: "file", multiple: true, hidden: true, onchange: function (e) { uploadFiles(e.target.files, null, function () { load(1); }); } })]),
        ]),
        el("div", { class: "progress", hidden: true }, [el("span")]),
        el("div", { class: "media-grid", "data-grid": "1" }),
        el("div", { style: "text-align:center;margin-top:1rem" }, [el("button", { type: "button", class: "btn", "data-more": "1", text: "موارد بیشتر", hidden: true, onclick: function () { load(pickPage + 1, true); } })]),
      ]),
    ]);
    document.body.appendChild(dialog);
    return dialog;
  }
  function debounce(fn, ms) { var t; return function () { clearTimeout(t); t = setTimeout(fn, ms); }; }
  function load(page, append) {
    pickPage = page;
    var q = $("[data-q]", dialog).value, grid = $("[data-grid]", dialog);
    fetch(window.HD_URLS.picker + "?kind=" + encodeURIComponent(pickKind) + "&q=" + encodeURIComponent(q) + "&page=" + page, { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(); return r.json(); })
      .then(function (data) {
        if (!append) grid.innerHTML = "";
        if (!data.items.length && !append) grid.appendChild(el("p", { class: "empty", text: "فایلی یافت نشد." }));
        data.items.forEach(function (it) {
          grid.appendChild(el("button", { type: "button", class: "media-tile", onclick: function () { dialog.close(); pickCallback(it); } }, [
            el("span", { class: "kind", text: it.kind === "video" ? "ویدیو" : it.kind === "document" ? "PDF" : "تصویر" }),
            el("span", { class: "thumb" }, [it.thumb ? el("img", { src: it.thumb, alt: "", loading: "lazy" }) : el("span", { text: it.kind })]),
            el("span", { class: "cap", text: it.title }),
          ]));
        });
        $("[data-more]", dialog).hidden = !data.has_next;
      })
      .catch(function () { toast("خطا در دریافت فهرست رسانه‌ها", "error"); });
  }
  function openPicker(kind, cb) { pickKind = kind || "image"; pickCallback = cb; ensureDialog().showModal(); $("[data-q]", dialog).value = ""; load(1); }
  window.HD.openPicker = openPicker;

  function previewNode(item) {
    if (!item) return el("span", { text: "بدون فایل" });
    var wrap = el("span", {}, []);
    if (item.thumb) wrap.appendChild(el("img", { src: item.thumb, alt: "" })); else wrap.appendChild(el("span", { text: item.kind === "video" ? "ویدیو" : "فایل" }));
    wrap.appendChild(el("span", { class: "badge-kind", text: item.kind === "video" ? "ویدیو" : item.kind === "document" ? "PDF" : "تصویر" }));
    return wrap;
  }
  window.HD.previewNode = previewNode;

  // Django form widget pickers
  $$("[data-media-picker]").forEach(function (w) {
    var kind = w.dataset.kind, multiple = w.dataset.multiple === "1", name = w.dataset.name;
    if (!multiple) {
      var input = $("input[type=hidden]", w), prev = $(".preview", w);
      $("[data-pick]", w).addEventListener("click", function () { openPicker(kind, function (it) { input.value = it.id; prev.innerHTML = ""; prev.appendChild(previewNode(it)); }); });
      $("[data-clear]", w).addEventListener("click", function () { input.value = ""; prev.innerHTML = ""; prev.appendChild(previewNode(null)); });
    } else {
      var list = $(".picker-multi", w);
      $("[data-pick]", w).addEventListener("click", function () {
        openPicker(kind, function (it) {
          var tile = el("span", { class: "preview" }, [previewNode(it), el("input", { type: "hidden", name: name, value: it.id }), el("button", { type: "button", class: "btn btn-sm btn-danger", text: "×", "aria-label": "حذف", onclick: function () { tile.remove(); } })]);
          list.appendChild(tile);
        });
      });
      $$("[data-remove]", w).forEach(function (b) { b.addEventListener("click", function () { b.parentElement.remove(); }); });
    }
  });

  /* ---------- uploads with progress (XHR) */
  function uploadFiles(files, folder, done) {
    if (!files || !files.length) return;
    var fd = new FormData();
    Array.prototype.forEach.call(files, function (f) { fd.append("files", f); });
    if (folder) fd.append("folder", folder);
    var bar = $(".progress", dialog && dialog.open ? dialog : document);
    if (bar) { bar.hidden = false; bar.firstElementChild.style.width = "0"; }
    var xhr = new XMLHttpRequest();
    xhr.open("POST", window.HD_URLS.upload);
    xhr.setRequestHeader("X-CSRFToken", csrf());
    xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
    xhr.upload.onprogress = function (e) { if (bar && e.lengthComputable) bar.firstElementChild.style.width = Math.round(e.loaded * 100 / e.total) + "%"; };
    xhr.onload = function () {
      if (bar) bar.hidden = true;
      var data; try { data = JSON.parse(xhr.responseText); } catch (err) { toast("خطا در آپلود (" + xhr.status + ")", "error"); return; }
      (data.results || []).forEach(function (r) { toast(r.ok ? ("«" + r.title + "» " + (r.duplicate ? "تکراری بود؛ فایل موجود انتخاب شد." : "آپلود شد.")) : (r.name + ": " + r.error), r.ok ? "success" : "error"); });
      if (done) done(data);
    };
    xhr.onerror = function () { if (bar) bar.hidden = true; toast("ارتباط با سرور قطع شد.", "error"); };
    xhr.send(fd);
  }
  window.HD.uploadFiles = uploadFiles;
  var dz = $("[data-dropzone]");
  if (dz) {
    var input = $("input[type=file]", dz), folderSel = $("[name=folder]");
    ["dragenter", "dragover"].forEach(function (ev) { dz.addEventListener(ev, function (e) { e.preventDefault(); dz.classList.add("over"); }); });
    ["dragleave", "drop"].forEach(function (ev) { dz.addEventListener(ev, function (e) { e.preventDefault(); dz.classList.remove("over"); }); });
    dz.addEventListener("drop", function (e) { uploadFiles(e.dataTransfer.files, folderSel && folderSel.value, function () { location.reload(); }); });
    input.addEventListener("change", function () { uploadFiles(input.files, folderSel && folderSel.value, function () { location.reload(); }); });
  }

  /* ---------- Sortable (drag & drop + keyboard buttons) */
  $$("[data-sortable]").forEach(function (list) {
    var dragged = null;
    function items() { return $$(":scope > li", list); }
    function save() {
      var ids = items().map(function (li) { return li.dataset.id; });
      var payload = list.dataset.nested ? items().map(function (li) { return { id: li.dataset.id, parent: li.dataset.parent || null }; }) : ids;
      fetch(list.dataset.sortable, { method: "POST", credentials: "same-origin", headers: { "X-CSRFToken": csrf(), "Content-Type": "application/json" }, body: JSON.stringify(payload) })
        .then(function (r) { return r.json().then(function (d) { if (!r.ok || !d.ok) throw new Error(d.error || ""); toast("ترتیب ذخیره شد.", "success"); }); })
        .catch(function (e) { toast("ذخیره ترتیب ناموفق بود. " + (e.message || ""), "error"); });
    }
    items().forEach(function (li) {
      var handle = $(".handle", li);
      if (handle) { handle.addEventListener("mousedown", function () { li.draggable = true; }); handle.addEventListener("touchstart", function () { li.draggable = true; }, { passive: true }); }
      li.addEventListener("dragstart", function (e) { dragged = li; li.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; });
      li.addEventListener("dragend", function () { li.classList.remove("dragging"); li.draggable = false; items().forEach(function (x) { x.classList.remove("drop-before"); }); if (dragged) { dragged = null; save(); } });
      li.addEventListener("dragover", function (e) { e.preventDefault(); if (!dragged || dragged === li) return; var r = li.getBoundingClientRect(); var before = e.clientY < r.top + r.height / 2; list.insertBefore(dragged, before ? li : li.nextSibling); });
      $$("[data-move]", li).forEach(function (b) {
        b.addEventListener("click", function () {
          var dir = b.dataset.move;
          if (dir === "up" && li.previousElementSibling) list.insertBefore(li, li.previousElementSibling);
          else if (dir === "down" && li.nextElementSibling) list.insertBefore(li.nextElementSibling, li);
          else if (dir === "indent" && li.previousElementSibling) { li.dataset.parent = li.previousElementSibling.dataset.id; setDepth(li); }
          else if (dir === "outdent") { var par = list.querySelector("li[data-id='" + li.dataset.parent + "']"); li.dataset.parent = par && par.dataset.parent ? par.dataset.parent : ""; setDepth(li); }
          b.focus(); save();
        });
      });
    });
    function setDepth(li) {
      var d = 0, p = li.dataset.parent;
      while (p) { d++; var n = list.querySelector("li[data-id='" + p + "']"); p = n ? n.dataset.parent : ""; if (d > 3) break; }
      li.classList.remove("depth-1", "depth-2"); if (d) li.classList.add("depth-" + Math.min(d, 2));
    }
  });

  /* ---------- Rich text editor (contenteditable → sanitized server-side) */
  $$("[data-rte]").forEach(function (wrap) {
    var ta = $("textarea", wrap), area = $(".rte-area", wrap);
    area.innerHTML = ta.value;
    function sync() { ta.value = area.innerHTML; }
    area.addEventListener("input", sync);
    area.addEventListener("paste", function (e) {
      e.preventDefault();
      var text = (e.clipboardData || window.clipboardData).getData("text/plain");
      document.execCommand("insertText", false, text);
    });
    $$("[data-cmd]", wrap).forEach(function (b) {
      b.addEventListener("click", function () {
        area.focus();
        var cmd = b.dataset.cmd, val = b.dataset.val || null;
        if (cmd === "createLink") { val = prompt("آدرس لینک (https://… یا /مسیر-داخلی/):"); if (!val || /^\s*javascript:/i.test(val)) return; }
        if (cmd === "insertImage" || cmd === "insertVideo") {
          var range = saveSel();
          openPicker(cmd === "insertImage" ? "image" : "video", function (it) {
            var node = document.createElement(cmd === "insertImage" ? "img" : "video");
            node.src = it.url;
            if (cmd === "insertImage") node.alt = it.title || ""; else { node.controls = true; node.preload = "metadata"; }
            if (wrap.classList.contains("source")) { ta.value += node.outerHTML; return; }
            area.focus(); restoreSel(range);
            var sel = window.getSelection();
            if (range && sel.rangeCount && area.contains(sel.getRangeAt(0).commonAncestorContainer)) {
              var rg = sel.getRangeAt(0); rg.deleteContents(); rg.insertNode(node); rg.setStartAfter(node); rg.collapse(true); sel.removeAllRanges(); sel.addRange(rg);
            } else { area.appendChild(node); }
            sync();
          });
          return;
        }
        if (cmd === "insertTable") {
          var rows = parseInt(prompt("تعداد ردیف‌ها:", "3"), 10) || 3, cols = parseInt(prompt("تعداد ستون‌ها:", "3"), 10) || 3, h = "<table><tbody>";
          for (var r = 0; r < rows; r++) { h += "<tr>"; for (var c = 0; c < cols; c++) h += r === 0 ? "<th>&nbsp;</th>" : "<td>&nbsp;</td>"; h += "</tr>"; }
          document.execCommand("insertHTML", false, h + "</tbody></table><p></p>"); sync(); return;
        }
        if (cmd === "source") { wrap.classList.toggle("source"); if (!wrap.classList.contains("source")) area.innerHTML = ta.value; return; }
        document.execCommand(cmd, false, val); sync();
      });
    });
    var fmt = $("select[data-format]", wrap);
    if (fmt) fmt.addEventListener("change", function () { area.focus(); document.execCommand("formatBlock", false, fmt.value); fmt.selectedIndex = 0; sync(); });
    ta.form && ta.form.addEventListener("submit", function () { if (!wrap.classList.contains("source")) sync(); });
    function saveSel() { var s = window.getSelection(); if (!s.rangeCount) return null; var r = s.getRangeAt(0); return area.contains(r.commonAncestorContainer) ? r.cloneRange() : null; }
    function restoreSel(r) { if (!r) return; var s = window.getSelection(); s.removeAllRanges(); s.addRange(r); }
  });

  /* ---------- Device preview */
  $$("[data-device]").forEach(function (b) {
    b.addEventListener("click", function () {
      $$("[data-device]").forEach(function (x) { x.setAttribute("aria-pressed", x === b); });
      $(".device-frame").style.width = b.dataset.device;
    });
  });
})();
