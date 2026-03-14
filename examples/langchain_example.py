"""
FZ-Claw LangChain 集成示例
展示如何在 LangChain 中使用 FZ-Claw Exec Tool
"""

import asyncio
from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain_core.messages import HumanMessage

from fz_claw.integrations.langchain import create_langchain_tools


async def example_langchain_basic():
    """LangChain 基本使用"""
    print("=== LangChain 基本使用 ===")
    
    # 创建工具
    exec_tool, process_tool = create_langchain_tools()
    
    # 直接调用
    result = await exec_tool._arun("ls -la")
    print(f"Result: {result[:200]}")
    print()


async def example_langchain_agent():
    """LangChain Agent 使用"""
    print("=== LangChain Agent 示例 ===")
    
    # 创建工具
    tools = create_langchain_tools()
    
    # 创建 LLM
    llm = ChatOpenAI(model="gpt-4")
    
    # 创建 Agent
    # 注意: 这是一个简化示例，实际使用时需要更完整的配置
    prompt = """You have access to shell execution tools.
    
Available tools:
- exec: Execute shell commands
- process: Manage running processes

Use these tools to help the user. Always explain what you're doing.

{chat_history}
Human: {input}
AI: """
    
    # 注意: 完整的 Agent 配置需要更多设置
    # 这里展示如何使用工具
    for tool in tools:
        print(f"Tool: {tool.name}")
        print(f"Description: {tool.description[:100]}...")
        print()


async def example_langchain_direct():
    """直接使用 LangChain Tool"""
    print("=== 直接使用 LangChain Tool ===")
    
    from fz_claw.integrations.langchain import create_langchain_exec_tool
    
    # 创建 LangChain 风格的 Tool
    tool = create_langchain_exec_tool()
    
    print(f"Tool name: {tool.name}")
    print(f"Tool description: {tool.description}")
    print(f"Args schema: {tool.args_schema}")
    print()
    
    # 调用 Tool
    result = tool.invoke({"command": "echo 'Hello from FZ-Claw!'"})
    print(f"Result: {result}")


async def example_custom_agent():
    """自定义 Agent 集成"""
    print("=== 自定义 Agent 集成 ===")
    
    from fz_claw import ExecTool
    
    # 创建原始 Tool
    exec_tool = ExecTool()
    
    # 模拟 Agent 循环
    messages = [
        {"role": "user", "content": "List files in current directory"}
    ]
    
    # 解析用户意图并调用 Tool
    user_message = messages[-1]["content"]
    
    if "list" in user_message.lower() and "file" in user_message.lower():
        command = "ls -la"
        result = await exec_tool.execute(command)
        
        print(f"Executed: {command}")
        print(f"Result: {result.content[0]['text'][:200]}")


async def main():
    await example_langchain_basic()
    await example_langchain_direct()
    await example_custom_agent()


if __name__ == "__main__":
    asyncio.run(main())
