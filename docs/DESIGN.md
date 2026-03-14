# FZ-Claw Exec Tool 详细设计文档

## 1. 系统架构

### 1.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         FZ-Claw Exec Tool 架构                              │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                           应用层 (Application Layer)                          │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────────┐ │
│  │  LangChain Tool │  │  Google ADK    │  │    Custom Integration     │ │
│  │                 │  │    Tool        │  │                           │ │
│  └────────┬────────┘  └────────┬────────┘  └──────────────┬──────────────┘ │
└───────────┼────────────────────┼──────────────────────────┼──────────────────┘
            │                    │                          │
            ▼                    ▼                          ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          核心层 (Core Layer)                                 │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                         Tool Factory                                    │  │
│  │   ┌─────────────────────────────────────────────────────────────────┐ │  │
│  │   │  create_exec_tool()  │  create_process_tool()               │ │  │
│  │   └─────────────────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                    │                                        │
│  ┌─────────────────────────────────┼────────────────────────────────────┐  │
│  │                                 ▼                                    │  │
│  │  ┌──────────────────────────────────────────────────────────────┐  │  │
│  │  │                    Security Manager                           │  │  │
│  │  │  • 环境变量验证  • 安全策略检查  • 审批机制                  │  │  │
│  │  └──────────────────────────────────────────────────────────────┘  │  │
│  │                                 │                                    │  │
│  │                                 ▼                                    │  │
│  │  ┌──────────────────────────────────────────────────────────────┐  │  │
│  │  │                   Process Supervisor                            │  │  │
│  │  │  • 进程管理  • 超时控制  • 输出捕获  • 会话管理              │  │  │
│  │  └──────────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
            │                                            │
            ▼                                            ▼
┌─────────────────────────────────┐    ┌─────────────────────────────────────────┐
│      本地执行模式 (Local)        │    │         Docker 执行模式               │
│  ┌───────────────────────────┐  │    │  ┌───────────────────────────────┐    │
│  │  subprocess.Popen        │  │    │  │     docker exec              │    │
│  │  ├── stdout/stderr      │  │    │  │     ├── 容器内执行           │    │
│  │  ├── stdin              │  │    │  │     ├── 隔离环境             │    │
│  │  └── PTY support       │  │    │  │     └── volume 挂载          │    │
│  └───────────────────────────┘  │    │  └───────────────────────────────┘    │
└─────────────────────────────────┘    └─────────────────────────────────────────┘

┌─────────────────────────────────┐
│       PTY 执行模式 (PTY)        │
│  ┌───────────────────────────┐  │
│  │   ptyprocess.PtyProcess  │  │
│  │   ├── 伪终端创建         │  │
│  │   ├── TTY 特性           │  │
│  │   └── 交互式支持         │  │
│  └───────────────────────────┘  │
└─────────────────────────────────┘
```

---

## 2. 模块设计

### 2.1 核心模块

#### 2.1.1 Tool Factory 模块

```python
# fz_claw/tools/__init__.py
from .exec_tool import ExecTool
from .process_tool import ProcessTool
from .tool_factory import create_exec_tool, create_process_tool

__all__ = [
    "ExecTool",
    "ProcessTool", 
    "create_exec_tool",
    "create_process_tool",
]
```

#### 2.1.2 Exec Tool 模块

```python
# fz_claw/tools/exec_tool.py

from dataclasses import dataclass
from typing import Optional, Callable, List, Dict, Any
from enum import Enum
import asyncio

class ExecHost(str, Enum):
    """执行主机类型"""
    LOCAL = "local"      # 本地执行
    DOCKER = "docker"   # Docker 容器执行
    PTY = "pty"         # PTY 伪终端

class SecurityMode(str, Enum):
    """安全策略模式"""
    DENY = "deny"           # 默认拒绝
    ALLOWLIST = "allowlist" # 白名单
    FULL = "full"           # 完全允许

class AskMode(str, Enum):
    """审批模式"""
    OFF = "off"         # 不审批
    ON_MISS = "on-miss" # 缺失时审批
    ALWAYS = "always"  # 总是审批

@dataclass
class ExecResult:
    """执行结果"""
    status: str                    # "completed" | "running" | "failed"
    content: List[Dict[str, Any]] # 内容列表
    details: Dict[str, Any]        # 详细信息
    
    # details 包含:
    # - session_id: str (后台模式)
    # - pid: int (进程ID)
    # - exit_code: int (退出码)
    # - duration_ms: int (执行时间)
    # - aggregated: str (合并输出)

@dataclass
class ExecOptions:
    """执行选项"""
    command: str
    workdir: Optional[str] = None
    env: Optional[Dict[str, str]] = None
    timeout: int = 1800
    background: bool = False
    yield_ms: int = 10000
    pty: bool = False
    host: ExecHost = ExecHost.LOCAL
    security: SecurityMode = SecurityMode.DENY
    ask: AskMode = AskMode.ON_MISS
    max_output: int = 200000

class ExecTool:
    """
    执行 shell 命令的工具
    
    支持三种执行模式:
    - local: 本地执行
    - docker: Docker 容器执行
    - pty: PTY 伪终端执行
    
    支持:
    - 同步/后台执行
    - 超时控制
    - 安全策略
    - 审批机制
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self._config = config or {}
        self._supervisor = ProcessSupervisor()
        self._security = SecurityManager(self._config)
    
    async def execute(
        self,
        command: str,
        workdir: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        timeout: int = 1800,
        background: bool = False,
        yield_ms: int = 10000,
        pty: bool = False,
        host: ExecHost = ExecHost.LOCAL,
        security: SecurityMode = SecurityMode.DENY,
        ask: AskMode = AskMode.ON_MISS,
    ) -> ExecResult:
        """执行 shell 命令"""
        
        # 1. 参数验证
        if not command:
            raise ValueError("Command is required")
        
        # 2. 安全检查
        self._security.validate_env(env)
        await self._security.check_policy(command, security, ask)
        
        # 3. 解析工作目录
        workdir = workdir or os.getcwd()
        
        # 4. 确定执行模式
        if host == ExecHost.DOCKER:
            runner = DockerRunner(self._config)
        elif pty or host == ExecHost.PTY:
            runner = PtyRunner(self._config)
        else:
            runner = LocalRunner(self._config)
        
        # 5. 执行命令
        session = await runner.run(
            command=command,
            workdir=workdir,
            env=env,
            timeout=timeout,
        )
        
        # 6. 处理后台/前台
        if background or yield_ms > 0:
            # 后台模式
            await asyncio.sleep(yield_ms / 1000)
            if not session.exited:
                return ExecResult(
                    status="running",
                    content=[{
                        "type": "text",
                        "text": f"Command still running (session {session.id})"
                    }],
                    details={
                        "session_id": session.id,
                        "pid": session.pid,
                    }
                )
        
        # 7. 等待结果
        result = await session.wait()
        
        # 8. 返回结果
        return ExecResult(
            status="completed" if result.exit_code == 0 else "failed",
            content=[{"type": "text", "text": result.output}],
            details={
                "exit_code": result.exit_code,
                "duration_ms": result.duration_ms,
            }
        )
    
    def get_definition(self) -> Dict[str, Any]:
        """获取 Tool 定义 (用于 LLM)"""
        return {
            "name": "exec",
            "description": "Execute shell commands with background continuation. Use yieldMs/background to continue later via process tool.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to execute"},
                    "workdir": {"type": "string", "description": "Working directory"},
                    "env": {"type": "object", "description": "Environment variables"},
                    "timeout": {"type": "integer", "description": "Timeout in seconds"},
                    "background": {"type": "boolean", "description": "Run in background"},
                    "yieldMs": {"type": "integer", "description": "Auto-background after ms"},
                    "pty": {"type": "boolean", "description": "Run in PTY"},
                    "host": {"type": "string", "enum": ["local", "docker", "pty"]},
                    "security": {"type": "string", "enum": ["deny", "allowlist", "full"]},
                    "ask": {"type": "string", "enum": ["off", "on-miss", "always"]},
                },
                "required": ["command"],
            }
        }
```

#### 2.1.3 Process Tool 模块

```python
# fz_claw/tools/process_tool.py

from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from enum import Enum

class ProcessAction(str, Enum):
    """进程操作类型"""
    LIST = "list"
    POLL = "poll"
    LOG = "log"
    WRITE = "write"
    SEND_KEYS = "send-keys"
    SUBMIT = "submit"
    PASTE = "paste"
    KILL = "kill"
    CLEAR = "clear"
    REMOVE = "remove"

@dataclass
class SessionInfo:
    """会话信息"""
    session_id: str
    status: str          # "running" | "completed" | "failed"
    pid: Optional[int]
    started_at: float
    cwd: str
    command: str

@dataclass
class PollResult:
    """轮询结果"""
    status: str
    content: List[Dict[str, Any]]
    details: Dict[str, Any]

class ProcessTool:
    """
    管理执行会话的工具
    
    用于管理 exec 启动的后台会话:
    - 列出会话
    - 轮询状态
    - 写入数据
    - 发送按键
    - 终止会话
    """
    
    def __init__(self, supervisor: "ProcessSupervisor"):
        self._supervisor = supervisor
    
    async def execute(
        self,
        action: ProcessAction,
        session_id: Optional[str] = None,
        data: Optional[str] = None,
        keys: Optional[List[str]] = None,
        text: Optional[str] = None,
        timeout: int = 0,
    ) -> PollResult:
        """执行进程操作"""
        
        if action == ProcessAction.LIST:
            return await self._list()
        
        if not session_id:
            raise ValueError("session_id is required")
        
        if action == ProcessAction.POLL:
            return await self._poll(session_id, timeout)
        elif action == ProcessAction.KILL:
            return await self._kill(session_id)
        elif action == ProcessAction.WRITE:
            return await self._write(session_id, data)
        elif action == ProcessAction.SEND_KEYS:
            return await self._send_keys(session_id, keys)
        # ... 其他操作
    
    async def _list(self) -> PollResult:
        """列出所有会话"""
        sessions = self._supervisor.list_sessions()
        lines = [
            f"{s.session_id} {s.status} {s.command}"
            for s in sessions
        ]
        return PollResult(
            status="completed",
            content=[{"type": "text", "text": "\n".join(lines) or "No sessions"}],
            details={"sessions": sessions}
        )
    
    async def _poll(self, session_id: str, timeout: int = 0) -> PollResult:
        """轮询会话"""
        session = self._supervisor.get_session(session_id)
        if not session:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": f"No session {session_id}"}],
                details={}
            )
        
        if session.exited:
            return PollResult(
                status="completed" if session.exit_code == 0 else "failed",
                content=[{"type": "text", "text": session.output}],
                details={
                    "exit_code": session.exit_code,
                    "session_id": session_id,
                }
            )
        
        return PollResult(
            status="running",
            content=[{"type": "text", "text": "Process still running"}],
            details={"session_id": session_id}
        )
    
    async def _kill(self, session_id: str) -> PollResult:
        """终止会话"""
        success = self._supervisor.kill(session_id)
        return PollResult(
            status="completed" if success else "failed",
            content=[{"type": "text", "text": "Killed" if success else "Failed"}],
            details={}
        )
```

---

### 2.2 执行器模块

#### 2.2.1 执行器接口

```python
# fz_claw/runners/base.py

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any
import asyncio

@dataclass
class ExecSession:
    """执行会话"""
    id: str
    command: str
    workdir: str
    env: Dict[str, str]
    pid: Optional[int] = None
    exited: bool = False
    exit_code: Optional[int] = None
    output: str = ""
    
    async def wait(self) -> "ExecSession":
        """等待执行完成"""
        pass
    
    def kill(self):
        """终止会话"""
        pass
    
    @property
    def stdin(self):
        """获取 stdin"""
        pass

class BaseRunner(ABC):
    """执行器基类"""
    
    @abstractmethod
    async def run(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        timeout: int,
    ) -> ExecSession:
        """执行命令"""
        pass
```

#### 2.2.2 本地执行器

```python
# fz_claw/runners/local.py

import os
import asyncio
import subprocess
from typing import Optional, Dict
from .base import BaseRunner, ExecSession

class LocalRunner(BaseRunner):
    """本地执行器"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self._config = config or {}
    
    async def run(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        timeout: int,
    ) -> ExecSession:
        """本地执行命令"""
        
        # 创建会话
        session = LocalSession(
            id=self._generate_id(),
            command=command,
            workdir=workdir,
            env=env,
        )
        
        # 启动进程
        process = await asyncio.create_subprocess_shell(
            command,
            cwd=workdir,
            env=env,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        
        session.pid = process.pid
        session._process = process
        
        # 启动输出收集
        asyncio.create_task(self._collect_output(process, session))
        
        return session
    
    async def _collect_output(self, process, session: LocalSession):
        """收集输出"""
        # 收集 stdout
        async for line in process.stdout:
            session.output += line.decode()
        
        # 等待进程结束
        await process.wait()
        session.exited = True
        session.exit_code = process.returncode


class LocalSession(ExecSession):
    """本地会话"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._process: Optional[asyncio.subprocess.Process] = None
    
    async def wait(self) -> ExecSession:
        if self._process:
            await self._process.wait()
            self.exited = True
            self.exit_code = self._process.returncode
        return self
    
    def kill(self):
        if self._process and self._process.poll() is None:
            self._process.terminate()
    
    @property
    def stdin(self):
        return self._process.stdin if self._process else None
```

#### 2.2.3 Docker 执行器

```python
# fz_claw/runners/docker.py

import docker
from typing import Dict, Any
from .base import BaseRunner, ExecSession

class DockerRunner(BaseRunner):
    """Docker 执行器"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self._config = config or {}
        self._client = docker.from_env()
        self._container_name = self._config.get("container_name", "fz-claw-sandbox")
    
    async def run(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        timeout: int,
    ) -> ExecSession:
        """在 Docker 容器中执行命令"""
        
        session = DockerSession(
            id=self._generate_id(),
            command=command,
            workdir=workdir,
            env=env,
        )
        
        # 确保容器运行
        container = self._ensure_container()
        
        # 执行命令
        result = container.exec_run(
            cmd=["sh", "-c", command],
            workdir=workdir,
            environment=env,
            stream=True,
        )
        
        session.pid = result.id
        session._exec_result = result
        
        # 收集输出
        output = b""
        for chunk in result.output:
            output += chunk
        session.output = output.decode()
        
        # 获取退出码
        exec_info = container.exec_inspect(result.id)
        session.exit_code = exec_info["ExitCode"]
        session.exited = True
        
        return session
    
    def _ensure_container(self):
        """确保容器存在并运行"""
        try:
            container = self._client.containers.get(self._container_name)
            if container.status != "running":
                container.start()
            return container
        except docker.errors.NotFound:
            # 创建容器
            return self._create_container()
    
    def _create_container(self):
        """创建新容器"""
        container = self._client.containers.run(
            "ubuntu:22.04",  # 或其他基础镜像
            name=self._container_name,
            detach=True,
            stdin_open=True,
            tty=True,
            volumes={
                self._config.get("workspace", "/workspace"): {
                    "bind": "/workspace",
                    "mode": "rw"
                }
            },
            working_dir="/workspace",
        )
        return container
```

#### 2.2.4 PTY 执行器

```python
# fz_claw/runners/pty.py

import os
import asyncio
import ptyprocess
from typing import Optional, Dict
from .base import BaseRunner, ExecSession

class PtyRunner(BaseRunner):
    """PTY 伪终端执行器"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self._config = config or {}
    
    async def run(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        timeout: int,
    ) -> ExecSession:
        """使用 PTY 执行命令"""
        
        session = PtySession(
            id=self._generate_id(),
            command=command,
            workdir=workdir,
            env=env,
        )
        
        # 获取 shell
        shell = os.environ.get("SHELL", "/bin/bash")
        
        # 启动 PTY 进程
        process = ptyprocess.PtyProcess.spawn(
            [shell, "-c", command],
            cwd=workdir,
            env=env,
        )
        
        session.pid = process.pid
        session._process = process
        
        # 收集输出
        asyncio.create_task(self._collect_output(process, session))
        
        return session
    
    async def _collect_output(self, process, session: PtySession):
        """收集输出"""
        while process.isalive():
            try:
                data = process.read(4096)
                if data:
                    session.output += data.decode("utf-8", errors="replace")
            except:
                break
        
        session.exited = True
        session.exit_code = process.exitstatus
```

---

### 2.3 安全模块

```python
# fz_claw/security/__init__.py

from typing import Dict, Optional, Set, List

# 危险环境变量
DANGEROUS_ENV_VARS = {
    "LD_PRELOAD",
    "LD_LIBRARY_PATH",
    "LD_AUDIT",
    "LD_DEBUG",
    "DYLD_INSERT_LIBRARIES",
    "DYLD_LIBRARY_PATH",
    "_LD_PRELOAD",
    "_DYLD_INSERT_LIBRARIES",
}

# 默认安全二进制
DEFAULT_SAFE_BINS = {
    "jq", "cut", "uniq", "head", "tail", "tr", "wc"
}

class SecurityManager:
    """安全管理器"""
    
    def __init__(self, config: Dict):
        self._config = config
        self._allowlist: Set[str] = set(config.get("allowlist", []))
        self._safe_bins: Set[str] = set(config.get("safe_bins", DEFAULT_SAFE_BINS))
    
    def validate_env(self, env: Optional[Dict[str, str]]):
        """验证环境变量安全性"""
        if not env:
            return
        
        for key in env.keys():
            if key.upper() in DANGEROUS_ENV_VARS:
                raise SecurityError(f"Environment variable '{key}' is forbidden")
            
            if key.upper() == "PATH":
                # PATH 修改需要特殊处理
                pass
    
    async def check_policy(
        self,
        command: str,
        security: str,
        ask: str,
    ):
        """检查安全策略"""
        
        if security == "full":
            return
        
        if security == "deny":
            # 默认拒绝，需要检查 allowlist 或 safeBins
            if not self._is_allowed(command):
                if ask == "always":
                    # 需要审批
                    await self._request_approval(command)
                else:
                    raise SecurityError(f"Command not allowed: {command}")
    
    def _is_allowed(self, command: str) -> bool:
        """检查命令是否允许"""
        # 检查是否是 safe bin
        cmd_bin = command.split()[0] if command.split() else ""
        if cmd_bin in self._safe_bins:
            return True
        
        # 检查白名单
        for allowed in self._allowlist:
            if allowed in command:
                return True
        
        return False
    
    async def _request_approval(self, command: str):
        """请求审批 (待实现)"""
        # 可以集成外部审批系统
        pass

class SecurityError(Exception):
    """安全错误"""
    pass
```

---

### 2.4 进程监管模块

```python
# fz_claw/supervisor/__init__.py

import asyncio
import uuid
from typing import Dict, Optional, List
from dataclasses import dataclass, field
from datetime import datetime

@dataclass
class ManagedSession:
    """托管会话"""
    id: str
    command: str
    workdir: str
    env: Dict[str, str]
    pid: Optional[int] = None
    started_at: float = field(default_factory=time.time)
    exited: bool = False
    exit_code: Optional[int] = None
    output: str = ""
    _process: Optional[Any] = None

class ProcessSupervisor:
    """进程监管器"""
    
    def __init__(self):
        self._sessions: Dict[str, ManagedSession] = {}
        self._lock = asyncio.Lock()
    
    async def create_session(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        process,
    ) -> str:
        """创建新会话"""
        async with self._lock:
            session_id = str(uuid.uuid4())[:8]
            self._sessions[session_id] = ManagedSession(
                id=session_id,
                command=command,
                workdir=workdir,
                env=env,
                _process=process,
            )
            return session_id
    
    def get_session(self, session_id: str) -> Optional[ManagedSession]:
        """获取会话"""
        return self._sessions.get(session_id)
    
    def list_sessions(self) -> List[ManagedSession]:
        """列出所有会话"""
        return list(self._sessions.values())
    
    def kill(self, session_id: str) -> bool:
        """终止会话"""
        session = self._sessions.get(session_id)
        if session and session._process:
            try:
                session._process.terminate()
                return True
            except:
                return False
        return False
```

---

## 3. 框架集成

### 3.1 LangChain 集成

```python
# fz_claw/integrations/langchain.py

from typing import Any, Dict, Optional
from langchain.tools import BaseTool
from pydantic import BaseModel

class FzClawExecToolSchema(BaseModel):
    """LangChain tool schema"""
    command: str
    workdir: Optional[str] = None
    env: Optional[Dict[str, str]] = None
    timeout: Optional[int] = 1800
    background: Optional[bool] = False
    yieldMs: Optional[int] = 10000
    pty: Optional[bool] = False
    host: Optional[str] = "local"
    security: Optional[str] = "deny"
    ask: Optional[str] = "on-miss"

class LangChainExecTool(BaseTool):
    """LangChain 集成的 Exec Tool"""
    
    name = "exec"
    description = "Execute shell commands with background continuation."
    args_schema = FzClawExecToolSchema
    
    def __init__(self, exec_tool: "ExecTool", **kwargs):
        super().__init__(**kwargs)
        self._exec_tool = exec_tool
    
    async def _arun(self, command: str, **kwargs) -> str:
        """异步执行"""
        result = await self._exec_tool.execute(command, **kwargs)
        return self._format_result(result)
    
    def _run(self, command: str, **kwargs) -> str:
        """同步执行"""
        import asyncio
        result = asyncio.run(self._exec_tool.execute(command, **kwargs))
        return self._format_result(result)
    
    def _format_result(self, result) -> str:
        """格式化结果"""
        if result.details.get("session_id"):
            return f"Command running in background. Session: {result.details['session_id']}"
        return result.content[0].get("text", "")


# 便捷函数
def create_langchain_exec_tool(config: Optional[Dict] = None) -> LangChainExecTool:
    """创建 LangChain tool"""
    exec_tool = ExecTool(config)
    return LangChainExecTool(exec_tool=exec_tool)
```

### 3.2 Google ADK 集成

```python
# fz_claw/integrations/google_adk.py

from typing import Any, Dict, Optional, List
from dataclasses import dataclass

@dataclass
class AdkTool:
    """Google ADK Tool 格式"""
    name: str
    description: str
    parameters: Dict[str, Any]

class GoogleAdkExecTool:
    """Google ADK 集成的 Exec Tool"""
    
    def __init__(self, exec_tool: "ExecTool"):
        self._exec_tool = exec_tool
    
    def as_adk_tool(self) -> AdkTool:
        """转换为 ADK Tool"""
        definition = self._exec_tool.get_definition()
        return AdkTool(
            name=definition["name"],
            description=definition["description"],
            parameters=definition["parameters"],
        )
    
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """执行并返回 ADK 格式"""
        result = await self._exec_tool.execute(**kwargs)
        return {
            "status": result.status,
            "content": result.content,
            "metadata": result.details,
        }


def create_adk_exec_tool(config: Optional[Dict] = None) -> GoogleAdkExecTool:
    """创建 ADK tool"""
    exec_tool = ExecTool(config)
    return GoogleAdkExecTool(exec_tool)
```

### 3.3 标准化 Tool 定义

```python
# fz_claw/integrations/standard.py

from typing import Dict, Any, List
from dataclasses import dataclass

@dataclass
class ToolDefinition:
    """标准化 Tool 定义"""
    name: str
    description: str
    parameters: Dict[str, Any]
    examples: List[Dict[str, Any]]

class StandardToolAdapter:
    """标准化 Tool 适配器"""
    
    @staticmethod
    def to_openai_function(defn: Dict[str, Any]) -> Dict[str, Any]:
        """转换为 OpenAI function calling 格式"""
        return {
            "type": "function",
            "function": {
                "name": defn["name"],
                "description": defn["description"],
                "parameters": defn["parameters"],
            }
        }
    
    @staticmethod
    def to_anthropic_tool(defn: Dict[str, Any]) -> Dict[str, Any]:
        """转换为 Anthropic tool 格式"""
        return {
            "name": defn["name"],
            "description": defn["description"],
            "input_schema": defn["parameters"],
        }
```

---

## 4. 目录结构

```
fz-claw/
├── docs/
│   ├── SRS.md              # 软件需求规格
│   └── DESIGN.md          # 本文档
├── fz_claw/
│   ├── __init__.py
│   ├── config.py           # 配置管理
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── exec_tool.py    # Exec Tool
│   │   ├── process_tool.py # Process Tool
│   │   └── tool_factory.py # Tool 工厂
│   ├── runners/
│   │   ├── __init__.py
│   │   ├── base.py         # 执行器基类
│   │   ├── local.py        # 本地执行器
│   │   ├── docker.py       # Docker 执行器
│   │   └── pty.py          # PTY 执行器
│   ├── security/
│   │   ├── __init__.py
│   │   └── manager.py      # 安全管理器
│   ├── supervisor/
│   │   └── __init__.py     # 进程监管器
│   └── integrations/
│       ├── __init__.py
│       ├── langchain.py     # LangChain 集成
│       ├── google_adk.py    # Google ADK 集成
│       └── standard.py      # 标准接口
├── tests/
│   ├── test_exec.py
│   ├── test_process.py
│   └── test_runners.py
├── pyproject.toml
└── README.md
```

---

## 5. 实现计划

### Phase 1: 核心功能
- [x] 需求分析
- [x] 详细设计
- [ ] ExecTool 核心实现
- [ ] LocalRunner 实现
- [ ] 基础测试

### Phase 2: 扩展模式
- [ ] DockerRunner 实现
- [ ] PtyRunner 实现
- [ ] ProcessTool 实现

### Phase 3: 安全与集成
- [ ] SecurityManager 实现
- [ ] LangChain 集成
- [ ] Google ADK 集成

### Phase 4: 完善
- [ ] 文档完善
- [ ] 性能优化
- [ ] CI/CD
