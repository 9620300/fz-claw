"""
FZ-Claw Google ADK 集成
提供 Google ADK 风格的 Tool 接口
"""

from typing import Any, Dict, Optional, List
from dataclasses import dataclass
from enum import Enum

from ..tools.exec_tool import ExecTool
from ..tools.process_tool import ProcessTool
from ..tools.browser_tool import BrowserTool


class AdkToolType(str, Enum):
    """ADK Tool 类型"""
    FUNCTION = "function"


@dataclass
class AdkFunctionParameter:
    """ADK 函数参数定义"""
    type: str
    description: str = ""
    enum: Optional[List[str]] = None


@dataclass
class AdkFunction:
    """ADK 函数定义"""
    name: str
    description: str
    parameters: Dict[str, Any]


@dataclass
class AdkTool:
    """Google ADK Tool 定义"""
    function: AdkFunction
    type: str = "function"


class GoogleAdkExecTool:
    """
    Google ADK 集成的 Exec Tool
    
    提供与 Google ADK (Agent Development Kit) 兼容的接口
    """
    
    def __init__(self, exec_tool: Optional[ExecTool] = None):
        self._exec_tool = exec_tool or ExecTool()
    
    def as_adk_tool(self) -> AdkTool:
        """转换为 ADK Tool 格式"""
        return AdkTool(
            type="function",
            function=AdkFunction(
                name="fz_exec",
                description=(
                    "Execute shell commands with background continuation. "
                    "Use background=true or yieldMs to run in background."
                ),
                parameters={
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
                            "description": "Milliseconds to wait before backgrounding"
                        },
                        "pty": {
                            "type": "boolean",
                            "description": "Run in a pseudo-terminal (PTY)"
                        },
                        "host": {
                            "type": "string",
                            "enum": ["local", "docker", "pty", "browser"],
                            "description": "Exec host"
                        },
                        "security": {
                            "type": "string",
                            "enum": ["deny", "allowlist", "full"],
                            "description": "Security mode"
                        },
                        "ask": {
                            "type": "string",
                            "enum": ["off", "on-miss", "always"],
                            "description": "Ask mode"
                        },
                    },
                    "required": ["command"],
                }
            )
        )
    
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """
        执行命令
        
        Args:
            **kwargs: 执行参数
        
        Returns:
            ADK 格式的结果
        """
        result = await self._exec_tool.execute(**kwargs)
        return self._to_adk_result(result)
    
    def _to_adk_result(self, result) -> Dict[str, Any]:
        """转换为 ADK 格式"""
        if result.details.get("session_id"):
            return {
                "status": "pending",
                "session_id": result.details["session_id"],
                "message": f"Command running in background (session {result.details['session_id']})"
            }
        
        return {
            "status": result.status,
            "output": result.content[0].get("text", ""),
            "exit_code": result.details.get("exit_code"),
            "duration_ms": result.details.get("duration_ms"),
        }


class GoogleAdkProcessTool:
    """
    Google ADK 集成的 Process Tool
    """
    
    def __init__(self, process_tool: Optional[ProcessTool] = None):
        self._process_tool = process_tool or ProcessTool()
    
    def as_adk_tool(self) -> AdkTool:
        """转换为 ADK Tool 格式"""
        return AdkTool(
            type="function",
            function=AdkFunction(
                name="fz_process",
                description=(
                    "Manage exec sessions: list, poll, log, write, send-keys, "
                    "submit, paste, kill, clear, remove."
                ),
                parameters={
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
                            "description": "Session ID"
                        },
                        "data": {
                            "type": "string",
                            "description": "Data to write"
                        },
                        "keys": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Keys to send"
                        },
                        "text": {
                            "type": "string",
                            "description": "Text to paste"
                        },
                        "timeout": {
                            "type": "integer",
                            "description": "Poll timeout"
                        },
                    },
                    "required": ["action"],
                }
            )
        )
    
    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        """执行操作"""
        result = await self._process_tool.execute(action=action, **kwargs)
        return {
            "status": result.status,
            "output": result.content[0].get("text", ""),
            "details": result.details,
        }


class GoogleAdkBrowserTool:
    """
    Google ADK 集成的 Browser Tool
    """

    def __init__(self, browser_tool: Optional[BrowserTool] = None, config: Optional[Dict] = None):
        self._browser_tool = browser_tool or BrowserTool(config)

    def as_adk_tool(self) -> AdkTool:
        """转换为 ADK Tool 格式"""
        return AdkTool(
            type="function",
            function=AdkFunction(
                name="fz_browser",
                description=(
                    "Control browser to navigate, click, type, and take screenshots. "
                    "Use 'state' to get available clickable elements before interaction."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["open", "click", "type", "screenshot", "state", "close",
                                    "go_back", "go_forward", "reload", "evaluate"],
                            "description": "Browser action to perform"
                        },
                        "url": {
                            "type": "string",
                            "description": "URL to open (required for 'open' action)"
                        },
                        "index": {
                            "type": "integer",
                            "description": "Element index to click or type into"
                        },
                        "text": {
                            "type": "string",
                            "description": "Text to type"
                        },
                        "clear": {
                            "type": "boolean",
                            "description": "Clear input before typing (default: true)"
                        },
                        "full_page": {
                            "type": "boolean",
                            "description": "Capture full page screenshot (default: false)"
                        },
                        "script": {
                            "type": "string",
                            "description": "JavaScript code to execute"
                        },
                    },
                    "required": ["action"],
                }
            )
        )

    async def execute(
        self,
        action: str,
        url: Optional[str] = None,
        index: Optional[int] = None,
        text: Optional[str] = None,
        clear: bool = True,
        full_page: bool = False,
        script: Optional[str] = None,
    ) -> Dict[str, Any]:
        """执行浏览器操作"""
        result = await self._browser_tool.execute(
            action=action,
            url=url,
            index=index,
            text=text,
            clear=clear,
            full_page=full_page,
            script=script,
        )
        return self._to_adk_result(result)

    def _to_adk_result(self, result) -> Dict[str, Any]:
        """转换为 ADK 格式"""
        if result.status == "error":
            return {
                "status": "error",
                "output": result.content[0].get("text", ""),
                "details": result.details,
            }

        output = result.content[0].get("text", "")

        if result.content[0].get("type") == "image":
            return {
                "status": "success",
                "output": "[Screenshot captured (base64)]",
                "image_data": result.content[0].get("data"),
                "details": result.details,
            }

        return {
            "status": result.status,
            "output": output,
            "details": result.details,
        }


def create_adk_exec_tool(config: Optional[Dict] = None) -> GoogleAdkExecTool:
    """
    创建 ADK 风格的 Exec Tool
    
    Args:
        config: 配置字典
    
    Returns:
        GoogleAdkExecTool 实例
    
    Example:
        >>> tool = create_adk_exec_tool()
        >>> result = await tool.execute(command="ls -la")
    """
    exec_tool = ExecTool(config) if config else None
    return GoogleAdkExecTool(exec_tool)


def create_adk_process_tool() -> GoogleAdkProcessTool:
    """创建 ADK 风格的 Process Tool"""
    return GoogleAdkProcessTool()


def create_adk_browser_tool(config: Optional[Dict] = None) -> GoogleAdkBrowserTool:
    """
    创建 ADK 风格的 Browser Tool

    Args:
        config: 配置字典

    Returns:
        GoogleAdkBrowserTool 实例

    Example:
        >>> tool = create_adk_browser_tool()
        >>> result = await tool.execute(action="open", url="https://example.com")
    """
    return GoogleAdkBrowserTool(config=config)


def create_adk_tools(config: Optional[Dict] = None) -> tuple[GoogleAdkExecTool, GoogleAdkProcessTool, GoogleAdkBrowserTool]:
    """
    创建 ADK 工具组

    Args:
        config: 配置字典

    Returns:
        (GoogleAdkExecTool, GoogleAdkProcessTool, GoogleAdkBrowserTool)
    """
    return (
        create_adk_exec_tool(config),
        create_adk_process_tool(),
        create_adk_browser_tool(config),
    )
