"""
FZ-Claw 本地执行器
在本地系统执行命令
"""

import os
import asyncio
import uuid
import time
import logging
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class LocalSession:
    """本地执行会话"""

    id: str
    command: str
    workdir: str
    env: Dict[str, str]
    pid: Optional[int] = None
    started_at: float = 0
    exited: bool = False
    exit_code: Optional[int] = None
    output: str = ""
    backgrounded: bool = False
    _process: Optional[asyncio.subprocess.Process] = None
    _task: Optional[asyncio.Task] = None

    async def wait(self) -> "LocalSession":
        """等待执行完成"""
        if self._process:
            try:
                await asyncio.wait_for(self._process.wait(), timeout=None)
            except asyncio.TimeoutError:
                pass
            self.exit_code = self._process.returncode
            self.exited = True
        return self

    def kill(self):
        """终止会话"""
        if self._process and self._process.returncode is None:
            self._process.terminate()

    @property
    def stdin(self):
        """获取 stdin"""
        if self._process:
            return self._process.stdin
        return None

    @property
    def duration_ms(self) -> int:
        """执行时间 (毫秒)"""
        return int((time.time() - self.started_at) * 1000)


class LocalRunner:
    """本地执行器"""

    def __init__(self, config: Dict[str, Any] = None):
        self._config = config or {}

    async def run(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        timeout: int,
        on_output: Optional[Callable[[str, str], None]] = None,
    ) -> LocalSession:
        """本地执行命令"""

        # 合并环境变量
        merged_env = {**os.environ, **env} if env else os.environ

        # 创建会话
        session = LocalSession(
            id=str(uuid.uuid4())[:8],
            command=command,
            workdir=workdir,
            env=env or {},
        )

        # 启动进程
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=workdir,
                env=merged_env,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except Exception as e:
            logger.error(f"Failed to start process: {e}")
            raise

        session._process = process
        session.pid = process.pid
        session.started_at = time.time()

        # 收集输出
        async def collect_output():
            try:
                timeout_task = None
                if timeout > 0:
                    async def timeout_handler():
                        await asyncio.sleep(timeout)
                        if process.returncode is None:
                            process.terminate()
                            try:
                                await asyncio.wait_for(process.wait(), timeout=5)
                            except asyncio.TimeoutError:
                                process.kill()
                    
                    timeout_task = asyncio.create_task(timeout_handler())
                
                # stdout
                if process.stdout:
                    while True:
                        line = await process.stdout.readline()
                        if not line:
                            break
                        text = line.decode("utf-8", errors="replace")
                        session.output += text
                        if on_output:
                            on_output("stdout", text)

                # stderr
                if process.stderr:
                    while True:
                        line = await process.stderr.readline()
                        if not line:
                            break
                        text = line.decode("utf-8", errors="replace")
                        session.output += text
                        if on_output:
                            on_output("stderr", text)

                # 等待进程结束
                await process.wait()
                session.exit_code = process.returncode
                session.exited = True
                
                # 取消超时任务
                if timeout_task and not timeout_task.done():
                    timeout_task.cancel()

            except Exception as e:
                logger.error(f"Error collecting output: {e}")
                session.exited = True

        session._task = asyncio.create_task(collect_output())

        return session


def create_local_runner(config: Optional[Dict[str, Any]] = None) -> LocalRunner:
    """创建本地执行器"""
    return LocalRunner(config)
