"""
FZ-Claw LangChain 集成
提供 LangChain 风格的 Tool 接口
"""

from typing import Any, Dict, Optional, Type, Union, Callable
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from ..tools.exec_tool import ExecTool, ExecResult
from ..tools.process_tool import ProcessTool
from ..tools.browser_tool import BrowserTool, BrowserResult


class ExecToolSchema(BaseModel):
    """Exec Tool 参数 Schema"""
    command: str = Field(description="Shell command to execute")
    workdir: Optional[str] = Field(default=None, description="Working directory")
    env: Optional[Dict[str, str]] = Field(default=None, description="Environment variables")
    timeout: Optional[int] = Field(default=1800, description="Timeout in seconds")
    background: Optional[bool] = Field(default=False, description="Run in background")
    yieldMs: Optional[int] = Field(default=10000, description="Auto-background after ms")
    pty: Optional[bool] = Field(default=False, description="Run in PTY")
    host: Optional[str] = Field(default="local", description="Exec host (local/docker/pty/browser)")
    security: Optional[str] = Field(default="deny", description="Security mode")
    ask: Optional[str] = Field(default="on-miss", description="Ask mode")


class ProcessToolSchema(BaseModel):
    """Process Tool 参数 Schema"""
    action: str = Field(description="Process action")
    session_id: Optional[str] = Field(default=None, description="Session ID")
    data: Optional[str] = Field(default=None, description="Data to write")
    keys: Optional[list] = Field(default=None, description="Keys to send")
    text: Optional[str] = Field(default=None, description="Text to paste")
    timeout: Optional[int] = Field(default=0, description="Poll timeout")


class BrowserToolSchema(BaseModel):
    """Browser Tool 参数 Schema"""
    action: str = Field(
        description="Browser action: open, click, type, screenshot, state, close, go_back, go_forward, reload, evaluate"
    )
    url: Optional[str] = Field(default=None, description="URL to open (required for 'open' action)")
    index: Optional[int] = Field(default=None, description="Element index to click or type into")
    text: Optional[str] = Field(default=None, description="Text to type")
    clear: Optional[bool] = Field(default=True, description="Clear input before typing")
    full_page: Optional[bool] = Field(default=False, description="Capture full page screenshot")
    script: Optional[str] = Field(default=None, description="JavaScript code to execute")


class LangChainExecTool(BaseTool):
    """LangChain 集成的 Exec Tool"""

    model_config = {"extra": "allow"}

    name: str = "fz_exec"
    description: str = (
        "Execute shell commands with background continuation. "
        "Use background=true or yieldMs to run in background."
    )
    args_schema: Type[BaseModel] = ExecToolSchema

    def __init__(
        self,
        exec_tool: Optional[ExecTool] = None,
        config: Optional[Dict[str, Any]] = None,
        **kwargs
    ):
        super().__init__(**kwargs)
        object.__setattr__(self, "_exec_tool", exec_tool or ExecTool(config))
    
    async def _arun(self, command: str, **kwargs) -> str:
        """异步执行"""
        result = await self._exec_tool.execute(command, **kwargs)
        return self._format_result(result)
    
    def _run(self, command: str, **kwargs) -> str:
        """同步执行"""
        import asyncio
        result = asyncio.run(self._exec_tool.execute(command, **kwargs))
        return self._format_result(result)
    
    def _format_result(self, result: ExecResult) -> str:
        """格式化结果"""
        if result.details.get("session_id"):
            return (
                f"Command still running (session {result.details['session_id']}, "
                f"pid {result.details.get('pid')}). "
                f"Use process tool for follow-up."
            )
        
        text = result.content[0].get("text", "")
        if result.status == "failed":
            exit_code = result.details.get("exit_code", 0)
            text += f"\n\n(Command exited with code {exit_code})"
        
        return text


class LangChainProcessTool(BaseTool):
    """LangChain 集成的 Process Tool"""

    model_config = {"extra": "allow"}

    name: str = "fz_process"
    description: str = (
        "Manage exec sessions: list, poll, log, write, send-keys, "
        "submit, paste, kill, clear, remove."
    )
    args_schema: Type[BaseModel] = ProcessToolSchema

    def __init__(
        self,
        process_tool: Optional[ProcessTool] = None,
        **kwargs
    ):
        super().__init__(**kwargs)
        object.__setattr__(self, "_process_tool", process_tool or ProcessTool())
    
    async def _arun(
        self,
        action: str,
        session_id: Optional[str] = None,
        **kwargs
    ) -> str:
        """异步执行"""
        result = await self._process_tool.execute(
            action=action,
            session_id=session_id,
            **kwargs
        )
        return result.content[0].get("text", "")
    
    def _run(
        self,
        action: str,
        session_id: Optional[str] = None,
        **kwargs
    ) -> str:
        """同步执行"""
        import asyncio
        result = asyncio.run(
            self._process_tool.execute(
                action=action,
                session_id=session_id,
                **kwargs
            )
        )
        return result.content[0].get("text", "")


class LangChainBrowserTool(BaseTool):
    """LangChain 集成的 Browser Tool"""

    model_config = {"extra": "allow"}

    name: str = "fz_browser"
    description: str = (
        "Control browser to navigate, click, type, and take screenshots. "
        "Use 'state' to get available clickable elements before interaction."
    )
    args_schema: Type[BaseModel] = BrowserToolSchema

    def __init__(
        self,
        browser_tool: Optional[BrowserTool] = None,
        config: Optional[Dict[str, Any]] = None,
        **kwargs
    ):
        super().__init__(**kwargs)
        object.__setattr__(self, "_browser_tool", browser_tool or BrowserTool(config))

    async def _arun(
        self,
        action: str,
        url: Optional[str] = None,
        index: Optional[int] = None,
        text: Optional[str] = None,
        clear: bool = True,
        full_page: bool = False,
        script: Optional[str] = None,
    ) -> str:
        """异步执行"""
        result = await self._browser_tool.execute(
            action=action,
            url=url,
            index=index,
            text=text,
            clear=clear,
            full_page=full_page,
            script=script,
        )
        return self._format_result(result)

    def _run(
        self,
        action: str,
        url: Optional[str] = None,
        index: Optional[int] = None,
        text: Optional[str] = None,
        clear: bool = True,
        full_page: bool = False,
        script: Optional[str] = None,
    ) -> str:
        """同步执行"""
        import asyncio
        result = asyncio.run(
            self._browser_tool.execute(
                action=action,
                url=url,
                index=index,
                text=text,
                clear=clear,
                full_page=full_page,
                script=script,
            )
        )
        return self._format_result(result)

    def _format_result(self, result: BrowserResult) -> str:
        """格式化结果"""
        if result.status == "error":
            return f"Error: {result.content[0].get('text', 'Unknown error')}"

        text = result.content[0].get("text", "")

        if result.content[0].get("type") == "image":
            return f"[Screenshot captured (base64)]\n{text}"

        details = result.details
        if details.get("url"):
            text += f"\nURL: {details.get('url')}"
        if details.get("title"):
            text += f"\nTitle: {details.get('title')}"
        if details.get("elements"):
            elements = details["elements"]
            text += f"\nElements: {len(elements)} clickable elements"
            for el in elements[:5]:
                text += f"\n  [{el.get('index')}] {el.get('tag')}: {el.get('text', '')[:30]}"

        return text


def create_langchain_exec_tool(
    config: Optional[Dict[str, Any]] = None
) -> LangChainExecTool:
    """
    创建 LangChain 风格的 Exec Tool
    
    Args:
        config: 配置字典
    
    Returns:
        LangChainExecTool 实例
    
    Example:
        >>> from langchain.agents import AgentExecutor
        >>> 
        >>> tool = create_langchain_exec_tool()
        >>> agent = AgentExecutor.from_agent_and_tools(
        ...     agent=agent,
        ...     tools=[tool]
        ... )
    """
    return LangChainExecTool(config=config)


def create_langchain_process_tool() -> LangChainProcessTool:
    """创建 LangChain 风格的 Process Tool"""
    return LangChainProcessTool()


def create_langchain_browser_tool(
    config: Optional[Dict[str, Any]] = None
) -> LangChainBrowserTool:
    """
    创建 LangChain 风格的 Browser Tool

    Args:
        config: 配置字典

    Returns:
        LangChainBrowserTool 实例

    Example:
        >>> from langchain.agents import AgentExecutor
        >>>
        >>> tool = create_langchain_browser_tool()
        >>> agent = AgentExecutor.from_agent_and_tools(
        ...     agent=agent,
        ...     tools=[tool]
        ... )
    """
    return LangChainBrowserTool(config=config)


def create_langchain_tools(
    config: Optional[Dict[str, Any]] = None
) -> list[BaseTool]:
    """
    创建 LangChain 工具列表
    
    Args:
        config: 配置字典
    
    Returns:
        [LangChainExecTool, LangChainProcessTool, LangChainBrowserTool]
    
    Example:
        >>> tools = create_langchain_tools()
        >>> for tool in tools:
        ...     print(tool.name)
    """
    return [
        create_langchain_exec_tool(config),
        create_langchain_process_tool(),
        create_langchain_browser_tool(config),
    ]
