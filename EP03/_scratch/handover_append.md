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
