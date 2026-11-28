# Lumina-Animate · 像素 OC 小项目

把 `assets/` 里的两位原创角色（粉发猫耳少女 / 蓝发猫耳少年）重绘成像素画，
并逐级做出动画与点击反应。三个任务各自独立成文件夹，**后一个任务复制前一个任务的代码后继续演进**。

> 交接/接手请先看 **[HANDOVER.md](HANDOVER.md)**（技术主线、参数速查、已知限制、验收记录）。

## 结构

```
Lumina-Animate/
├─ HANDOVER.md          交接文档（先看这个）
├─ README.md            简介 + 进度
├─ assets/              原始插画（1.webp 粉 / 2.webp 蓝），只在构建期使用，不进页面
├─ task-1/              像素立绘（HTML/CSS，逐像素，内联 SVG）
├─ task-2/              动画（眨眼 / 走路 / 问好）
├─ task-3/              点击感知与反应（命中测试 / 视线跟随 / 摸头·害羞·挠痒·吓一跳 / 点地面走过去）
├─ editor/              **像素编辑器**：把截图拖进去手改，导出 PNG / 差异 JSON（工具页，见其 README）
└─ review/              各版本的截图对照（按日期分文件夹，便于区分版本）
```

## 手臂/衣服分离（v3 → v5）

默认待机与 v2 逐像素相同（原有边界无缝，刻意保留），所以静态看会觉得"没改"。
分层证据：`review/2026-11-04-arms-split/shots/separation-proof.png`；
交互式 QA（滑杆外移手臂 / 棋盘格 / 关闭手臂层）：`review/2026-11-04-arms-split/split-view.html`。
抬手（问好/摸头/吓一跳）时袖子单独转，外套前襟/肩片/侧发不动。

## 任务进度

| 任务 | 内容 | 状态 | 入口 |
|---|---|---|---|
| task-1 | 用 HTML/CSS 逐像素重绘（212×352 / 130×352 格，各 20 色），两人一左一右，分层场景，无界面控件 | ✅ 完成 | `task-1/index.html` |
| task-2 | 让角色动起来：眨眼 / 走路 / 问好（拆出 base / 腿 / 眼四类部件 + 导演时间线） | ✅ 完成 | `task-2/index.html` |
| task-3 | 让角色知道点在哪：SVG 级命中测试 + 视线跟随 + 5 种反应（含点地面走过去、点天空一起看过去） | ✅ 完成 | `task-3/index.html` |

## 打开方式

直接双击各任务下的 `index.html`（纯静态、离线可开、无 CDN）。
任务 1 的页面没有用到任何图片文件，也没有 JS：逐像素网格经矩形合并后，按调色板生成 40 条内联
`<path>`（每个颜色一条），`shape-rendering: crispEdges` 保证像素边缘不发虚。
任务 2 在此基础上把每个角色拆成 base / leg-l / leg-r / arm-l / arm-r / eye-l / eye-r（少女多 strand）等组；v5 去掉了 arm-back，改为 base 里的 underlay 衣服补片，
用 CSS 做眨眼、走路、问好，`js/director.js` 只负责按时间线加/去状态类。
任务 3 加上 `js/app.js`：`elementFromPoint` 拿到点击处真正的 SVG 图形（连发丝镂空都不会误判），
再按 `data-chin` / `data-hip` 分成头/身/腿，触发摸头、害羞、挠痒、吓一跳；点地面则让最近的角色走过去。

## 约定

- 每个任务目录自带 `NOTES.md`：记录尝试、失败方案、参数、验收截图。
- 生成物（`index.html`、`data/rects-*.json` 等）不手改：改 `page/template.html` 或 `tools/` 后重跑 `./build.sh`。
- 想换像素密度 / 色数：`cd task-2/tools && ./build.sh h=704 colors=24`（h=352 是默认 ×2，h=176 是 ×1 粗颗粒）；
  改完记得把 `task-1` 同步一份（两个任务各自独立，不共享文件）。
