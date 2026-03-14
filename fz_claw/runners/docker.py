"""
FZ-Claw Docker 执行器
在 Docker 容器中执行命令
"""

import asyncio
import uuid
import logging
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)

try:
    import docker
    DOCKER_AVAILABLE = True
except ImportError:
    DOCKER_AVAILABLE = False
    logger.warning("Docker SDK not available. Install with: pip install docker")


@dataclass
class DockerConfig:
    """Docker 配置"""
    container_name: str = "fz-claw-sandbox"
    image: str = "ubuntu:22.04"
    workspace_dir: str = "/workspace"
    volumes: Optional[Dict[str, Dict[str, str]]] = None
    network_mode: Optional[str] = None
    mem_limit: Optional[str] = "512m"
    cpu_period: Optional[int] = None
    cpu_quota: Optional[int] = None


class DockerSession:
    """Docker 执行会话"""

    def __init__(
        self,
        session_id: str,
        command: str,
        workdir: str,
        env: Dict[str, str],
        container: Any = None,
        exec_result: Any = None,
    ):
        self.id = session_id
        self.command = command
        self.workdir = workdir
        self.env = env
        self.container = container
        self.exec_result = exec_result
        self.pid: Optional[int] = None
        self.started_at = 0  # Docker 执行是同步的
        self.exited = True  # Docker 执行是同步的
        self.exit_code: Optional[int] = None
        self.output = ""
        self.backgrounded = False

    async def wait(self) -> "DockerSession":
        """等待执行完成 (Docker 是同步的)"""
        return self

    def kill(self):
        """终止会话"""
        if self.container:
            try:
                self.container.stop(timeout=5)
            except Exception as e:
                logger.error(f"Failed to stop container: {e}")

    @property
    def stdin(self):
        """Docker 不支持交互式 stdin"""
        return None

    @property
    def duration_ms(self) -> int:
        """执行时间"""
        return 0


class DockerRunner:
    """Docker 执行器"""

    def __init__(self, config: Dict[str, Any] = None):
        self._config = config or {}
        self._docker_config = DockerConfig(
            container_name=self._config.get("container_name", "fz-claw-sandbox"),
            image=self._config.get("image", "ubuntu:22.04"),
            workspace_dir=self._config.get("workspace_dir", "/workspace"),
            volumes=self._config.get("volumes"),
            network_mode=self._config.get("network_mode"),
            mem_limit=self._config.get("mem_limit", "512m"),
        )
        self._client = None
        self._container = None

    def _get_client(self):
        """获取 Docker 客户端"""
        if not DOCKER_AVAILABLE:
            raise RuntimeError(
                "Docker SDK not available. Install with: pip install docker"
            )
        
        if self._client is None:
            self._client = docker.from_env()
        return self._client

    def _ensure_container(self) -> Any:
        """确保容器存在并运行"""
        client = self._get_client()
        
        try:
            container = client.containers.get(self._docker_config.container_name)
            if container.status != "running":
                container.start()
            return container
        except docker.errors.NotFound:
            return self._create_container()
        except Exception as e:
            logger.error(f"Error ensuring container: {e}")
            raise

    def _create_container(self) -> Any:
        """创建新容器"""
        client = self._get_client()
        
        # 准备挂载卷
        volumes = self._docker_config.volumes
        if volumes is None:
            # 默认挂载当前目录到 /workspace
            import os
            volumes = {
                os.getcwd(): {
                    "bind": self._docker_config.workspace_dir,
                    "mode": "rw"
                }
            }
        
        # 创建容器
        container = client.containers.run(
            self._docker_config.image,
            name=self._docker_config.container_name,
            detach=True,
            stdin_open=True,  # 保持 stdin 打开
            tty=True,        # 分配伪终端
            volumes=volumes,
            working_dir=self._docker_config.workspace_dir,
            mem_limit=self._docker_config.mem_limit,
            network_mode=self._docker_config.network_mode,
            remove=False,  # 保留容器以便复用
        )
        
        logger.info(f"Created container: {container.id}")
        return container

    async def run(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
        timeout: int,
        on_output: Optional[Callable[[str, str], None]] = None,
    ) -> DockerSession:
        """在 Docker 容器中执行命令"""

        if not DOCKER_AVAILABLE:
            raise RuntimeError(
                "Docker SDK not available. Install with: pip install docker"
            )

        # 创建会话
        session = DockerSession(
            session_id=str(uuid.uuid4())[:8],
            command=command,
            workdir=workdir,
            env=env,
        )

        try:
            # 确保容器运行
            container = self._ensure_container()
            session.container = container

            # 准备环境变量
            docker_env = []
            for key, value in env.items():
                docker_env.append(f"{key}={value}")

            # 执行命令
            # 使用低级别 API 以支持流式输出
            exec_result = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: container.exec_run(
                    cmd=["sh", "-c", command],
                    workdir=workdir,
                    environment=docker_env,
                    stream=False,  # 同步执行
                    demux=False,
                )
            )

            session.exec_result = exec_result
            session.output = exec_result.output.decode("utf-8", errors="replace")
            session.exit_code = exec_result.exit_code
            session.exited = True

            # 触发输出回调
            if on_output:
                on_output("stdout", session.output)

            logger.info(
                f"Command executed in Docker: exit_code={session.exit_code}"
            )

        except Exception as e:
            logger.error(f"Docker execution failed: {e}")
            session.output = str(e)
            session.exit_code = 1
            session.exited = True
            raise

        return session

    async def exec_stream(
        self,
        command: str,
        workdir: str,
        env: Dict[str, str],
    ) -> tuple[DockerSession, Any]:
        """
        在 Docker 容器中执行命令 (流式)
        返回会话和流对象
        """

        if not DOCKER_AVAILABLE:
            raise RuntimeError(
                "Docker SDK not available. Install with: pip install docker"
            )

        # 创建会话
        session = DockerSession(
            session_id=str(uuid.uuid4())[:8],
            command=command,
            workdir=workdir,
            env=env,
        )

        # 确保容器运行
        container = self._ensure_container()
        session.container = container

        # 准备环境变量
        docker_env = []
        for key, value in env.items():
            docker_env.append(f"{key}={value}")

        # 执行命令 (流式)
        exec_result = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: container.exec_run(
                cmd=["sh", "-c", command],
                workdir=workdir,
                environment=docker_env,
                stream=True,
                demux=False,
            )
        )

        session.exec_result = exec_result
        session.pid = exec_result.id

        return session, exec_result.output

    def stop_container(self):
        """停止容器"""
        if self._container:
            try:
                self._container.stop(timeout=5)
                logger.info("Container stopped")
            except Exception as e:
                logger.error(f"Failed to stop container: {e}")

    def remove_container(self):
        """移除容器"""
        if self._container:
            try:
                self._container.remove(force=True)
                logger.info("Container removed")
            except Exception as e:
                logger.error(f"Failed to remove container: {e}")


class DockerTool:
    """
    Docker 管理工具
    
    用于管理 Docker 容器的生命周期
    """

    def __init__(self, config: Dict[str, Any] = None):
        self._config = config or {}
        self._runner = DockerRunner(config)

    async def start(self, image: Optional[str] = None) -> Dict[str, Any]:
        """启动 Docker 容器"""
        if image:
            self._runner._docker_config.image = image
        
        try:
            container = self._runner._ensure_container()
            return {
                "status": "ok",
                "container_id": container.id,
                "container_name": self._runner._docker_config.container_name,
                "message": f"Container started: {container.id}"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }

    async def stop(self) -> Dict[str, Any]:
        """停止 Docker 容器"""
        try:
            self._runner.stop_container()
            return {
                "status": "ok",
                "message": "Container stopped"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }

    async def status(self) -> Dict[str, Any]:
        """获取容器状态"""
        if not DOCKER_AVAILABLE:
            return {
                "status": "error",
                "message": "Docker SDK not available"
            }
        
        try:
            client = self._runner._get_client()
            container = client.containers.get(
                self._runner._docker_config.container_name
            )
            return {
                "status": "ok",
                "container_id": container.id,
                "status": container.status,
                "created": container.attrs.get("Created"),
            }
        except docker.errors.NotFound:
            return {
                "status": "ok",
                "message": "Container not found"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }

    async def remove(self) -> Dict[str, Any]:
        """移除容器"""
        try:
            self._runner.remove_container()
            return {
                "status": "ok",
                "message": "Container removed"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }

    def get_definition(self) -> Dict[str, Any]:
        """获取 Tool 定义"""
        return {
            "name": "docker",
            "description": "Manage Docker containers for sandboxed execution",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["start", "stop", "status", "remove"],
                        "description": "Docker action"
                    },
                    "image": {
                        "type": "string",
                        "description": "Docker image to use"
                    }
                },
                "required": ["action"],
            }
        }


def create_docker_runner(config: Optional[Dict[str, Any]] = None) -> DockerRunner:
    """创建 Docker 执行器"""
    return DockerRunner(config)


def create_docker_tool(config: Optional[Dict[str, Any]] = None) -> DockerTool:
    """创建 Docker 管理工具"""
    return DockerTool(config)
