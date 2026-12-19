/* ============================================================
   task-6 · feet.js
   鞋的“世界角度”归零。

   腿是一条骨骼链：大腿 → 小腿 → 鞋。鞋挂在链子末端，所以
       鞋的世界角度 = 大腿角 + 小腿角
   腿一动，鞋就跟着整条腿翘起来 —— 走路时脚尖会往地里扎，摆姿势时鞋会立起来。

   每条鞋在 build 时已经是独立的一组（tools/build_site.py 的 foot_split
   自动认出鞋、轴放在鞋底中心），这里每帧读一次大腿和小腿的 rotate，
   给鞋一个 -(两者之和)，于是鞋永远保持原画里那个朝向（贴地、水平），
   无论是关键帧动画在跑还是控制面板在摆。

   只读 4 个 getComputedStyle（两条腿），角度没变就跳过；
   角度为 0 时把行内 rotate 删掉，待机画面因此和之前逐像素一致。
   ============================================================ */
(() => {
  'use strict';

  const num = (v) => {
    const n = parseFloat(v);
    return Number.isFinite(n) ? n : 0;
  };

  const feet = [...document.querySelectorAll('g[data-part^="foot-"]')]
    .map((g) => ({ g, lo: g.parentElement, up: g.parentElement && g.parentElement.parentElement }))
    .filter((f) => f.lo && f.up && f.up.classList.contains('leg--up'));

  if (!feet.length) return;

  for (const f of feet) {
    f.last = null;
  }

  function tick() {
    for (const f of feet) {
      const world = num(getComputedStyle(f.up).rotate) + num(getComputedStyle(f.lo).rotate);
      if (f.last !== null && Math.abs(world - f.last) < 0.05) continue;
      f.last = world;
      if (Math.abs(world) < 0.05) f.g.style.removeProperty('rotate');
      else f.g.style.setProperty('rotate', `${(-world).toFixed(2)}deg`);
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);

  window.luminaFeet = { feet };
})();
