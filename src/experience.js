/* Local presentation only. Native Streamlit widgets retain all data/state handling. */
(() => {
  const hostWindow = window.parent;
  const document = hostWindow.document;
  const requestAnimationFrame = hostWindow.requestAnimationFrame.bind(hostWindow);
  if (hostWindow.stayOptExperience) { hostWindow.stayOptExperience.refresh(); return; }
  const reduced = hostWindow.matchMedia('(prefers-reduced-motion: reduce)');
  const animate = (el, frames, options = {}) => {
    if (!el || reduced.matches) return;
    return el.animate(frames, {duration: 520, easing: 'cubic-bezier(.22,1,.36,1)', ...options});
  };
  const seen = new WeakSet();
  const values = new WeakMap();
  let selectedTab = null, selectedIndex = 0, framePending = false;
  let entrance = null, returnFocus = null, entranceTimer = null;
  const lobbyImageUrl = '/app/static/hotel-lobby-v2.png';
  const lobbyPreload = new hostWindow.Image();
  let imageLoaded = false;
  const lobbyReady = new Promise(resolve => {
    lobbyPreload.onload = () => { imageLoaded = true; resolve(true); };
    lobbyPreload.onerror = () => resolve(false);
    lobbyPreload.src = lobbyImageUrl;
  });
  const setAppInert = (value) => { const app = document.querySelector('#root') || document.querySelector('.stApp'); if (app) app.inert = value; };

  function openEntrance() {
    if (entrance) return;
    returnFocus = document.activeElement;
    entrance = document.createElement('section');
    entrance.className = 'hotel-entrance';
    entrance.setAttribute('role', 'dialog');
    entrance.setAttribute('aria-modal', 'true');
    entrance.setAttribute('aria-labelledby', 'entrance-title');
    entrance.setAttribute('tabindex', '-1');
    entrance.innerHTML = `
      <div class="entrance-world" aria-hidden="true">
        <div class="entrance-lobby">
          <img class="lobby-photograph" src="${lobbyImageUrl}" alt="" decoding="async" fetchpriority="high">
          <div class="lobby-atmosphere"></div>
        </div>
        <div class="entrance-door entrance-door-left"><i></i><span></span></div>
        <div class="entrance-door entrance-door-right"><i></i><span></span></div>
        <div class="entrance-threshold"></div>
      </div>
      <div class="entrance-reading-shade" aria-hidden="true"></div>
      <div class="entrance-topline"><span>STAYOPT / HOSPITALITY INTELLIGENCE</span><span>WELCOME HOME</span></div>
      <div class="entrance-content">
        <div class="entrance-emblem" aria-hidden="true"><svg viewBox="0 0 64 72" fill="none"><path d="M8 68V29a24 24 0 0 1 48 0v39M19 68V30a13 13 0 0 1 26 0v38M32 5v63M3 68h58" stroke="currentColor" stroke-width="1.3"/></svg></div>
        <p class="entrance-eyebrow">YOUR NEXT CHAPTER IN HOSPITALITY</p>
        <h1 id="entrance-title">좋은 운영의 시작,<br>StayOpt에 오신 것을 환영합니다.</h1>
        <p class="entrance-description">예약 하나부터 호텔의 내일까지.<br>데이터와 함께 더 섬세한 운영을 시작하세요.</p>
        <p class="entrance-hint" role="status">잠시 후 문이 열립니다. 호텔의 내일로 함께 들어가세요.</p>
      </div>
      <div class="entrance-bottomline"><span>A THOUGHTFUL STAY. A SMARTER TOMORROW.</span><span>01 — WELCOME</span></div>
      <div class="entrance-arrival-label" aria-hidden="true"><span>STAYOPT</span><small>한 걸음 더 나은 호텔 운영으로.</small></div>
      <div class="entrance-light-spill" aria-hidden="true"></div>`;
    document.body.appendChild(entrance);
    document.documentElement.classList.add('stayopt-controller-ready');
    const opened = entrance;
    lobbyReady.then(ready => {
      if (opened.isConnected) opened.classList.toggle('is-lobby-ready', ready);
    });
    setAppInert(true);
    entrance.focus({preventScroll:true});
    entrance.addEventListener('keydown', event => {
      if (event.key === 'Tab') event.preventDefault();
    });
    // Automatic on every full page load; internal Streamlit reruns reuse this controller.
    hostWindow.setTimeout(() => {if (entrance === opened) closeEntrance();}, 1100);
  }

  async function closeEntrance() {
    if (!entrance || entrance.classList.contains('is-entering') || entrance.classList.contains('is-preparing')) return;
    const closing = entrance;
    const finish = () => {
      if (entrance !== closing) return;
      if (entranceTimer !== null) { hostWindow.clearTimeout(entranceTimer); entranceTimer = null; }
      closing.remove(); entrance = null; setAppInert(false);
      document.documentElement.classList.remove('stayopt-arriving');
      document.documentElement.classList.remove('stayopt-cinematic-active');
      const target = returnFocus?.isConnected && returnFocus !== document.body ? returnFocus : document.querySelector('[role="tab"][aria-selected="true"]');
      target?.focus({preventScroll:true});
      animate(document.querySelector('[data-testid="stMainBlockContainer"]'), [{opacity:.3,transform:'translateY(20px)'},{opacity:1,transform:'translateY(0)'}], {duration:700});
      document.querySelectorAll('[data-count]').forEach(el => {values.delete(el); countValue(el);});
      document.querySelectorAll('.risk-gauge-fill').forEach(el => values.delete(el));
      refresh();
    };
    // The user requires the full entrance automatically. Dashboard/automatic
    // effects continue to honor the system motion preference separately.
    if (!imageLoaded) {
      closing.classList.add('is-preparing');
      closing.querySelector('.entrance-hint').textContent = '로비를 준비하고 있어요…';
      await Promise.race([lobbyReady, new Promise(resolve => hostWindow.setTimeout(resolve, 1800))]);
      if (entrance !== closing) return;
      closing.classList.remove('is-preparing');
    }
    closing.classList.add('is-entering');
    document.documentElement.classList.add('stayopt-arriving');
    document.documentElement.classList.add('stayopt-cinematic-active');
    const revealDeadline = Date.now() + 18000;
    const revealWorkspace = () => {
      if (entrance !== closing) return;
      const ready = document.querySelector('[role="tab"]') || document.querySelector('[data-testid="stException"], [data-testid="stAlert"]');
      if (!ready && Date.now() < revealDeadline) {
        closing.classList.add('is-awaiting-workspace');
        const label = closing.querySelector('.entrance-arrival-label');
        label.removeAttribute('aria-hidden'); label.setAttribute('role','status');
        label.querySelector('small').textContent = '운영 워크스페이스를 준비하고 있습니다…';
        entranceTimer = hostWindow.setTimeout(revealWorkspace, 150);
        return;
      }
      closing.classList.add('is-revealing');
      entranceTimer = hostWindow.setTimeout(finish, 900);
    };
    entranceTimer = hostWindow.setTimeout(revealWorkspace, 2700);
  }

  function countValue(el) {
    const target = el.dataset.count;
    if (target == null || values.get(el) === target) return;
    const previous = Number(values.get(el) || 0); values.set(el,target);
    const finalValue = Number(target);
    if (reduced.matches || !Number.isFinite(finalValue)) return;
    const start = performance.now();
    const tick = now => {
      if (!el.isConnected) return;
      const progress = Math.min(1,(now-start)/850);
      el.textContent = Math.round(previous+(finalValue-previous)*(1-Math.pow(1-progress,3))).toLocaleString('en-US') + (el.dataset.suffix || '');
      if (progress<1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  const observed = new WeakSet();
  const revealObserver = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      revealObserver.unobserve(entry.target);
      animate(entry.target,[{opacity:0,transform:'translateY(22px)'},{opacity:1,transform:'translateY(0)'}],{duration:650});
    });
  }, {threshold:.08});
  function refresh() {
    const tabs = [...document.querySelectorAll('[data-testid="stTabs"] > [data-baseweb="tab-list"] [role="tab"], [data-testid="stTabs"] [role="tablist"] [role="tab"]')];
    const uniqueTabs = [...new Set(tabs)];
    uniqueTabs.forEach((tab,index) => tab.dataset.step = String(index+1).padStart(2,'0'));
    const active = uniqueTabs.find(tab => tab.getAttribute('aria-selected') === 'true');
    if (active && active !== selectedTab) {
      const index = uniqueTabs.indexOf(active), direction = index >= selectedIndex ? 1 : -1;
      const panel = document.getElementById(active.getAttribute('aria-controls'));
      if (selectedTab && panel) {
        const container = panel.querySelector('[data-testid="stVerticalBlock"]') || panel;
        animate(container,[{opacity:0,transform:`translateX(${direction*32}px)`},{opacity:1,transform:'translateX(0)'}],{duration:560});
        [...container.children].slice(0,7).forEach((child,i) => animate(child,[{opacity:0,transform:'translateY(14px)'},{opacity:1,transform:'translateY(0)'}],{delay:45*i,duration:450,fill:'backwards'}));
      }
      selectedTab = active; selectedIndex = index;
      const progress = document.querySelector('.workspace-journey-fill');
      if (progress) progress.style.width = `${(index+1)/uniqueTabs.length*100}%`;
    }
    document.querySelectorAll('[data-count]').forEach(countValue);
    document.querySelectorAll('.risk-gauge-fill').forEach(el => {
      const signature = el.dataset.risk;
      if (values.get(el) === signature) return;
      values.set(el,signature);
      animate(el,[{transform:'scaleX(0)'},{transform:'scaleX(1)'}],{duration:850});
    });
    document.querySelectorAll('[data-motion-identity]').forEach(el => {
      const identity = el.dataset.motionIdentity, previous = values.get(el);
      if (identity === previous) return;
      values.set(el,identity);
      const host = el.closest('.st-key-queue_detail,.st-key-calendar_detail') || el;
      if (previous || !seen.has(host)) {
        animate(host,[{opacity:.25,transform:'translateY(12px)'},{opacity:1,transform:'translateY(0)'}],{duration:500});
        seen.add(host);
      }
    });
    const grid = document.querySelector('.st-key-calendar_grid');
    if (grid && grid.getClientRects().length) {
      const marker = document.querySelector('[data-calendar-month]');
      const month = marker?.dataset.calendarMonth;
      const previous = values.get(grid);
      if (month && month !== previous) {
        values.set(grid,month);
        const direction = !previous || month > previous ? 1 : -1;
        animate(grid,[{opacity:0,transform:`translateX(${direction*22}px)`},{opacity:1,transform:'translateX(0)'}]);
        grid.querySelectorAll('button').forEach((cell,i) => animate(cell,[{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'translateY(0)'}],{delay:Math.min(i*12,260),duration:360,fill:'backwards'}));
      }
    }
    document.querySelectorAll('[data-testid="stPlotlyChart"],.decision,.st-key-queue_list').forEach(el => {
      if (observed.has(el)) return;
      observed.add(el); revealObserver.observe(el);
    });
    applyGlossary();
    if (entrance) setAppInert(true);
  }

  /* ---- Interactive Luxury Hospitality Glossary Tooltips ---- */
  const GLOSSARY = [
    {re: /고정\s*오버부킹|스마트\s*오버부킹|무오버부킹|오버부킹/, title: '오버부킹 (Overbooking · 초과 예약 전략)', desc: '예약 취소를 감안해 총 객실 정원(100%)을 넘겨 추가 예약을 받는 수익관리 전략입니다. 고정 오버부킹(+15%/+30%)은 일괄 비율을, AI 스마트 오버부킹은 개별 취소 확률과 위험 상한(5%)을 계산해 선별 수락합니다.'},
    {re: /공헌이익률|공헌이익/, title: '공헌이익 · 공헌이익률 (Contribution Margin)', desc: '객실 요금(ADR)에서 청소·어메니티·수수료 등 변동비를 뺀 순수 이익입니다. 기본 마진 70% 기준: 1박 100 · 3박 정상 투숙 시 +210 수익.'},
    {re: /Walk\s*이관\s*비용\s*배수|Walk|이관\s*비용|재생\s*이관/, title: 'Walk (초과 예약 이관) & 이관 비용', desc: '객실 초과 예약으로 투숙객을 타 호텔로 안내·보상하는 상황입니다. 투숙 매출은 0원이 되고 ADR × 숙박일수 × 배수(기본 2.00배)만큼 손실이 발생합니다.'},
    {re: /예측\s*위험\s*상한|초과\s*확률|초과확률/, title: '공통 예측 위험 상한 (일별 초과확률)', desc: '하루 기준으로 실제 도착 투숙객이 총 객실 수를 넘길 확률의 허용 상한(안전벨트, 기본 5%)입니다. 5대 전략 모두에 동일하게 적용됩니다.'},
    {re: /고단가\s*보호|가격\s*보호/, title: 'AI + 고단가 보호 (Yield Protection)', desc: '예측 점유율 ≥80% & 리드타임 ≥14일인 성수기·공급 제한 구간에서 검증 ADR 60분위수 미만 저단가 예약을 거절해 고단가 고객용 객실을 보존합니다.'},
    {re: /보증금\s*없는|No\s*Deposit/, title: 'No Deposit (무보증금 예약 필터)', desc: '보증금 없는 예약군만 추출해 전용 가상 재고로 엄격히 재검증합니다. Non Refund 단체 계약의 왜곡을 제거하며, "무료취소 보장"을 뜻하지 않습니다.'},
    {re: /조건부\s*최소\s*단가|최소\s*단가/, title: '조건부 최소 단가 (Minimum Acceptable ADR)', desc: '현재 취소 확률·재고·마진·이관 비용을 고정했을 때 수락 조건을 충족하는 1박 단가 하한입니다. 가격 인하 권고가 아닙니다.'},
    {re: /시나리오\s*객실\s*용량|가정\s*용량|숙박일별\s*총\s*객실\s*수|70분위수/, title: '가정 객실 용량 (검증 코호트 70분위수)', desc: '실제 호텔 객실 수가 아닌 검증 코호트 야간 점유의 70분위수(Resort 87실 / City 138실)입니다. 75%·50% 프리셋으로 성수기 스트레스 테스트를 할 수 있습니다.'},
    {re: /Resort\s*Hotel/, title: 'Resort Hotel (휴양형 리조트 데이터)', desc: '정제 유효 39,307건(33.5%) · 전체 취소율 28.1% · 평균 4.37박(장기 휴양 연박 중심) · 평균 ADR 96.8 · 기본 용량 87실/일.'},
    {re: /City\s*Hotel/, title: 'City Hotel (도심형 시티 호텔 데이터)', desc: '정제 유효 78,091건(66.5%) · 전체 취소율 42.2%(고변동성) · 평균 3.00박(단기 출장·도시 여행) · 평균 ADR 106.9 · 기본 용량 138실/일.'},
    {re: /TreeSHAP|로그오즈/, title: 'TreeSHAP & 로그오즈 기여도', desc: '개별 예약의 취소 위험 점수(보정 전 로그오즈)에 각 입력 조건이 얼마나 기여했는지 분해해 보여주는 설명 기법입니다(인과효과 아님).'},
    {re: /ROC-AUC/, title: 'ROC-AUC (판별 성능 지표)', desc: '모델이 취소 예약과 비취소 예약을 얼마나 잘 구별하는지 나타냅니다(0.5=무작위, 1.0=완벽). 단순 정답률(Accuracy)과 다릅니다.'},
    {re: /Brier\s*Score|Brier/, title: 'Brier Score (확률 정확도 오차)', desc: '예측 취소 확률과 실제 취소 결과 사이의 평균 제곱 오차입니다. 낮을수록 실제 비율에 정확히 맞으며, Isotonic 보정으로 개선합니다.'},
    {re: /리드타임|lead_time/, title: '리드타임 (Lead Time)', desc: '예약 접수일부터 체크인(도착일)까지의 사전 예약 기간(일)입니다. 리드타임이 길수록 취소 변동성이 커지는 핵심 예측 변수입니다.'},
    {re: /연박|PMF/, title: '연박 공유 재고 & Poisson-binomial (PMF)', desc: '체크인일부터 체크아웃 전날까지 모든 숙박일 객실 재고를 공유하며, Monte Carlo 근사 대신 정확한 Poisson-binomial 분포로 초과확률을 계산합니다.'},
    {re: /\bADR\b|1박\s*단가/, title: 'ADR (Average Daily Rate · 1박 객실 단가)', desc: '객실 1박당 평균 판매 단가입니다. StayOpt는 원자료 통화를 달러/원으로 단정하지 않으며, 공헌이익과 Walk 이관 비용 계산의 기준이 됩니다.'},
  ];
  const COMBINED_RE = new RegExp('(' + GLOSSARY.map(g => g.re.source).join('|') + ')', 'g');
  let tipEl = null;
  function ensureTip() {
    if (tipEl && document.body.contains(tipEl)) return tipEl;
    tipEl = document.getElementById('stayopt-glossary-tip') || document.createElement('div');
    tipEl.id = 'stayopt-glossary-tip';
    tipEl.setAttribute('role', 'tooltip');
    if (!tipEl.parentNode) document.body.appendChild(tipEl);
    return tipEl;
  }
  function showTip(target) {
    const tip = ensureTip();
    tip.innerHTML = `<div class="tip-title">${target.dataset.termTitle}</div><div class="tip-desc">${target.dataset.termDesc}</div>`;
    tip.classList.add('is-visible');
    const r = target.getBoundingClientRect();
    const tw = tip.offsetWidth || 300;
    const th = tip.offsetHeight || 96;
    let left = r.left + r.width / 2 - tw / 2;
    left = Math.max(12, Math.min(left, hostWindow.innerWidth - tw - 12));
    let top = r.top - th - 10;
    if (top < 12) top = r.bottom + 10;
    tip.style.left = `${Math.round(left)}px`;
    tip.style.top = `${Math.round(top)}px`;
  }
  function hideTip() {
    if (tipEl) tipEl.classList.remove('is-visible');
  }
  const SKIP_TAGS = new Set(['SCRIPT','STYLE','INPUT','TEXTAREA','SELECT','OPTION','BUTTON','CODE','PRE','SVG','A']);
  function applyGlossary() {
    const roots = document.querySelectorAll('.stApp [data-testid="stMarkdownContainer"] p, .stApp [data-testid="stMarkdownContainer"] li, .stApp [data-testid="stCaptionContainer"] p, .stApp [data-testid="stWidgetLabel"] p, .stApp [data-testid="stMetricLabel"] p, .stApp .lux-kpi-label, .stApp .lux-kpi-note, .stApp .lux-hero-lead, .stApp .decision strong, .stApp .decision p, .stApp .chip');
    roots.forEach(el => {
      if (el.dataset.glossaryDone === '1' || el.closest('.hotel-entrance,#stayopt-glossary-tip,button,a')) return;
      el.dataset.glossaryDone = '1';
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
      const nodes = [];
      let n;
      while ((n = walker.nextNode())) {
        if (!n.nodeValue || !n.nodeValue.trim()) continue;
        const p = n.parentElement;
        if (!p || SKIP_TAGS.has(p.tagName) || p.closest('.stayopt-term,button,a')) continue;
        COMBINED_RE.lastIndex = 0;
        if (COMBINED_RE.test(n.nodeValue)) nodes.push(n);
      }
      nodes.forEach(textNode => {
        const text = textNode.nodeValue;
        COMBINED_RE.lastIndex = 0;
        const frag = document.createDocumentFragment();
        let last = 0, match;
        while ((match = COMBINED_RE.exec(text)) !== null) {
          if (match.index > last) frag.appendChild(document.createTextNode(text.slice(last, match.index)));
          const word = match[0];
          const entry = GLOSSARY.find(g => new RegExp('^(?:' + g.re.source + ')$').test(word));
          if (entry) {
            const span = document.createElement('span');
            span.className = 'stayopt-term';
            span.tabIndex = 0;
            span.textContent = word;
            span.dataset.termTitle = entry.title;
            span.dataset.termDesc = entry.desc;
            frag.appendChild(span);
          } else {
            frag.appendChild(document.createTextNode(word));
          }
          last = match.index + word.length;
        }
        if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
        textNode.parentNode?.replaceChild(frag, textNode);
      });
    });
  }
  document.addEventListener('mouseover', e => { const t = e.target.closest?.('.stayopt-term'); if (t) showTip(t); });
  document.addEventListener('mouseout', e => { if (e.target.closest?.('.stayopt-term')) hideTip(); });
  document.addEventListener('focusin', e => { const t = e.target.closest?.('.stayopt-term'); if (t) showTip(t); });
  document.addEventListener('focusout', e => { if (e.target.closest?.('.stayopt-term')) hideTip(); });
  hostWindow.addEventListener('scroll', hideTip, {passive: true});

  const observer = new MutationObserver(records => {
    // Ignore animation text/overlay/tooltip mutations; observe Streamlit's actual content changes.
    if (!records.some(record => !record.target.closest?.('.hotel-entrance,[data-count],.workspace-journey-fill,#stayopt-glossary-tip,.stayopt-term'))) return;
    if (framePending) return;
    framePending = true;
    requestAnimationFrame(() => {framePending=false; refresh();});
  });
  observer.observe(document.querySelector('.stApp') || document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['aria-selected','data-count','data-risk','data-motion-identity','data-calendar-month']});
  document.addEventListener('click', event => {
    if (event.target.closest('.replay-entrance')) {openEntrance();return;}
    const summary = event.target.closest('summary');
    if (summary) requestAnimationFrame(() => {
      const details = summary.closest('details');
      if (details?.open) animate(details.querySelector('[data-testid="stExpanderDetails"]') || details.lastElementChild,[{opacity:0,transform:'translateY(-8px)'},{opacity:1,transform:'translateY(0)'}],{duration:360});
    });
  });
  reduced.addEventListener('change', () => {
    if (reduced.matches) document.getAnimations().forEach(animation => { try { animation.finish(); } catch { animation.cancel(); } });
  });
  hostWindow.stayOptExperience = {refresh};
  refresh(); openEntrance();
})();
