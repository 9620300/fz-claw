"""
LangChain 集成测试
测试 LangChain 风格的 Tool 接口
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Optional, Any

from fz_claw.integrations.langchain import (
    LangChainExecTool,
    LangChainProcessTool,
    LangChainBrowserTool,
    create_langchain_exec_tool,
    create_langchain_process_tool,
    create_langchain_tools,
    ExecToolSchema,
    ProcessToolSchema,
)


class TestExecToolSchema:
    """测试 ExecToolSchema"""

    def test_default_values(self):
        """测试默认参数"""
        schema = ExecToolSchema(command="ls")
        assert schema.command == "ls"
        assert schema.workdir is None
        assert schema.env is None
        assert schema.timeout == 1800
        assert schema.background is False
        assert schema.yieldMs == 10000
        assert schema.pty is False
        assert schema.host == "local"
        assert schema.security == "deny"
        assert schema.ask == "on-miss"

    def test_custom_values(self):
        """测试自定义参数"""
        schema = ExecToolSchema(
            command="ls -la",
            workdir="/tmp",
            env={"PATH": "/usr/bin"},
            timeout=300,
            background=True,
            yieldMs=5000,
            pty=True,
            host="docker",
            security="allowlist",
            ask="always",
        )
        assert schema.command == "ls -la"
        assert schema.workdir == "/tmp"
        assert schema.env == {"PATH": "/usr/bin"}
        assert schema.timeout == 300
        assert schema.background is True
        assert schema.yieldMs == 5000
        assert schema.pty is True
        assert schema.host == "docker"
        assert schema.security == "allowlist"
        assert schema.ask == "always"


class TestProcessToolSchema:
    """测试 ProcessToolSchema"""

    def test_default_values(self):
        """测试默认参数"""
        schema = ProcessToolSchema(action="list")
        assert schema.action == "list"
        assert schema.session_id is None
        assert schema.data is None
        assert schema.keys is None
        assert schema.text is None
        assert schema.timeout == 0

    def test_custom_values(self):
        """测试自定义参数"""
        schema = ProcessToolSchema(
            action="write",
            session_id="test-session",
            data="test data",
            keys=["key1", "key2"],
            text="test text",
            timeout=30,
        )
        assert schema.action == "write"
        assert schema.session_id == "test-session"
        assert schema.data == "test data"
        assert schema.keys == ["key1", "key2"]
        assert schema.text == "test text"
        assert schema.timeout == 30


class TestLangChainExecTool:
    """测试 LangChainExecTool 类"""

    def test_init_default(self):
        """测试默认初始化"""
        tool = LangChainExecTool()
        assert tool.name == "fz_exec"
        assert tool.description is not None
        assert tool.args_schema == ExecToolSchema

    def test_init_with_config(self):
        """测试带配置的初始化"""
        config = {"timeout": 300}
        tool = LangChainExecTool(config=config)
        assert tool._exec_tool is not None

    def test_init_with_exec_tool(self):
        """测试使用已有的 ExecTool"""
        mock_exec_tool = MagicMock()
        tool = LangChainExecTool(exec_tool=mock_exec_tool)
        assert tool._exec_tool is mock_exec_tool

    @pytest.mark.asyncio
    async def test_arun_success(self):
        """测试异步执行成功"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "test output"}]
        mock_result.status = "success"
        mock_result.details = {}

        mock_exec_tool = AsyncMock()
        mock_exec_tool.execute = AsyncMock(return_value=mock_result)

        tool = LangChainExecTool(exec_tool=mock_exec_tool)
        result = await tool._arun(command="echo test")

        assert "test output" in result

    @pytest.mark.asyncio
    async def test_arun_with_background_session(self):
        """测试后台会话"""
        mock_result = MagicMock()
        mock_result.content = [{"text": ""}]
        mock_result.status = "success"
        mock_result.details = {"session_id": "session-123", "pid": 12345}

        mock_exec_tool = AsyncMock()
        mock_exec_tool.execute = AsyncMock(return_value=mock_result)

        tool = LangChainExecTool(exec_tool=mock_exec_tool)
        result = await tool._arun(command="sleep 100", background=True)

        assert "session-123" in result

    @pytest.mark.asyncio
    async def test_arun_failed(self):
        """测试执行失败"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "error output"}]
        mock_result.status = "failed"
        mock_result.details = {"exit_code": 1}

        mock_exec_tool = AsyncMock()
        mock_exec_tool.execute = AsyncMock(return_value=mock_result)

        tool = LangChainExecTool(exec_tool=mock_exec_tool)
        result = await tool._arun(command="false")

        assert "error output" in result
        assert "exited with code 1" in result

    def test_run_sync(self):
        """测试同步执行"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "sync output"}]
        mock_result.status = "success"
        mock_result.details = {}

        mock_exec_tool = MagicMock()
        mock_exec_tool.execute = AsyncMock(return_value=mock_result)

        tool = LangChainExecTool(exec_tool=mock_exec_tool)
        result = tool._run(command="echo sync")

        assert "sync output" in result


class TestLangChainProcessTool:
    """测试 LangChainProcessTool 类"""

    def test_init_default(self):
        """测试默认初始化"""
        tool = LangChainProcessTool()
        assert tool.name == "fz_process"
        assert tool.description is not None
        assert tool.args_schema == ProcessToolSchema

    def test_init_with_process_tool(self):
        """测试使用已有的 ProcessTool"""
        mock_process_tool = MagicMock()
        tool = LangChainProcessTool(process_tool=mock_process_tool)
        assert tool._process_tool is mock_process_tool

    @pytest.mark.asyncio
    async def test_arun_list_action(self):
        """测试 list 操作"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "session1\nsession2"}]
        mock_result.status = "success"

        mock_process_tool = AsyncMock()
        mock_process_tool.execute = AsyncMock(return_value=mock_result)

        tool = LangChainProcessTool(process_tool=mock_process_tool)
        result = await tool._arun(action="list")

        assert "session1" in result

    @pytest.mark.asyncio
    async def test_arun_with_session_id(self):
        """测试带 session_id 的操作"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "output"}]
        mock_result.status = "success"

        mock_process_tool = AsyncMock()
        mock_process_tool.execute = AsyncMock(return_value=mock_result)

        tool = LangChainProcessTool(process_tool=mock_process_tool)
        result = await tool._arun(action="poll", session_id="test-session")

        mock_process_tool.execute.assert_called_once()
        call_kwargs = mock_process_tool.execute.call_args.kwargs
        assert call_kwargs["session_id"] == "test-session"

    def test_run_sync(self):
        """测试同步执行"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "sync output"}]
        mock_result.status = "success"

        mock_process_tool = MagicMock()
        mock_process_tool.execute = AsyncMock(return_value=mock_result)

        tool = LangChainProcessTool(process_tool=mock_process_tool)
        result = tool._run(action="list")

        assert "sync output" in result


class TestCreateLangChainFunctions:
    """测试 create_* 函数"""

    def test_create_langchain_exec_tool(self):
        """测试 create_langchain_exec_tool 函数"""
        tool = create_langchain_exec_tool()
        assert isinstance(tool, LangChainExecTool)

    def test_create_langchain_exec_tool_with_config(self):
        """测试带配置的 create_langchain_exec_tool"""
        config = {"timeout": 600}
        tool = create_langchain_exec_tool(config=config)
        assert isinstance(tool, LangChainExecTool)

    def test_create_langchain_process_tool(self):
        """测试 create_langchain_process_tool 函数"""
        tool = create_langchain_process_tool()
        assert isinstance(tool, LangChainProcessTool)

    def test_create_langchain_tools(self):
        """测试 create_langchain_tools 函数"""
        tools = create_langchain_tools()
        assert len(tools) == 3
        assert isinstance(tools[0], LangChainExecTool)
        assert isinstance(tools[1], LangChainProcessTool)
        assert isinstance(tools[2], LangChainBrowserTool)

    def test_create_langchain_tools_with_config(self):
        """测试带配置的 create_langchain_tools"""
        config = {"timeout": 600}
        tools = create_langchain_tools(config=config)
        assert len(tools) == 3
        assert isinstance(tools[0], LangChainExecTool)


class TestLangChainToolIntegration:
    """测试 LangChain 工具集成"""

    def test_tool_has_required_attributes(self):
        """测试工具具有必需的 LangChain 属性"""
        exec_tool = create_langchain_exec_tool()
        process_tool = create_langchain_process_tool()

        assert hasattr(exec_tool, "name")
        assert hasattr(exec_tool, "description")
        assert hasattr(exec_tool, "args_schema")
        assert hasattr(exec_tool, "_arun")
        assert hasattr(exec_tool, "_run")

        assert hasattr(process_tool, "name")
        assert hasattr(process_tool, "description")
        assert hasattr(process_tool, "args_schema")
        assert hasattr(process_tool, "_arun")
        assert hasattr(process_tool, "_run")

    def test_exec_tool_schema_fields(self):
        """测试 ExecToolSchema 包含所有必需字段"""
        schema = ExecToolSchema.__fields__
        assert "command" in schema
        assert "workdir" in schema
        assert "env" in schema
        assert "timeout" in schema
        assert "background" in schema
        assert "yieldMs" in schema
        assert "pty" in schema
        assert "host" in schema
        assert "security" in schema
        assert "ask" in schema

    def test_process_tool_schema_fields(self):
        """测试 ProcessToolSchema 包含所有必需字段"""
        schema = ProcessToolSchema.__fields__
        assert "action" in schema
        assert "session_id" in schema
        assert "data" in schema
        assert "keys" in schema
        assert "text" in schema
        assert "timeout" in schema
