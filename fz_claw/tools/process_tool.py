"""
FZ-Claw Process Tool - 进程管理工具
管理 exec 启动的后台会话
"""

import asyncio
import uuid
from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from enum import Enum

from .exec_tool import get_supervisor, BaseSession, ProcessSupervisor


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
class PollResult:
    """轮询结果"""
    status: str
    content: List[Dict[str, Any]]
    details: Dict[str, Any]


class ProcessTool:
    """
    管理执行会话的工具
    
    用于管理 exec 启动的后台会话:
    - 列出会话 (list)
    - 轮询状态 (poll)
    - 查看日志 (log)
    - 写入数据 (write)
    - 发送按键 (send-keys)
    - 提交 (submit)
    - 粘贴 (paste)
    - 终止 (kill)
    - 清除 (clear)
    - 移除 (remove)
    """
    
    def __init__(self, supervisor: Optional[ProcessSupervisor] = None):
        self._supervisor = supervisor or get_supervisor()
    
    async def execute(
        self,
        action: str,
        session_id: Optional[str] = None,
        data: Optional[str] = None,
        keys: Optional[List[str]] = None,
        text: Optional[str] = None,
        timeout: int = 0,
        offset: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> PollResult:
        """
        执行进程操作
        
        Args:
            action: 操作类型 (list/poll/log/write/send-keys/submit/paste/kill/clear/remove)
            session_id: 会话 ID
            data: 写入数据
            keys: 按键序列
            text: 粘贴文本
            timeout: 轮询超时 (毫秒)
            offset: 日志偏移
            limit: 日志限制
        
        Returns:
            PollResult: 操作结果
        """
        
        action_enum = ProcessAction(action)
        
        if action_enum == ProcessAction.LIST:
            return await self._list()
        
        if not session_id:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": "session_id is required"}],
                details={}
            )
        
        if action_enum == ProcessAction.POLL:
            return await self._poll(session_id, timeout)
        elif action_enum == ProcessAction.LOG:
            return await self._log(session_id, offset, limit)
        elif action_enum == ProcessAction.WRITE:
            return await self._write(session_id, data or "")
        elif action_enum == ProcessAction.SEND_KEYS:
            return await self._send_keys(session_id, keys or [])
        elif action_enum == ProcessAction.SUBMIT:
            return await self._send_keys(session_id, ["Enter"])
        elif action_enum == ProcessAction.PASTE:
            return await self._paste(session_id, text or "")
        elif action_enum == ProcessAction.KILL:
            return await self._kill(session_id)
        elif action_enum == ProcessAction.CLEAR:
            return await self._clear(session_id)
        elif action_enum == ProcessAction.REMOVE:
            return await self._remove(session_id)
        
        return PollResult(
            status="failed",
            content=[{"type": "text", "text": f"Unknown action: {action}"}],
            details={}
        )
    
    async def _list(self) -> PollResult:
        """列出所有会话"""
        running = self._supervisor.list_running_sessions()
        finished = self._supervisor.list_finished_sessions()
        
        def format_session(s: BaseSession) -> str:
            status = "running" if not s.exited else ("completed" if s.exit_code == 0 else "failed")
            runtime_ms = int((s.duration_ms / 1000) * 1000)  # 简化的运行时长
            # 提取命令名称
            cmd_name = s.command.split()[0] if s.command.split() else s.command
            cmd_preview = cmd_name[:40] + "..." if len(cmd_name) > 40 else cmd_name
            return f"{s.id} {status:9} {runtime_ms:>6}s :: {cmd_preview}"
        
        lines = [format_session(s) for s in running + finished]
        
        return PollResult(
            status="completed",
            content=[{
                "type": "text",
                "text": "\n".join(lines) or "No running or recent sessions."
            }],
            details={
                "sessions": [
                    {
                        "session_id": s.id,
                        "status": "running" if not s.exited else "completed",
                        "pid": s.pid,
                        "started_at": s.started_at,
                        "command": s.command,
                        "cwd": s.workdir,
                    }
                    for s in running + finished
                ]
            }
        )
    
    async def _poll(self, session_id: str, timeout: int = 0) -> PollResult:
        """轮询会话"""
        session = self._supervisor.get_session(session_id)
        
        if not session:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": f"No session found for {session_id}"}],
                details={}
            )
        
        if not session.backgrounded:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": f"Session {session_id} is not backgrounded."}],
                details={}
            )
        
        # 等待
        if timeout > 0 and not session.exited:
            deadline = asyncio.get_event_loop().time() + timeout / 1000
            while not session.exited and asyncio.get_event_loop().time() < deadline:
                await asyncio.sleep(0.25)
        
        if session.exited:
            status = "completed" if session.exit_code == 0 else "failed"
            exit_info = f"\n\nProcess exited with code {session.exit_code}."
            return PollResult(
                status=status,
                content=[{
                    "type": "text",
                    "text": (session.output or "(no output)") + exit_info
                }],
                details={
                    "status": status,
                    "session_id": session_id,
                    "exit_code": session.exit_code,
                    "aggregated": session.output,
                }
            )
        
        return PollResult(
            status="running",
            content=[{"type": "text", "text": "Process still running."}],
            details={
                "status": "running",
                "session_id": session_id,
            }
        )
    
    async def _log(
        self,
        session_id: str,
        offset: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> PollResult:
        """查看会话日志"""
        session = self._supervisor.get_session(session_id)
        finished_session = None
        
        if not session:
            # 查找已结束的会话
            for s in self._supervisor.list_finished_sessions():
                if s.id == session_id:
                    finished_session = s
                    break
        
        target = session or finished_session
        
        if not target:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": f"No session found for {session_id}"}],
                details={}
            )
        
        if session and not session.backgrounded:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": f"Session {session_id} is not backgrounded."}],
                details={}
            )
        
        # 截取日志
        lines = target.output.split("\n")
        
        if offset is not None:
            lines = lines[offset:]
        if limit is not None:
            lines = lines[:limit]
        
        text = "\n".join(lines) or "(no output yet)"
        
        return PollResult(
            status="completed" if target.exited else "running",
            content=[{"type": "text", "text": text}],
            details={
                "status": "completed" if target.exited else "running",
                "session_id": session_id,
                "total": len(target.output.split("\n")),
                "truncated": len(target.output) > 200000,
            }
        )
    
    async def _write(self, session_id: str, data: str) -> PollResult:
        """写入 stdin"""
        session = self._supervisor.get_session(session_id)
        
        if not session:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": f"No session found for {session_id}"}],
                details={}
            )
        
        if not session.backgrounded:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": f"Session {session_id} is not backgrounded."}],
                details={}
            )
        
        if not session.stdin:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": f"Session {session_id} stdin is not writable."}],
                details={}
            )
        
        try:
            session.stdin.write(data.encode() if isinstance(data, str) else data)
            await session.stdin.drain()
            return PollResult(
                status="running",
                content=[{
                    "type": "text",
                    "text": f"Wrote {len(data)} bytes to session {session_id}."
                }],
                details={"session_id": session_id}
            )
        except Exception as e:
            return PollResult(
                status="failed",
                content=[{"type": "text", "text": str(e)}],
                details={}
            )
    
    async def _send_keys(self, session_id: str, keys: List[str]) -> PollResult:
        """发送按键序列"""
        # 转换按键序列
        key_data = self._encode_keys(keys)
        return await self._write(session_id, key_data)
    
    async def _paste(self, session_id: str, text: str) -> PollResult:
        """粘贴文本"""
        # 简单的粘贴实现
        return await self._write(session_id, text)
    
    def _encode_keys(self, keys: List[str]) -> str:
        """编码按键序列"""
        result = ""
        for key in keys:
            # 处理特殊按键
            if key == "Enter":
                result += "\r"
            elif key == "Tab":
                result += "\t"
            elif key == "Escape":
                result += "\x1b"
            elif key == "Backspace":
                result += "\x7f"
            elif key == "ArrowUp":
                result += "\x1b[A"
            elif key == "ArrowDown":
                result += "\x1b[B"
            elif key == "ArrowRight":
                result += "\x1b[C"
            elif key == "ArrowLeft":
                result += "\x1b[D"
            elif key == "C-c":
                result += "\x03"  # Ctrl+C
            elif key == "C-d":
                result += "\x04"  # Ctrl+D
            elif key == "C-z":
                result += "\x1a"  # Ctrl+Z
            else:
                result += key
        return result
    
    async def _kill(self, session_id: str) -> PollResult:
        """终止会话"""
        success = self._supervisor.kill(session_id)
        
        return PollResult(
            status="completed" if success else "failed",
            content=[{
                "type": "text",
                "text": f"Terminated session {session_id}." if success else f"Failed to kill {session_id}"
            }],
            details={}
        )
    
    async def _clear(self, session_id: str) -> PollResult:
        """清除会话"""
        success = self._supervisor.delete_session(session_id)
        
        return PollResult(
            status="completed" if success else "failed",
            content=[{
                "type": "text",
                "text": f"Cleared session {session_id}." if success else f"Session {session_id} not found"
            }],
            details={}
        )
    
    async def _remove(self, session_id: str) -> PollResult:
        """移除会话 (先终止再删除)"""
        # 先尝试终止
        killed = self._supervisor.kill(session_id)
        # 再删除
        deleted = self._supervisor.delete_session(session_id)
        
        if killed or deleted:
            return PollResult(
                status="completed",
                content=[{"type": "text", "text": f"Removed session {session_id}."}],
                details={}
            )
        
        return PollResult(
            status="failed",
            content=[{"type": "text", "text": f"Session {session_id} not found"}],
            details={}
        )
    
    def get_definition(self) -> Dict[str, Any]:
        """获取 Tool 定义"""
        return {
            "name": "process",
            "description": (
                "Manage running exec sessions: list, poll, log, write, "
                "send-keys, submit, paste, kill, clear, remove."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "poll", "log", "write", "send-keys", 
                                "submit", "paste", "kill", "clear", "remove"],
                        "description": "Process action"
                    },
                    "session_id": {
                        "type": "string",
                        "description": "Session id for actions other than list"
                    },
                    "data": {
                        "type": "string",
                        "description": "Data to write for write"
                    },
                    "keys": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Key tokens to send for send-keys"
                    },
                    "text": {
                        "type": "string",
                        "description": "Text to paste for paste"
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Poll timeout in milliseconds"
                    },
                    "offset": {
                        "type": "integer",
                        "description": "Log offset"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Log limit"
                    },
                },
                "required": ["action"],
            }
        }
