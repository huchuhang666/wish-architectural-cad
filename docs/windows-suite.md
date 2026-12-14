# Windows 桌面联动

一份规格生成 SketchUp 模型和视图、CAD 平立剖、展板 PNG，并可用 Photoshop 输出分层 PSD。仅出二维图可继续用 `wish-cad plan`。

## 安装

需要 Windows、Python 3.10+ 和桌面版 SketchUp。使用 PSD 或 AutoCAD 原生读回时，分别需要已安装且可运行的 Photoshop、AutoCAD。先完成这些软件自己的首次启动和登录。

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install ".[desktop,studio]"
.\.venv\Scripts\python tools/package_sketchup.py build/wish-suite-bridge.rbz
```

也可使用 GitHub 版本页附带的 `wish-suite-bridge.rbz`。在 SketchUp 的「扩展程序管理器 → 安装扩展程序」中选择此包，按应用提示审核。扩展包未签名。打开一个空白或已保存的模型，再选「扩展程序 → Wish Suite Bridge → Start Bridge」。

桥接仅监听本机回环地址。启动时在当前用户目录的 `WishSuite/bridge.json` 写入端口和随机访问凭据，Windows 上默认位于 `%LOCALAPPDATA%`。如需换位置，在启动 SketchUp 和调用 CLI 前，对两个进程设同一个 `WISH_SU_STATE` 文件路径。保留凭据在本机。完成后可从同一菜单停止桥接。

## 先生成第一份 SKP

```powershell
.\.venv\Scripts\wish-cad doctor --output build/first-su
.\.venv\Scripts\wish-cad check examples/bookbar.json
.\.venv\Scripts\wish-cad build examples/bookbar.json --output build/first-su
```

每次构建用新目录。若诊断提示当前模型有未保存改动，先在 SketchUp 保存或关闭，再重试。成功后打开 SKP 和 `views/iso_open.png`，核对入口、桌凳及书架位置。根目录 `report.json` 内的 `sketchup.reopened.assets` 记录重开时核对的家具组件与贴图数量。

## 添加 Photoshop 或 AutoCAD

在新目录重复 `build`，可选加 `--ps` 生成分层 PSD，加 `--autocad` 在本机 AutoCAD 中只读打开每张 DXF。DXF 为毫米制 1:1 模型空间图，可在 AutoCAD 中另存为 DWG。若自动读回出错，先打开 AutoCAD 并处理启动对话框。Photoshop 报字体错误时，可用 `WISH_PS_FONT` 指定本机字体的 PostScript 名称，默认 `SimHei`。CAD/PDF 通过 `WISH_CAD_FONT` 指定字体文件。
AutoCAD 有多个版本时可用 `WISH_AUTOCAD_PROGID` 指定本机 COM ProgID。

可选步骤出现错误时，`core_ok: true` 表示 SKP、CAD 图纸和展板 PNG 已通过验证，`issues` 记录失败步骤，`files` 提供已有成果路径。CLI 在任何已请求步骤失败时返回非零状态。

## 用样例改一次方案

从 `examples/bookbar.json` 的副本开始。让 AI 将 `ENTRY` 的 `at` 从 6100 改为 5800，将靠背墙的 `BACK_SHELF` 沿 X 轴右移 300 mm。运行 `check`，再把 `build` 指向新目录，打开两次的 `iso_open.png` 核对入口和书架。其余字段沿用样例以便比较相同视角。

公开版随附三种家具与一张木地板颜色贴图。家具在 `boxes[].asset` 中引用，`at` 是旋转后占地矩形的最小角，`size` 可选，指定后等比缩放到适合的尺寸。可用编号、示例和授权见 [书吧规格](../examples/bookbar.json) 与 [素材来源](../src/wish_cad/data/ASSETS.md)。

## AI 客户端接入

按 [主流 AI 接入与出图指导](ai-clients.md) 配置你的客户端，并复制首次出图或改稿指令。

## Codex MCP

愿意通过 Codex 运行时，按本地路径调整 [配置示例](../examples/codex-windows.toml) 的 `wish` 配置。它提供 `wish_doctor`、`wish_check`、`wish_plan`、`wish_build`、`arch_studio`。

直接编辑已有 CAD 文件可另外安装 `.[autocad-mcp]` 并启用示例的 `cad_local`，设定允许访问的工作目录。它来自 [U-C4N/Autocad-MCP](https://github.com/U-C4N/Autocad-MCP)。SketchUp 桥接内复用了 [SAIE](https://github.com/iamahsanmehmood/saie) 的 Ruby 操作，自带原始 MIT 许可。
