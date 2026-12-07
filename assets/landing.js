/* landing.js — 靈動智境商業頁小型加強（漸進增強，冇呢個檔頁面照樣完整）
 *
 * 做三件事：
 * 1. 影片：<video data-src="…" poster="…" muted loop playsinline> 入畫面先載入同播放，出畫面暫停；
 *    減少動態（prefers-reduced-motion）時預設唔播、唔下載，只顯示海報圖。
 * 2. 「暫停影片／播放影片」掣：[data-lp-video-toggle]（HTML 預設 hidden，冇 JS 唔會出現）；
 *    揀咗會記低（localStorage），下一頁沿用。
 * 3. 捲動揭示：[data-lp-reveal] 入畫面先淡入；減少動態或唔支援 IntersectionObserver 時唔隱藏任何嘢。
 *
 * 唔載任何外部資源，符合 CSP script-src 'self'。
 */
(function () {
  'use strict';

  var doc = document;
  var root = doc.documentElement;
  var reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  var hasIO = 'IntersectionObserver' in window;
  var STORE_KEY = 'lp-video-paused';

  /** 讀用戶之前揀過嘅暫停設定；冇揀過就跟「減少動態」設定。 */
  function readPaused() {
    try {
      var v = window.localStorage.getItem(STORE_KEY);
      if (v === '1') return true;
      if (v === '0') return false;
    } catch (e) { /* 私隱模式可能唔准用 storage，照用預設 */ }
    return reduce;
  }

  /** 記低用戶揀嘅暫停設定。 */
  function savePaused(value) {
    try { window.localStorage.setItem(STORE_KEY, value ? '1' : '0'); } catch (e) { /* 忽略 */ }
  }

  /* ---------- 1. 影片 ---------- */
  var videos = [].slice.call(doc.querySelectorAll('.lp video[data-src]'));
  var paused = readPaused();

  /** 按「暫停狀態」同「喺唔喺畫面」決定一條片播定停；第一次播先至設 src（即係先至下載）。 */
  function sync(video) {
    if (paused || !video._lpInView) { video.pause(); return; }
    if (!video.getAttribute('src')) video.setAttribute('src', video.getAttribute('data-src'));
    var p = video.play();
    if (p && typeof p.catch === 'function') p.catch(function () { /* 瀏覽器唔准自動播就保持海報 */ });
  }

  if (videos.length) {
    if (hasIO) {
      var videoIO = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) { entry.target._lpInView = entry.isIntersecting; sync(entry.target); });
      }, { rootMargin: '200px 0px' });
      videos.forEach(function (v) { videoIO.observe(v); });
    } else {
      videos.forEach(function (v) { v._lpInView = true; sync(v); });
    }
  }

  /* ---------- 2. 暫停掣 ---------- */
  var toggles = [].slice.call(doc.querySelectorAll('[data-lp-video-toggle]'));

  /** 更新掣嘅文字同 aria-pressed。 */
  function renderToggle(btn) {
    btn.textContent = paused ? '播放影片' : '暫停影片';
    btn.setAttribute('aria-pressed', String(paused));
  }

  toggles.forEach(function (btn) {
    if (!videos.length) return;              // 冇片嘅頁唔顯示個掣
    btn.hidden = false;
    renderToggle(btn);
    btn.addEventListener('click', function () {
      paused = !paused;
      savePaused(paused);
      toggles.forEach(renderToggle);
      videos.forEach(sync);
    });
  });

  /* ---------- 3. 捲動揭示 ---------- */
  var reveals = [].slice.call(doc.querySelectorAll('[data-lp-reveal]'));
  if (reveals.length && hasIO && !reduce) {
    root.classList.add('lp-reveal-on');      // CSS 只喺有呢個 class 時先隱藏
    var revealIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) { entry.target.classList.add('is-in'); revealIO.unobserve(entry.target); }
      });
    }, { rootMargin: '0px 0px -8% 0px' });
    reveals.forEach(function (el) { revealIO.observe(el); });
    // 列印時全部顯示
    window.addEventListener('beforeprint', function () { reveals.forEach(function (el) { el.classList.add('is-in'); }); });
  }
})();
