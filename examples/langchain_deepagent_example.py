"""
LangChain DeepAgent 示例 - 使用 FZ-Claw Exec Tool 构建 AI Agent
完整示例展示如何创建一个能够执行 shell 命令的 AI Agent
"""

import os
import asyncio
from typing import List, Union
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.tools import BaseTool, tool
from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from fz_claw import create_exec_tool, create_process_tool
from fz_claw.integrations.langchain import create_langchain_tools


# ============================================================
# 方法 1: 使用 FZ-Claw 内置的 LangChain 集成
# ============================================================

async def example_basic_langchain_integration():
    """基础 LangChain 集成示例"""
    print("=" * 60)
    print("方法 1: 使用 FZ-Claw 内置 LangChain 集成")
    print("=" * 60)
    
    # 创建 FZ-Claw Tools (已自动适配 LangChain 接口)
    exec_tool, process_tool = create_langchain_tools()
    
    # 直接调用测试
    print("\n1. 测试 exec tool:")
    result = await exec_tool._arun("echo 'Hello from FZ-Claw!'")
    print(f"   结果: {result}")
    
    print("\n2. 测试 process tool (list):")
    result = await process_tool._arun(action="list")
    print(f"   结果: {result}")


# ============================================================
# 方法 2: 构建完整的 LangChain Agent
# ============================================================

class LangChainExecAgent:
    """
    使用 FZ-Claw 构建的 LangChain Agent
    可以执行 shell 命令并管理后台进程
    """
    
    def __init__(self, model_name: str = "gpt-4", api_key: str = None):
        """
        初始化 Agent
        
        Args:
            model_name: 使用的模型名称
            api_key: OpenAI API Key
        """
        self.model_name = model_name
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        
        # 创建 LLM
        self.llm = ChatOpenAI(
            model=model_name,
            api_key=self.api_key,
            temperature=0,
        )
        
        # 创建 FZ-Claw Tools
        self.exec_tool, self.process_tool = create_langchain_tools()
        
        # 构建 Agent
        self._build_agent()
    
    def _build_agent(self):
        """构建 Agent"""
        
        # 定义系统提示词
        system_message = """你是一个强大的 AI Agent，可以通过执行 shell 命令来完成用户任务。

你可以使用以下工具：

1. **exec** - 执行 shell 命令
   - 用法: exec(command="ls -la", workdir="/tmp")
   - 支持参数: command, workdir, env, timeout, background, yieldMs, pty, host, security, ask
   
2. **process** - 管理后台进程
   - 用法: process(action="list")
   - 支持操作: list, poll, log, write, send-keys, submit, paste, kill, clear, remove
   
使用指南：
- 对于长时间运行的命令，使用 background=True 或 yieldMs 来后台执行
- 使用 process tool 来管理后台进程
- 始终向用户解释你正在做什么

注意：
- 不要执行危险命令 (如 rm -rf /)
- 在执行前解释你的计划
- 返回命令结果给用户
"""
        
        # 创建提示词模板
        prompt = ChatPromptTemplate.from_messages([
            SystemMessage(content=system_message),
            MessagesPlaceholder(variable_name="chat_history", optional=True),
            HumanMessage(content="{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])
        
        # 创建 Agent
        self.agent = create_openai_functions_agent(
            llm=self.llm,
            tools=[self.exec_tool, self.process_tool],
            prompt=prompt,
        )
        
        # 创建 Agent Executor
        self.agent_executor = AgentExecutor(
            agent=self.agent,
            tools=[self.exec_tool, self.process_tool],
            verbose=True,
            max_iterations=10,
            max_execution_time=300,
            handle_parsing_errors=True,
        )
    
    def run(self, user_input: str, chat_history: List = None):
        """
        运行 Agent
        
        Args:
            user_input: 用户输入
            chat_history: 聊天历史
        
        Returns:
            Agent 执行结果
        """
        inputs = {
            "input": user_input,
        }
        if chat_history:
            inputs["chat_history"] = chat_history
        
        return self.agent_executor.invoke(inputs)
    
    async def run_async(self, user_input: str, chat_history: List = None):
        """
        异步运行 Agent
        
        Args:
            user_input: 用户输入
            chat_history: 聊天历史
        
        Returns:
            Agent 执行结果
        """
        # 由于 AgentExecutor 是同步的，我们需要在线程池中运行
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(self.run, user_input, chat_history)
            return future.result()


# ============================================================
# 方法 3: 自定义 Tool 封装
# ============================================================

class CustomExecTool:
    """
    自定义的 Exec Tool 封装
    提供更灵活的配置选项
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.exec_tool = create_exec_tool(config)
        self.process_tool = create_process_tool()
    
    @property
    def as_langchain_tools(self) -> List[BaseTool]:
        """转换为 LangChain Tools"""
        
        @tool("exec_command", args_schema=None)
        def exec_command(command: str, **kwargs) -> str:
            """执行 shell 命令并返回结果。"""
            result = asyncio.run(self.exec_tool.execute(command, **kwargs))
            return self._format_result(result)
        
        @tool("manage_process", args_schema=None)
        def manage_process(action: str, session_id: str = None, **kwargs) -> str:
            """管理后台进程 (list/poll/kill 等)。"""
            result = asyncio.run(self.process_tool.execute(
                action=action,
                session_id=session_id,
                **kwargs
            ))
            return result.content[0].get("text", "")
        
        return [exec_command, manage_process]
    
    def _format_result(self, result) -> str:
        """格式化结果"""
        if result.details.get("session_id"):
            return f"命令正在后台运行。会话ID: {result.details['session_id']}"
        
        output = result.content[0].get("text", "")
        if result.status == "failed":
            output += f"\n(退出码: {result.details.get('exit_code')})"
        
        return output


# ============================================================
# 方法 4: 完整 Agent 示例 - 带工具选择
# ============================================================

class SmartExecAgent:
    """
    智能执行 Agent
    可以根据任务自动选择合适的工具和执行方式
    """
    
    def __init__(self, model_name: str = "gpt-4"):
        self.exec_tool = create_exec_tool()
        self.process_tool = create_process_tool()
        
        # 创建 LLM
        self.llm = ChatOpenAI(model=model_name, temperature=0)
        
        # 构建 Agent
        self._build_agent()
    
    def _build_agent(self):
        """构建 Agent"""
        
        prompt = ChatPromptTemplate.from_messages([
            SystemMessage(content="""你是一个命令行助手。分析用户请求并执行适当的命令。

可用工具：
- exec: 执行命令
- process: 管理进程

执行策略：
1. 短期命令 -> 直接执行
2. 长期命令 -> 后台执行
3. 交互式命令 -> 使用 pty=True
4. 敏感操作 -> 解释并请求确认

对于每个请求：
1. 确定需要的命令
2. 选择合适的参数
3. 执行并返回结果
4. 解释结果
"""),
            HumanMessage(content="{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])
        
        # 创建自定义 Tools
        tools = self._create_tools()
        
        self.agent = create_openai_functions_agent(
            llm=self.llm,
            tools=tools,
            prompt=prompt,
        )
        
        self.agent_executor = AgentExecutor(
            agent=self.agent,
            tools=tools,
            verbose=True,
            handle_parsing_errors="出错了，请重试。",
        )
    
    def _create_tools(self) -> List[BaseTool]:
        """创建 Tools"""
        
        @tool("execute_command")
        def execute_command(
            command: str,
            workdir: str = None,
            timeout: int = 1800,
            background: bool = False,
            yield_ms: int = 10000,
            pty: bool = False,
        ) -> str:
            """
            执行 shell 命令。
            
            Args:
                command: 要执行的命令
                workdir: 工作目录
                timeout: 超时秒数
                background: 是否后台执行
                yield_ms: 自动后台延迟
                pty: 是否使用 PTY
            """
            result = asyncio.run(self.exec_tool.execute(
                command=command,
                workdir=workdir,
                timeout=timeout,
                background=background,
                yield_ms=yield_ms,
                pty=pty,
            ))
            
            return self._format_result(result)
        
        @tool("manage_process")
        def manage_process(
            action: str,
            session_id: str = None,
            data: str = None,
            keys: list = None,
            timeout: int = 0,
        ) -> str:
            """
            管理后台进程。
            
            Args:
                action: 操作类型 (list/poll/kill/log/write/send-keys)
                session_id: 会话 ID
                data: 写入数据
                keys: 按键序列
                timeout: 轮询超时
            """
            result = asyncio.run(self.process_tool.execute(
                action=action,
                session_id=session_id,
                data=data,
                keys=keys,
                timeout=timeout,
            ))
            
            return result.content[0].get("text", "")
        
        return [execute_command, manage_process]
    
    def _format_result(self, result) -> str:
        """格式化结果"""
        if result.details.get("session_id"):
            return f"命令已在后台启动。会话ID: {result.details['session_id']}\nPID: {result.details.get('pid')}"
        
        output = result.content[0].get("text", "")
        
        if result.status == "completed":
            return f"✅ 执行成功 (耗时: {result.details.get('duration_ms')}ms)\n\n{output}"
        else:
            return f"❌ 执行失败 (退出码: {result.details.get('exit_code')})\n\n{output}"
    
    def run(self, user_input: str):
        """运行 Agent"""
        return self.agent_executor.invoke({"input": user_input})


# ============================================================
# 使用示例
# ============================================================

async def main():
    """主函数 - 演示各种使用方法"""
    
    print("\n" + "=" * 70)
    print("LangChain DeepAgent 示例 - FZ-Claw Exec Tool")
    print("=" * 70)
    
    # ----------------------------
    # 示例 1: 基础使用
    # ----------------------------
    print("\n【示例 1】基础使用")
    print("-" * 40)
    
    # 直接使用 FZ-Claw Tools
    exec_tool, process_tool = create_langchain_tools()
    
    # 执行简单命令
    result = await exec_tool._arun("ls -la /tmp | head -5")
    print(f"ls 结果: {result[:200]}...")
    
    # ----------------------------
    # 示例 2: 使用自定义 Agent
    # ----------------------------
    print("\n【示例 2】自定义 Agent")
    print("-" * 40)
    
    # 创建 Agent (需要 API Key)
    # agent = LangChainExecAgent(model_name="gpt-4")
    # result = agent.run("列出当前目录的文件")
    # print(result["output"])
    
    print("提示: 需要设置 OPENAI_API_KEY 环境变量才能使用 LangChain Agent")
    print("      或者直接使用 FZ-Claw Tools")
    
    # ----------------------------
    # 示例 3: 后台执行
    # ----------------------------
    print("\n【示例 3】后台执行")
    print("-" * 40)
    
    # 后台执行长时间命令
    result = await exec_tool._arun(
        command="sleep 10 && echo done",
        yieldMs=100,  # 100ms 后自动后台
    )
    print(f"后台执行结果: {result}")
    
    # 提取 session_id
    # session_id = ...
    
    # ----------------------------
    # 示例 4: 进程管理
    # ----------------------------
    print("\n【示例 4】进程管理")
    print("-" * 40)
    
    # 列出所有会话
    result = await process_tool._arun(action="list")
    print(f"会话列表: {result}")
    
    # ----------------------------
    # 示例 5: 环境变量和工作目录
    # ----------------------------
    print("\n【示例 5】环境变量和工作目录")
    print("-" * 40)
    
    # 使用自定义环境变量
    result = await exec_tool._arun(
        command="echo $MY_VAR && pwd",
        env={"MY_VAR": "Hello from Env!"},
        workdir="/tmp",
    )
    print(f"结果: {result}")
    
    # ----------------------------
    # 示例 6: PTY 模式
    # ----------------------------
    print("\n【示例 6】PTY 模式 (交互式)")
    print("-" * 40)
    
    # PTY 模式用于交互式命令
    # result = await exec_tool._arun(
    #     command="python",
    #     pty=True,
    # )
    
    print("提示: PTY 模式需要 ptyprocess 库: pip install ptyprocess")
    
    # ----------------------------
    # 示例 7: Docker 模式
    # ----------------------------
    print("\n【示例 7】Docker 模式 (沙箱)")
    print("-" * 40)
    
    # Docker 模式在隔离容器中执行
    # result = await exec_tool._arun(
    #     command="ls -la",
    #     host="docker",
    # )
    
    print("提示: Docker 模式需要 docker 库: pip install docker")
    
    print("\n" + "=" * 70)
    print("示例完成!")
    print("=" * 70)


# ============================================================
# 快速开始代码
# ============================================================

"""
快速开始 - 复制以下代码即可使用:

```python
import os
from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import SystemMessage

# 1. 设置 API Key
os.environ["OPENAI_API_KEY"] = "your-api-key"

# 2. 创建 FZ-Claw Tools
from fz_claw.integrations.langchain import create_langchain_tools
exec_tool, process_tool = create_langchain_tools()

# 3. 创建 LLM
llm = ChatOpenAI(model="gpt-4", temperature=0)

# 4. 创建提示词
prompt = ChatPromptTemplate.from_messages([
    SystemMessage(content="你是一个命令行助手。"),
    MessagesPlaceholder(variable_name="chat_history", optional=True),
    HumanMessage(content="{input}"),
    MessagesPlaceholder(variable_name="agent_scratchpad"),
])

# 5. 创建 Agent
agent = create_openai_functions_agent(
    llm=llm,
    tools=[exec_tool, process_tool],
    prompt=prompt,
)

# 6. 创建 Executor
executor = AgentExecutor(
    agent=agent,
    tools=[exec_tool, process_tool],
    verbose=True,
)

# 7. 运行
result = executor.invoke({
    "input": "列出当前目录的文件"
})

print(result["output"])
```
"""


if __name__ == "__main__":
    asyncio.run(main())
