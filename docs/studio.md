# Wish Studio 0.4.0 使用说明

在整包解压目录启动 PowerShell。Windows 推荐 Python 3.12 x64，首次安装需要联网。Blender 5.3.1 已实际试跑。使用其他软件的步骤见[桌面安装](windows-suite.md)。只运行将要使用的部分。

## 先确认装的是哪个版本

```powershell
.\Start-Wish.cmd
$wish = (Resolve-Path .\.venv\Scripts\wish-cad.exe).Path
& $wish studio catalog
& $wish studio diagnose
```

确认 version 为 0.4.0，missing_or_corrupt 为空。render_ready 表示找到了程序和所需资源，真正渲染还需跑下面的示例。若自动检测不到 Blender，把下方示例路径换成自己电脑上 blender.exe 的完整路径后再运行。若使用 MCP，在启动该客户端的环境中也设置此变量，随后重启客户端。

```powershell
$env:WISH_BLENDER = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
& $wish studio diagnose
```

安装失败时从 PowerShell 运行 Start-Wish.cmd 查看第一条错误。缺字体时安装中文字体或将 WISH_CAD_FONT 指向可用字体。做 SketchUp 时另运行 `& $wish doctor`。安装了旧版本的用户请使用新目录，检查[AI 客户端](ai-clients.md)实际启动的执行文件。公开 MCP 共五个工具，Studio 的 13 个动作共用 arch_studio。

## 先看实渲，再看自己的模型

```powershell
& $wish studio visual --example tea --output build/tea
& $wish studio visual --config examples/bookbar-view.json --output build/book
```

双击 Render-Tea.cmd 已运行过第一条时，直接从第二条开始。每次写入都用新目录。看 view_01.png 等图片并核对 result.json。默认预览宽 900，采样 12。选定风格和构图后用 `--quality final` 提到宽 2400、采样 96。此设置会增加渲染时间。使用 `--style linen` 等选项换风格，可用选项见 catalog。

[茶室效果](../examples/tea-preview.png)来自专用场景。书吧示例在 Blender 中用参数模型替代三种 SKP 家具。其他不认识的家具可能显示为体块。自己的房间请复制 [bookbar-view.json](../examples/bookbar-view.json)，改 source 和机位。规格用毫米，机位 eye、aim 用米，lens 用毫米。检查相机位置、遮挡、家具和光线。渲染结果、建模视口和 CAD 线稿分别验收。

## 从几何交换到一次局部改稿

配置 JSON 内的相对输入路径从该文件所在目录解析，命令行参数从当前目录解析。给 MCP 的 config、source、output 使用绝对路径。保留首次运行生成的 build/tea 目录。

```powershell
& $wish studio sync --source examples/tea.json --config examples/exchange.config.json --output build/base
& $wish studio plan --config examples/revise.config.json
```

核对变化只涉及茶桌 T2_V1，从 750 毫米升到 775 毫米，另外六个构件保留。确认后执行下一条。

```powershell
& $wish studio revise --config examples/revise.config.json --output build/v2
```

检查 DXF、几何模型 model.blend、深化副本和测量报告。成片仍是旧版时要重新渲染。CAD 使用毫米 DXF。需要 DWG 时请在兼容软件内确认并另存。同步的 SU、CAD 和 Blender 几何模型以固定 ID 为准，深化表现单独保存。局改支持经过校验的平移与正向轴缩放。专用茶室深化仅接受原位置和轮廓的桌高调整，范围为 660 至 880 毫米。新增、删除、旋转及拓扑或材质变化需单独复核。

联动 SketchUp 先安装 RBZ 并启动桥接。请先保存当前工作，打开专用的已保存副本。将 exchange.config.json 复制一份，targets 设置为 ["su"]，expected_skp 填活动副本的绝对路径。sync 会切换活动文件并重开新模型。局改时在 files 中用 su 指定这份带 ID 的新模型并使它保持活动且无未保存改动。普通 SKP 需先建立对应关系。

原生 Blender 另存用 native，配置示例如下。请换成自己可信文件及实际对象名，仅操作副本，逐步核对结果。

```json
{"input":"scene.blend","steps":[[{"id":"Table","action":"translate","mm":[50,0,0]}],[{"id":"Key Light","action":"light","watts":120}]]}
```

## 批处理、素材与交付

```powershell
& $wish studio batch --config examples/batch.config.json --output build/batch
& $wish studio lookup
& $wish studio assets --config examples/assets.config.json --output build/library
& $wish studio deliver --config examples/order.config.json --output build/order
$r = Get-Content build/order/result.json -Raw -Encoding UTF8 | ConvertFrom-Json
@{ folder=$r.package; key=$r.key } | ConvertTo-Json | Set-Content build/verify.json -Encoding UTF8
& $wish studio verify --config build/verify.json
```

- batch 只跑离线 sync 或 visual。重跑时给配置加 resume_from 指向上一批目录，并指定新的输出目录。只复用匹配的已完成文件。
- 素材库含 26 套 [CC0 材质源](../src/wish_cad/studio/MATERIALS.md)的 78 张随包贴图。658 项由 300 个家具变体、100 个植物变体、208 个材质配方、20 个灯光和 30 个机位组成。多个变体共享基础形体或贴图。
- 交付示例取第一版茶室的三张预览和 build/base 图纸，导出分层栅格 PSD、PDF、JPG 与 DXF。verify 核验清单和文件完整性。对外提交前需检查设计、图纸和像素质量。生产时另存清单密钥并使用同一版本的图纸和成片。
- bench 用独立测试目录验证读取、打包及复核，配置示例为 `{"cases":[{"project":"demo","file":"tea-preview.png"}]}`。可提供 machine_per_hour、human_per_hour、human_minutes、other 估算费用。
- 失败时保留 failed.json、日志和已完成内容。反馈时提供版本、动作、首次错误和脱敏过的目录结构，移除个人路径和项目内容。源代码、示例和运行时可单独检查，专有软件与个人插件需自行配置。
