# task-6 画板（editor/）自测脚本

| 脚本 | 干什么 |
|---|---|
| `_qa/noidle.mjs` | 进页面静置 7s：确认没有自动动作、只剩呼吸 |
| `_qa/ed-test6.mjs` | 打开编辑器 → 画两格眼 → 保存（自动构建）→ 打印状态 |
| `_qa/ed-mouth.mjs` | 画一张嘴型 → 保存 → 打印 data/mouths 的 rect |
| `_qa/lid-shot.mjs` / `_qa/shot-closed.mjs` | 瞪眼/闭眼两帧截图（`getAnimations()` 钉相位） |
| `_qa/eq-test.mjs` | 关掉所有动画后截图，用来和旧构建做“逐像素一致”比对 |
