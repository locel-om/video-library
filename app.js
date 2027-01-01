(function(){
  "use strict";
  var BASE = window.LIB || {categories:[]};
  var app = document.getElementById("app");
  var actionBar = document.getElementById("actionBar");
  var modalRoot = document.getElementById("modalRoot");
  var WKEY = "vl_watched_v1";
  var EKEY = "vl_edits_v2";

  function loadJSON(key, fallback){
    try { var v = JSON.parse(localStorage.getItem(key) || "null"); return v || fallback; }
    catch(e){ return fallback; }
  }
  function saveJSON(key, val){
    try { localStorage.setItem(key, JSON.stringify(val)); } catch(e){}
  }

  var watched = loadJSON(WKEY, {});
  var edits = loadJSON(EKEY, {moved:{}, deleted:{}, cats:{}});
  if (!edits.moved) edits.moved = {};
  if (!edits.deleted) edits.deleted = {};
  if (!edits.cats) edits.cats = {};

  var model = null;
  var state = { selectMode:false, selected:{}, view:"home", catId:null, q:"",
                filter:"all", sub:"all", searchText:"", platform:"all", catPlatform:"all" };

  var PLATFORMS = {};
  (BASE.sources || []).forEach(function(s){ PLATFORMS[s.id] = s; });
  var PREFIX_TO_PLATFORM = {};
  BASE.categories.forEach(function(c){
    if (c.id && c.id.indexOf(":") > 0 && c.platform){
      PREFIX_TO_PLATFORM[c.id.slice(0, c.id.indexOf(":"))] = c.platform;
    }
  });
  function platName(id){
    return (PLATFORMS[id] && PLATFORMS[id].name) || id || "";
  }
  var PLAT_ORDER = (BASE.sources || []).map(function(s){ return s.id; });

  function esc(s){
    return String(s == null ? "" : s)
      .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
      .replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }
  function catEmoji(name){
    if (!name) return "📁";
    if (name.indexOf("الأنمي") !== -1) return "⛩️";
    if (name.indexOf("اقتباسات") !== -1) return "❝";
    if (name.indexOf("أغاني") !== -1 || name.indexOf("الأغاني") !== -1) return "🎵";
    if (name.indexOf("أكل") !== -1 || name.indexOf("طبخ") !== -1) return "🍽️";
    if (name.indexOf("سفر") !== -1) return "✈️";
    if (name.indexOf("جيم") !== -1) return "🏋️";
    if (name.indexOf("برمجة") !== -1 || name.indexOf("تقني") !== -1) return "💻";
    if (name.indexOf("ذكاء") !== -1) return "🤖";
    if (name.indexOf("كتب") !== -1) return "📚";
    if (name.indexOf("أفلام") !== -1) return "🎬";
    if (name.indexOf("مسلسلات") !== -1) return "📺";
    if (name.indexOf("ألعاب") !== -1) return "🎮";
    if (name.indexOf("حب") !== -1) return "❤️";
    if (name.indexOf("حزينة") !== -1) return "🥀";
    if (name.indexOf("دين") !== -1) return "🕌";
    if (name.indexOf("صحة") !== -1 || name.indexOf("تعافي") !== -1) return "🌿";
    if (name.indexOf("لبس") !== -1) return "👕";
    if (name.indexOf("عطور") !== -1) return "🧴";
    if (name.indexOf("ساعات") !== -1) return "⌚";
    if (name.indexOf("سيارات") !== -1) return "🚗";
    if (name.indexOf("قطط") !== -1) return "🐈";
    if (name.indexOf("طبخ") !== -1) return "🍳";
    return "📁";
  }

  function buildModel(){
    var cats = [];
    var byId = {};
    var legacyById = {};

    function ensureUnified(id, name, opts){
      if (byId[id]) return byId[id];
      var o = {id:id, name:name, ready: opts.ready !== false, custom:!!opts.custom,
               items:[], subs:[], platforms:[], count:0, legacyIds:[]};
      byId[id] = o; cats.push(o); return o;
    }

    // One unified category per name across every platform.
    BASE.categories.forEach(function(c){
      var u = ensureUnified(c.name, c.name, {ready: c.ready !== false, custom:false});
      if (c.ready === false) u.ready = false;
      if (c.id){
        legacyById[c.id] = u;
        u.legacyIds.push(c.id);
      }
    });

    Object.keys(edits.cats).forEach(function(id){
      if (!byId[id]){
        ensureUnified(id, edits.cats[id].name, {ready:true, custom:true});
      }
    });

    function resolveRef(val){
      if (!val) return null;
      if (byId[val]) return byId[val];
      if (legacyById[val]) return legacyById[val];
      var i = String(val).indexOf(":");
      if (i > 0){
        var nm = String(val).slice(i + 1);
        if (byId[nm]) return byId[nm];
      }
      for (var j=0;j<cats.length;j++) if (cats[j].name === val) return cats[j];
      return null;
    }

    BASE.categories.forEach(function(bc){
      if (!bc.items) return;
      var baseU = legacyById[bc.id] || byId[bc.name];
      if (!baseU) return;
      bc.items.forEach(function(it){
        if (edits.deleted[it.id]) return;
        var mv = edits.moved[it.id];
        var target = baseU;
        if (mv){
          target = resolveRef(mv.cat) || baseU;
        }
        if (!target) return;
        var rec = {
          id: it.id, n: it.n, title: it.title, desc: it.desc, author: it.author,
          url: it.url, type: it.type, date: it.date, thumb: it.thumb,
          sub: mv ? (mv.sub || null) : (it.sub || null),
          moved: !!mv, baseCat: bc.id, catId: target.id, catName: target.name,
          platform: bc.platform || "instagram"
        };
        target.items.push(rec);
      });
    });

    var all = [];
    cats.forEach(function(c){
      var sc = {}, pc = {};
      c.items.forEach(function(r){
        if (r.sub) sc[r.sub] = (sc[r.sub] || 0) + 1;
        pc[r.platform] = (pc[r.platform] || 0) + 1;
        all.push(r);
      });
      c.count = c.items.length;
      c.subs = Object.keys(sc).map(function(k){ return {name:k, count:sc[k]}; })
        .sort(function(a,b){ return b.count - a.count; });
      c.platforms = Object.keys(pc).map(function(k){
        return {id:k, name:platName(k), count:pc[k]};
      }).sort(function(a,b){
        var ia = PLAT_ORDER.indexOf(a.id), ib = PLAT_ORDER.indexOf(b.id);
        if (ia === -1) ia = 99;
        if (ib === -1) ib = 99;
        if (ia !== ib) return ia - ib;
        return b.count - a.count;
      });
    });
    cats.sort(function(a,b){
      if (!!a.custom !== !!b.custom) return a.custom ? 1 : -1;
      if (a.ready !== b.ready) return a.ready ? -1 : 1;
      return b.count - a.count;
    });
    return {cats:cats, byId:byId, legacyById:legacyById, all:all};
  }
  function rebuild(){ model = buildModel(); }
  rebuild();

  function totalItems(){ return model.all.length; }
  function watchedCount(items){
    var w = 0; items.forEach(function(r){ if (watched[r.id]) w++; }); return w;
  }

  /* ---------- selection & edits ---------- */
  function selectedIds(){ return Object.keys(state.selected); }
  function selCount(){ return selectedIds().length; }
  function clearSelection(){ state.selected = {}; }
  function setSelectMode(on){
    state.selectMode = on;
    document.body.classList.toggle("select-mode", on);
    if (!on) clearSelection();
    renderActionBar();
    if (state.view === "category") renderCategory(state.catId, true);
    else if (state.view === "search") renderSearch(state.q, true);
  }
  function toggleSelect(id){
    if (state.selected[id]) delete state.selected[id];
    else state.selected[id] = 1;
    updateSelectionUI();
  }
  function updateSelectionUI(){
    document.querySelectorAll(".card").forEach(function(card){
      var id = card.getAttribute("data-id");
      card.classList.toggle("selected", !!state.selected[id]);
    });
    renderActionBar();
  }
  function renderActionBar(){
    if (!state.selectMode){
      actionBar.hidden = true; actionBar.innerHTML = ""; return;
    }
    var n = selCount();
    actionBar.hidden = false;
    actionBar.innerHTML =
      '<span class="count">' + (n ? (n + ' محدد') : 'اضغط على الكروت لتحديدها') + '</span>' +
      '<button class="btn primary" id="abMove"' + (n ? '' : ' disabled style="opacity:.45"') + '>نقل إلى فئة</button>' +
      '<button class="btn danger" id="abDelete"' + (n ? '' : ' disabled style="opacity:.45"') + '>حذف</button>' +
      '<button class="btn" id="abExport">تصدير التعديلات</button>' +
      '<button class="btn" id="abCancel">إنهاء التحديد</button>';
    var mv = document.getElementById("abMove");
    var dl = document.getElementById("abDelete");
    var ex = document.getElementById("abExport");
    var cn = document.getElementById("abCancel");
    if (mv) mv.onclick = function(){ if (selCount()) openMoveModal(); };
    if (dl) dl.onclick = function(){ if (selCount()) openDeleteModal(); };
    if (ex) ex.onclick = exportEdits;
    if (cn) cn.onclick = function(){ setSelectMode(false); };
  }
  function afterEdit(){
    saveJSON(EKEY, edits);
    rebuild();
    clearSelection();
    renderActionBar();
    if (state.view === "category") renderCategory(state.catId, true);
    else if (state.view === "search") renderSearch(state.q, true);
    else renderHome();
  }

  function exportEdits(){
    var d = new Date();
    var stamp = d.getFullYear() + "-" + String(d.getMonth()+1).padStart(2,"0") + "-" + String(d.getDate()).padStart(2,"0");
    var payload = {
      app: "video-library",
      exported_at: new Date().toISOString(),
      edits: edits,
      watched: watched
    };
    var blob = new Blob([JSON.stringify(payload, null, 2)], {type:"application/json"});
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "video-library-edits-" + stamp + ".json";
    document.body.appendChild(a);
    a.click();
    setTimeout(function(){ URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }

  function closeModal(){ modalRoot.innerHTML = ""; }

  function openMoveModal(){
    var ids = selectedIds();
    if (!ids.length) return;
    var opts = model.cats.filter(function(c){ return c.ready; }).map(function(c){
      return '<option value="' + esc(c.id) + '">' + esc(c.name) + ' (' + c.count + ')</option>';
    }).join("");
    modalRoot.innerHTML =
      '<div class="modal-back" id="mb">' +
        '<div class="modal">' +
          '<h3>نقل ' + ids.length + ' عنصر إلى</h3>' +
          '<label for="mvCat">الفئة</label>' +
          '<select id="mvCat">' + opts + '<option value="__new__">➕ فئة جديدة...</option></select>' +
          '<input type="text" id="mvNewCat" placeholder="اسم الفئة الجديدة" style="display:none">' +
          '<label for="mvSub">الفئة الفرعية (اختياري)</label>' +
          '<input type="text" id="mvSub" list="mvSubs" placeholder="اختار فئة فرعية أو اكتب واحدة جديدة">' +
          '<datalist id="mvSubs"></datalist>' +
          '<div class="modal-actions">' +
            '<button class="btn primary" id="mvOk">نقل</button>' +
            '<button class="btn" id="mvCancel">إلغاء</button>' +
          '</div>' +
        '</div>' +
      '</div>';
    var sel = document.getElementById("mvCat");
    var subEl = document.getElementById("mvSub");
    var newEl = document.getElementById("mvNewCat");
    var dl = document.getElementById("mvSubs");
    function refreshSubs(){
      var c = model.byId[sel.value];
      dl.innerHTML = (c && c.subs ? c.subs : []).map(function(s){
        return '<option value="' + esc(s.name) + '">';
      }).join("");
    }
    sel.onchange = function(){
      newEl.style.display = sel.value === "__new__" ? "block" : "none";
      refreshSubs();
    };
    refreshSubs();
    document.getElementById("mvCancel").onclick = closeModal;
    document.getElementById("mb").onclick = function(e){ if (e.target.id === "mb") closeModal(); };
    document.getElementById("mvOk").onclick = function(){
      var target = sel.value;
      var newName = newEl.value.trim();
      if (target === "__new__"){
        if (!newName){ newEl.focus(); return; }
        target = "u:" + Date.now();
        edits.cats[target] = {name:newName};
      }
      var sub = subEl.value.trim() || null;
      ids.forEach(function(id){ edits.moved[id] = {cat: target, sub: sub}; });
      closeModal();
      afterEdit();
    };
  }

  function openDeleteModal(){
    var ids = selectedIds();
    if (!ids.length) return;
    modalRoot.innerHTML =
      '<div class="modal-back" id="mb">' +
        '<div class="modal">' +
          '<h3>حذف ' + ids.length + ' عنصر؟</h3>' +
          '<p style="margin:0;color:#6d6d76;font-size:13px">العناصر هتختفي من المكتبة، وتقدر ترجّعها بمسح التعديلات من الرئيسية.</p>' +
          '<div class="modal-actions">' +
            '<button class="btn danger" id="dlOk">حذف</button>' +
            '<button class="btn" id="dlCancel">إلغاء</button>' +
          '</div>' +
        '</div>' +
      '</div>';
    document.getElementById("dlCancel").onclick = closeModal;
    document.getElementById("mb").onclick = function(e){ if (e.target.id === "mb") closeModal(); };
    document.getElementById("dlOk").onclick = function(){
      ids.forEach(function(id){ edits.deleted[id] = 1; });
      closeModal();
      afterEdit();
    };
  }

  function openResetModal(){
    modalRoot.innerHTML =
      '<div class="modal-back" id="mb">' +
        '<div class="modal">' +
          '<h3>مسح كل التعديلات؟</h3>' +
          '<p style="margin:0;color:#6d6d76;font-size:13px">هيرجع كل اللي اتنقل أو اتحذف لمكانه الأصلي. «اتفرجت» مش هيتأثر.</p>' +
          '<div class="modal-actions">' +
            '<button class="btn danger" id="rsOk">امسح التعديلات</button>' +
            '<button class="btn" id="rsCancel">إلغاء</button>' +
          '</div>' +
        '</div>' +
      '</div>';
    document.getElementById("rsCancel").onclick = closeModal;
    document.getElementById("mb").onclick = function(e){ if (e.target.id === "mb") closeModal(); };
    document.getElementById("rsOk").onclick = function(){
      edits = {moved:{}, deleted:{}, cats:{}};
      closeModal();
      afterEdit();
    };
  }

  /* ---------- rendering ---------- */
  function cardHtml(r, showCat){
    var w = !!watched[r.id];
    var title = r.title || (r.author ? ("ريل من " + r.author) : "بدون عنوان");
    var typeLabel = r.type === "reel" ? "ريل" : (r.type === "post" ? "بوست" : (r.type === "video" ? "فيديو" : ""));
    var phName = r.author || title;
    var sel = !!state.selected[r.id];
    var flags = '';
    if (showCat){
      flags += '<span class="cat-chip" title="' + esc(r.catName) + '">' + esc(r.catName) + '</span>';
    }
    flags += '<span class="plat-chip">' + esc(platName(r.platform)) + '</span>';
    if (r.moved) flags += '<span class="moved-flag">منقولة</span>';
    return '<article class="card' + (w ? ' watched' : '') + (sel ? ' selected' : '') + '" data-id="' + esc(r.id) + '">' +
      '<div class="thumb' + (r.thumb ? '' : ' noimg') + '" data-cat="' + esc(r.catName) + '">' +
        '<span class="select-box"></span>' +
        (r.thumb ? '<img loading="lazy" src="' + esc(r.thumb) + '" alt="' + esc(title) + '" onerror="this.parentNode.classList.add(\'noimg\')">' : '') +
        '<div class="ph"><div class="ph-icon">' + catEmoji(r.catName) + '</div><div class="ph-name">' + esc(phName) + '</div></div>' +
        '<span class="num">#' + r.n + '</span>' +
        (typeLabel ? '<span class="type">' + typeLabel + '</span>' : '') +
        '<span class="watched-flag">اتفرجت ✓</span>' +
      '</div>' +
      '<div class="card-body">' +
        '<div class="card-flags">' + flags + '</div>' +
        '<h3 class="card-title">' + esc(title) + '</h3>' +
        (r.desc ? '<p class="card-desc">' + esc(r.desc) + '</p>' : '') +
        '<div class="card-foot">' +
          '<span class="author">' + esc(r.author || "") + '</span>' +
          (r.url ? '<a class="open-link" href="' + esc(r.url) + '" target="_blank" rel="noopener">افتح ↗</a>' : '<span class="open-link nolink">من غير لينك</span>') +
          '<button class="watch-btn" type="button" data-toggle="' + esc(r.id) + '">' + (w ? 'اتفرجت ✓' : 'اتفرجت') + '</button>' +
        '</div>' +
      '</div>' +
    '</article>';
  }

  function bindGrid(grid, onAfterWatch){
    grid.addEventListener("click", function(e){
      var card = e.target.closest(".card");
      if (!card) return;
      var id = card.getAttribute("data-id");
      if (state.selectMode){
        e.preventDefault();
        toggleSelect(id);
        return;
      }
      var btn = e.target.closest("button[data-toggle]");
      if (!btn) return;
      if (watched[id]) delete watched[id]; else watched[id] = 1;
      saveJSON(WKEY, watched);
      var nowW = !!watched[id];
      card.classList.toggle("watched", nowW);
      btn.textContent = nowW ? "اتفرجت ✓" : "اتفرجت";
      if (onAfterWatch) onAfterWatch(id);
    });
  }

  function renderHome(){
    state.view = "home";
    document.title = "مكتبة الفيديوهات";
    var readyCats = model.cats.filter(function(c){ return c.ready; });
    var soonCats = model.cats.filter(function(c){ return !c.ready; });
    function itemsFor(c){
      if (state.platform === "all") return c.items;
      return c.items.filter(function(r){ return r.platform === state.platform; });
    }
    var shown = readyCats.filter(function(c){
      return state.platform === "all" || itemsFor(c).length > 0;
    });
    var moves = Object.keys(edits.moved).length;
    var dels = Object.keys(edits.deleted).length;

    var tabs = (BASE.sources || []).map(function(s){
      return '<button class="ptab' + (state.platform === s.id ? ' on' : '') + '" data-plat="' + esc(s.id) + '">' +
        esc(s.name) + (s.ready ? (' · ' + s.count) : ' · قريبًا') + '</button>';
    }).join("");
    tabs = '<button class="ptab' + (state.platform === "all" ? ' on' : '') + '" data-plat="all">كل المنصات</button>' + tabs;

    var folderHtml = shown.map(function(c){
      var items = itemsFor(c);
      var cnt = items.length;
      var sc = {};
      items.forEach(function(r){ if (r.sub) sc[r.sub] = (sc[r.sub] || 0) + 1; });
      var subs = Object.keys(sc).map(function(k){ return {name:k, count:sc[k]}; })
        .sort(function(a,b){ return b.count - a.count; })
        .slice(0,4).map(function(s){
          return '<span class="sub">' + esc(s.name) + ' · ' + s.count + '</span>';
        }).join("");
      var plats = (state.platform === "all" && c.platforms.length > 1)
        ? ('<div class="plats">' + c.platforms.map(function(p){
            return '<span class="plat">' + esc(p.name) + ' · ' + p.count + '</span>';
          }).join("") + '</div>')
        : '';
      var w = watchedCount(items);
      var prog = w > 0 ? ('اتفرجت ' + w + ' من ' + cnt) : (c.custom ? 'فئة جديدة' : 'لسه مبدءتش');
      return '<a class="folder' + (c.custom ? ' custom' : '') + '" href="#/c/' + encodeURIComponent(c.id) + '">' +
        '<div class="folder-top"><div class="emoji">' + catEmoji(c.name) + '</div>' +
        '<h3>' + esc(c.name) + '</h3><span class="count">' + cnt + ' فيديو</span></div>' +
        plats +
        (subs ? '<div class="subs">' + subs + '</div>' : '') +
        '<div class="go">' + prog + ' ←</div></a>';
    }).join("");

    var soonHtml = soonCats.map(function(c){
      return '<div class="folder soon"><div class="folder-top"><div class="emoji">📁</div>' +
        '<h3>' + esc(c.name) + '</h3><span class="count">' + c.count + '</span></div>' +
        '<div class="go">لسه بتتجهز</div></div>';
    }).join("");

    app.innerHTML =
      '<section class="hero">' +
        '<h1>مكتبة الفيديوهات</h1>' +
        '<p>كل فيديوهاتك المحفوظة في مكان واحد، مقسمة فئات ومرقّمة. علّم اللي خلصته بـ«اتفرجت»، وحدّد عناصر تنقلها أو تمسحها.</p>' +
        '<div class="stat-row">' +
          '<span class="stat"><b>' + readyCats.length + '</b> فئة</span>' +
          '<span class="stat"><b>' + totalItems() + '</b> فيديو</span>' +
          '<span class="stat"><b>' + (BASE.sources || []).length + '</b> منصة</span>' +
        '</div>' +
      '</section>' +
      ((moves || dels) ? '<div class="edits-box">' +
        '<span class="grow">تعديلاتك المحفوظة: <b>' + moves + '</b> منقول · <b>' + dels + '</b> محذوف</span>' +
        '<button class="btn" id="homeExport">تصدير التعديلات</button>' +
        '<button class="btn danger" id="homeReset">مسح التعديلات</button>' +
      '</div>' : '') +
      '<div class="section-title">الفئات <small>' + shown.length + ' فئة' +
        (state.platform !== "all" ? (' · ' + esc(platName(state.platform)) + ' · ' + readyCats.filter(function(c){ return itemsFor(c).length > 0; }).reduce(function(a,c){ return a + itemsFor(c).length; }, 0) + ' فيديو') : '') +
      '</small></div>' +
      '<div class="platform-tabs" id="platTabs">' + tabs + '</div>' +
      '<div class="folder-grid" id="folders">' + (folderHtml || '<div class="empty-state">مفيش فئات على المنصة دي لسه.</div>') + '</div>' +
      (soonHtml ? ('<div class="section-title">منصات لسه بتتجهز <small>' + soonCats.length + '</small></div>' +
      '<div class="folder-grid">' + soonHtml + '</div>') : '');

    var hx = document.getElementById("homeExport");
    if (hx) hx.onclick = exportEdits;
    var hr = document.getElementById("homeReset");
    if (hr) hr.onclick = openResetModal;
    document.getElementById("platTabs").addEventListener("click", function(e){
      var b = e.target.closest(".ptab");
      if (!b) return;
      state.platform = b.getAttribute("data-plat");
      renderHome();
    });
  }

  function resolveCat(val){
    if (val == null) return null;
    val = String(val);
    if (model.byId[val]) return {cat: model.byId[val], platform:"all"};
    if (model.legacyById[val]){
      var pre = val.slice(0, val.indexOf(":"));
      return {cat: model.legacyById[val], platform: PREFIX_TO_PLATFORM[pre] || "all"};
    }
    var ci = val.indexOf(":");
    if (ci > 0){
      var nm = val.slice(ci + 1);
      if (model.byId[nm]){
        return {cat: model.byId[nm], platform: PREFIX_TO_PLATFORM[val.slice(0, ci)] || "all"};
      }
    }
    for (var i=0;i<model.cats.length;i++){
      if (model.cats[i].name === val) return {cat: model.cats[i], platform:"all"};
    }
    return null;
  }

  function renderCategory(catVal, keepState){
    state.view = "category";
    var res = resolveCat(catVal);
    if (!res || !res.cat.ready){
      app.innerHTML = '<a class="back" href="#/">→ رجوع للفئات</a><p>الفئة دي مش موجودة.</p>';
      return;
    }
    var cat = res.cat;
    state.catId = cat.id;
    document.title = cat.name + " — مكتبة الفيديوهات";
    if (!keepState){
      state.searchText = ""; state.filter = "all"; state.sub = "all";
      state.catPlatform = res.platform || "all";
      if (state.catPlatform !== "all" && !cat.platforms.some(function(p){ return p.id === state.catPlatform; })){
        state.catPlatform = "all";
      }
    }
    if (state.catPlatform !== "all" && !cat.platforms.some(function(p){ return p.id === state.catPlatform; })){
      state.catPlatform = "all";
    }

    var hasSubs = cat.subs && cat.subs.length > 0;
    var subChips = hasSubs ? ('<div class="chips sub-row" id="subChips">' +
        '<button class="chip' + (state.sub === "all" ? " on" : "") + '" data-sub="all">كل ' + esc(cat.name) + '</button>' +
        cat.subs.map(function(s){
          return '<button class="chip' + (state.sub === s.name ? " on" : "") + '" data-sub="' + esc(s.name) + '">' +
            esc(s.name) + ' · ' + s.count + '</button>';
        }).join("") + '</div>') : '';

    var platChips = '<div class="chips plat-row" id="platChips">' +
      '<button class="chip' + (state.catPlatform === "all" ? " on" : "") + '" data-cplat="all">كل المنصات · ' + cat.count + '</button>' +
      cat.platforms.map(function(p){
        return '<button class="chip' + (state.catPlatform === p.id ? " on" : "") + '" data-cplat="' + esc(p.id) + '">' +
          esc(p.name) + ' · ' + p.count + '</button>';
      }).join("") + '</div>';

    app.innerHTML =
      '<a class="back" href="#/">→ الفئات</a>' +
      '<div class="cat-head">' +
        '<h1>' + catEmoji(cat.name) + ' ' + esc(cat.name) + (cat.custom ? ' <span class="moved-flag">فئة جديدة</span>' : '') + '</h1>' +
        '<div class="meta">' + cat.count + ' فيديو · ' + cat.platforms.length + ' منصة · مرقمين بالترتيب' + (hasSubs ? (' · ' + cat.subs.length + ' فئة فرعية') : '') + '</div>' +
      '</div>' +
      '<div class="progress-row">' +
        '<div class="progress"><i id="bar" style="width:0%"></i></div>' +
        '<span class="progress-label" id="progLabel"></span>' +
      '</div>' +
      '<div class="controls">' +
        '<input class="search" id="search" type="search" placeholder="ابحث داخل الفئة..." value="' + esc(state.searchText) + '" autocomplete="off">' +
        '<div class="chips" id="filterChips">' +
          '<button class="chip' + (state.filter === "all" ? " on" : "") + '" data-filter="all">الكل</button>' +
          '<button class="chip' + (state.filter === "unwatched" ? " on" : "") + '" data-filter="unwatched">لسه</button>' +
          '<button class="chip' + (state.filter === "watched" ? " on" : "") + '" data-filter="watched">اتفرجت</button>' +
        '</div>' +
        '<button class="btn' + (state.selectMode ? " on" : "") + '" id="btnSelect">' + (state.selectMode ? 'إنهاء التحديد' : 'تحديد متعدد') + '</button>' +
        '<button class="btn" id="btnExport">تصدير التعديلات</button>' +
      '</div>' +
      platChips +
      subChips +
      '<div class="grid" id="grid"></div>';

    function scopeItems(){
      if (state.catPlatform === "all") return cat.items;
      return cat.items.filter(function(r){ return r.platform === state.catPlatform; });
    }
    function filtered(){
      var q = (state.searchText || "").trim().toLowerCase();
      return cat.items.filter(function(r){
        if (state.catPlatform !== "all" && r.platform !== state.catPlatform) return false;
        if (state.filter === "watched" && !watched[r.id]) return false;
        if (state.filter === "unwatched" && watched[r.id]) return false;
        if (state.sub !== "all" && (r.sub || "") !== state.sub) return false;
        if (q){
          var hay = ((r.title||"") + " " + (r.desc||"") + " " + (r.author||"")).toLowerCase();
          if (hay.indexOf(q) === -1) return false;
        }
        return true;
      });
    }
    function updateProgress(){
      var scope = scopeItems();
      var w = watchedCount(scope);
      var total = scope.length;
      var pct = total ? Math.round(w * 100 / total) : 0;
      var bar = document.getElementById("bar");
      if (bar) bar.style.width = pct + "%";
      var lbl = document.getElementById("progLabel");
      if (lbl) lbl.innerHTML = '<b>اتفرجت ' + w + '</b> من ' + total + ' · ' + pct + '%' +
        (state.catPlatform !== "all" ? (' · ' + esc(platName(state.catPlatform))) : '');
    }
    function paint(){
      var list = filtered();
      var grid = document.getElementById("grid");
      if (!list.length){
        grid.innerHTML = '<div class="empty-state">مفيش حاجة مطابقة للبحث أو الفلتر ده.</div>';
      } else {
        grid.innerHTML = list.map(function(r){ return cardHtml(r, false); }).join("");
      }
      updateProgress();
    }
    var searchEl = document.getElementById("search");
    searchEl.addEventListener("input", function(){ state.searchText = searchEl.value; paint(); });
    document.getElementById("filterChips").addEventListener("click", function(e){
      var b = e.target.closest("button[data-filter]"); if (!b) return;
      state.filter = b.getAttribute("data-filter");
      this.querySelectorAll(".chip").forEach(function(c){ c.classList.remove("on"); });
      b.classList.add("on"); paint();
    });
    document.getElementById("platChips").addEventListener("click", function(e){
      var b = e.target.closest("button[data-cplat]"); if (!b) return;
      state.catPlatform = b.getAttribute("data-cplat");
      this.querySelectorAll(".chip").forEach(function(c){ c.classList.remove("on"); });
      b.classList.add("on"); paint();
    });
    var subEl = document.getElementById("subChips");
    if (subEl) subEl.addEventListener("click", function(e){
      var b = e.target.closest("button[data-sub]"); if (!b) return;
      state.sub = b.getAttribute("data-sub");
      this.querySelectorAll(".chip").forEach(function(c){ c.classList.remove("on"); });
      b.classList.add("on"); paint();
    });
    document.getElementById("btnSelect").onclick = function(){ setSelectMode(!state.selectMode); };
    document.getElementById("btnExport").onclick = exportEdits;
    bindGrid(document.getElementById("grid"), function(){
      if (state.filter !== "all") paint();
      else updateProgress();
    });
    paint();
  }

  function renderSearch(q, keepState){
    state.view = "search";
    state.q = q;
    state.catId = null;
    document.title = "بحث: " + q + " — مكتبة الفيديوهات";
    var needle = q.trim().toLowerCase();
    var results = [];
    if (needle){
      for (var i=0;i<model.all.length && results.length < 150;i++){
        var r = model.all[i];
        var hay = ((r.title||"") + " " + (r.desc||"") + " " + (r.author||"") + " " + (r.catName||"")).toLowerCase();
        if (hay.indexOf(needle) !== -1) results.push(r);
      }
    }
    app.innerHTML =
      '<a class="back" href="#/">→ الفئات</a>' +
      '<div class="cat-head">' +
        '<h1>🔎 نتيجة البحث</h1>' +
        '<div class="meta">' + (needle ? ('«' + esc(q) + '» · ' + results.length + (results.length >= 150 ? ' (أول 150 نتيجة)' : ' نتيجة')) : 'اكتب كلمة في البحث فوق') + '</div>' +
      '</div>' +
      '<div class="controls">' +
        '<button class="btn' + (state.selectMode ? " on" : "") + '" id="btnSelect">' + (state.selectMode ? 'إنهاء التحديد' : 'تحديد متعدد') + '</button>' +
        '<button class="btn" id="btnExport">تصدير التعديلات</button>' +
      '</div>' +
      '<div class="grid" id="grid"></div>';
    document.getElementById("btnSelect").onclick = function(){ setSelectMode(!state.selectMode); };
    document.getElementById("btnExport").onclick = exportEdits;
    var grid = document.getElementById("grid");
    grid.innerHTML = results.length
      ? results.map(function(r){ return cardHtml(r, true); }).join("")
      : '<div class="empty-state">' + (needle ? 'مفيش نتائج للبحث ده.' : 'ابحث عن أي حاجة في كل الفئات.') + '</div>';
    bindGrid(grid);
  }

  function route(){
    clearSelection();
    closeModal();
    var h = location.hash || "#/";
    var mCat = h.match(/^#\/c\/(.+)$/);
    var mSearch = h.match(/^#\/s\/(.*)$/);
    if (mCat){
      renderCategory(decodeURIComponent(mCat[1]));
      document.getElementById("topSearch").value = "";
    } else if (mSearch){
      var q = decodeURIComponent(mSearch[1]);
      document.getElementById("topSearch").value = q;
      renderSearch(q);
    } else {
      renderHome();
      document.getElementById("topSearch").value = "";
    }
    renderActionBar();
    window.scrollTo(0, 0);
  }

  document.getElementById("topSearchForm").addEventListener("submit", function(e){
    e.preventDefault();
    var q = document.getElementById("topSearch").value.trim();
    if (!q) return;
    location.hash = "#/s/" + encodeURIComponent(q);
  });

  window.addEventListener("hashchange", route);
  route();
})();
