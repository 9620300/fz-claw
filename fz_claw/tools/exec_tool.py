"""
FZ-Claw Exec Tool - 核心执行工具
参考 OpenClaw 实现，支持本地、Docker、PTY 三种执行模式
"""

import os
import asyncio
import uuid
import time
from dataclasses import dataclass, field
from typing import Optional, Callable, List, Dict, Any, AsyncIterator
from enum import Enum
from abc import ABC, abstractmethod
import logging

from ..runners.local import LocalRunner, LocalSession
from ..runners.docker import DockerRunner
from ..runners.pty import PtyRunner
from ..runners.browser import BrowserRunner

logger = logging.getLogger(__name__)


class ExecHost(str, Enum):
    """执行主机类型"""
    LOCAL = "local"
    DOCKER = "docker"
    PTY = "pty"
    BROWSER = "browser"


class SecurityMode(str, Enum):
    """安全策略模式"""
    DENY = "deny"
    ALLOWLIST = "allowlist"
    FULL = "full"


class AskMode(str, Enum):
    """审批模式"""
    OFF = "off"
    ON_MISS = "on-miss"
    ALWAYS = "always"


class ExecStatus(str, Enum):
    """执行状态"""
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ExecResult:
    """执行结果"""
    status: str
    content: List[Dict[str, Any]]
    details: Dict[str, Any]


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
    notify_on_exit: bool = True


class BaseSession(ABC):
    """执行会话基类"""
    
    def __init__(
        self,
        session_id: str,
        command: str,
        workdir: str,
        env: Dict[str, str],
    ):
        self.id = session_id
        self.command = command
        self.workdir = workdir
        self.env = env
        self.pid: Optional[int] = None
        self.started_at = time.time()
        self.exited = False
        self.exit_code: Optional[int] = None
        self.output = ""
        self.backgrounded = False
    
    @abstractmethod
    async def wait(self) -> "BaseSession":
        """等待执行完成"""
        pass
    
    @abstractmethod
    def kill(self):
        """终止会话"""
        pass
    
    @property
    @abstractmethod
    def stdin(self):
        """获取 stdin"""
        pass
    
    @property
    def duration_ms(self) -> int:
        """执行时间 (毫秒)"""
        return int((time.time() - self.started_at) * 1000)


class ProcessSupervisor:
    """进程监管器 - 管理所有执行会话"""
    
    def __init__(self):
        self._sessions: Dict[str, BaseSession] = {}
        self._lock = asyncio.Lock()
    
    async def create_session(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        session: BaseSession,
    ) -> str:
        """创建新会话"""
        async with self._lock:
            session_id = str(uuid.uuid4())[:8]
            self._sessions[session_id] = session
            return session_id
    
    def get_session(self, session_id: str) -> Optional[BaseSession]:
        """获取会话"""
        return self._sessions.get(session_id)
    
    def list_sessions(self) -> List[BaseSession]:
        """列出所有会话"""
        return list(self._sessions.values())
    
    def list_running_sessions(self) -> List[BaseSession]:
        """列出运行中的会话"""
        return [s for s in self._sessions.values() if not s.exited]
    
    def list_finished_sessions(self) -> List[BaseSession]:
        """列出已结束的会话"""
        return [s for s in self._sessions.values() if s.exited]
    
    def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False
    
    def kill(self, session_id: str) -> bool:
        """终止会话"""
        session = self._sessions.get(session_id)
        if session and not session.exited:
            try:
                session.kill()
                return True
            except Exception as e:
                logger.error(f"Failed to kill session {session_id}: {e}")
                return False
        return False


# 全局监管器实例
_supervisor = ProcessSupervisor()


def get_supervisor() -> ProcessSupervisor:
    """获取全局进程监管器"""
    return _supervisor


class ExecTool:
    """
    执行 shell 命令的工具
    
    特性:
    - 支持本地、Docker、PTY 三种执行模式
    - 支持后台执行和自动后台化
    - 支持超时控制
    - 支持安全策略和审批机制
    - 标准化接口，便于集成到各种 Agent 框架
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self._config = config or {}
        self._supervisor = get_supervisor()
        self._local_runner = LocalRunner(self._config)
        self._docker_runner = DockerRunner(self._config)
        self._pty_runner = PtyRunner(self._config)
        self._browser_runner = BrowserRunner(self._config)
    
    async def execute(
        self,
        command: str,
        workdir: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        timeout: int = 1800,
        background: bool = False,
        yield_ms: int = 10000,
        pty: bool = False,
        host: str = "local",
        security: str = "deny",
        ask: str = "on-miss",
        max_output: int = 200000,
        on_output: Optional[Callable[[str, str], None]] = None,
    ) -> ExecResult:
        """
        执行 shell 命令
        
        Args:
            command: 要执行的命令 (必填)
            workdir: 工作目录 (默认当前目录)
            env: 环境变量
            timeout: 超时秒数 (默认 1800)
            background: 是否后台执行
            yield_ms: 自动后台延迟 (毫秒)
            pty: 是否使用 PTY
            host: 执行主机 (local/docker/pty)
            security: 安全策略 (deny/allowlist/full)
            ask: 审批模式 (off/on-miss/always)
            max_output: 最大输出字符数
            on_output: 输出回调函数
        
        Returns:
            ExecResult: 执行结果
        
        Example:
            >>> tool = ExecTool()
            >>> result = await tool.execute("ls -la")
            >>> print(result.content)
        """
        
        # 参数验证
        if not command:
            raise ValueError("Command is required")
        
        # 解析工作目录
        workdir = workdir or os.getcwd()
        
        # 安全检查
        if env:
            self._validate_env(env)
        
        # 确定执行模式
        exec_host = ExecHost(host)
        
        # 创建输出缓冲区
        output_buffer = []
        
        def handle_output(stream: str, text: str):
            if on_output:
                on_output(stream, text)
        
        # 执行命令
        if exec_host == ExecHost.DOCKER:
            # Docker 模式
            session = await self._docker_runner.run(
                command=command,
                workdir=workdir,
                env=env or {},
                timeout=timeout,
                on_output=handle_output,
            )
        elif pty or exec_host == ExecHost.PTY:
            # PTY 模式
            session = await self._pty_runner.run(
                command=command,
                workdir=workdir,
                env=env or {},
                timeout=timeout,
                on_output=handle_output,
            )
        elif exec_host == ExecHost.BROWSER:
            # 浏览器模式
            return await self._execute_browser(command, max_output)
        else:
            # 本地模式
            session = await self._local_runner.run(
                command=command,
                workdir=workdir,
                env=env or {},
                timeout=timeout,
                on_output=handle_output,
            )
        
        # 处理后台/前台执行
        if background:
            if not session.exited:
                session.backgrounded = True
                await self._supervisor.create_session(
                    command=command,
                    workdir=workdir,
                    env=env or {},
                    session=session,
                )
                return ExecResult(
                    status=ExecStatus.RUNNING.value,
                    content=[{
                        "type": "text",
                        "text": f"Command still running (session {session.id}, pid {session.pid}). "
                                f"Use process tool for follow-up."
                    }],
                    details={
                        "session_id": session.id,
                        "pid": session.pid,
                        "started_at": session.started_at,
                        "cwd": session.workdir,
                    }
                )
        
        if yield_ms > 0:
            await asyncio.sleep(yield_ms / 1000)
            
            if not session.exited:
                session.backgrounded = True
                await self._supervisor.create_session(
                    command=command,
                    workdir=workdir,
                    env=env or {},
                    session=session,
                )
                return ExecResult(
                    status=ExecStatus.RUNNING.value,
                    content=[{
                        "type": "text",
                        "text": f"Command still running (session {session.id}, pid {session.pid}). "
                                f"Use process tool for follow-up."
                    }],
                    details={
                        "session_id": session.id,
                        "pid": session.pid,
                        "started_at": session.started_at,
                        "cwd": session.workdir,
                    }
                )
        
        # 等待完成
        await session.wait()
        
        # 截断输出
        aggregated = session.output
        if len(aggregated) > max_output:
            aggregated = aggregated[:max_output] + f"\n... (truncated, {len(session.output)} total chars)"
        
        # 构建结果
        if session.exit_code == 0:
            status = ExecStatus.COMPLETED.value
        else:
            status = ExecStatus.FAILED.value
        
        exit_msg = "" if session.exit_code == 0 else f"\n\n(Command exited with code {session.exit_code})"
        
        return ExecResult(
            status=status,
            content=[{
                "type": "text",
                "text": aggregated + exit_msg
            }],
            details={
                "exit_code": session.exit_code,
                "duration_ms": session.duration_ms,
                "aggregated": aggregated,
                "cwd": session.workdir,
            }
        )
    
    def _validate_env(self, env: Dict[str, str]):
        """验证环境变量安全性"""
        dangerous_vars = {
            "LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "LD_DEBUG",
            "DYLD_INSERT_LIBRARIES", "DYLD_LIBRARY_PATH",
            "_LD_PRELOAD", "_DYLD_INSERT_LIBRARIES",
        }
        
        for key in env.keys():
            if key.upper() in dangerous_vars:
                raise SecurityError(
                    f"Security Violation: Environment variable '{key}' is forbidden."
                )

    async def _execute_browser(self, command: str, max_output: int) -> ExecResult:
        """执行浏览器操作"""
        parts = command.strip().split()
        if not parts:
            return ExecResult(
                status=ExecStatus.FAILED.value,
                content=[{"type": "text", "text": "No browser command provided"}],
                details={"error": "empty command"}
            )

        action = parts[0].lower()
        args = parts[1:] if len(parts) > 1 else []

        try:
            if action == "open":
                if not args:
                    return ExecResult(
                        status=ExecStatus.FAILED.value,
                        content=[{"type": "text", "text": "URL required: open <url>"}],
                        details={"error": "missing url"}
                    )
                session = await self._browser_runner.open(args[0])
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{"type": "text", "text": f"Opened {session.current_url}"}],
                    details={"url": session.current_url, "title": session.title}
                )

            elif action == "click":
                index = int(args[0]) if args else 0
                session = await self._browser_runner.click(index)
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{"type": "text", "text": f"Clicked element {index}"}],
                    details={"url": session.current_url}
                )

            elif action == "type":
                if len(args) < 2:
                    return ExecResult(
                        status=ExecStatus.FAILED.value,
                        content=[{"type": "text", "text": "Usage: type <index> <text>"}],
                        details={"error": "invalid arguments"}
                    )
                index = int(args[0])
                text = " ".join(args[1:])
                session = await self._browser_runner.type(index, text)
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{"type": "text", "text": f"Typed to element {index}"}],
                    details={"url": session.current_url}
                )

            elif action == "screenshot":
                full_page = args and args[0].lower() == "full"
                screenshot = await self._browser_runner.screenshot(full_page)
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{"type": "image", "data": screenshot}],
                    details={"format": "base64"}
                )

            elif action == "back":
                session = await self._browser_runner.go_back()
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{"type": "text", "text": f"Went back to {session.current_url}"}],
                    details={"url": session.current_url}
                )

            elif action == "forward":
                session = await self._browser_runner.go_forward()
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{"type": "text", "text": f"Went forward to {session.current_url}"}],
                    details={"url": session.current_url}
                )

            elif action == "reload":
                session = await self._browser_runner.reload()
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{"type": "text", "text": f"Reloaded {session.current_url}"}],
                    details={"url": session.current_url}
                )

            elif action == "state":
                session = await self._browser_runner.get_state()
                elements_info = "\n".join([
                    f"[{e['index']}] {e['tag']}: {e['text'][:50]}"
                    for e in session.elements[:10]
                ])
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{
                        "type": "text",
                        "text": f"URL: {session.current_url}\nTitle: {session.title}\n\nElements:\n{elements_info}"
                    }],
                    details={
                        "url": session.current_url,
                        "title": session.title,
                        "elements": session.elements
                    }
                )

            elif action == "close":
                await self._browser_runner.close()
                return ExecResult(
                    status=ExecStatus.COMPLETED.value,
                    content=[{"type": "text", "text": "Browser closed"}],
                    details={}
                )

            else:
                return ExecResult(
                    status=ExecStatus.FAILED.value,
                    content=[{
                        "type": "text",
                        "text": f"Unknown browser action: {action}\n"
                                "Available: open, click, type, screenshot, back, forward, reload, state, close"
                    }],
                    details={"error": "unknown action"}
                )

        except Exception as e:
            logger.exception("Browser execution failed")
            return ExecResult(
                status=ExecStatus.FAILED.value,
                content=[{"type": "text", "text": f"Browser error: {str(e)}"}],
                details={"error": str(e)}
            )
    
    def get_definition(self) -> Dict[str, Any]:
        """获取 Tool 定义 (用于 LLM)"""
        return {
            "name": "exec",
            "description": (
                "Execute shell commands with background continuation. "
                "Use yieldMs/background to continue later via process tool. "
                "Use pty=true for TTY-required commands (terminal UIs, coding agents)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute"
                    },
                    "workdir": {
                        "type": "string",
                        "description": "Working directory (defaults to cwd)"
                    },
                    "env": {
                        "type": "object",
                        "description": "Environment variables",
                        "additionalProperties": {"type": "string"}
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds (default 1800)"
                    },
                    "background": {
                        "type": "boolean",
                        "description": "Run in background immediately"
                    },
                    "yieldMs": {
                        "type": "integer",
                        "description": "Milliseconds to wait before backgrounding (default 10000)"
                    },
                    "pty": {
                        "type": "boolean",
                        "description": "Run in a pseudo-terminal (PTY)"
                    },
                    "host": {
                        "type": "string",
                        "enum": ["local", "docker", "pty", "browser"],
                        "description": "Exec host (local|docker|pty|browser)"
                    },
                    "security": {
                        "type": "string",
                        "enum": ["deny", "allowlist", "full"],
                        "description": "Exec security mode"
                    },
                    "ask": {
                        "type": "string",
                        "enum": ["off", "on-miss", "always"],
                        "description": "Exec ask mode"
                    },
                },
                "required": ["command"],
            }
        }


class SecurityError(Exception):
    """安全错误"""
    pass
