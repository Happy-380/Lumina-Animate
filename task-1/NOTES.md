# task-1 · 用 HTML/CSS 逐像素重绘两位 OC

> 手写需求：用 html/css 把 `assets/` 里的两个人画成**像素画**，**在代码中逐像素复制、不许直接引用图片**；
> 两人同时出现、一左一右、分层（背景层可透明 + 角色层，可自行加层）。

## 0. 本版（v2）改了什么

| 反馈 | 处理 |
|---|---|
| 「不需要多余的界面控件」 | 删掉标题、图层说明卡、边框卡片、角色名牌、调色板色块、页脚统计。现在整页只有场景本身（天空/云/地面/两人/暗角）。 |
| 「分辨率过低，X2/X4」 | 像素网格 **106×176 → 212×352（×2）**；`./build.sh h=704` 可直接出 ×4（实测 ~1MB / 65k 矩形，能跑但已超出原画自身的分辨力）。 |
| 「允许跳色（稍微降低饱和度？）」 | 调色板 **48 → 20 色**、关掉抖动、加 1 遍众数滤波 → 出现明显的**色阶跳变/扁平色块**；饱和度从 1.10 降到 **1.06**（只微微提，原画本身就是淡彩）。 |
| 渲染方式 | 见 §3：2x 之后 `box-shadow` 方案撞墙，改为**内联 SVG，每个颜色一条 path**，数据仍来自逐像素网格。 |

## 1. 结论先看

| 项 | 值 |
|---|---|
| 入口 | `task-1/index.html`（双击即开；无网络请求、无 JS） |
| 角色 | 左：粉发猫耳少女（`assets/1.webp`） / 右：蓝发猫耳少年（`assets/2.webp`） |
| 像素分辨率 | **212 × 352**（女） / **130 × 352**（男）格，原画 402×536 的 ~88% 细度 |
| 颜色 | 各 20 色（median-cut），无抖动 → 允许跳色 |
| 代码量 | `index.html` 331 KB：**22 286 个矩形**压成 **40 条 `<path>`** |
| 图片 | 0（无 `<img>`、无 `url(...)`、无 data-URI） |
| 截图 | `_shots/task-1-1440x900.png`、`_shots/task-1-1024x680.png`、`_shots/*-detail.png` |

## 2. 目录

```
task-1/
├─ index.html           ← 生成物：page/template.html + 两段内联 SVG
├─ page/template.html   ← 手改这里（图层骨架，<!--{{GIRL}}--> / <!--{{BOY}}--> 是注入点）
├─ css/scene.css        ← 手写：图层、位置、尺寸、小屏适配
├─ data/
│  ├─ girl.json         212×352 调色板索引网格（-1 = 透明）
│  ├─ boy.json          130×352
│  └─ rects-*.json      合并后的矩形表（调试用）
├─ tools/
│  ├─ pixelize.py         webp → 网格（抠背景 / 采样 / 量化 / 去噪 / 众数滤波）
│  ├─ build_site.py       网格 → 矩形 → SVG path → 注入模板生成 index.html
│  ├─ build_css_legacy.py 旧方案（1x 时一条 box-shadow = 一个像素），留档用
│  └─ build.sh            一条命令跑完整条流水线
├─ _preview/            网格放大 3 倍的 PNG（QA）
├─ _shots/              浏览器真实渲染截图（QA）
└─ NOTES.md
```

`assets/*.webp ──pixelize.py──> data/*.json ──build_site.py──> index.html`
**原图只在构建期被读一次，页面里没有任何图片。**

## 3. 渲染方式：为什么从 box-shadow 换成了内联 SVG

- **v1（1x，106×176）**：一个像素 = 一条 `box-shadow`，女生 10.5k 条、男生 7.2k 条，页面 420KB，渲染正常。
- **v2（2x，212×352）**：同样做法要 **42k + 29k = 71k 条 box-shadow**（`box-shadow` 的形状是方块，
  矩形无法合并，只能一格一条），首次绘制明显卡，CSS 涨到 1.5MB 以上，×4 直接不可能。
- 所以 v2 只换“绘制后端”，**数据还是逐像素网格**：

```
每个矩形 →  M{x} {y}h{w}v{h}h-{w}z         （path 命令，一个字符都不多）
每个调色板颜色 → 一条 <path>，里面串起该颜色所有矩形
```

  - 相邻同色格子先横向、再纵向贪心合并：42 219 个像素 → **14 565 个矩形**（女生），
    7 721 个（男生），再按颜色归并成 40 条 path；
  - `<svg viewBox="0 0 212 352" shape-rendering="crispEdges">`，`crispEdges` 关掉抗锯齿，
    像素边缘是硬的（不加会得到半透明白缝，整张图发灰）；
  - 内联在 HTML 里 → 仍然 **0 图片、0 请求**；CSS 负责图层、位置、缩放、动画。
- 想回到纯 `box-shadow` 版本：`python tools/build_css_legacy.py`（数据要先用 `./build.sh h=176` 生成 1x）。

## 4. 像素化流水线（`tools/pixelize.py`）

### 4.1 抠背景 —— 只删「与边框连通的近白」

原图白底，但角色身上有大面积白色（连衣裙 / 袜子 / 球鞋 / 卫衣下摆），不能用“白色→透明”：

1. 命近白像素：`min(R,G,B) > 232 且 (max-min) < 14`；
2. `scipy.ndimage.label` 连通域，只保留**碰到画布边框**的那块；
3. 被线稿包住的白衣服原样保留。

### 4.2 采样 —— 关键的一步

原画非常淡（平均亮度 **245**），直接缩小会把线稿平均掉（v0 试过 LANCZOS + quantize：眼睛糊成一团）。

现在每个输出格子是两种颜色的混合：

```
cell = mean(格内像素) × 0.34  +  最显著像素 × 0.66
显著性 = α · (0.62 · 暗 + 0.38 · 饱和)
```

- 均值项保留柔和阴影；
- 「最显著像素」保住线稿、睫毛、瞳孔、纽扣、鞋带。
- `SALIENT = 0.66`：0.5 会把粉色洗掉，0.8 噪点太多。

### 4.3 调色（本版的“跳色”）

- SAT 1.06、contrast 1.14（枢轴 209）；**不加 dither**；
- **20 色** median-cut，只对不透明像素统计（否则白色会吃掉 1/4 调色板）；
- 映射后用 1 遍 **众数滤波**（8 邻域 ≥5 票改色）把采样噪点压成扁平的色阶块
  —— 这正是现在看到的“跳色”效果，也顺带让矩形数少了 ~7%。

### 4.4 去噪（克制）

- alpha 阈值 0.38（0.55 会把 1px 线稿切成虚线）；
- 只有一个 4-邻居的孤点删掉；四邻居同色且自身颜色差 ≥26 → 改邻居色；
- 不做中值/开运算：原画的 1px 发丝要留着。

### 4.5 参数

```bash
cd task-1/tools
./build.sh                     # 默认 h=352(×2) colors=20 sat=1.06 contrast=1.14
./build.sh h=176 colors=48     # 回到 1x 细颗粒
./build.sh h=704 colors=24     # ×4：42219→~169k 像素、65k 矩形、页面 ~1.0MB（已超原画细度）
```

## 5. 页面结构（对应手写示意图的分层）

```
.scene
├─ .layer--sky     背景层   渐变天空 + 像素太阳（可透明：删掉 background 即可）
├─ .layer--back    远景     像素云 ×2 + 角色身后柔光
├─ .layer--floor   地面     地平线 + 网格（mask 渐隐）
├─ .layer--chars   角色层   左 .char--girl / 右 .char--boy（内联 SVG）
└─ .layer--front   前景     暗角
```

- 两人同一基线站立（`bottom: 9%`），位置 36% / 64%（居中偏左右），互不遮挡；
- 默认 1 格 = 2px（角色 704px 高）；`@media (max-height)` 逐步降到 1.5 / 1.25px；
- 每个角色带 `.contact` 接触阴影；`.char` 上留了 `data-char="girl|boy"`，任务 2/3 直接复用；
- 没有任何标题、图例、名牌、页脚 —— 整页就是一个场景。

## 5.1 分层是"真分层"的验证

`_shots/layer-check.png`：把 `sky / back / floor / front` 四层全部 `display:none`、`body` 换成棋盘格后，
两个角色仍然完整站立、四周完全透明 —— 说明背景没有被烤进角色，角色也不是一张整图贴在场景里。
复现方式（临时给 `index.html` 追加一段 CSS，不改任何文件）：

```css
body   { background: repeating-conic-gradient(#e9e9ee 0 25%, #fff 0 50%) 0 0/26px 26px !important; }
.scene { background: transparent !important; }
.layer--sky, .layer--back, .layer--floor, .layer--front { display: none !important; }
```

## 6. 验收自查

- [x] 纯 HTML/CSS，无 JS，无 `<img>`、无 `url(...)`、无外链字体
- [x] 逐像素：`data/*.json` 每格一个调色板索引，`index.html` 里每格都能在 path 里找到
- [x] 两人同时出现、一左一右、不重叠
- [x] 分层（背景层允许透明）
- [x] 分辨率 ×2（212×352 / 130×352），可比原画细节
- [x] 跳色：20 色 + 无抖动 + 众数滤波
- [x] 无多余界面控件

```bash
grep -c "<img" task-1/index.html     # 0
grep -c "url(" task-1/index.html     # 0
grep -c "<path fill" task-1/index.html       # 40（20 色 × 2 人）
```

## 7. 已知取舍

1. 2x 下 1 格 = 2px，像素颗粒不再是“马赛克感”，更接近把插画拍平成色块——这是分辨率提高的必然结果；
   想回到颗粒感明显的版本用 `./build.sh h=176 colors=48`。
2. 20 色 + 众数滤波会牺牲少量渐变（例如少女头发的高光带变得硬），换来的是干净的色阶与更小的体积。
3. 少女的虹膜高光在 2x 下已经能看出来了；任务 2 做眨眼时会把眼睛单独抽成 `<g data-part="eyes">`（开/半闭/闭）。
4. `shape-rendering: crispEdges` 在 1.5px/格 这类非整数缩放时会让个别格子宽 1px（比例尺轻微不均），
   换来的是完全不发虚；默认的 2px/格 是整数倍，没有这个问题。

## 8. 复现

```bash
cd task-1/tools && ./build.sh                  # 生成 data + index.html
start task-1/index.html                        # Windows 打开

# 无头截图（本机用 Edge）
msedge --headless=new --disable-gpu --window-size=1440,900 \
  --screenshot=task-1/_shots/out.png file:///D:/Lumina-Animate/task-1/index.html
```
