(function(){
  "use strict";
  var LIB = window.LIB || {categories:[]};
  var app = document.getElementById("app");
  var KEY = "vl_watched_v1";
  var state = { q:"", filter:"all", sub:"all" };

  function loadWatched(){
    try { return JSON.parse(localStorage.getItem(KEY) || "{}") || {}; }
    catch(e){ return {}; }
  }
  var watched = loadWatched();
  function saveWatched(){
    try { localStorage.setItem(KEY, JSON.stringify(watched)); } catch(e){}
  }
  function isWatched(id){ return !!watched[id]; }
  function toggleWatched(id){
    if (watched[id]) delete watched[id]; else watched[id] = 1;
    saveWatched();
  }
  function esc(s){
    return String(s == null ? "" : s)
      .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
      .replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }
  function catEmoji(name){
    if (name === "الأنمي") return "⛩️";
    if (name === "اقتباسات") return "❝";
    return "📁";
  }
  function catByName(name){
    for (var i=0;i<LIB.categories.length;i++) if (LIB.categories[i].name === name) return LIB.categories[i];
    return null;
  }
  var readyCats = LIB.categories.filter(function(c){ return c.ready; });
  var soonCats = LIB.categories.filter(function(c){ return !c.ready; });
  var totalReady = readyCats.reduce(function(s,c){ return s + c.count; }, 0);

  function renderHome(){
    document.title = "مكتبة الفيديوهات";
    var readyHtml = readyCats.map(function(c){
      var subs = (c.subs || []).slice(0,4).map(function(s){
        return '<span class="sub">' + esc(s.name) + ' · ' + s.count + '</span>';
      }).join("");
      var w = c.items.filter(function(it){ return isWatched(it.id); }).length;
      var progress = w > 0 ? ('اتفرجت ' + w + ' من ' + c.count) : 'لسه مبدءتش';
      return '<a class="folder" href="#/c/' + encodeURIComponent(c.name) + '">' +
        '<div class="folder-top"><div class="emoji">' + catEmoji(c.name) + '</div>' +
        '<h3>' + esc(c.name) + '</h3><span class="count">' + c.count + ' فيديو</span></div>' +
        (subs ? '<div class="subs">' + subs + '</div>' : '') +
        '<div class="go">' + progress + ' ←</div></a>';
    }).join("");

    var soonHtml = soonCats.map(function(c){
      return '<div class="folder soon"><div class="folder-top"><div class="emoji">📁</div>' +
        '<h3>' + esc(c.name) + '</h3><span class="count">' + c.count + '</span></div>' +
        '<div class="go">لسه بتتجهز</div></div>';
    }).join("");

    app.innerHTML =
      '<section class="hero">' +
        '<h1>مكتبة الفيديوهات</h1>' +
        '<p>فيديوهاتك المحفوظة والمعجب بها من إنستجرام، مرتبة ومرقمة. افتح الفئة، علّم اللي خلصته بـ«اتفرجت»، وكمّل من حيث وقفت.</p>' +
        '<div class="stat-row">' +
          '<span class="stat"><b>' + readyCats.length + '</b> فئتين جاهزين</span>' +
          '<span class="stat"><b>' + totalReady + '</b> فيديو فيهم</span>' +
          '<span class="stat"><b>' + LIB.total_classified + '</b> فيديو مصنّف من إنستجرام</span>' +
        '</div>' +
      '</section>' +
      '<div class="section-title">الفئات الجاهزة <small>افتح الفئة وابدأ</small></div>' +
      '<div class="folder-grid">' + readyHtml + '</div>' +
      '<div class="section-title">فئات لسه بتتجهز <small>' + soonCats.length + ' فئة</small></div>' +
      '<div class="folder-grid">' + soonHtml + '</div>';
  }

  function cardHtml(it, cat){
    var w = isWatched(it.id);
    var title = it.title || ("ريل من " + (it.author || ""));
    var desc = it.desc || "";
    var typeLabel = it.type === "reel" ? "ريل" : "بوست";
    var phName = it.author || it.title || "";
    return '<article class="card' + (w ? ' watched' : '') + '" data-id="' + esc(it.id) + '">' +
      '<div class="thumb" data-cat="' + esc(cat.name) + '">' +
        '<img loading="lazy" src="' + esc(it.thumb) + '" alt="' + esc(title) + '" onerror="this.parentNode.classList.add(\'noimg\')">' +
        '<div class="ph"><div class="ph-icon">' + catEmoji(cat.name) + '</div><div class="ph-name">' + esc(phName) + '</div></div>' +
        '<span class="num">#' + it.n + '</span>' +
        '<span class="type">' + typeLabel + '</span>' +
        '<span class="watched-flag">اتفرجت ✓</span>' +
      '</div>' +
      '<div class="card-body">' +
        '<h3 class="card-title">' + esc(title) + '</h3>' +
        (desc ? '<p class="card-desc">' + esc(desc) + '</p>' : '') +
        '<div class="card-foot">' +
          '<span class="author">' + esc(it.author || "") + '</span>' +
          '<a class="open-link" href="' + esc(it.url) + '" target="_blank" rel="noopener">افتح ↗</a>' +
          '<button class="watch-btn" type="button" data-toggle="' + esc(it.id) + '">' + (w ? 'اتفرجت ✓' : 'اتفرجت') + '</button>' +
        '</div>' +
      '</div>' +
    '</article>';
  }

  function filteredItems(cat){
    var q = state.q.trim().toLowerCase();
    return cat.items.filter(function(it){
      if (state.filter === "watched" && !isWatched(it.id)) return false;
      if (state.filter === "unwatched" && isWatched(it.id)) return false;
      if (state.sub !== "all" && (it.sub || "") !== state.sub) return false;
      if (q){
        var hay = ((it.title||"") + " " + (it.desc||"") + " " + (it.author||"")).toLowerCase();
        if (hay.indexOf(q) === -1) return false;
      }
      return true;
    });
  }

  function renderCategory(name){
    var cat = catByName(name);
    if (!cat || !cat.ready){
      app.innerHTML = '<a class="back" href="#/">← رجوع للفئات</a><p>الفئة دي مش موجودة.</p>';
      return;
    }
    document.title = cat.name + " — مكتبة الفيديوهات";
    state.q = ""; state.filter = "all"; state.sub = "all";

    var subChips = "";
    if (cat.subs && cat.subs.length){
      subChips = '<div class="chips sub-row" id="subChips">' +
        '<button class="chip on" data-sub="all">كل الأنمي</button>' +
        cat.subs.map(function(s){
          return '<button class="chip" data-sub="' + esc(s.name) + '">' + esc(s.name) + ' · ' + s.count + '</button>';
        }).join("") + '</div>';
    }

    app.innerHTML =
      '<a class="back" href="#/">→ الفئات</a>' +
      '<div class="cat-head">' +
        '<h1>' + catEmoji(cat.name) + ' ' + esc(cat.name) + '</h1>' +
        '<div class="meta">' + cat.count + ' فيديو · مرقمين بالترتيب</div>' +
      '</div>' +
      '<div class="progress-row">' +
        '<div class="progress"><i id="bar" style="width:0%"></i></div>' +
        '<span class="progress-label" id="progLabel"></span>' +
      '</div>' +
      '<div class="controls">' +
        '<input class="search" id="search" type="search" placeholder="ابحث في العنوان أو الوصف أو المؤلف..." autocomplete="off">' +
        '<div class="chips" id="filterChips">' +
          '<button class="chip on" data-filter="all">الكل</button>' +
          '<button class="chip" data-filter="unwatched">لسه</button>' +
          '<button class="chip" data-filter="watched">اتفرجت</button>' +
        '</div>' +
      '</div>' +
      subChips +
      '<div class="grid" id="grid"></div>';

    function paint(){
      var list = filteredItems(cat);
      var grid = document.getElementById("grid");
      if (!list.length){
        grid.innerHTML = '<div class="empty-state">مفيش حاجة مطابقة للبحث أو الفلتر ده.</div>';
      } else {
        grid.innerHTML = list.map(function(it){ return cardHtml(it, cat); }).join("");
      }
      var w = cat.items.filter(function(it){ return isWatched(it.id); }).length;
      var pct = cat.count ? Math.round(w * 100 / cat.count) : 0;
      document.getElementById("bar").style.width = pct + "%";
      document.getElementById("progLabel").innerHTML = '<b>اتفرجت ' + w + '</b> من ' + cat.count + ' · ' + pct + '%';
    }

    var searchEl = document.getElementById("search");
    searchEl.addEventListener("input", function(){
      state.q = searchEl.value; paint();
    });
    document.getElementById("filterChips").addEventListener("click", function(e){
      var b = e.target.closest("button[data-filter]"); if (!b) return;
      state.filter = b.getAttribute("data-filter");
      this.querySelectorAll(".chip").forEach(function(c){ c.classList.remove("on"); });
      b.classList.add("on");
      paint();
    });
    var subEl = document.getElementById("subChips");
    if (subEl) subEl.addEventListener("click", function(e){
      var b = e.target.closest("button[data-sub]"); if (!b) return;
      state.sub = b.getAttribute("data-sub");
      this.querySelectorAll(".chip").forEach(function(c){ c.classList.remove("on"); });
      b.classList.add("on");
      paint();
    });
    document.getElementById("grid").addEventListener("click", function(e){
      var btn = e.target.closest("button[data-toggle]");
      if (!btn) return;
      var id = btn.getAttribute("data-toggle");
      toggleWatched(id);
      var card = btn.closest(".card");
      var nowW = isWatched(id);
      card.classList.toggle("watched", nowW);
      btn.textContent = nowW ? "اتفرجت ✓" : "اتفرجت";
      paintProgressOnly();
    });
    function paintProgressOnly(){
      var w = cat.items.filter(function(it){ return isWatched(it.id); }).length;
      var pct = cat.count ? Math.round(w * 100 / cat.count) : 0;
      document.getElementById("bar").style.width = pct + "%";
      document.getElementById("progLabel").innerHTML = '<b>اتفرجت ' + w + '</b> من ' + cat.count + ' · ' + pct + '%';
      // keep filtered view in sync when "لسه"/"اتفرجت" filter is active
      if (state.filter !== "all"){
        var list = filteredItems(cat);
        if (list.length !== document.querySelectorAll("#grid .card").length) paint();
      }
    }

    paint();
  }

  function route(){
    var h = location.hash || "#/";
    var m = h.match(/^#\/c\/(.+)$/);
    if (m){ renderCategory(decodeURIComponent(m[1])); }
    else { renderHome(); }
    window.scrollTo(0, 0);
  }
  window.addEventListener("hashchange", route);
  route();
})();
