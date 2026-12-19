/* ============================================================
   task-6 · hip.js —— 髋部形变（腿 ← 腰）

   2026-12-13 反馈②：扭腰的动作（鞠躬 / 打哈欠 / 歪头 / 侧倾）里，
   裙摆跟着腰转，两条腿还钉在原地 —— 裙边和大腿之间会“裂开”一格，
   看起来像腿和身体断成两截。

   做法（和最上面那层“肩/髋网格”是同一个思路，只是这里用一整段骨头）：
       腿的 rotate = 自己的骨头角度 + 腰角度 × HIP_K
   轴就是每条腿的髋轴（build 时写死在行内 transform-origin），
   所以腿的上端始终跟着裙摆走，小腿和鞋照旧（feet.js 会把鞋的世界角度归零）。

   HIP_K = 0.5：腰转 2°，腿跟 1°
     * 太大（=1）时腿会跟着腰整条歪，脚会滑出原位；
     * 0 就是老行为（裂）。
   面板手动摆姿势（.is-posed）时同样生效：腰一转，腿就跟着走一半 ——
   手动摆骨也是“扭腰不能把腿撕开”。
   ============================================================ */
(() => {
  'use strict';

  const HIP_K = 0.5;

  const num = (v) => {
    const n = parseFloat(v);
    return Number.isFinite(n) ? n : 0;
  };

  const chars = [...document.querySelectorAll('.char')];
  if (!chars.length) return;

  const items = chars.map((el) => {
    const torso = el.querySelector('.part--torso');
    return torso ? { el, torso, last: null } : null;
  }).filter(Boolean);
  if (!items.length) return;

  function tick() {
    for (const it of items) {
      const a = num(getComputedStyle(it.torso).rotate);
      const hip = Math.abs(a) > 0.05 ? a * HIP_K : 0;
      if (it.last !== null && Math.abs(hip - it.last) < 0.05) continue;
      it.last = hip;
      if (!hip) it.el.style.removeProperty('--r-hip');
      else it.el.style.setProperty('--r-hip', `${hip.toFixed(2)}deg`);
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);

  window.luminaHip = { items, K: HIP_K };
})();
