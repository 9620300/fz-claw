"""
FZ-Claw PTY 执行器
使用伪终端执行命令，支持交互式命令
"""

import os
import asyncio
import uuid
import logging
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)

try:
    import ptyprocess
    from ptyprocess import PtyProcess
    import inspect
    sig = inspect.signature(PtyProcess.spawn)
    PTY_AVAILABLE = 'encoding' in sig.parameters
    if not PTY_AVAILABLE:
        logger.warning("ptyprocess version too old, upgrade to 0.7.0+ for encoding support")
except ImportError:
    PTY_AVAILABLE = False
    logger.warning("ptyprocess not available. Install with: pip install ptyprocess")


@dataclass
class PtySession:
    """PTY 执行会话"""
    
    id: str
    command: str
    workdir: str
    env: Dict[str, str]
    process: Optional["PtyProcess"] = None
    task: Optional[asyncio.Task] = None
    
    pid: Optional[int] = None
    exited: bool = False
    exit_code: Optional[int] = None
    output: str = ""
    backgrounded: bool = False
    started_at: float = 0
    
    _closed: bool = False
    
    async def wait(self) -> "PtySession":
        """等待执行完成"""
        if self.task:
            try:
                await self.task
            except Exception as e:
                logger.error(f"PTY process error: {e}")
        return self
    
    def kill(self):
        """终止会话"""
        if self.process and self.process.isalive():
            try:
                self.process.terminate(force=True)
            except Exception as e:
                logger.error(f"Failed to kill PTY process: {e}")
    
    @property
    def stdin(self):
        """获取 stdin"""
        if self.process and self.process.fd:
            return self.process.fd
        return None
    
    @property
    def duration_ms(self) -> int:
        """执行时间"""
        return 0


class PtyRunner:
    """PTY 伪终端执行器"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self._config = config or {}
        self._sessions: Dict[str, PtySession] = {}
    
    async def run(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        timeout: int,
        on_output: Optional[Callable[[str, str], None]] = None,
    ) -> PtySession:
        """使用 PTY 执行命令"""
        
        if not PTY_AVAILABLE:
            raise RuntimeError(
                "ptyprocess not available. Install with: pip install ptyprocess"
            )
        
        # 创建会话
        session = PtySession(
            id=str(uuid.uuid4())[:8],
            command=command,
            workdir=workdir,
            env=env,
        )
        
        # 获取 shell
        shell = os.environ.get("SHELL", "/bin/bash")
        
        # 准备环境变量
        merged_env = {**os.environ, **env}
        
        # 启动 PTY 进程
        def spawn_pty():
            return PtyProcess.spawn(
                [shell, "-c", command],
                cwd=workdir,
                env=merged_env,
                dimensions=(24, 80),  # 默认终端尺寸
                encoding="utf-8",
            )
        
        # 在线程池中创建 PTY 进程 (阻塞操作)
        loop = asyncio.get_event_loop()
        process = await loop.run_in_executor(None, spawn_pty)
        
        session.process = process
        session.pid = process.pid
        session.started_at = asyncio.get_event_loop().time()
        
        # 收集输出
        async def collect_output():
            try:
                while process.isalive():
                    try:
                        # 读取输出 (非阻塞)
                        data = process.read(4096)
                        if data:
                            session.output += data
                            if on_output:
                                on_output("stdout", data)
                    except EOFError:
                        break
                    except Exception as e:
                        logger.debug(f"PTY read error: {e}")
                        break
                
                # 等待进程结束
                process.close()
                session.exit_code = process.exitstatus
                session.exited = True
                
            except Exception as e:
                logger.error(f"PTY collect error: {e}")
                session.exited = True
        
        session.task = asyncio.create_task(collect_output())
        
        return session
    
    async def write(self, session_id: str, data: str) -> bool:
        """写入数据到 PTY"""
        session = self._sessions.get(session_id)
        if not session or not session.process:
            return False
        
        try:
            session.process.write(data)
            return True
        except Exception as e:
            logger.error(f"PTY write error: {e}")
            return False
    
    async def send_keys(self, session_id: str, keys: str) -> bool:
        """发送按键序列"""
        # 转换按键序列
        key_data = self._encode_keys(keys)
        return await self.write(session_id, key_data)
    
    def _encode_keys(self, keys: str) -> str:
        """编码按键序列"""
        result = ""
        for char in keys:
            if char == "\n":
                result += "\r"
            elif char == "\t":
                result += "\t"
            elif char == "\x03":  # Ctrl+C
                result += "\x03"
            elif char == "\x04":  # Ctrl+D
                result += "\x04"
            elif char == "\x1a":  # Ctrl+Z
                result += "\x1a"
            else:
                result += char
        return result
    
    def resize(self, session_id: str, rows: int = 24, cols: int = 80) -> bool:
        """调整终端尺寸"""
        session = self._sessions.get(session_id)
        if not session or not session.process:
            return False
        
        try:
            session.process.setwinsize(rows, cols)
            return True
        except Exception as e:
            logger.error(f"PTY resize error: {e}")
            return False
    
    def get_session(self, session_id: str) -> Optional[PtySession]:
        """获取会话"""
        return self._sessions.get(session_id)
    
    def list_sessions(self) -> list[PtySession]:
        """列出所有会话"""
        return list(self._sessions.values())


def create_pty_runner(config: Optional[Dict[str, Any]] = None) -> PtyRunner:
    """创建 PTY 执行器"""
    return PtyRunner(config)
