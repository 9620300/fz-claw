# FZ-Claw Exec Tool 软件需求规格说明书 (SRS)

## 1. 项目概述

### 1.1 项目名称
**FZ-Claw Exec Tool** - Python 版执行工具

### 1.2 项目目标
实现一个类似于 OpenClaw 的 exec tool，能够在 Python 环境中执行 shell 命令，支持 Docker 沙箱、本地执行、PTY 伪终端三种模式，并提供标准化的 Agent 框架集成接口。

### 1.3 目标用户
- AI Agent 开发者
- LangChain/Google ADK 等框架用户
- 需要在 AI Agent 中执行系统命令的开发者

---

## 2. 功能需求

### 2.1 核心功能需求

#### 2.1.1 命令执行
- **FR-01**: 支持执行任意 shell 命令
- **FR-02**: 支持指定工作目录 (workdir)
- **FR-03**: 支持自定义环境变量 (env)
- **FR-04**: 支持命令超时设置 (timeout)
- **FR-05**: 支持后台执行 (background)
- **FR-06**: 支持 yieldMs 自动后台化

#### 2.1.2 执行模式
- **FR-10**: **Docker 模式** - 在 Docker 容器中执行命令，提供隔离环境
- **FR-11**: **本地模式** - 直接在本地系统执行命令
- **FR-12**: **PTY 模式** - 伪终端模式，支持交互式命令

#### 2.1.3 进程管理
- **FR-20**: 支持列出运行中的会话
- **FR-21**: 支持轮询会话状态
- **FR-22**: 支持向会话 stdin 写入数据
- **FR-23**: 支持发送按键序列 (send-keys)
- **FR-24**: 支持终止会话 (kill)
- **FR-25**: 支持查看会话日志

#### 2.1.4 安全机制
- **FR-30**: 支持安全策略配置 (deny/allowlist/full)
- **FR-31**: 支持审批机制 (ask: off/on-miss/always)
- **FR-32**: 支持安全二进制白名单 (safeBins)
- **FR-33**: 支持环境变量安全验证

#### 2.1.5 框架集成
- **FR-40**: 提供标准化的 Tool 接口定义
- **FR-41**: 支持 LangChain 集成
- **FR-42**: 支持 Google ADK 集成
- **FR-43**: 支持自定义 Tool 注册

### 2.2 扩展功能需求

#### 2.2.1 脚本预检
- **FR-50**: 检测 Python/JS 文件中的 shell 变量泄漏

#### 2.2.2 输出管理
- **FR-60**: 支持输出截断 (maxOutput)
- **FR-61**: 支持实时输出回调 (onUpdate)

---

## 3. 非功能需求

### 3.1 性能需求
- **NFR-01**: 命令执行延迟 < 100ms (不含命令本身执行时间)
- **NFR-02**: 支持同时运行 100+ 会话

### 3.2 可靠性需求
- **NFR-10**: 支持超时自动终止
- **NFR-11**: 支持异常状态恢复

### 3.3 安全性需求
- **NFR-20**: 阻止危险环境变量 (LD_*, DYLD_* 等)
- **NFR-21**: 阻止 PATH 劫持

---

## 4. 接口需求

### 4.1 Exec Tool 接口

```python
class ExecTool:
    """执行 shell 命令的工具"""
    
    def execute(
        self,
        command: str,                    # 必填：执行的命令
        workdir: str = None,              # 工作目录
        env: dict = None,                 # 环境变量
        timeout: int = 1800,              # 超时秒数
        background: bool = False,         # 后台执行
        yieldMs: int = 10000,            # 自动后台延迟
        pty: bool = False,               # PTY 模式
        host: str = "local",             # 执行主机: docker/local/pty
        security: str = "deny",          # 安全策略
        ask: str = "on-miss",            # 审批模式
    ) -> ExecResult:
        """执行命令"""
        pass
```

### 4.2 Process Tool 接口

```python
class ProcessTool:
    """管理执行会话的工具"""
    
    def list(self) -> List[SessionInfo]:
        """列出所有会话"""
        pass
    
    def poll(self, session_id: str, timeout: int = 0) -> SessionResult:
        """轮询会话状态"""
        pass
    
    def kill(self, session_id: str) -> bool:
        """终止会话"""
        pass
    
    def write(self, session_id: str, data: str) -> bool:
        """写入 stdin"""
        pass
    
    def send_keys(self, session_id: str, keys: List[str]) -> bool:
        """发送按键"""
        pass
```

### 4.3 框架集成接口

```python
# LangChain 风格
tool = FzClawExecTool()
langchain_tool = tool.as_langchain_tool()

# Google ADK 风格  
adk_tool = tool.as_adk_tool()

# 标准 Tool 定义
tool_definition = tool.get_definition()
```

---

## 5. 数据流设计

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           FZ-Claw Exec Tool 数据流                          │
└─────────────────────────────────────────────────────────────────────────────┘

   Agent (LLM)
      │
      ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        FZ-Claw Exec Tool                                  │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ 1. 参数验证 & 安全检查                                              │ │
│  │    - 环境变量安全验证                                               │ │
│  │    - 安全策略检查 (deny/allowlist/full)                            │ │
│  │    - 审批检查 (off/on-miss/always)                                 │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
│                                 │                                          │
│                                 ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ 2. 选择执行模式                                                     │ │
│  │    ┌──────────┐  ┌──────────┐  ┌──────────┐                        │ │
│  │    │  Docker  │  │   Local  │  │   PTY   │                        │ │
│  │    │  模式    │  │   模式   │  │   模式  │                        │ │
│  │    └────┬─────┘  └────┬─────┘  └────┬─────┘                        │ │
│  │         │              │              │                               │ │
│  └─────────┼──────────────┼──────────────┼───────────────────────────────┘ │
│            │              │              │                                │
│            ▼              ▼              ▼                                │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ 3. 执行进程 (ProcessSupervisor)                                     │ │
│  │    - 启动子进程 / Docker / PTY                                      │ │
│  │    - 捕获 stdout/stderr                                            │ │
│  │    - 管理超时                                                       │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
│                                 │                                          │
│                                 ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ 4. 返回结果                                                         │ │
│  │    - 同步模式: 返回执行结果                                         │ │
│  │    - 后台模式: 返回 sessionId                                       │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. 验收标准

### 6.1 功能验收

| 需求ID | 验收条件 | 测试方法 |
|--------|----------|----------|
| FR-01 | 能执行 `ls -la` 命令 | 调用 execute("ls -la") |
| FR-10 | Docker 模式下命令在容器内执行 | 检查 docker exec 输出 |
| FR-11 | 本地模式下命令在本地执行 | 检查本地文件操作 |
| FR-12 | PTY 模式下支持交互式命令 | 执行 vim/top 测试 |
| FR-20 | 能列出所有会话 | 调用 process.list() |
| FR-21 | 能轮询会话状态 | 调用 process.poll(session_id) |
| FR-24 | 能终止会话 | 调用 process.kill(session_id) |
| FR-40 | LangChain 可调用 | 测试 as_langchain_tool() |
| FR-41 | Google ADK 可调用 | 测试 as_adk_tool() |

### 6.2 性能验收

| 指标 | 目标 | 测试方法 |
|------|------|----------|
| 命令启动延迟 | < 100ms | 测量 execute() 调用时间 |
| 内存占用 | < 100MB (空闲) | 监控内存使用 |

---

## 7. 依赖项

### 7.1 Python 依赖
- `ptyprocess` - PTY 伪终端支持
- `docker` - Docker API 客户端
- `asyncio` - 异步支持
- `pydantic` - 数据验证
- `typing_extensions` - 类型扩展

### 7.2 系统依赖
- Docker (可选，用于 Docker 模式)
- bash/zsh shell (本地模式)
