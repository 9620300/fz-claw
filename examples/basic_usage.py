"""
FZ-Claw 使用示例
展示如何在各种场景下使用 FZ-Claw Exec Tool
"""

import asyncio
from fz_claw import create_exec_tool, create_process_tool


async def example_basic():
    """基本使用示例"""
    print("=== 基本使用示例 ===")
    
    # 创建工具
    exec_tool = create_exec_tool()
    
    # 执行命令
    result = await exec_tool.execute("ls -la")
    
    print(f"Status: {result.status}")
    print(f"Output: {result.content[0]['text'][:200]}")
    print(f"Exit Code: {result.details.get('exit_code')}")
    print()


async def example_background():
    """后台执行示例"""
    print("=== 后台执行示例 ===")
    
    exec_tool = create_exec_tool()
    process_tool = create_process_tool()
    
    # 后台执行命令
    result = await exec_tool.execute(
        command="sleep 5 && echo done",
        background=True
    )
    
    if result.details.get("session_id"):
        session_id = result.details["session_id"]
        print(f"Command running in background: {session_id}")
        
        # 轮询状态
        poll_result = await process_tool.execute("poll", session_id=session_id, timeout=1000)
        print(f"Poll result: {poll_result.content[0]['text']}")
    print()


async def example_with_env():
    """自定义环境变量示例"""
    print("=== 自定义环境变量示例 ===")
    
    exec_tool = create_exec_tool()
    
    result = await exec_tool.execute(
        command="echo $MY_VAR",
        env={"MY_VAR": "Hello from environment!"}
    )
    
    print(f"Output: {result.content[0]['text']}")
    print()


async def example_with_workdir():
    """自定义工作目录示例"""
    print("=== 自定义工作目录示例 ===")
    
    exec_tool = create_exec_tool()
    
    result = await exec_tool.execute(
        command="pwd && ls",
        workdir="/tmp"
    )
    
    print(f"Output: {result.content[0]['text']}")
    print()


async def example_process_list():
    """列出所有会话"""
    print("=== 列出所有会话 ===")
    
    # 先创建一些后台会话
    exec_tool = create_exec_tool()
    await exec_tool.execute("sleep 10", background=True)
    await exec_tool.execute("sleep 20", background=True)
    
    # 列出会话
    process_tool = create_process_tool()
    result = await process_tool.execute("list")
    
    print(result.content[0]["text"])
    print()


async def example_long_running():
    """长时间运行的命令"""
    print("=== 长时间运行命令示例 ===")
    
    exec_tool = create_exec_tool()
    
    # 使用 yieldMs 自动后台化
    result = await exec_tool.execute(
        command="for i in {1..10}; do echo $i; sleep 1; done",
        yield_ms=5000,  # 5秒后自动后台化
    )
    
    if result.details.get("session_id"):
        print(f"Command backgrounded: {result.details['session_id']}")
    else:
        print(f"Completed: {result.content[0]['text']}")
    print()


async def example_timeout():
    """超时示例"""
    print("=== 超时示例 ===")
    
    exec_tool = create_exec_tool()
    
    # 设置 1 秒超时
    result = await exec_tool.execute(
        command="sleep 10",
        timeout=1
    )
    
    print(f"Status: {result.status}")
    print(f"Details: {result.details}")
    print()


async def main():
    """运行所有示例"""
    await example_basic()
    await example_with_env()
    await example_with_workdir()
    await example_timeout()
    await example_long_running()
    # await example_background()  # 需要等待较长时间
    # await example_process_list()  # 需要先创建后台会话


if __name__ == "__main__":
    asyncio.run(main())
