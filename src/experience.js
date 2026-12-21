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
  const lobbyImageUrl = new URL('./app/static/hotel-lobby-v2.png', hostWindow.location.href).href;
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
    if (entrance) setAppInert(true);
  }
  const observer = new MutationObserver(records => {
    // Ignore animation text/overlay mutations; observe Streamlit's actual content changes.
    if (!records.some(record => !record.target.closest?.('.hotel-entrance,[data-count],.workspace-journey-fill'))) return;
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
