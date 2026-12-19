# task-6 · 交接文档

> 更新：2026-12-14 · 当前版本：**骨架 + 表情 + 控制面板 + 抬手臂补板 + 像素眼皮**
> 设计与踩坑在 `task-6/NOTES.md`；本文件只写“怎么接、改哪里、别踩什么”。

## 1. 当前状态（一句话）

在 task-5（两段式肢体 + 5 块变形网格）之上，task-6 做了四件事：

1. **补板**：手臂/腿从 base 挖走后，原位置补一层颜色（`g[data-part=behind]`），
   抬手 52° 不再露出页面背景；
2. **骨架**：新增 `g[data-part=torso]`（腰轴）与 `g[data-part=head]`（颈轴，只有五官），
   连原有 8 条肢体骨共 **10 根**，全部由 CSS 变量驱动；
3. **表情**：6 种，嘴型 + 脸红 + 头部角度（眼型没做，原因见 NOTES §2.2）；
4. **控制面板**：左下角。上排是**行为参数**：自动待机 / 视线跟随 / 眨眼 / 表情强度 /
   动作幅度；10 根骨头的滑杆收进「高级：手动摆骨」折叠区。
   **一碰面板就接管**：自动演出停机、角色身上所有关键帧动画关掉，只有“自动”交还导演。
5. **动作 13 个**：东张西望 / 挥手 / 摸头 / 害羞 / 吓一跳 / 挠痒 / 鞠躬 / 蹦一下 / 打哈欠 /
   点头 / 摇头 / 走一走 / 静止，外加 4 个待机小动作（看四周、歪头、抖耳、换重心）。

待机与 task-5 **0 px 差**，页面 506 KB，无头 55–60 fps（SwiftShader 噪声，同机 task-5 为 52–59）。

- 入口：`task-6/index.html`（双击即可，file:// 可用）
- 笔记：`task-6/NOTES.md`；上一版：`task-5/NOTES.md`
- 截图：`_shots/task-6-*.png`（见 `_shots/README.md`）

## 2. 构建 / 运行

```bash
cd task-6
python tools/build_site.py        # 唯一需要的构建命令
```

- `tools/build_site.py` 是 **CRLF**；用 Python 改时 `open(..., encoding='utf-8', newline='')`。
- 依赖：Python 3 + numpy + scipy（`tools/deform_mesh.py`）。
- 页面零图片、零外链；JS 只有 `deform.js` / `app.js` / `rig.js` 三个本地文件。

## 3. 契约（改代码前先看这三块 DOM）

### 3.1 层级

```
svg.sprite[data-char][data-width][data-height][data-hip][data-chin][data-face][data-eye-l][data-eye-r]
├ g[data-part=behind]                    补板（最先画，最底层）
├ g[data-part=leg-up-l] → g[data-part=leg-lo-l] → g[data-part=foot-l]   （一层嵌一层）
├ g[data-part=leg-up-r] → g[data-part=leg-lo-r] → g[data-part=foot-r]
├ g[data-part=torso]  style="transform-origin: face_cx, hip-16"
│  ├ g[data-part=base]  （内含 5 块 g.deform 里的 1 块）
│  ├ g[data-part=arm-up-l] → g[data-part=arm-lo-l]  （各自内含一块 g.deform）
│  ├ g[data-part=arm-up-r] → g[data-part=arm-lo-r]
│  └ g[data-part=strand]                （只有少女）
└ g[data-part=head]   style="transform-origin: face_cx, chin+4"
   ├ g[data-part=eye-l] / eye-r
   ├ g[data-part=blush]
   └ g[data-part=mouth]  内含 6 个 g.expr[data-expr]
```

### 3.2 骨骼变量（`css/anim.css` 末尾）

```
--r-torso  --r-head
--r-arm-up-l --r-arm-up-r --r-arm-lo-l --r-arm-lo-r
--r-leg-up-l --r-leg-up-r --r-leg-lo-l --r-leg-lo-r
```

- 默认不设 = 0°，关键帧动画优先，所以**不设变量时和 task-5 完全一样**；
- `.char.is-posed, .char.is-posed *` 用 `animation: none !important` 把角色里**所有**动画停掉，
  变量是唯一驱动 —— 面板和待机循环不会同时跑；
- 关节角是“屏幕顺时针为正”的角度（和 `css/anim.css` 里的关键帧同一个约定）。

## 3.5 动作与幅度（改这里）

- **加一个纯 CSS 动作**：`css/anim.css` 写 `@keyframes` + `.char.is-xxx .part--yyy { animation: … }`，
  再在 `js/rig.js` 的 `CLS_ACTIONS` 里登记 `[类名, 时长ms]`，面板写 `<button data-act="xxx">`。
  关键帧里的角度一律写成 `calc(Ndeg * var(--act-amp))`，面板的「动作幅度」才生效。
- **不要**用一条静态规则去写 `rotate: calc(...)`：动画一结束就会残留那个角度。
- 手臂大幅上举做不到：袖子缝在外套上、没有单独图层，转多了会把外套一起拉过来（限 24°）。

**第 11 根骨头：鞋（自动识别）**

`tools/build_site.py` 的 `foot_split()` 会给每条腿自动找出鞋口（分段判别 Fisher：
`Δ均值 / (内部离散度 + 8)`，鞋底 4 行不参与），把鞋口以下切成 `g[data-part="foot-l/r"]`，
轴点 = 鞋口中心，坐标记在 `data/parts.json` 的 `joints.leg-*.ankle / foot_pivot`。
`js/feet.js` 每帧把 `-(大腿 + 小腿)` 写到鞋上，**鞋的世界角度恒为 0**（贴地、水平），
不管是关键帧动画还是面板摆姿势。待机时角度为 0，行内 rotate 会被删掉 → 画面不变。

所以：**别再往膝盖关键帧里写“补偿大腿”的常数**（第一版那么干过，已废弃）；
面板也不需要替用户补膝盖。要动鞋的口径，改 `foot_split`，别改关键帧。

### 3.3 表情

`<figure class="char" data-expr="joy">`（`natural` 也可以显式写，空值 = 只显示原画的嘴）。
新增一种：`build_site.py` 的 `face_exprs()` 里 `mouths` 加一行 → 跑构建 →
`css/face.css` 里加一条 `.char[data-expr="xxx"] .expr[data-expr="xxx"] { display: inline }`。

### 3.4 面板

`page/template.html` 里 `</main>` 之后：`#panel`，内部 id 固定为
`panel-target` / `panel-acts` / `panel-exprs` / `panel-rig` / `panel-reset` / `panel-hide`，
动作按钮 `data-act`（idle/auto/walk/greet/pat/shy/startled/tickle），
表情按钮 `data-expr`，滑杆 `input[type=range][data-bone]`。
`js/rig.js` 读这些 id —— 改 HTML 记得同步。

`js/app.js` 在文件末尾暴露：

```js
window.luminaApp = { chars, react, walk, walkTo, lookAt, stopAuto, resumeAutoLater, auto, greet }
```

面板就是调它，和点击角色走同一套逻辑。

小屏（`innerWidth<980` 或 `innerHeight<760`）默认收起，左下角留一个“面板”胶囊
（`#panel-open`）点开；`H` 键和右上角 `×` 也能收起，收起态是 `display:none`。

## 3.6 眼睛（2026-12-06 追加，改这三处）

> 详细复现、试过但不对的做法、参数见 `NOTES.md` §7–§10。证据 `_shots/task-6-eyes-before-after.png`。

1. **FK**：`g[data-part=head]` 现在是 `g[data-part=torso]` 的**子结点**（原来挂了兄弟，腰一转
   五官就留在原地）。`js/rig.js` 的 FK 线框也跟着改（`headPt()` 先乘颈轴再乘腰轴）。
2. **眼睛按轮廓切**：`tools/build_site.py` 的 `eye_mask()`（深色种子 → 闭运算 → 补洞 → 膨胀 2 →
   剔掉“比虹膜亮且带色”的头发）+ `cut_mask()`。所以眼睛组里**不再含刘海**，眨眼不会把刘海压扁。
3. **皮肤缓冲圈**：`halo`（轮廓外 8 格、只吃皮肤色）复制进眼睛组（base 里原样留着）。
   眼睛跟着头骨/视线动几像素时，露出来的是“皮肤盖皮肤”，不会出洞、不会露垫片。
   `eye_patch()` 也按轮廓出图（`mask=` 参数），闭眼闭的是**眼睛形状**的皮肤。

口径：头骨滑杆 **±5°**（原 ±8°）、动作里的头角度 ▸ 0.62 倍 —— 再大眼睛相对脸的位移超过 4px
就开始“看得出在滑”。真正的歪头请用**躯干骨**（它带得动整个脑袋）。

## 4. QA（无头、静音、一次只开一个浏览器）

```bash
rm -rf _qa/.profile _qa/.profile-frames                   # 必做，否则改过的 CSS/JS 不生效
python _qa/shoot.py --out _qa/shots idle expr-joy expr-sad expr-surprise expr-angry expr-shy
python _qa/shoot.py --out _qa/shots rig rig-posed pose-arm pose-lean girl-l52 idle-nopanel
python _qa/frames.py --state walk --n 8 --crop 470,600,700,900   # 走路连拍（相位钉死）
python _qa/frames.py --state greet --n 6 --char boy              # 问好连拍
python _qa/sweep.py --bone arm-up-l --angles 0,20,40,60,72       # 单根骨头扫角
python _qa/sweep.py --bone leg-up-l --angles 0,10,20,30 --extra leg-lo-l:-0.8
node _qa/probe.mjs "file:///D:/Lumina-Animate/task-6/index.html"
node _qa/panel.mjs "file:///D:/Lumina-Animate/task-6/index.html"
```

`frames.py` / `sweep.py` 是这轮新加的：前者把 CSS 动画用负 `animation-delay` + `paused`
钉在指定相位，后者按面板的方式（`--r-*` + `.is-posed`）扫一根骨头的角度范围，
两个都会顺手拼成一条对照图。它们只截局部，比全页图更容易看出肢体结构问题。

- `idle-nopanel` 是给回归用的（它把面板**和“面板”胶囊按钮**都藏掉，否则 diff 会全红）；
  与 `_shots/task-5-idle.png` 比：**4 px 差**（max 20/255）。
- `probe.mjs` 现在读 57 fps / 10 组网格 / 600 polygon / 0 报错；
  若掉到 40 以下，先清 `%TEMP%/t5probe` 缓存再测，再怀疑 CSS。
- `panel.mjs` 会打印每个表情落到的 `data-expr`、滑杆变量、**摆姿势后各元素的 `animationName`**（应全是 `none`）、
  **鞋的反向补偿**（`up=24deg, lo=-18deg, foot=-6deg` → 世界角度 0）、骨架层线条数、动作类、复位结果。
- 鞋口/轴点是否认对：`data/parts.json` 的 `joints.leg-*.ankle`；
  图证据 `_shots/task-6-shoe-detection.png`，连拍 `_shots/task-6-walk-strip*.png`。

## 5. 别踩这些

1. **别给眼睛加 `scale` 缩小 / 用矩形盖眼睛**：眼睛组拥有整个眼睛盒子（含刘海），
   后面还有 `eye_patch` 垫片，缩小/覆盖会露出垫片或糊出一条白杠（NOTES §2.2 有三次失败记录）。
2. **别用 `backdrop-filter`**：无头环境整页每帧重合成，实测 −20 fps。
3. **`behind` 组必须画在最前面（最底层）**：它和肢体像素在同样的格子里，画在上面会盖住腿。
3b. **鞋的朝向由 `js/feet.js` 兜**：它读大腿+小腿的 `rotate` 给鞋反向角度。
    新增任何“会转腿”的动画都自动被兜住；但如果把鞋从 `leg-lo` 里挪出去，它就不工作了。
3c. **鞋的轴点必须是鞋口**（`foot_pivot`）：绕鞋底转会钉住鞋底、踝部裂开。
3d. **面板接管期间别让导演复活**：`app.js` 的 `resumeAutoLater()` 已经问了 `luminaRig.holdsAuto()`，
    新增的“延时恢复”入口也要问，否则会出现“摆着姿势角色自己走开”。
4. **头骨不要包头发**：头发是一整片，跟着头转会撕开。
5. **改 `data/*.json` 后要重跑 `build_site.py`**；改 `css/` `js/` 不用构建，但要清缓存。
6. **不要动 task-1 … task-5**：这次所有改动都在 `task-6/`。
7. 不要结束 `Lumina-Engine-Train.exe`。
8. **别把皮肤圈塞回 `.part--eye`**：它是 `scale` 的对象，眨眼会把一圈皮肤压成浅色带（§9①）。
9. **别把 `eye_mask` 的种子阈值调回 168**：暗粉 / 暗蓝的刘海就会被当眼睛，眨眼拖头发（§9①）。

## 6. 下一步可以做的

| 想做的事 | 从哪下手 |
|---|---|
| 眼型真的随表情变 | 得把眼睛组拆成“眼白 / 虹膜 / 上睫 / 下睫”，或者给每个表情准备一张眼睛贴片（逐像素），再按表情换 —— 光靠 CSS 不行 |
| 补板去掉横带 | `behind_fill` 的中值窗口调大，或者改成“按边界距离加权的双线性”，代价是更糊 |
| 真的把少女被手挡住的发丝画回来 | 逐像素改头发层（`data/girl.json` 的 strand/rows 或新增一层），补板只解决“不露底” |
| 加腿部/手指的滑杆 | `page/template.html` 加 `data-bone` 滑杆即可，`BONES` 里已有 `leg-up/lo-l/r` |
| 面板记住上次设置 | `rig.js` 里把变量写进 `localStorage`，`DOMContentLoaded` 时读回来 |

---

## 7. 2026-12-13 反馈（五条）

### ① 待机只剩呼吸

* `js/app.js`：整段 `choreography()` / `IDLE_MOVES` / `autoOn` 删除；`resumeAutoLater()` 变成空函数。
  页面不会再自己动。
* `css/anim.css`：去掉手臂静息微摆（`arm-idle-l/r`，原来 ±1.6°）。
  **现在常驻动画只有 `breathe`（`.body`，4.6s，±2px）和眨眼。**
* 面板：`自动` 动作按钮、`待机微动作` 勾选、`data-act="auto"` 分支全部删除。

验收：`node _qa/noidle.mjs` → 静置 7 秒 `classes: []`，`.body: breathe`，手臂/腿/腰/头 `animationName: none`。

### ② 髋部形变（腿 ← 腰），防止“腿部断裂”

* `js/hip.js`（新增）：每帧读 `.part--torso` 的 `rotate`，给角色写 `--r-hip = 腰角 × 0.5`。
* `css/anim.css`：`.leg--up-l/r { rotate: calc(var(--r-leg-up-*) + var(--r-hip, 0deg)) }`
  —— 轴还是每条腿的髋轴，所以腿的上端跟着裙摆走、小腿和鞋照旧（`feet.js` 继续把鞋的世界角度归零）。
* 走路时腿有自己的关键帧，关键帧优先，`--r-hip` 不添乱（走路本来也不扭腰）。
* 注意：试过用 `deform_mesh` 做头部/髋部的像素网格（粗网格 4px），
  逐像素线稿会被打碎成马赛克，已回退 —— 这种“线稿立绘”不要用粗网格硬扭。

### ③ 眼睛必须贴在脸上：歪头改成动“腰”

根因：`g[data-part=head]` 里只有五官（眼/嘴/脸红），头骨一转，五官在**不动的脸**上滑。

* 所有“只转 head 骨”的动画改成转 `torso`（整段上身一起歪，眼睛天然跟着脸走）：
  `is-nod / is-shake / is-ear / is-tilt`、鞠躬的 `bow-head`、打哈欠的 `yawn-head`、表情里的
  `surprise/sad` 的头部位移。
* 面板的「头」滑杆删掉（`page/template.html`）—— 唯一会滑五官的入口没了。
* 验证：`_qa/sweep.py --bone torso --angles 0,10` 头发/脸/眼睛一起转，像素连续。

### ④ 动作幅度统一降到 40%～60%

* `:root { --act-amp: 0.5 }`（原来 1），面板滑杆 `#panel-amp` 默认 0.5、范围 0.2–1.2。
* 所有关键帧本来就是 `calc(Ndeg * var(--act-amp))`，所以一刀切就是 50%。

### ⑤ task-6 自己的编辑器（表情 / 眼睛画板）

**和 Plan-B 的编辑器互不影响**（Plan-B 用 8777，这个用 8778，可以同时开）：

```bash
cd task-6
python tools/serve.py            # -> http://127.0.0.1:8778/editor/
```

* 眼睛：两只眼 × 睁/半闭/闭 三张逐像素画板（`data/eyes/<角色>.json`）。
* 表情：6 种嘴型的画板（`data/mouths/<角色>.json`）。
* **保存 = 写 data/ → 自动跑 `tools/build_site.py` → index.html 立刻变**（约 4 秒）。
* 构建接入口：
  * `build_site.py` 的 `face_exprs(..., painted=)`：有手绘就用，空的表情退回自动嘴型；
  * 眼睛有三帧时，`index.html` 的 `<svg data-eyepaint="1">` 会输出三组
    `.lid--open/.lid--half/.lid--closed`，`css/anim.css` 用 `steps(1,end)` 交叉淡入
    （时间点和原来的压扁式 blink 对齐；`.no-blink` 也管这三帧）。
  * 没有 data 文件时，构建结果和以前**逐像素一致**（已验证：关掉动画后 diff = 0 px）。

## 8. 2026-12-14 画板（editor/）UX 修正

反馈：“睁眼/半闭/闭眼无法切换画板” + “底图设为半透明”。

* **看起来切不了**：三帧底稿都是从原画抄的，切过去画面一模一样（代码本身是切了，
  `state.frame` 真的变）。现在每块画板左上角画一行标题：
  `少女 · 左眼 · 半闭  ● 已修改` / `（还没改：和原画一样）`；
  帧按钮上用 `●`（`.chip[data-dirty="1"]::after`）标出哪些帧动过手。
* **底图半透明**：`#art-alpha` 滑杆（默认 55%）。原画永远半透明地铺在底下当参考，
  **只有你画过、且和底稿不一样的像素才实心显示**（`pristineMaps` 逐像素对比）——
  一眼看出哪里改过。滑杆拉到 100% 就是原来的样子。
* 「抄原画打底」改名「重置为原画」：点完 = 这一帧不改（画面会变回半透明原画）。
* 保存成功后底稿快照会重置，不会刚存完就显示“已修改”。

验收：`node _qa/ed-ui.mjs` → 切 open/half/closed 三个状态都正确、`half` 动过的手标 `●`、
其它帧不带；截图 `_qa/ed-t6-half2.png`（半透明底 + 实心红线）、`_qa/ed-t6-zoom.png`。

## 9. 2026-12-14 反馈（两条 + 一个新动作）

> 手写纸条：`C:\Users\seewo\Pictures\Camera Roll\WIN_20261214_17_13_59_Pro.jpg`
> 证据：`_shots/task-6-lids.png`、`_shots/task-6-blink.png`、`_shots/task-6-doze-strip.png`

### ① 眨眼不再压扁眼睛：改成像素级上眼皮

三处改动，缺一不可：

1. **`tools/build_site.py` 的 `eye_mask()`**：种子从 `lum < 168` 收到 `lum < 110`、
   只留最大的连通块、只在“非头发”的格子上外扩 1 格。眼睛组（`g.part--eye`）现在
   **只有眼睛像素**，头发留在 base —— 待机眨眼（还是原来的 `scale: 1 .07`）
   不会再把刘海一起压扁（纸条里的“眼睛动画带走了周边的像素”）。
2. **皮肤缓冲圈从眼睛组里搬出来**：新的 `g.part--eyehalo`（`css/reactions.css` 单独一条
   `translate: var(--look-x/y)`）。它跟着视线走，但**不跟着眨眼 scale**，否则压扁时
   会在眼睛上方糊出一条浅色带把刘海盖掉。
3. **`lid_frames()` 生成三帧眼皮**（`.lidframe--half / --closed / --doze`），
   动作里的眯眼 / 闭眼只切它的 `opacity`：
   - `half`：眼睛顶边往下 3 格换成皮肤 + 1 格睫毛线（= 纸条里的“向下平移 2~3px”）；
   - `closed`：整只眼换成皮肤 + 一条闭眼线（用画面最深的 ink：少女 #6a3f48、少年 #364e68）；
   - `doze`：闭眼线更低、带一点下垂，给“打瞌睡”用。
   原来那套 `scale` 式眯眼（`yawn-eye` / `micro-ear-squint` / `happy-eyes`）全部删掉了。

三者绑在一起：`lid_frames` 用的是 `eye_mask` 的轮廓 + `eye_patch` 的皮肤垫片，
而 `.part--eyehalo` 在 DOM 里的位置（`eyepad` 之后、`eye_group` 之前）决定眨眼时谁盖谁。

### ② 歪头时“头不动只动眼睛”：选了 B（把偏转压到 0~2）

`js/app.js` 的 `lookAt()`：横向 `±2.5 → ±2` 格、纵向 `±1.8 → ±1` 格，
`--lean` 从 `lx*1.3` 降到 `lx*0.9`（≤1.8°）。原画的眼睛几乎占满眼窝，
2.5 格的时候整只眼在脸上滑；2 格以内读起来只是“瞄了一眼”。

没选的另外两条：A 让脸 / 头发一起转 —— 要动 base 里的头发，粗网格会把线稿打碎
（§7 的老坑）；C 取消歪头动作 —— 面板上还在用。

### ③ 新动作「打瞌睡」（doze）

- `css/anim.css`：`doze-body`（身子往下沉 3px）+ `doze-torso`（腰前倾
  `7deg × --act-amp`）+ `lid-doze-half` / `lid-doze-closed`，总长 4.6s，
  62%→70% 那一下“惊醒”抬回来。
- `js/rig.js` 的 `CLS_ACTIONS` 加 `doze: ['is-doze', 4600]`；
  `page/template.html` 在「打哈欠」后面加 `<button class="chip" data-act="doze">打瞌睡</button>`
  （`_qa/panel.mjs` 的动作清单也同步加了 `doze`）。
- 只转腰、不转头骨 —— 五官永远跟着脸走。

### ④ 这轮的 QA（全部无头、静音、一次一个浏览器）

```bash
python _qa/lids.py                                    # 三帧眼皮 / 眨眼 / 打瞌睡 对照图 -> _shots/
python _qa/frames.py --state yawn --n 6 --crop 470,240,660,360
node _qa/noidle.mjs        # 待机只剩呼吸：classes: []
node _qa/probe.mjs         # 60 fps / errors: []
node _qa/panel.mjs         # cssActs 里多了 doze
```

`_qa/lids.py` 只截图、不改产物；`_qa/frames.py` 的 yawn 状态现在把两层 `lidframe`
也钉上相位了（否则连拍里眼皮是随机的）。

### ⑤ 已知遗留

- 画板（`editor/`）手绘过眼睛时（存在 `data/eyes/*.json`）构建会**跳过**自动眼皮，
  动作里的眯眼就退回“不眯”（手绘三帧只服务待机眨眼）。要补就在 `eye_group()` 里
  给手绘帧也起 `.lidframe--*` 的名字。
- 眼睛轮廓外还有十几格 #6a3f48 的**头发描边**（和睫毛同色），它们在 base 里，
  闭眼时留在原地 —— 正常尺寸下是 1 px 级，看不出来；别为了它把描边一起挖进眼睛组。

### ⑦ 2026-12-14（再补）表情的嘴

原来表情嘴钉在 `eyes[0][3] + 2`（比原画的嘴高 5~6 格），底图的原嘴还在 → **两张嘴**。
现在 `build_site.detect_mouth()` 在原画里找嘴（少女 (109,118)、少年 (70,102)，
写进 `parts.json` 的 `mouth`），表情嘴画在那儿；`mouth_cover()` 生成
`<g class="mouth-pad">` 皮肤补丁，`css/face.css` 只在 joy/sad/surprise/angry/shy
时显示它盖住原嘴（平常 / natural 不显示，待机 0 diff）。

验收：`python _qa/expressions.py` → `_shots/task-6-expressions.png` /
`task-6-expressions-boy.png`（每个表情只有一张嘴）。改嘴型只动
`face_exprs()` 里的 `mouths` 表（偏移相对锚点），别再改锚点算法。

### ⑥ 2026-12-14（补）少女补板里的头发颜色

`tools/build_site.py` 的 `behind_fill()`：`side_colour()` 的 6 格内没找到非描边色时，
再往外看 14 格，允许收 `hair_tone`（`lum 100~175 & sat >= 0.30 & R > G`，也就是少女的
`#b55e76` / `#e087a0`；少年蓝发 R<G，不受影响）。补出来的头发从上到下跟着外侧的
真实头发走，不再比旁边浅一截。验收：待机 0 diff；`_qa/shoot.py --out ... girl-noarm`
看袖子后面那片。
