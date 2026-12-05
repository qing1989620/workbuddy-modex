# PPT / draw.io 科学插图（scientific-illustrator）

上游：`https://github.com/icebird1998/scientific-illustrator`（MIT，v1.5.4，三个 MCP 服务器）。
作用：把参考图**重绘为可编辑对象**（PowerPoint / WPS 演示 / draw.io），而不是贴一张图。

## 什么时候用

| 场景 | 用不用 |
|---|---|
| 机理示意图、装置图、技术路线图（要投期刊/答辩 PPT） | ✅ 用；图库与流程图渲染器都做不出这种"质感" |
| 论文里的研究框架/算法流程，要求可复现可 diff | ❌ 用 `references/flowchart.md` |
| 数据图 | ❌ 用 `references/plot-library.md` |
| 需要显微照片/纹理区域 | ✅ 用；但只把**最小必要区域**裁剪为图片，其余保持可编辑 |

## 环境与安装

```bash
ommw illustration --action status          # 看 repo / node / draw.io / PowerPoint / WPS
ommw vendor-fetch --only illustration      # 拉到 vendor/（不入 git）
ommw illustration --action install --dry-run
ommw illustration --action install --register   # 同时把 3 个 MCP 服务器写进 ~/.workbuddy/mcp.json
```

`--register` 之后必须**重启 WorkBuddy**，在连接器页面**信任**新服务器，否则 MCP 不生效。
状态只有 `repo=ok + node=ok` 时 `PPT:illustration` 才 PASS；PowerPoint 的实时刻绘还需
COM（Windows）或 Office.js 桥；draw.io 需要桌面版可执行文件。

## 出图流程（四角色，照上游）

1. **Designer**：先给版面方案（分区、每区对象类型、字号层级、配色），确认后再画。
2. **Drawer**：逐区域绘制；每完成一区就截图/刷新自检，有问题先修再继续。
3. **Reviewer**：与参考图并排对比（结构、对齐、文字、箭头、留白）。
4. **Corrector**：只改有问题的对象，不整体重画。

## 提示词（`ommw illustration --action prompt --host ...` 会带上任务上下文）

**PowerPoint**
```
使用 Scientific Illustrator，在当前 Microsoft PowerPoint 中复刻我上传的参考图。
先连接 PowerPoint，检查状态、可用能力、backend 和当前幻灯片；如果没有演示文稿就新建。
只有 COM 或 officejs-context-sync 才能声称连接当前窗口；如果使用 OOXML，明确说明正在编辑工作副本。
默认在后台绘制，不要反复抢占窗口。优先使用可编辑的文字、形状、连接线、表格和图表。
只有无法可靠绘制的最小区域，例如显微照片或复杂纹理，才裁剪为图片插入。
按区域逐步绘制，每完成一个区域就检查结构和预览图，有问题先修正再继续。
完成后做全图对比检查，保存 PPTX 并导出最终预览图。
```

**WPS 演示**：同一段，但把 `host_application` 明确设为 `wps`，确认
`target_application=wps`、`microsoft_powerpoint_used=false`，检查
`open_dispatched / document_open_verified / refresh_verified` 三项。

**draw.io**：连接实时画布，优先可编辑对象，结束时保存 `.drawio` 并导出 2000px PNG。

想让窗口保持前台：追加"绘制期间请将 focus_policy 设置为 foreground"。

## 交付纪律

- 图必须是**可编辑对象**：文字、箭头、框、表格都在；整图贴图 = 不合格。
- 保存 `figures/xxx.pptx` 与导出的 `figures/xxx.pdf|png` **同名**，两者都登记到
  `state/figures.jsonl`，`generator` 写 `scientific-illustrator(<host>)`。
- 论文里只用导出的 PDF/PNG；PPTX 作为"可编辑源文件"放进支撑材料。
- 报告中如实写连接方式：`COM` / `Office.js` / `OOXML 工作副本` / `drawio live`。
  没连上就写"工作副本"，不许写"已在当前窗口绘制"。

## 无宿主时的降级

`PowerPoint` 与 `WPS` 都 absence、draw.io 也没有时：

```bash
ommw flowchart --spec my-framework.yaml -o figures/my-framework   # 矢量、可复现、但不可在 PPT 改
```

并在终态报告里写 `VISUAL_QA: DEGRADED (illustration host unavailable)`，同时说明
"结构图已用矢量渲染器产出，机理示意图待补"。**不许**用截图冒充可编辑图。

## 与合规的关系

- 比赛若要求"AI 使用声明"，插图环节的 AI 使用同样要记进 `ommw ai-report` 的日志。
- 第三方参考图（别人的论文插图）不得直接复制进交付物；只可"看风格后重绘"。
