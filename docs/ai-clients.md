# 用 AI 生成和修改 SketchUp 模型

先在 **运行 SketchUp 的同一台 Windows 电脑**解压 0.4.0 整包或主分支源码、安装桌面依赖与 SketchUp 扩展，并在一个空白或已保存的模型里启动 Wish Suite Bridge。先按[桌面安装说明](windows-suite.md)跑一次示例，确认本机能生成 SKP。

下文用 `D:/Wish` 作安装路径示例。把它换成你的实际路径。已经配置了其他 MCP 时，只合并 `wish` 条目。Wish 客户端启动本地 `wish-cad-mcp.exe`，无需给 Wish 单独申请模型 API 密钥。配置改完后重新打开客户端或新会话，再查看工具列表。

## 检查是否接入新版

下方的 SketchUp 步骤只用于桌面联动。单独使用 Blender 时，先安装 [Studio](studio.md) 再配置同一个 MCP 即可。旧客户端要把启动路径换到新目录并重启。仅出现四个旧工具时，先检查配置路径和安装环境。

> 请调用 arch_studio，action 先用 catalog，再用 diagnose。确认版本为 0.4.0 且 render_ready 为 true 后，调用 arch_studio(action="visual", example="tea", output="D:/Wish/build/ai-tea-01")。请看三张 view_*.png 并报告实际路径和问题。不要用示例截图代替本次输出。

需要自定义配置时，给 config 传 JSON 文件绝对路径。文件内相对输入路径以 JSON 所在目录为基准。MCP 无法调用时，可以用同一安装目录里的 wish-cad.exe 执行相同 Studio 动作。命令超时先核查已有目录和日志。

## 按客户端接入

| 客户端 | 配置位置或命令 |
| --- | --- |
| Codex 桌面 / CLI | Codex 的 `config.toml`，或运行 `codex mcp add` |
| Claude Code | 在项目目录运行 `claude mcp add` |
| Claude Desktop | 桌面应用实际使用的 `claude_desktop_config.json` |
| Gemini CLI | 在项目目录运行 `gemini mcp add` |
| Google Antigravity | MCP Servers → Manage MCP Servers → View raw config |
| Grok Build / 原 Cursor 客户端 | 项目目录的 `.cursor/mcp.json` |
| VS Code / GitHub Copilot | 项目目录的 `.vscode/mcp.json` |
| ChatGPT、Claude、Gemini、DeepSeek 普通网页聊天 | 让 AI 生成或修改 JSON，在 Windows 本机运行 Wish 命令 |

### Codex 桌面和 CLI

在 Codex 的 MCP 配置界面打开配置文件，合并以下内容。命令里的路径采用 TOML 单引号，因此可以直接使用 Windows 反斜杠。

```toml
[mcp_servers.wish]
command = 'D:\Wish\.venv\Scripts\wish-cad-mcp.exe'
startup_timeout_sec = 30
tool_timeout_sec = 900
```

也可在本机 PowerShell 运行以下命令，再从配置界面确认 `wish` 已启用。

```powershell
codex mcp add wish -- 'D:\Wish\.venv\Scripts\wish-cad-mcp.exe'
codex mcp list
```

使用 Codex 的本地执行环境，在命令行会话可用 `/mcp` 查看工具。更新配置后开新会话，再发下文的第一条指令。[Codex MCP 官方文档](https://developers.openai.com/codex/mcp)

### Claude Code

在项目文件夹的 PowerShell 中执行：

```powershell
claude mcp add --transport stdio --scope local wish -- 'D:\Wish\.venv\Scripts\wish-cad-mcp.exe'
claude mcp list
```

从同一文件夹启动 Claude Code，输入 `/mcp`，确认 `wish` 已连接。这里的 `local` 将配置限定在当前用户和当前项目。[Claude Code MCP 官方文档](https://code.claude.com/docs/en/mcp)

### Claude Desktop

通过桌面设置打开本机 MCP 配置。如果当前版本显示「Developer → Edit Config」，用该按钮打开实际文件。经典 Windows 安装的文件名为 `%APPDATA%\Claude\claude_desktop_config.json`。把下文的[通用 JSON](#通用-json)合并进去，完全退出 Claude Desktop 再启动，然后在聊天框的 Connectors 或桌面设置中确认 `wish` 和工具已出现。对于由组织管理的安装，本机 MCP 功能取决于组织设置。[Claude Desktop 本地 MCP](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop) · [MCP SDK 的 Claude Desktop 配置](https://py.sdk.modelcontextprotocol.io/get-started/real-host/)

### Gemini CLI

在本机打开项目文件夹，注册到当前项目并检查状态：

```powershell
gemini mcp add --scope project wish 'D:\Wish\.venv\Scripts\wish-cad-mcp.exe'
gemini mcp list
```

重开 Gemini CLI 后可用 `/mcp list` 查看工具。[Gemini CLI MCP 官方文档](https://geminicli.com/docs/tools/mcp-server/)

### Google Antigravity

在本地工作区的 Agent 侧栏打开「… → MCP Servers → Manage MCP Servers → View raw config」，合并下文的[通用 JSON](#通用-json)，保存并刷新服务器列表。当前文档列出的工作区路径是 `.agents/mcp_config.json`，全局路径是 `~/.gemini/config/mcp_config.json`。以客户端实际打开的配置为准。[Antigravity MCP 官方文档](https://antigravity.google/docs/mcp/?tab=ide)

### Grok Build / 原 Cursor 客户端

在本地项目的 `.cursor/mcp.json` 合并下文的[通用 JSON](#通用-json)，并在 `wish` 对象里加 `"type": "stdio"`。在客户端的 MCP 管理界面确认 `wish` 已启用。使用运行在这台 Windows 电脑上的本地会话。[Grok Build MCP 官方文档](https://docs.grok.com/build/agents-window/mcp)

### VS Code / GitHub Copilot

将以下内容合并进本地项目的 `.vscode/mcp.json`。VS Code 的顶层键是 `servers`。

```json
{
  "servers": {
    "wish": {
      "type": "stdio",
      "command": "D:/Wish/.venv/Scripts/wish-cad-mcp.exe",
      "args": []
    }
  }
}
```

在命令面板运行 `MCP: List Servers`，启动 `wish`，再用 Agent 模式选择或查看工具。[VS Code MCP 官方文档](https://code.visualstudio.com/docs/agent-customization/mcp-servers)

### 通用 JSON

Claude Desktop 和 Antigravity 可用这一配置。其他支持本地 stdio 的客户端，可按其界面填写下面相同的命令与空参数列表。ZCode、DeepSeek Harness 等客户端的配置入口随版本而定。能在本机运行终端命令的客户端，也可直接执行[桌面 CLI 命令](windows-suite.md#先生成第一份-skp)。

```json
{
  "mcpServers": {
    "wish": {
      "command": "D:/Wish/.venv/Scripts/wish-cad-mcp.exe",
      "args": []
    }
  }
}
```

若用 `WISH_SU_STATE` 自定义桥接状态文件，在 SketchUp 进程和 MCP 客户端启动的进程里设置同一个绝对路径。文件里的访问凭据应保留在本机。

## 第一条指令 · 生成一份真的 SKP

连接后应能调用 `wish_doctor`、`wish_check`、`wish_plan`、`wish_build`、`arch_studio`。复制以下内容给 AI，并替换路径：

> 请用 Wish 构建软件自带的庭角书吧。先调用 wish_doctor，输出目录用 D:/Wish/build/ai-bookbar-01。诊断通过后，用 wish_check 校验 D:/Wish/examples/bookbar.json，再调用 wish_build，photoshop 和 autocad 都设为 false。完成后给我 SKP、views/iso_open.png 和 report.json 的路径。检查 report.json 中模型已经重开，家具和贴图数量与示例一致。若你可以看本地图片，请检查去顶鸟瞰里的书架、圆桌和木凳；否则把图片路径发给我核对。某一步失败时，给出阶段、第一条错误和已有文件。

首轮应得到 SKP、5 张 SketchUp 视图、CAD 平立剖和展板 PNG。随附书吧重开时应有 18 个家具组件与 1 项贴图。只需要二维图时，使用 `wish_plan`。

## 第二条指令 · 修改入口并用同一视角出图

> 请复制 D:/Wish/examples/bookbar.json 到 D:/Wish/build/bookbar-revised.json。将 ENTRY 的 at 从 6100 改到 5800，将 BACK_SHELF 的 X 坐标增加 300 毫米。保持 views 设置，先用 wish_check 检查，再用 wish_build 出到新目录 D:/Wish/build/ai-bookbar-02。请给我前后两张 iso_open.png 和新版 SKP，指出入口和书架的变化。

需要分层展板时，可另用新目录构建并设置 `photoshop: true`。需要 AutoCAD 逐张打开 DXF 验证时，设置 `autocad: true`。可选步骤报错时，通过 `report.json` 的 `core_ok` 和 `files` 取回已生成的成果。

## 普通网页聊天

在 ChatGPT、Claude、Gemini 或 DeepSeek 的普通网页聊天里上传仓库的 `examples/bookbar.json`，让 AI 按第二条指令修改其中两处数据并返回完整 JSON。下载到本机后，从仓库根目录的 PowerShell 执行以下命令。将示例路径替换成实际保存位置。

```powershell
.\.venv\Scripts\wish-cad check 'D:/Wish/build/bookbar-revised.json'
.\.venv\Scripts\wish-cad build 'D:/Wish/build/bookbar-revised.json' --output build/ai-bookbar-02
```

网页端负责规格与审图，本机 Wish 执行 Windows 桌面出图。ChatGPT 的自定义 MCP 以远程服务为接入对象，Wish 提供本机 stdio。将出图 PNG 上传回聊天即可请 AI 对照修改前后的入口与家具。[ChatGPT MCP 官方说明](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

## 让 AI 在发现缺陷时上报

先让客户端读取 [AGENTS.md](../AGENTS.md) 和 [反馈与维护指南](../CONTRIBUTING.md#ai-协助上报)。会自动加载项目规则的客户端可从仓库目录启动。其他客户端可以把链接和下面的指令一并发到对话里。默认由 AI 脱敏、查重并起草，经你确认后提交。

如果你希望 AI 在本次会话找到可复现的缺陷后直接上报，可以发送下面这句话：

> 我授权你在本次会话把已复现且已脱敏的 Wish 缺陷提交到 huchuhang666/wish-architectural-cad 的 GitHub Issues。遇到报错先看 report.json，用仓库样例在新目录复现。确认是项目缺陷后马上查重并提交，即使本机已有绕法也要反馈。已有同类 Issue 时，只有掌握新证据才补充评论。请只公开版本、最小复现步骤和必要的脱敏报错，不公开项目文件、完整日志或访问凭据。提交后给我 Issue 链接。没有 GitHub 写入工具时，给我脱敏草稿和表单链接。

提交需要客户端已有 GitHub 连接，或由操作者登录本机 GitHub CLI。普通网页聊天也能协助整理复现报告，可使用 [Bug 反馈表单](https://github.com/huchuhang666/wish-architectural-cad/issues/new?template=bug_report.yml) 手动提交。

## 常见卡点

| 现象 | 怎么查 |
| --- | --- |
| AI 工具列表没有 `wish` | 检查配置文件、路径、客户端的本地执行环境及 MCP 启用状态。确认装过 `.[desktop,studio]`，重开客户端。 |
| `wish_doctor` 提示桥接不可用 | 确认 SketchUp 已进入模型窗口，启动 Wish Suite Bridge，并关闭启动提示等对话框。 |
| 只得到 DXF/PDF/PNG 图纸 | 看调用记录是否运行了 `wish_plan`。需要 SKP 时使用 `wish_build`。 |
| 已有输出目录被拒绝 | 给这次构建选一个尚不存在的新目录。 |
| AI 回复“完成”却找不到模型 | 查看根报告的 `core_ok`、`files.skp` 和 `sketchup.reopened`，然后打开实际 SKP。 |

## 验证范围

项目已用真实的本机 stdio MCP 调用完成诊断、规格检查、书吧改稿和生成 SKP，也用 CLI 完成 AutoCAD 与 Photoshop 联动。以上各客户端配置按官方文档整理。客户端版本、组织策略与实际安装位置可能不同，第一次接入请按上面的工具列表和书吧出图步骤核验。
