(() => {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const app = $("#app");
  const weekSelect = $("#weekSelect");
  const state = { weeks: [], week: null, filter: "전체", cache: {} };

  const TYPE_TONE = { 추락: "fall", 떨어짐: "fall", 부딪힘: "hit", 충돌: "hit", 맞음: "drop", 낙하: "drop", 무너짐: "collapse", 붕괴: "collapse", 끼임: "caught", 깔림: "tip", 뒤집힘: "tip", 감전: "elec", 화재: "fire", 폭발: "fire", 질식: "gas", 중독: "gas" };
  const tone = (t = "") => { for (const k in TYPE_TONE) if (t.includes(k)) return TYPE_TONE[k]; return "etc"; };
  const shortType = (t = "") => t.replace(/\(.*\)/, "").trim() || t;
  const esc = (s = "") => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  // 장항공장 적용 설명: 4개 행(원인·유사 위험 장소·현장 확인·당부) + 핵심 메시지
  const PLANT_ROWS = [
    ["cause", "사고 핵심 원인"],
    ["places", "우리 장항공장이라면?", "(유사 위험 장소)"],
    ["checks", "현장 확인 사항"],
    ["asks", "안전보건파트", "당부 사항"],
  ];
  // 근거 문서명만 추리기: "문서A – '단계' / 위험요인 '...', 문서B – ..." → "문서A, 문서B"
  const srcDocs = (src = "") => { const m = [...src.matchAll(/(?:^|,\s*)([^,'/–]+?)\s+–\s/g)].map(x => x[1].trim()); return m.length ? m.join(", ") : src; };
  const MATCH_TONE = { 상: "hi", 중: "mid", 하: "lo", 없음: "none" };
  const plantTable = (p, slide = false) => `
    <div class="plant-table">${PLANT_ROWS.filter(([k]) => p[k]?.length).map(([k, h1, h2]) => `
      <div class="plant-row plant-${k}">
        <div class="plant-h">${esc(h1)}${h2 ? `<br/><small>${esc(h2)}</small>` : ""}</div>
        <ul class="plant-d">${p[k].map(x => `<li>${esc(x)}</li>`).join("")}</ul>
      </div>`).join("")}
    </div>
    ${p.message ? `<p class="plant-msg">핵심 메시지 <span aria-hidden="true">▶</span> ${esc(p.message)}</p>` : ""}
    ${slide
      ? (p.source ? `<p class="plant-src">근거: ${esc(srcDocs(p.source))}</p>` : "")
      : `${p.match ? `<p class="plant-match"><span class="match match-${MATCH_TONE[p.match] || "none"}">작업지도서 적합도 ${esc(p.match)}</span>${p.reason ? ` ${esc(p.reason)}` : ""}</p>` : ""}
         ${p.source ? `<details class="plant-src"><summary>근거: ${esc(srcDocs(p.source))}</summary><p>${esc(p.source)}</p></details>` : ""}`}`;
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} },
  };

  async function loadJSON(url) {
    const r = await fetch(url, { cache: "no-cache" });
    if (!r.ok) throw new Error(url + " " + r.status);
    return r.json();
  }
  async function getWeek(id) {
    if (!state.cache[id]) state.cache[id] = await loadJSON(`data/${id}.json`);
    return state.cache[id];
  }

  // ---------- 선택(TBM 포함) 상태 ----------
  const selKey = id => `tbm-sel:${id}`;
  const getSel = w => new Set(store.get(selKey(w.id), w.cases.map(c => c.no)));
  const setSel = (w, set) => store.set(selKey(w.id), [...set].sort((a, b) => a - b));

  // ---------- 라우팅 ----------
  async function route() {
    const parts = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
    let id = parts[0] === "w" ? parts[1] : null;
    if (!id || !state.weeks.some(w => w.id === id)) id = state.weeks[0]?.id;
    if (!id) { app.innerHTML = `<div class="empty">등록된 주차 자료가 없습니다.</div>`; return; }
    const week = await getWeek(id);
    if (state.week?.id !== week.id) state.filter = "전체";
    state.week = week;
    weekSelect.value = id;
    $("#footerOrg").textContent = week.org ? `작성: ${week.org}` : "";
    const no = parts[0] === "w" && parts[2] ? Number(parts[2]) : null;
    const c = no && week.cases.find(x => x.no === no);
    if (c) renderDetail(week, c); else renderList(week);
    app.focus({ preventScroll: true });
  }

  // ---------- 목록 ----------
  function renderList(week) {
    document.title = `${week.label} · TBM 중대재해 사례`;
    const counts = {};
    week.cases.forEach(c => { const t = shortType(c.type); counts[t] = (counts[t] || 0) + 1; });
    const types = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    const sel = getSel(week);
    const list = week.cases.filter(c => state.filter === "전체" || shortType(c.type) === state.filter);
    const top = types[0];

    app.innerHTML = `
      <section class="hero">
        <div class="hero-text">
          <p class="eyebrow">${esc(week.title)}</p>
          <h1>${esc(week.label)}</h1>
          <p class="hero-sub">${week.published ? esc(fmtDate(week.published)) + " 배포 · " : ""}${esc(week.org || "")}</p>
        </div>
        <div class="stats">
          <div class="stat"><b>${week.cases.length}</b><span>발생 사례</span></div>
          ${top ? `<div class="stat stat-${tone(top[0])} tone-${tone(top[0])}"><b>${top[1]}</b><span>최다 유형 · ${esc(top[0])}</span></div>` : ""}
          <div class="stat"><b>${new Set(week.cases.map(c => c.industry)).size}</b><span>업태 수</span></div>
        </div>
      </section>

      <section class="typebar" aria-label="재해 유형">
        <div class="typebar-track">${types.map(([t, n]) =>
          `<i class="seg tone-${tone(t)}" style="flex:${n}" title="${esc(t)} ${n}건"></i>`).join("")}</div>
        <div class="chips" role="tablist">
          ${[["전체", week.cases.length], ...types].map(([t, n]) =>
            `<button type="button" role="tab" class="chip ${t === "전체" ? "" : "tone-" + tone(t)}" aria-selected="${state.filter === t}" data-filter="${esc(t)}">
              ${t === "전체" ? "" : '<i class="dot"></i>'}${esc(t)} <em>${n}</em></button>`).join("")}
        </div>
      </section>

      <div class="list-head">
        <p><b id="selCount">${sel.size}</b>건이 TBM에 포함됩니다 <span class="muted">— 카드의 체크로 오늘 다룰 사례를 고르세요</span></p>
        <div class="list-tools">
          <button type="button" class="btn btn-ghost" data-sel="all">모두 선택</button>
          <button type="button" class="btn btn-ghost" data-sel="none">선택 해제</button>
          <button type="button" class="btn btn-ghost" onclick="window.print()">인쇄</button>
        </div>
      </div>

      <section class="grid">
        ${list.map(c => card(week, c, sel.has(c.no))).join("") || `<div class="empty">해당 유형의 사례가 없습니다.</div>`}
      </section>`;

    app.querySelectorAll("[data-filter]").forEach(b => b.onclick = () => { state.filter = b.dataset.filter; renderList(week); });
    app.querySelectorAll("[data-sel]").forEach(b => b.onclick = () => {
      setSel(week, new Set(b.dataset.sel === "all" ? week.cases.map(c => c.no) : []));
      renderList(week);
    });
    app.querySelectorAll(".pick input").forEach(inp => inp.onchange = () => {
      const s = getSel(week);
      inp.checked ? s.add(+inp.value) : s.delete(+inp.value);
      setSel(week, s);
      $("#selCount").textContent = s.size;
      inp.closest(".card").classList.toggle("unpicked", !inp.checked);
    });
  }

  function card(week, c, picked) {
    const t = tone(c.type);
    return `
      <article class="card ${picked ? "" : "unpicked"}">
        <a class="card-link" href="#/w/${week.id}/${c.no}" aria-label="${esc(c.title)} 상세 보기"></a>
        <div class="card-media">
          ${c.poster ? `<img src="${esc(c.poster)}" alt="" loading="lazy" />` : ""}
          <span class="badge tone-${t}">${esc(shortType(c.type))}</span>
        </div>
        <div class="card-body">
          <p class="card-no">사례 ${String(c.no).padStart(2, "0")}</p>
          <h3>${esc(c.title)}</h3>
          <p class="card-meta">${esc(shortDate(c.datetime))} · ${esc(c.region || "")} · ${esc(c.industry || "")}</p>
        </div>
        <label class="pick" title="TBM에 포함">
          <input type="checkbox" value="${c.no}" ${picked ? "checked" : ""} />
          <span>TBM</span>
        </label>
      </article>`;
  }

  // ---------- 상세 ----------
  function renderDetail(week, c) {
    document.title = `${c.title} · TBM 중대재해 사례`;
    const i = week.cases.indexOf(c);
    const prev = week.cases[i - 1], next = week.cases[i + 1];
    const t = tone(c.type);
    app.innerHTML = `
      <nav class="crumbs"><a href="#/w/${week.id}">← ${esc(week.label)} 목록</a></nav>
      <article class="detail">
        <figure class="detail-poster">
          ${c.poster ? `<button type="button" class="zoom" aria-label="포스터 크게 보기"><img src="${esc(c.poster)}" alt="중대재해 발생 알림 포스터: ${esc(c.title)}" /></button>` : ""}
          <figcaption>포스터를 누르면 크게 볼 수 있습니다</figcaption>
        </figure>
        <div class="detail-body">
          <p class="card-no">사례 ${String(c.no).padStart(2, "0")} / ${week.cases.length}</p>
          <h1>${esc(c.title)}</h1>
          <dl class="facts">
            <div><dt>일시</dt><dd>${esc(c.datetime || "-")}</dd></div>
            <div><dt>지역</dt><dd>${esc(c.region || "-")}</dd></div>
            <div><dt>업태</dt><dd>${esc(c.industry || "-")}</dd></div>
            <div><dt>재해 형태</dt><dd><span class="badge tone-${t}">${esc(c.type || "-")}</span></dd></div>
          </dl>

          <section class="block">
            <h2>사고 내용</h2>
            <p class="summary">${esc(c.summary || "")}</p>
          </section>

          <section class="block block-measure">
            <h2><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2 4 5v6c0 5 3.4 9.4 8 11 4.6-1.6 8-6 8-11V5z" fill="currentColor"/><path d="m8.5 12 2.5 2.5 4.5-5" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>재발방지대책</h2>
            <ol class="measures">${c.measures.map(m => `<li>${esc(m)}</li>`).join("")}</ol>
          </section>

          ${c.plant ? `
          <section class="block block-plant">
            <h2>장항공장 적용 설명</h2>
            ${plantTable(c.plant)}
          </section>` : `
          <section class="block block-plant pending">
            <h2>장항공장 적용 설명</h2>
            <p class="muted">AI Atlas(장항공장 작업지도서·위험성평가) 확인 전입니다. 안전보건파트 확인 후 추가됩니다.</p>
          </section>`}

          <section class="block">
            <h2>관련 법령 <small>${esc(c.lawSource || "")}</small></h2>
            ${c.laws.map((l, k) => `
              <details class="law" ${k === 0 ? "open" : ""}>
                <summary>${esc(l.article)}</summary>
                <ul>${l.items.map(x => `<li>${esc(x)}</li>`).join("")}</ul>
              </details>`).join("")}
          </section>

          <div class="detail-actions">
            <button type="button" class="btn btn-primary" id="tbmHere">이 사례부터 TBM 진행</button>
          </div>
        </div>
      </article>
      <nav class="pager">
        ${prev ? `<a href="#/w/${week.id}/${prev.no}"><small>이전 사례</small>${esc(prev.title)}</a>` : "<span></span>"}
        ${next ? `<a class="next" href="#/w/${week.id}/${next.no}"><small>다음 사례</small>${esc(next.title)}</a>` : "<span></span>"}
      </nav>`;
    window.scrollTo({ top: 0 });
    const z = $(".zoom", app);
    if (z) z.onclick = () => openLightbox(c.poster);
    $("#tbmHere").onclick = () => startTBM(c.no, true);
  }

  // ---------- 라이트박스 ----------
  const lb = $("#lightbox");
  function openLightbox(src) { $("#lightboxImg").src = src; lb.hidden = false; }
  lb.onclick = () => { lb.hidden = true; };

  // ---------- TBM 발표 모드 ----------
  const tbm = $("#tbm"), stage = $("#tbmStage");
  const tb = { slides: [], i: 0 };

  function startTBM(fromNo, includeAll) {
    const w = state.week; if (!w) return;
    const sel = getSel(w);
    let cases = includeAll ? w.cases.filter(c => c.no >= fromNo) : w.cases.filter(c => sel.has(c.no));
    if (!cases.length) cases = w.cases;
    tb.slides = [{ kind: "cover", cases }, ...cases.flatMap(c => c.plant ? [{ kind: "case", c }, { kind: "plant", c }] : [{ kind: "case", c }]), { kind: "close", cases }];
    tb.i = fromNo && includeAll ? 1 : 0;
    tbm.hidden = false;
    document.body.classList.add("tbm-open");
    drawTBM();
  }
  function closeTBM() {
    tbm.hidden = true;
    document.body.classList.remove("tbm-open");
    if (document.fullscreenElement) document.exitFullscreen?.();
  }
  function go(d) { const n = tb.i + d; if (n < 0 || n >= tb.slides.length) return; tb.i = n; drawTBM(); }

  function drawTBM() {
    const s = tb.slides[tb.i], w = state.week, total = tb.slides.length;
    const caseList = tb.slides.filter(x => x.kind === "case").map(x => x.c);
    $("#tbmProgress").textContent = s.c ? `${caseList.indexOf(s.c) + 1} / ${caseList.length}` : s.kind === "cover" ? "시작" : "마무리";
    $("#tbmBar").style.width = `${(tb.i / (total - 1)) * 100}%`;
    $("#tbmPrev").disabled = tb.i === 0;
    $("#tbmNext").disabled = tb.i === total - 1;

    if (s.kind === "cover") {
      const counts = {};
      s.cases.forEach(c => { const t = shortType(c.type); counts[t] = (counts[t] || 0) + 1; });
      stage.innerHTML = `
        <div class="ts ts-cover">
          <p class="eyebrow">작업 전 안전점검회의 · TBM</p>
          <h1>중대재해 발생 알림<br/>사례 교육</h1>
          <p class="ts-week">${esc(w.label)}</p>
          <div class="ts-counts">${Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([t, n]) =>
            `<span class="badge tone-${tone(t)}">${esc(t)} ${n}건</span>`).join("")}</div>
          <p class="ts-hint">→ 키 또는 화면을 넘겨 시작하세요</p>
          <span class="ts-logo"><img src="hansol-logo.png" alt="한솔제지" /></span>
        </div>`;
    } else if (s.kind === "case") {
      const c = s.c, t = tone(c.type);
      stage.innerHTML = `
        <div class="ts ts-case">
          ${c.poster ? `<img class="ts-poster" src="${esc(c.poster)}" alt="중대재해 발생 알림 포스터: ${esc(c.title)}" />` : ""}
          <div class="ts-info">
            <div class="ts-tags"><span class="badge tone-${t}">${esc(shortType(c.type))}</span><span>${esc(c.datetime || "")}</span><span>${esc(c.region || "")} · ${esc(c.industry || "")}</span></div>
            <h2>${esc(c.title)}</h2>
            <p class="ts-summary">${esc(c.summary || "")}</p>
            <div class="ts-measure">
              <h3>이렇게 예방합시다</h3>
              <ol>${c.measures.map(m => `<li>${esc(m)}</li>`).join("")}</ol>
            </div>
            <p class="ts-law">${c.laws.map(l => esc(l.article.replace(/\s*-.*$/, ""))).join(" · ")} <span>(${esc(c.lawSource || "")})</span></p>
          </div>
        </div>`;
    } else if (s.kind === "plant") {
      const c = s.c;
      stage.innerHTML = `
        <div class="ts ts-plant">
          <div class="plant-sheet">
            <header class="plant-head">
              <h2><span>[장항공장 적용 설명]</span> ${esc(c.title)}</h2>
              <img src="hansol-logo.png" alt="한솔제지" />
            </header>
            ${plantTable(c.plant, true)}
          </div>
        </div>`;
    } else {
      const byType = {};
      const msgs = s.cases.filter(c => c.plant?.message);
      s.cases.forEach(c => { const t = shortType(c.type); (byType[t] ||= new Set()); c.measures.forEach(m => byType[t].size < 2 && byType[t].add(m)); });
      stage.innerHTML = `
        <div class="ts ts-close">
          <p class="eyebrow">오늘의 핵심 정리</p>
          <h1>우리 작업장에서도 일어날 수 있습니다</h1>
          ${msgs.length ? `
          <ul class="ts-msgs">${msgs.map(c => `<li><span class="badge tone-${tone(c.type)}">${esc(shortType(c.type))}</span>${esc(c.plant.message)}</li>`).join("")}</ul>` : `
          <div class="ts-sum">${Object.entries(byType).map(([t, ms]) => `
            <div class="ts-sum-item tone-${tone(t)}"><span class="badge tone-${tone(t)}">${esc(t)}</span>
              <ul>${[...ms].map(m => `<li>${esc(m)}</li>`).join("")}</ul></div>`).join("")}</div>`}
          <p class="ts-chant">작업 전 위험요인 확인! 안전수칙 준수! <b>좋아! 좋아! 좋아!</b></p>
        </div>`;
    }
  }

  $("#tbmBtn").onclick = () => startTBM();
  $("#tbmClose").onclick = closeTBM;
  $("#tbmPrev").onclick = () => go(-1);
  $("#tbmNext").onclick = () => go(1);
  $("#tbmFs").onclick = () => document.fullscreenElement ? document.exitFullscreen() : tbm.requestFullscreen?.();
  document.addEventListener("keydown", e => {
    if (!lb.hidden && e.key === "Escape") { lb.hidden = true; return; }
    if (tbm.hidden) return;
    if (["ArrowRight", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); go(1); }
    else if (["ArrowLeft", "PageUp", "Backspace"].includes(e.key)) { e.preventDefault(); go(-1); }
    else if (e.key === "Escape" && !document.fullscreenElement) closeTBM();
    else if (e.key === "f" || e.key === "F") $("#tbmFs").click();
    else if (e.key === "Home") { tb.i = 0; drawTBM(); }
    else if (e.key === "End") { tb.i = tb.slides.length - 1; drawTBM(); }
  });
  let sx = null;
  stage.addEventListener("touchstart", e => { sx = e.touches[0].clientX; }, { passive: true });
  stage.addEventListener("touchend", e => {
    if (sx == null) return; const dx = e.changedTouches[0].clientX - sx; sx = null;
    if (Math.abs(dx) > 50) go(dx < 0 ? 1 : -1);
  });

  // ---------- 날짜 ----------
  function fmtDate(iso) { const [y, m, d] = iso.split("-").map(Number); return `${y}년 ${m}월 ${d}일`; }
  function shortDate(s = "") { const m = s.match(/(\d+)월\s*(\d+)일(\([^)]*\))?/); return m ? `${m[1]}/${m[2]}${m[3] || ""}` : s; }

  // ---------- 시작 ----------
  (async () => {
    try {
      state.weeks = await loadJSON("data/weeks.json");
      weekSelect.innerHTML = state.weeks.map(w => `<option value="${esc(w.id)}">${esc(w.label)} (${w.count}건)</option>`).join("");
      weekSelect.onchange = () => { location.hash = `#/w/${weekSelect.value}`; };
      window.addEventListener("hashchange", route);
      await route();
    } catch (e) {
      app.innerHTML = `<div class="empty">자료를 불러오지 못했습니다. 잠시 후 다시 시도하세요.<br/><small>${esc(e.message)}</small></div>`;
    }
  })();
})();
