"""
Google ADK DeepAgent 示例 - 使用 FZ-Claw Exec Tool 构建 Agent
完整示例展示如何在 Google ADK 中使用 FZ-Claw
"""

import os
import asyncio
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

# Google ADK 核心组件
from google.adk.agents import Agent
from google.adk.agents import LlmAgent
from google.adk.tools import Tool
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from fz_claw import create_exec_tool, create_process_tool
from fz_claw.integrations.google_adk import (
    create_adk_exec_tool,
    create_adk_process_tool,
    AdkTool,
)


# ============================================================
# 方法 1: 使用 FZ-Claw 内置的 Google ADK 集成
# ============================================================

async def example_basic_adk_integration():
    """基础 Google ADK 集成示例"""
    print("=" * 60)
    print("方法 1: 使用 FZ-Claw 内置 Google ADK 集成")
    print("=" * 60)
    
    # 创建 FZ-Claw ADK Tools
    exec_tool, process_tool = create_adk_tools()
    
    # 获取 ADK 格式的 Tool 定义
    exec_adk_tool = exec_tool.as_adk_tool()
    process_adk_tool = process_tool.as_adk_tool()
    
    print("\nExec Tool 定义:")
    print(f"  Name: {exec_adk_tool.function.name}")
    print(f"  Description: {exec_adk_tool.function.description[:50]}...")
    print(f"  Parameters: {list(exec_adk_tool.function.parameters['properties'].keys())}")
    
    print("\nProcess Tool 定义:")
    print(f"  Name: {process_adk_tool.function.name}")
    print(f"  Description: {process_adk_tool.function.description[:50]}...")
    print(f"  Parameters: {list(process_adk_tool.function.parameters['properties'].keys())}")
    
    # 异步调用测试
    print("\n测试执行命令:")
    result = await exec_tool.execute(command="echo 'Hello from FZ-Claw!'")
    print(f"  结果: {result}")
    
    print("\n测试进程管理:")
    result = await process_tool.execute(action="list")
    print(f"  结果: {result}")


# ============================================================
# 方法 2: 构建完整的 Google ADK Agent
# ============================================================

class AdkExecAgent:
    """
    使用 FZ-Claw 构建的 Google ADK Agent
    """
    
    def __init__(
        self,
        model_name: str = "gemini-2.0-flash",
        api_key: str = None,
        session_id: str = "default-session",
    ):
        """
        初始化 ADK Agent
        
        Args:
            model_name: 使用的模型名称
            api_key: Google API Key
            session_id: 会话 ID
        """
        self.model_name = model_name
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY")
        self.session_id = session_id
        
        # 创建 FZ-Claw Tools
        self.exec_tool = create_adk_exec_tool()
        self.process_tool = create_adk_process_tool()
        
        # 创建 ADK Tools
        self._adk_tools = [
            self._convert_to_adk_tool(self.exec_tool),
            self._convert_to_adk_tool(self.process_tool),
        ]
        
        # 创建 Agent
        self.agent = self._create_agent()
        
        # 创建 Runner
        self.session_service = InMemorySessionService()
        self.runner = Runner(
            agent=self.agent,
            session_service=self.session_service,
        )
    
    def _convert_to_adk_tool(self, fz_tool) -> Tool:
        """
        将 FZ-Claw Tool 转换为 Google ADK Tool
        
        注意: 这是一个简化实现
        实际使用中可能需要根据 ADK API 调整
        """
        # 获取 Tool 定义
        adk_tool_def = fz_tool.as_adk_tool()
        
        # 这里返回原始 Tool，实际使用需要 ADK 包装
        return adk_tool_def
    
    def _create_agent(self) -> LlmAgent:
        """创建 ADK Agent"""
        
        # 生成 Tool 定义字符串
        tool_schemas = []
        for tool in self._adk_tools:
            if hasattr(tool, 'function'):
                tool_schemas.append(tool.function)
        
        return LlmAgent(
            name="fz_exec_agent",
            model=self.model_name,
            description="一个可以执行 shell 命令的 AI Agent",
            instruction=self._get_system_instruction(),
            tools=self._adk_tools,
        )
    
    def _get_system_instruction(self) -> str:
        """获取系统指令"""
        return """你是一个强大的 AI Agent，可以通过执行 shell 命令来完成用户任务。

你可以使用以下工具：

1. **fz_exec** - 执行 shell 命令
   - 用法: fz_exec(command="ls -la", workdir="/tmp")
   - 支持参数: command, workdir, env, timeout, background, yieldMs, pty, host, security, ask
   
2. **fz_process** - 管理后台进程
   - 用法: fz_process(action="list", session_id="xxx")
   - 支持操作: list, poll, log, write, send-keys, submit, paste, kill, clear, remove

使用指南：
- 对于长时间运行的命令，使用 background=True 或 yieldMs 来后台执行
- 使用 fz_process tool 来管理后台进程
- 始终向用户解释你正在做什么
- 不要执行危险命令

请根据用户请求执行适当的命令。"""
    
    async def run(self, user_input: str) -> Dict[str, Any]:
        """
        运行 Agent
        
        Args:
            user_input: 用户输入
        
        Returns:
            Agent 执行结果
        """
        # 创建会话
        session = await self.session_service.create_session(
            app_name="fz_exec_agent",
            user_id="default-user",
            session_id=self.session_id,
        )
        
        # 运行 Agent
        async for event in self.runner.run_async(
            user_id="default-user",
            session_id=self.session_id,
            new_message=user_input,
        ):
            if event.is_final_response:
                return {
                    "response": event.content,
                    "tool_calls": event.tool_calls if hasattr(event, 'tool_calls') else [],
                }
        
        return {"response": "No response", "tool_calls": []}


# ============================================================
# 方法 3: 自定义 ADK Tool 包装
# ============================================================

class CustomAdkExecTool:
    """
    自定义的 ADK Exec Tool 包装器
    提供更灵活的配置
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.exec_tool = create_exec_tool(config)
        self.process_tool = create_process_tool()
    
    def as_google_adk_tools(self) -> List[Tool]:
        """
        转换为 Google ADK Tools 列表
        
        Returns:
            ADK Tool 列表
        """
        
        # 创建 exec tool 定义
        exec_def = self.exec_tool.get_definition()
        
        # 创建 process tool 定义
        process_def = self.process_tool.get_definition()
        
        # 这里返回简化版本
        # 实际 ADK 使用需要根据其 API 调整
        return [
            self._create_tool_from_def("fz_exec", exec_def),
            self._create_tool_from_def("fz_process", process_def),
        ]
    
    def _create_tool_from_def(self, name: str, defn: Dict) -> Tool:
        """从定义创建 Tool"""
        
        async def execute_func(**kwargs):
            if name == "fz_exec":
                return await self.exec_tool.execute(**kwargs)
            else:
                action = kwargs.pop("action", "list")
                return await self.process_tool.execute(action=action, **kwargs)
        
        # 返回简化的 Tool 对象
        # 实际使用需要根据 ADK API 调整
        tool = Tool(
            name=name,
            description=defn.get("description", ""),
            args_schema=defn.get("parameters", {}),
        )
        
        # 设置异步执行函数
        tool._execute_func = execute_func
        
        return tool
    
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """直接执行命令"""
        return await self.exec_tool.execute(**kwargs)
    
    async def manage_process(self, action: str, **kwargs) -> Dict[str, Any]:
        """管理进程"""
        return await self.process_tool.execute(action=action, **kwargs)


# ============================================================
# 方法 4: 完整 Agent 示例 (ADK 风格)
# ============================================================

class GoogleAdkExecAgent:
    """
    完整的 Google ADK 风格 Agent
    基于 FZ-Claw 构建
    """
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.fz_exec = create_adk_exec_tool()
        self.fz_process = create_adk_process_tool()
    
    def get_agent_config(self) -> Dict[str, Any]:
        """
        获取 Agent 配置
        
        用于创建 Google ADK Agent
        """
        return {
            "name": "fz_exec_agent",
            "model": "gemini-2.0-flash",
            "description": "一个可以执行 shell 命令的 AI Agent",
            "instruction": self._get_instruction(),
            "tools": self._get_tool_definitions(),
        }
    
    def _get_instruction(self) -> str:
        """获取系统指令"""
        return """你是一个命令行助手。分析用户请求并执行适当的命令。

可用工具：
- fz_exec: 执行命令
- fz_process: 管理进程

执行策略：
1. 短期命令 -> 直接执行
2. 长期命令 -> 后台执行 (background=True 或 yieldMs)
3. 交互式命令 -> 使用 pty=True
4. 敏感操作 -> 解释并请求确认

对于每个请求：
1. 确定需要的命令
2. 选择合适的参数
3. 执行并返回结果
4. 解释结果"""
    
    def _get_tool_definitions(self) -> List[Dict]:
        """获取 Tool 定义"""
        
        exec_def = self.fz_exec.as_adk_tool()
        process_def = self.fz_process.as_adk_tool()
        
        return [
            {
                "name": exec_def.function.name,
                "description": exec_def.function.description,
                "parameters": exec_def.function.parameters,
            },
            {
                "name": process_def.function.name,
                "description": process_def.function.description,
                "parameters": process_def.function.parameters,
            },
        ]
    
    async def execute_command(self, command: str, **kwargs) -> Dict[str, Any]:
        """直接执行命令"""
        return await self.fz_exec.execute(command=command, **kwargs)
    
    async def manage_process(self, action: str, **kwargs) -> Dict[str, Any]:
        """管理进程"""
        return await self.fz_process.execute(action=action, **kwargs)


# ============================================================
# 使用示例
# ============================================================

async def main():
    """主函数"""
    
    print("\n" + "=" * 70)
    print("Google ADK DeepAgent 示例 - FZ-Claw Exec Tool")
    print("=" * 70)
    
    # ----------------------------
    # 示例 1: 基础使用
    # ----------------------------
    print("\n【示例 1】基础 ADK 集成")
    print("-" * 40)
    
    # 创建 ADK 工具
    exec_tool, process_tool = create_adk_tools()
    
    # 获取 Tool 定义
    exec_adk = exec_tool.as_adk_tool()
    print(f"Exec Tool: {exec_adk.function.name}")
    print(f"  Description: {exec_adk.function.description[:60]}...")
    
    # 执行命令
    result = await exec_tool.execute(command="ls -la | head -5")
    print(f"\n执行结果:")
    print(f"  Status: {result['status']}")
    print(f"  Output: {result.get('output', '')[:200]}...")
    
    # ----------------------------
    # 示例 2: 后台执行
    # ----------------------------
    print("\n【示例 2】后台执行")
    print("-" * 40)
    
    result = await exec_tool.execute(
        command="sleep 5 && echo done",
        background=True,
    )
    print(f"后台执行结果: {result}")
    
    if result.get("session_id"):
        session_id = result["session_id"]
        print(f"会话 ID: {session_id}")
        
        # 轮询状态
        poll_result = await process_tool.execute(
            action="poll",
            session_id=session_id,
            timeout=1000,
        )
        print(f"轮询结果: {poll_result}")
    
    # ----------------------------
    # 示例 3: 进程管理
    # ----------------------------
    print("\n【示例 3】进程管理")
    print("-" * 40)
    
    result = await process_tool.execute(action="list")
    print(f"进程列表: {result}")
    
    # ----------------------------
    # 示例 4: 环境变量
    # ----------------------------
    print("\n【示例 4】环境变量")
    print("-" * 40)
    
    result = await exec_tool.execute(
        command="echo $MY_VAR",
        env={"MY_VAR": "Hello from ADK!"},
    )
    print(f"结果: {result}")
    
    # ----------------------------
    # 示例 5: Agent 配置
    # ----------------------------
    print("\n【示例 5】ADK Agent 配置")
    print("-" * 40)
    
    agent = GoogleAdkExecAgent()
    config = agent.get_agent_config()
    
    print(f"Agent Name: {config['name']}")
    print(f"Model: {config['model']}")
    print(f"Tools: {[t['name'] for t in config['tools']]}")
    
    print("\n" + "=" * 70)
    print("示例完成!")
    print("=" * 70)


# ============================================================
# 快速开始代码 (Google ADK)
# ============================================================

"""
快速开始 - 复制以下代码即可使用:

```python
import asyncio
from fz_claw.integrations.google_adk import create_adk_tools

async def main():
    # 1. 创建 ADK Tools
    exec_tool, process_tool = create_adk_tools()
    
    # 2. 获取 Tool 定义 (用于 ADK Agent)
    exec_adk = exec_tool.as_adk_tool()
    process_adk = process_tool.as_adk_tool()
    
    # 3. 创建 Google ADK Agent (伪代码)
    # from google.adk.agents import LlmAgent
    # agent = LlmAgent(
    #     name="exec_agent",
    #     model="gemini-2.0-flash",
    #     tools=[exec_adk, process_adk],
    # )
    
    # 4. 直接调用 (测试用)
    result = await exec_tool.execute(command="ls -la")
    print(result)

asyncio.run(main())
```

完整的 Google ADK Agent 示例:

```python
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from fz_claw.integrations.google_adk import create_adk_tools

# 创建 Tools
exec_tool, process_tool = create_adk_tools()

# 创建 Agent
agent = LlmAgent(
    name="shell_agent",
    model="gemini-2.0-flash", 
    description="执行 shell 命令的 Agent",
    instruction="你是一个命令行助手。",
    tools=[exec_tool.as_adk_tool(), process_tool.as_adk_tool()],
)

# 运行
runner = Runner(agent=agent, session_service=InMemorySessionService())

async for event in runner.run(user_id="user", session_id="session", message="列出文件"):
    if event.is_final_response:
        print(event.content)
```
"""


if __name__ == "__main__":
    asyncio.run(main())
