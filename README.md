# Wish Architectural CAD

用一份毫米制 JSON 规格生成建筑平立剖。在 Windows 上连接桌面版 SketchUp，还可以生成可编辑模型、模型视图和展板。改方案时更新同一份规格，模型与图纸一起重出。

Generate coordinated architectural drawings, SketchUp models and presentation boards from one building specification.

## SU · CAD · PS · Blender 0.4.0

**[下载 Windows 整包](https://github.com/huchuhang666/wish-architectural-cad/releases/download/v0.4.0/su-cad-ps-v0.4.0.zip)** · [版本页与校验值](https://github.com/huchuhang666/wish-architectural-cad/releases/tag/v0.4.0) · [Studio 使用说明](docs/studio.md) · [AI 接入](docs/ai-clients.md)

先选要看的结果。仅复制 SKILL.md 无法安装运行库、素材和桌面桥接。GitHub 自动生成的 Source code 需要另行打包或下载 RBZ。

| 想得到什么 | 运行入口 | 查看结果 |
| --- | --- | --- |
| 茶室室内效果图 | 安装后双击 Render-Tea.cmd，需要 Blender | build/tea/view_01.png 至 view_03.png |
| 可编辑 SketchUp 模型 | 安装并启动 RBZ 后运行下文的 build | .skp 和 views/iso_open.png |
| 毫米制 CAD 图纸 | plan | DXF、PDF 与 PNG |
| 局部改稿、批量生产、出展板 | [Studio 示例](docs/studio.md) | result.json 和新版本目录 |

**第一次看效果图**　准备 Windows、64 位 Python 3.12、中文字体和 Blender（实测 5.3）。解压到可写目录，联网双击 `Start-Wish.cmd` 安装依赖。确认诊断里的 `render_ready` 为 true，再双击 `Render-Tea.cmd`。首次输出在 `build/tea`，重跑会另建目录。找不到 Blender 时按[路径说明](docs/studio.md)设置。无需先启动 SketchUp。

![公开茶室样例的 Blender 实渲预览](examples/tea-preview.png)

这是随包茶室专门布置的灯光、软装和机位。自有项目需要按空间重新布置。打开 .blend 时默认是编辑视口，成片请看输出 PNG。[看茶席细节](examples/tea-detail.png)

## Windows 快速开始 · 生成第一份 SketchUp 模型

准备 Python 3.10+、中文字体和桌面版 SketchUp。下载源码及发行页的 `wish-suite-bridge.rbz`，在 SketchUp 的扩展程序管理器安装插件。打开空白或已保存模型，选择「扩展程序 → Wish Suite Bridge → Start Bridge」，确认提示后回到 PowerShell。

在源码目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install ".[desktop,studio]"
.\.venv\Scripts\wish-cad doctor --output build/first-su
.\.venv\Scripts\wish-cad build examples/bookbar.json --output build/first-su
```

打开 `build/first-su` 内的 SKP、`views/iso_open.png` 和 `report.json`。书吧随附原生家具组件与木地板贴图，素材随 Python 包安装。默认出图需要打开 SketchUp。需要分层 PSD 或 AutoCAD 只读回开 DXF 时，可在新输出目录分别加 `--ps` 或 `--autocad`。详细步骤见 [桌面联动与 AI 接入](docs/windows-suite.md)。

用 Codex、Claude、Gemini、Antigravity、Cursor 或 VS Code 操作时，按 [主流 AI 接入与出图指导](docs/ai-clients.md) 选择客户端。

![庭角书吧的 SketchUp 去顶视图](examples/bookbar-preview.jpg)

## 只要 CAD 平立剖

二维模式只需 Python 3.10+ 和可用的中文字体。在源码目录用 PowerShell 执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\wish-cad check examples/reading-room.json
.\.venv\Scripts\wish-cad plan examples/reading-room.json --output build/reading-room
```

macOS 和 Linux 的虚拟环境命令位于 `.venv/bin/`。如果系统没有检测到黑体、微软雅黑、Noto Sans CJK 或思源黑体，先安装中文字体，或用 `WISH_CAD_FONT` 指定它的文件路径（TTF、OTF 或 TTC）。在其他电脑打开 DXF 时，也需要该文字样式所引用的字体。

输出目录须是新目录。默认使用 `build/<方案名>`，也可在 JSON 内指定 `out_dir` 或用 `--output` 覆盖。先看 `report.json`，再打开 PNG 检查标注、文字和出图范围。失败时保留已生成的图纸和错误明细。

## 规格怎么写

[小型阅览室](examples/reading-room.json) 是纯虚构示例，包含外墙、门窗、房间、家具、屋顶和剖切线。模型坐标与长度均为毫米。图纸比例通过 `drawing.scale` 指定分母，例如 `100` 对应 1:100。外墙按轮廓点的顺序编号，门窗位置沿对应的墙段从起点量。

核心支持轴网、尺寸、门窗表、标高、建筑外轮廓和基本家具图块。可以使用 JSON 的 `drawing.elevations: false` 跳过四向立面，显式指定的剖面仍会生成。

## 发布范围

当前是建筑方案出图预览版。可先看[样例平面](examples/reading-room-preview.png)。DXF 为毫米制 1:1 模型空间图，A 系列图框与标题栏绘制在 PDF 和 PNG 上。打印时使用 PDF 的实际大小。剖面和立面中的楼梯、室外台阶坡道、家具与材料引注需人工补充。图纸供方案推敲和后续深化，工程交付仍需按项目要求复核。

二维模式仅依赖 Python 库。Windows 桌面联动需要对应桌面软件。小型阅览室示例使用基础颜色和家具体块，庭角书吧示例可查看随包素材的效果。作为 Codex 技能使用时，把整个仓库置于可发现的技能目录，并先在可用的 Python 环境中完成上述安装。使用入口见 [SKILL.md](SKILL.md)。

开发验证：安装后运行 `python -m unittest discover -s tests -v`。本版已在 Windows / Python 3.12 试跑。

## 遇到问题

先用仓库示例复现，记下版本、步骤和试过的修复。发布版的问题即使有临时绕法，也欢迎反馈。AI 助手的排查、脱敏和提交步骤见 [反馈与维护指南](CONTRIBUTING.md)。希望 AI 在发现可复现缺陷后当轮上报，可使用 [会话授权指令](docs/ai-clients.md#让-ai-在发现缺陷时上报)。

[提交 Bug 反馈](https://github.com/huchuhang666/wish-architectural-cad/issues/new?template=bug_report.yml) · [查看已有反馈](https://github.com/huchuhang666/wish-architectural-cad/issues)

代码使用 [MIT](LICENSE)。素材来源见 [SketchUp 素材](src/wish_cad/data/ASSETS.md) 与 [CC0 贴图清单](src/wish_cad/studio/MATERIALS.md)。
