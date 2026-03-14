# FZ-Claw Exec Tool

Python 版本的 exec tool，参考 OpenClaw 实现，支持本地、Docker、PTY、Browser 四种执行模式。

## 特性

- 🚀 **本地执行** - 直接在本地系统执行命令
- 🐳 **Docker 模式** - 在 Docker 容器中隔离执行
- 📺 **PTY 支持** - 伪终端模式，支持交互式命令
- 🌐 **Browser 支持** - 浏览器自动化，基于 Playwright
- 🔒 **安全机制** - 支持安全策略和审批机制
- 🔄 **后台执行** - 支持后台运行和自动后台化
- 🔌 **框架集成** - 支持 LangChain、Google ADK 等框架

## 安装

### 从 PyPI 安装

```bash
pip install fz-claw
```

### 从源码安装

```bash
git clone https://github.com/fz-claw/fz-claw.git
cd fz-claw
pip install -e ".[dev,langchain,google-adk]"
```

### 依赖项

- `playwright` - 浏览器自动化支持
- `ptyprocess` - PTY 伪终端支持
- `docker` - Docker API 客户端 (可选)
- `langchain` - LangChain 集成 (可选)
- `google-adk` - Google ADK 集成 (可选)

安装 Playwright 后需要运行:
```bash
playwright install chromium
```

## 快速开始

### 命令执行

```python
import asyncio
from fz_claw import create_exec_tool

async def main():
    tool = create_exec_tool()
    result = await tool.execute("ls -la")
    print(result.content[0]["text"])

asyncio.run(main())
```

### 浏览器自动化

```python
import asyncio
from fz_claw import BrowserTool

async def main():
    browser = BrowserTool()
    
    # 打开网页
    await browser.execute(action="open", url="https://example.com")
    
    # 截图
    await browser.execute(action="screenshot", path="page.png")
    
    # 执行 JavaScript
    result = await browser.execute(action="evaluate", script="document.title")
    
    # 关闭浏览器
    await browser.execute(action="close")

asyncio.run(main())
```

## API 说明

### 核心类

#### ExecTool

执行 shell 命令的核心工具类。

```python
from fz_claw import ExecTool

tool = ExecTool(config=None)
```

**构造函数参数:**

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| config | Dict[str, Any] | None | 配置字典 |

**配置选项:**

| 配置键 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| max_output | int | 200000 | 最大输出字符数 |
| default_timeout | int | 1800 | 默认超时秒数 |
| allowlist | List[str] | [] | 命令白名单 |
| safe_bins | List[str] | ["jq", "cut", ...] | 安全二进制 |

#### ExecTool.execute()

执行 shell 命令。

```python
async def execute(
    command: str,                    # 必填：要执行的命令
    workdir: Optional[str] = None,   # 工作目录 (默认当前目录)
    env: Optional[Dict[str, str]] = None,  # 环境变量
    timeout: int = 1800,             # 超时秒数
    background: bool = False,        # 是否后台执行
    yield_ms: int = 10000,          # 自动后台延迟 (毫秒)
    pty: bool = False,              # 是否使用 PTY
    host: str = "local",            # 执行主机: local/docker/pty/browser
    security: str = "deny",         # 安全策略: deny/allowlist/full
    ask: str = "on-miss",           # 审批模式: off/on-miss/always
    max_output: int = 200000,       # 最大输出字符数
    on_output: Optional[Callable[[str, str], None]] = None,  # 输出回调
) -> ExecResult
```

**返回值 - ExecResult:**

```python
@dataclass
class ExecResult:
    status: str                    # "running" | "completed" | "failed"
    content: List[Dict[str, Any]]  # 内容列表 [{"type": "text", "text": "..."}]
    details: Dict[str, Any]        # 详细信息
```

---

#### ProcessTool

管理执行会话的工具类。

```python
from fz_claw import ProcessTool, create_process_tool

process = create_process_tool()
```

#### ProcessTool.execute()

执行进程操作。

```python
async def execute(
    action: str,                         # 操作类型
    session_id: Optional[str] = None,    # 会话 ID
    data: Optional[str] = None,          # 写入数据
    keys: Optional[List[str]] = None,     # 按键序列
    text: Optional[str] = None,           # 粘贴文本
    timeout: int = 0,                    # 轮询超时 (毫秒)
    offset: Optional[int] = None,         # 日志偏移
    limit: Optional[int] = None,          # 日志限制
) -> PollResult
```

**action 可选值:**

| 操作 | 说明 |
|------|------|
| "list" | 列出所有会话 |
| "poll" | 轮询会话状态 |
| "log" | 查看会话日志 |
| "write" | 写入 stdin |
| "send-keys" | 发送按键序列 |
| "submit" | 提交 (发送 Enter) |
| "paste" | 粘贴文本 |
| "kill" | 终止会话 |
| "clear" | 清除会话 |
| "remove" | 移除会话 (先终止再删除) |

---

#### BrowserTool

浏览器自动化工具类，基于 Playwright 实现。

```python
from fz_claw import BrowserTool

browser = BrowserTool(config=None)
```

#### BrowserTool.execute()

执行浏览器操作。

```python
async def execute(
    action: str,                    # 操作类型
    url: Optional[str] = None,      # 网址 (用于 open)
    index: Optional[int] = None,    # 元素索引 (用于 click/type)
    text: Optional[str] = None,    # 文本 (用于 type)
    script: Optional[str] = None,  # JavaScript 代码 (用于 evaluate)
    full_page: bool = False,       # 是否截取全页 (用于 screenshot)
    path: Optional[str] = None,    # 保存路径 (用于 screenshot)
    wait_for: Optional[str] = None, # 等待选择器
) -> BrowserResult
```

**action 可选值:**

| 操作 | 说明 | 参数 |
|------|------|------|
| "open" | 打开 URL | url, wait_for |
| "click" | 点击元素 | index |
| "type" | 输入文本 | index, text |
| "screenshot" | 截图 | full_page, path |
| "state" | 获取页面状态 | - |
| "close" | 关闭浏览器 | - |
| "go_back" | 后退 | - |
| "go_forward" | 前进 | - |
| "reload" | 刷新 | - |
| "evaluate" | 执行 JavaScript | script |

---

### 工具工厂函数

#### create_exec_tool()

创建 ExecTool 实例。

```python
from fz_claw import create_exec_tool

tool = create_exec_tool(config=None)
```

#### create_process_tool()

创建 ProcessTool 实例。

```python
from fz_claw import create_process_tool

process = create_process_tool()
```

#### create_browser_tool()

创建 BrowserTool 实例。

```python
from fz_claw import create_browser_tool

browser = create_browser_tool(config=None)
```

---

### 枚举类

#### ExecHost

执行主机类型。

```python
from fz_claw import ExecHost

ExecHost.LOCAL    # 本地执行
ExecHost.DOCKER   # Docker 容器执行
ExecHost.PTY      # PTY 伪终端执行
ExecHost.BROWSER  # 浏览器执行
```

---

## 使用示例

### 基本使用

```python
import asyncio
from fz_claw import create_exec_tool

async def basic_example():
    tool = create_exec_tool()

    # 执行简单命令
    result = await tool.execute("ls -la")
    print(f"Status: {result.status}")
    print(f"Output: {result.content[0]['text']}")
    print(f"Exit code: {result.details.get('exit_code')}")

asyncio.run(basic_example())
```

### 执行模式

#### 本地模式 (默认)

```python
result = await tool.execute("ls -la")
```

#### Docker 模式

```python
result = await tool.execute(
    "python script.py",
    host="docker",
    workdir="/workspace"
)
```

#### PTY 模式

```python
result = await tool.execute(
    "python -i",
    pty=True,
    background=True
)
```

#### Browser 模式

```python
result = await tool.execute(
    "open https://example.com",
    host="browser"
)
```

### 后台执行

```python
result = await tool.execute("sleep 100", background=True)
session_id = result.details["session_id"]
```

### 进程管理

```python
from fz_claw import create_exec_tool, create_process_tool

exec_tool = create_exec_tool()
process = create_process_tool()

# 启动后台命令
result = await exec_tool.execute("sleep 60", background=True)
session_id = result.details["session_id"]

# 列出所有会话
result = await process.execute("list")

# 轮询会话状态
result = await process.execute("poll", session_id=session_id)

# 终止会话
result = await process.execute("kill", session_id=session_id)
```

### 浏览器自动化

```python
import asyncio
from fz_claw import BrowserTool

async def browser_example():
    browser = BrowserTool()
    
    # 打开网页
    result = await browser.execute(action="open", url="https://news.sina.com.cn/")
    print(f"Opened: {result.content[0]['text']}")
    
    # 获取页面状态
    result = await browser.execute(action="state")
    
    # 点击元素
    result = await browser.execute(action="click", index=0)
    
    # 输入文本
    result = await browser.execute(action="type", index=1, text="hello")
    
    # 执行 JavaScript
    result = await browser.execute(action="evaluate", script="document.title")
    
    # 截图
    result = await browser.execute(action="screenshot", path="page.png")
    
    # 关闭
    result = await browser.execute(action="close")

asyncio.run(browser_example())
```

---

## 框架集成

### LangChain 集成

```python
from fz_claw.integrations.langchain import (
    create_langchain_exec_tool,
    create_langchain_process_tool,
    create_langchain_browser_tool,
    create_langchain_tools,
)

# 创建 LangChain 工具列表 (包含 exec, process, browser)
tools = create_langchain_tools(config=None)
# tools[0]: LangChainExecTool
# tools[1]: LangChainProcessTool
# tools[2]: LangChainBrowserTool

# 在 LangChain Agent 中使用
from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-4")
agent = create_openai_functions_agent(llm, tools, prompt)
agent_executor = AgentExecutor(agent=agent, tools=tools)

result = await agent_executor.ainvoke({"input": "打开网页并截图"})
```

### Google ADK 集成

```python
from fz_claw.integrations.google_adk import (
    create_adk_exec_tool,
    create_adk_process_tool,
    create_adk_browser_tool,
    create_adk_tools,
)

# 创建 ADK 工具
exec_tool, process_tool, browser_tool = create_adk_tools()

# 获取 ADK 格式的 Tool 定义
adk_tool_def = exec_tool.as_adk_tool()

# 执行命令
result = await exec_tool.execute(command="ls -la")
```

---

## 配置说明

### 完整配置示例

```python
config = {
    # 输出配置
    "max_output": 200000,       # 最大输出字符数

    # 超时配置
    "default_timeout": 1800,     # 默认超时秒数

    # 安全配置
    "allowlist": [               # 命令白名单
        "/bin/ls",
        "/bin/cat",
        "/usr/bin/git",
    ],
    "safe_bins": [               # 安全二进制
        "jq", "cut", "uniq", "head", "tail", "tr", "wc", "grep", "awk"
    ],
    
    # 浏览器配置
    "headless": True,           # 无头模式
    "browser_timeout": 30000,   # 浏览器超时
}

tool = create_exec_tool(config)
```

---

## 项目结构

```
fz-claw/
├── fz_claw/
│   ├── __init__.py              # 公共 API 导出
│   ├── tools/
│   │   ├── __init__.py          # 工具模块
│   │   ├── exec_tool.py         # ExecTool 实现
│   │   ├── process_tool.py      # ProcessTool 实现
│   │   ├── browser_tool.py      # BrowserTool 实现
│   │   └── tool_factory.py      # 工具工厂
│   ├── runners/
│   │   ├── __init__.py
│   │   ├── local.py             # 本地执行器
│   │   ├── docker.py            # Docker 执行器
│   │   ├── pty.py               # PTY 执行器
│   │   └── browser.py           # 浏览器执行器
│   └── integrations/
│       ├── __init__.py
│       ├── langchain.py         # LangChain 集成
│       └── google_adk.py        # Google ADK 集成
├── examples/
│   ├── basic_usage.py           # 基本使用示例
│   ├── langchain_example.py     # LangChain 示例
│   ├── google_adk_example.py   # Google ADK 示例
│   └── browser_news_test.py    # 浏览器测试示例
├── docs/
│   ├── SRS.md                   # 软件需求规格
│   └── DESIGN.md                # 详细设计文档
├── tests/
│   ├── test_exec.py             # 测试
│   ├── test_langchain.py       # LangChain 测试
│   └── test_google_adk.py      # Google ADK 测试
└── pyproject.toml               # 项目配置
```

---

## 开发

### 安装开发依赖

```bash
pip install -e ".[dev,langchain,google-adk,pty,docker,browser]"
```

### 安装 Playwright

```bash
pip install playwright
playwright install chromium
```

### 运行测试

```bash
pytest
```

### 代码检查

```bash
ruff check fz_claw/
mypy fz_claw/
```

---

## 参考

- [OpenClaw](https://github.com/OpenClawAI/OpenClaw) - 原始项目
- [browser-use](https://github.com/browser-use/browser-use) - 浏览器自动化 (参考)
- [Playwright](https://playwright.dev/) - 浏览器自动化库
- [LangChain](https://github.com/langchain-ai/langchain) - Python Agent 框架
- [Google ADK](https://google.github.io/adk-docs/) - Google Agent Development Kit

---

## License

MIT License
