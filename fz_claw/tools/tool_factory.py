"""
FZ-Claw Tool Factory - 工具工厂
用于创建标准化的 ExecTool 和 ProcessTool 实例
"""

from typing import Optional, Dict, Any

from .exec_tool import ExecTool, get_supervisor
from .process_tool import ProcessTool


def create_exec_tool(config: Optional[Dict[str, Any]] = None) -> ExecTool:
    """
    创建 ExecTool 实例
    
    Args:
        config: 配置字典
    
    Returns:
        ExecTool 实例
    
    Example:
        >>> tool = create_exec_tool({"max_output": 100000})
        >>> result = await tool.execute("ls -la")
    """
    return ExecTool(config)


def create_process_tool(supervisor: Optional[Any] = None) -> ProcessTool:
    """
    创建 ProcessTool 实例
    
    Args:
        supervisor: 可选的进程监管器
    
    Returns:
        ProcessTool 实例
    
    Example:
        >>> process = create_process_tool()
        >>> result = await process.execute("list")
    """
    return ProcessTool(supervisor)


def create_tools(config: Optional[Dict[str, Any]] = None) -> tuple[ExecTool, ProcessTool]:
    """
    同时创建 ExecTool 和 ProcessTool
    
    Args:
        config: 配置字典
    
    Returns:
        (ExecTool, ProcessTool) 元组
    
    Example:
        >>> exec_tool, process_tool = create_tools()
    """
    exec_tool = create_exec_tool(config)
    supervisor = get_supervisor()
    process_tool = create_process_tool(supervisor)
    return exec_tool, process_tool
