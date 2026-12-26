/* Builds the section content form from the server-provided schema. The server re-validates everything. */
(function () {
  "use strict";
  var root = document.getElementById("section-editor");
  if (!root) return;
  var el = window.HD.el;
  var schema = JSON.parse(document.getElementById("schema-json").textContent);
  var data = JSON.parse(document.getElementById("data-json").textContent) || {};
  var errors = JSON.parse(document.getElementById("errors-json").textContent) || {};
  var media = JSON.parse(document.getElementById("media-json").textContent) || {};
  var refs = JSON.parse(document.getElementById("refs-json").textContent) || {};
  var readonly = root.dataset.readonly === "1";
  var uid = 0;

  function errFor(key) { var e = errors[key]; return e ? el("div", { class: "sf-error", role: "alert", text: Array.isArray(e) ? e.join(" ") : e }) : null; }
  function mediaKind(t) { return t === "media" ? "media" : t; }

  function buildField(f, value, key, onChange) {
    var id = "sf-" + (++uid), wrap = el("div", { class: "sf-field" });
    var label = el("label", { for: id, text: f.label + (f.required ? " *" : "") });
    var ctrl;
    if (f.type === "bool") {
      ctrl = el("input", { type: "checkbox", class: "switch", id: id, checked: !!value, disabled: readonly, onchange: function () { onChange(ctrl.checked); } });
      wrap.appendChild(el("div", { class: "check-row" }, [ctrl, label]));
    } else if (f.type === "list") {
      wrap.appendChild(el("span", { class: "form-label", text: f.label }));
      wrap.appendChild(buildList(f, Array.isArray(value) ? value : [], key, onChange));
    } else if (["image", "video", "media", "document"].indexOf(f.type) > -1) {
      var hidden = value || "";
      var prev = el("span", { class: "preview" }, [window.HD.previewNode(media[value] || (value ? { kind: f.type, title: "#" + value } : null))]);
      var pick = el("button", { type: "button", class: "btn btn-sm", id: id, text: "انتخاب از کتابخانه", disabled: readonly, onclick: function () {
        window.HD.openPicker(mediaKind(f.type), function (it) { media[it.id] = it; hidden = it.id; prev.innerHTML = ""; prev.appendChild(window.HD.previewNode(it)); onChange(it.id); });
      } });
      var clear = el("button", { type: "button", class: "btn btn-sm btn-danger", text: "حذف", disabled: readonly, onclick: function () { hidden = ""; prev.innerHTML = ""; prev.appendChild(window.HD.previewNode(null)); onChange(null); } });
      wrap.appendChild(label);
      wrap.appendChild(el("div", { class: "picker" }, [prev, pick, clear]));
    } else if (f.type === "select" || f.type === "icon" || ["slider", "product_category", "article_category", "font"].indexOf(f.type) > -1) {
      var options = f.choices || (refs[f.type] || []);
      ctrl = el("select", { class: "input", id: id, disabled: readonly, onchange: function () { onChange(ctrl.value === "" ? null : ctrl.value); } });
      if (!f.choices) ctrl.appendChild(el("option", { value: "", text: "— انتخاب کنید —" }));
      options.forEach(function (o) { var opt = el("option", { value: o[0], text: o[1] }); if (String(o[0]) === String(value)) opt.selected = true; ctrl.appendChild(opt); });
      wrap.appendChild(label); wrap.appendChild(ctrl);
      if (f.type === "slider") wrap.appendChild(el("div", { class: "help muted", text: "اسلایدرها از منوی «اسلایدرها و بنرها» ساخته می‌شوند." }));
    } else if (f.type === "code") {
      ctrl = el("textarea", { class: "input code-input", id: id, rows: 14, dir: "ltr", spellcheck: "false", disabled: readonly, oninput: function () { onChange(ctrl.value); } });
      ctrl.value = value || "";
      ctrl.style.fontFamily = "ui-monospace, Consolas, monospace";
      ctrl.addEventListener("keydown", function (ev) {
        if (ev.key !== "Tab" || ev.shiftKey) return;
        ev.preventDefault();
        var a = ctrl.selectionStart; ctrl.setRangeText("  ", a, ctrl.selectionEnd, "end"); onChange(ctrl.value);
      });
      wrap.appendChild(label); wrap.appendChild(ctrl);
    } else if (f.type === "textarea" || f.type === "richtext") {
      ctrl = el("textarea", { class: "input", id: id, rows: f.type === "richtext" ? 10 : 4, disabled: readonly, oninput: function () { onChange(ctrl.value); } });
      ctrl.value = value || "";
      wrap.appendChild(label); wrap.appendChild(ctrl);
      if (f.type === "richtext") {
        // lightweight rich editor reuse: contenteditable bound to textarea
        var area = el("div", { class: "rte-area", contenteditable: readonly ? "false" : "true", "aria-label": f.label });
        area.innerHTML = value || "";
        var tb = el("div", { class: "rte-toolbar" });
        [["bold", "B"], ["italic", "I"], ["insertUnorderedList", "•"], ["insertOrderedList", "1."], ["formatBlock:H3", "H3"], ["createLink", "لینک"]].forEach(function (c) {
          tb.appendChild(el("button", { type: "button", text: c[1], onclick: function () {
            area.focus(); var parts = c[0].split(":"), v = parts[1] || null;
            if (parts[0] === "createLink") { v = prompt("آدرس لینک:"); if (!v || /^\s*javascript:/i.test(v)) return; }
            document.execCommand(parts[0], false, v); ctrl.value = area.innerHTML; onChange(ctrl.value);
          } }));
        });
        area.addEventListener("input", function () { ctrl.value = area.innerHTML; onChange(ctrl.value); });
        ctrl.style.display = "none";
        wrap.appendChild(el("div", { class: "rte" }, [tb, area]));
      }
    } else {
      ctrl = el("input", { class: "input", id: id, type: f.type === "int" ? "number" : "text", dir: f.type === "link" ? "ltr" : null, disabled: readonly, oninput: function () { onChange(f.type === "int" ? (ctrl.value === "" ? null : parseInt(ctrl.value, 10)) : ctrl.value); } });
      ctrl.value = value === null || value === undefined ? "" : value;
      if (f.type === "link") ctrl.placeholder = "/products/ یا https://…";
      wrap.appendChild(label); wrap.appendChild(ctrl);
    }
    if (f.help) wrap.appendChild(el("div", { class: "help muted", text: f.help }));
    var e = errFor(key); if (e) wrap.appendChild(e);
    return wrap;
  }

  function buildList(f, items, key, onChange) {
    var box = el("div", { class: "sf-list" });
    function render() {
      box.innerHTML = "";
      items.forEach(function (item, i) {
        var card = el("div", { class: "sf-item" });
        var head = el("div", { class: "sf-item-head" }, [el("strong", { text: f.label + " " + (i + 1) }), el("div", { class: "actions" }, readonly ? [] : [
          el("button", { type: "button", class: "btn btn-sm btn-icon", "aria-label": "بالا", text: "↑", disabled: i === 0, onclick: function () { items.splice(i - 1, 0, items.splice(i, 1)[0]); render(); onChange(items); } }),
          el("button", { type: "button", class: "btn btn-sm btn-icon", "aria-label": "پایین", text: "↓", disabled: i === items.length - 1, onclick: function () { items.splice(i + 1, 0, items.splice(i, 1)[0]); render(); onChange(items); } }),
          el("button", { type: "button", class: "btn btn-sm", text: "کپی", onclick: function () { items.splice(i + 1, 0, JSON.parse(JSON.stringify(item))); render(); onChange(items); } }),
          el("button", { type: "button", class: "btn btn-sm btn-danger", text: "حذف", onclick: function () { if (confirm("این آیتم حذف شود؟")) { items.splice(i, 1); render(); onChange(items); } } }),
        ])]);
        card.appendChild(head);
        f.item_fields.forEach(function (sf) {
          card.appendChild(buildField(sf, item[sf.name], key + "." + i + "." + sf.name, function (v) { item[sf.name] = v; onChange(items); }));
        });
        box.appendChild(card);
      });
      if (!readonly && items.length < (f.max_items || 24)) {
        box.appendChild(el("button", { type: "button", class: "btn btn-sm btn-primary", text: "+ افزودن " + f.label, onclick: function () {
          var blank = {}; f.item_fields.forEach(function (sf) { blank[sf.name] = sf.type === "bool" ? false : (sf.type === "icon" ? (sf.choices[0] || [""])[0] : null); });
          items.push(blank); render(); onChange(items);
        } }));
      }
      var e = errFor(key); if (e) box.appendChild(e);
    }
    render();
    return box;
  }

  var hidden = document.getElementById("id_data");
  function sync() { hidden.value = JSON.stringify(data); }
  schema.forEach(function (f) {
    root.appendChild(buildField(f, data[f.name], f.name, function (v) { data[f.name] = v; sync(); }));
  });
  sync();

  // Unsaved preview: posts current state to the preview endpoint in a new tab.
  var pv = document.getElementById("live-preview");
  if (pv) pv.addEventListener("click", function () {
    sync();
    var form = document.getElementById("section-form");
    var old = form.action, target = form.target;
    form.action = pv.dataset.url; form.target = "_blank"; form.setAttribute("data-no-loading", "1");
    form.submit();
    form.action = old; form.target = target || ""; form.removeAttribute("data-no-loading");
  });
  window.addEventListener("beforeunload", function (e) { if (root.dataset.dirty === "1") { e.preventDefault(); e.returnValue = ""; } });
  root.addEventListener("input", function () { root.dataset.dirty = "1"; });
  document.getElementById("section-form").addEventListener("submit", function () { root.dataset.dirty = "0"; });
})();
