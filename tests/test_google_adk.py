"""
Google ADK 集成测试
测试 Google ADK 风格的 Tool 接口
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from typing import Dict, Any, Optional

from fz_claw.integrations.google_adk import (
    GoogleAdkExecTool,
    GoogleAdkProcessTool,
    GoogleAdkBrowserTool,
    create_adk_exec_tool,
    create_adk_process_tool,
    create_adk_tools,
    AdkToolType,
    AdkFunctionParameter,
    AdkFunction,
    AdkTool,
)


class TestAdkToolTypes:
    """测试 ADK Tool 类型枚举"""

    def test_function_type(self):
        """测试 FUNCTION 类型"""
        assert AdkToolType.FUNCTION == "function"


class TestAdkFunctionParameter:
    """测试 ADK 函数参数定义"""

    def test_creation(self):
        """测试参数创建"""
        param = AdkFunctionParameter(
            type="string",
            description="Test parameter",
            enum=["option1", "option2"],
        )
        assert param.type == "string"
        assert param.description == "Test parameter"
        assert param.enum == ["option1", "option2"]

    def test_creation_without_enum(self):
        """测试无枚举值的参数"""
        param = AdkFunctionParameter(type="integer", description="Number")
        assert param.type == "integer"
        assert param.description == "Number"
        assert param.enum is None


class TestAdkFunction:
    """测试 ADK 函数定义"""

    def test_creation(self):
        """测试函数创建"""
        func = AdkFunction(
            name="test_func",
            description="Test function",
            parameters={"type": "object"},
        )
        assert func.name == "test_func"
        assert func.description == "Test function"
        assert func.parameters == {"type": "object"}


class TestAdkTool:
    """测试 ADK Tool 定义"""

    def test_creation(self):
        """测试 Tool 创建"""
        func = AdkFunction(
            name="test",
            description="Test",
            parameters={"type": "object"},
        )
        tool = AdkTool(type="function", function=func)
        assert tool.type == "function"
        assert tool.function == func


class TestGoogleAdkExecTool:
    """测试 GoogleAdkExecTool 类"""

    def test_init_default(self):
        """测试默认初始化"""
        tool = GoogleAdkExecTool()
        assert tool._exec_tool is not None

    def test_init_with_exec_tool(self):
        """测试使用已有的 ExecTool"""
        mock_exec_tool = MagicMock()
        tool = GoogleAdkExecTool(exec_tool=mock_exec_tool)
        assert tool._exec_tool is mock_exec_tool

    def test_as_adk_tool(self):
        """测试转换为 ADK Tool 格式"""
        tool = GoogleAdkExecTool()
        adk_tool = tool.as_adk_tool()

        assert isinstance(adk_tool, AdkTool)
        assert adk_tool.type == "function"
        assert adk_tool.function.name == "fz_exec"
        assert adk_tool.function.description is not None

    def test_as_adk_tool_schema(self):
        """测试 ADK Tool 参数 schema"""
        tool = GoogleAdkExecTool()
        adk_tool = tool.as_adk_tool()

        params = adk_tool.function.parameters
        assert params["type"] == "object"
        assert "properties" in params
        assert "required" in params

        properties = params["properties"]
        assert "command" in properties
        assert properties["command"]["type"] == "string"

    def test_as_adk_tool_has_all_params(self):
        """测试 ADK Tool 包含所有参数"""
        tool = GoogleAdkExecTool()
        adk_tool = tool.as_adk_tool()

        params = adk_tool.function.parameters["properties"]
        expected_params = [
            "command", "workdir", "env", "timeout", "background",
            "yieldMs", "pty", "host", "security", "ask",
        ]
        for param in expected_params:
            assert param in params, f"Missing parameter: {param}"

    @pytest.mark.asyncio
    async def test_execute_success(self):
        """测试执行成功"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "test output"}]
        mock_result.status = "success"
        mock_result.details = {"exit_code": 0, "duration_ms": 100}

        mock_exec_tool = AsyncMock()
        mock_exec_tool.execute = AsyncMock(return_value=mock_result)

        tool = GoogleAdkExecTool(exec_tool=mock_exec_tool)
        result = await tool.execute(command="echo test")

        assert result["status"] == "success"
        assert result["output"] == "test output"
        assert result["exit_code"] == 0

    @pytest.mark.asyncio
    async def test_execute_background_session(self):
        """测试后台会话"""
        mock_result = MagicMock()
        mock_result.content = [{}]
        mock_result.status = "success"
        mock_result.details = {"session_id": "session-123", "pid": 12345}

        mock_exec_tool = AsyncMock()
        mock_exec_tool.execute = AsyncMock(return_value=mock_result)

        tool = GoogleAdkExecTool(exec_tool=mock_exec_tool)
        result = await tool.execute(command="sleep 100", background=True)

        assert result["status"] == "pending"
        assert result["session_id"] == "session-123"

    @pytest.mark.asyncio
    async def test_execute_with_kwargs(self):
        """测试传递额外参数"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "output"}]
        mock_result.status = "success"
        mock_result.details = {}

        mock_exec_tool = AsyncMock()
        mock_exec_tool.execute = AsyncMock(return_value=mock_result)

        tool = GoogleAdkExecTool(exec_tool=mock_exec_tool)
        await tool.execute(command="ls", workdir="/tmp", timeout=60)

        mock_exec_tool.execute.assert_called_once_with(
            command="ls",
            workdir="/tmp",
            timeout=60,
        )


class TestGoogleAdkProcessTool:
    """测试 GoogleAdkProcessTool 类"""

    def test_init_default(self):
        """测试默认初始化"""
        tool = GoogleAdkProcessTool()
        assert tool._process_tool is not None

    def test_init_with_process_tool(self):
        """测试使用已有的 ProcessTool"""
        mock_process_tool = MagicMock()
        tool = GoogleAdkProcessTool(process_tool=mock_process_tool)
        assert tool._process_tool is mock_process_tool

    def test_as_adk_tool(self):
        """测试转换为 ADK Tool 格式"""
        tool = GoogleAdkProcessTool()
        adk_tool = tool.as_adk_tool()

        assert isinstance(adk_tool, AdkTool)
        assert adk_tool.type == "function"
        assert adk_tool.function.name == "fz_process"
        assert adk_tool.function.description is not None

    def test_as_adk_tool_schema(self):
        """测试 ADK Tool 参数 schema"""
        tool = GoogleAdkProcessTool()
        adk_tool = tool.as_adk_tool()

        params = adk_tool.function.parameters
        assert params["type"] == "object"
        assert "properties" in params
        assert "required" in params

        properties = params["properties"]
        assert "action" in properties
        assert properties["action"]["type"] == "string"

    def test_as_adk_tool_has_all_params(self):
        """测试 ADK Tool 包含所有参数"""
        tool = GoogleAdkProcessTool()
        adk_tool = tool.as_adk_tool()

        params = adk_tool.function.parameters["properties"]
        expected_params = ["action", "session_id", "data", "keys", "text", "timeout"]
        for param in expected_params:
            assert param in params, f"Missing parameter: {param}"

    @pytest.mark.asyncio
    async def test_execute_list_action(self):
        """测试 list 操作"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "session1\nsession2"}]
        mock_result.status = "success"
        mock_result.details = {}

        mock_process_tool = AsyncMock()
        mock_process_tool.execute = AsyncMock(return_value=mock_result)

        tool = GoogleAdkProcessTool(process_tool=mock_process_tool)
        result = await tool.execute(action="list")

        assert result["status"] == "success"
        assert "session1" in result["output"]

    @pytest.mark.asyncio
    async def test_execute_with_session_id(self):
        """测试带 session_id 的操作"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "output"}]
        mock_result.status = "success"
        mock_result.details = {}

        mock_process_tool = AsyncMock()
        mock_process_tool.execute = AsyncMock(return_value=mock_result)

        tool = GoogleAdkProcessTool(process_tool=mock_process_tool)
        await tool.execute(action="poll", session_id="test-session")

        mock_process_tool.execute.assert_called_once()
        call_kwargs = mock_process_tool.execute.call_args.kwargs
        assert call_kwargs["action"] == "poll"
        assert call_kwargs["session_id"] == "test-session"

    @pytest.mark.asyncio
    async def test_execute_write_action(self):
        """测试 write 操作"""
        mock_result = MagicMock()
        mock_result.content = [{"text": "Data written"}]
        mock_result.status = "success"
        mock_result.details = {}

        mock_process_tool = AsyncMock()
        mock_process_tool.execute = AsyncMock(return_value=mock_result)

        tool = GoogleAdkProcessTool(process_tool=mock_process_tool)
        result = await tool.execute(
            action="write",
            session_id="test-session",
            data="test data",
        )

        assert result["status"] == "success"
        mock_process_tool.execute.assert_called_once_with(
            action="write",
            session_id="test-session",
            data="test data",
        )


class TestCreateAdkFunctions:
    """测试 create_* 函数"""

    def test_create_adk_exec_tool(self):
        """测试 create_adk_exec_tool 函数"""
        tool = create_adk_exec_tool()
        assert isinstance(tool, GoogleAdkExecTool)

    def test_create_adk_exec_tool_with_config(self):
        """测试带配置的 create_adk_exec_tool"""
        config = {"timeout": 600}
        tool = create_adk_exec_tool(config=config)
        assert isinstance(tool, GoogleAdkExecTool)

    def test_create_adk_process_tool(self):
        """测试 create_adk_process_tool 函数"""
        tool = create_adk_process_tool()
        assert isinstance(tool, GoogleAdkProcessTool)

    def test_create_adk_tools(self):
        """测试 create_adk_tools 函数"""
        exec_tool, process_tool, browser_tool = create_adk_tools()
        assert isinstance(exec_tool, GoogleAdkExecTool)
        assert isinstance(process_tool, GoogleAdkProcessTool)
        assert isinstance(browser_tool, GoogleAdkBrowserTool)

    def test_create_adk_tools_with_config(self):
        """测试带配置的 create_adk_tools"""
        config = {"timeout": 600}
        exec_tool, process_tool, browser_tool = create_adk_tools(config=config)
        assert isinstance(exec_tool, GoogleAdkExecTool)
        assert isinstance(process_tool, GoogleAdkProcessTool)
        assert isinstance(browser_tool, GoogleAdkBrowserTool)


class TestAdkToolIntegration:
    """测试 ADK 工具集成"""

    def test_exec_tool_has_required_methods(self):
        """测试 ExecTool 具有必需的方法"""
        tool = GoogleAdkExecTool()
        assert hasattr(tool, "as_adk_tool")
        assert hasattr(tool, "execute")
        assert callable(tool.as_adk_tool)
        assert callable(tool.execute)

    def test_process_tool_has_required_methods(self):
        """测试 ProcessTool 具有必需的方法"""
        tool = GoogleAdkProcessTool()
        assert hasattr(tool, "as_adk_tool")
        assert hasattr(tool, "execute")
        assert callable(tool.as_adk_tool)
        assert callable(tool.execute)

    def test_exec_tool_as_adk_result_structure(self):
        """测试 ExecTool ADK 结果结构"""
        tool = GoogleAdkExecTool()

        mock_result = MagicMock()
        mock_result.content = [{"text": "output"}]
        mock_result.status = "success"
        mock_result.details = {"exit_code": 0}

        result = tool._to_adk_result(mock_result)
        assert "status" in result
        assert "output" in result

    def test_process_tool_result_structure(self):
        """测试 ProcessTool 结果结构"""
        tool = GoogleAdkProcessTool()

        mock_result = MagicMock()
        mock_result.content = [{"text": "output"}]
        mock_result.status = "success"
        mock_result.details = {"key": "value"}

        result = tool._process_tool.execute(action="list")
        result_mock = MagicMock()
        result_mock.content = [{"text": "output"}]
        result_mock.status = "success"
        result_mock.details = {}

    def test_both_tools_can_be_created(self):
        """测试可以创建两个工具"""
        exec_tool = create_adk_exec_tool()
        process_tool = create_adk_process_tool()

        assert exec_tool is not None
        assert process_tool is not None

    def test_adk_tool_format_compliance(self):
        """测试 ADK Tool 格式符合规范"""
        exec_tool = create_adk_exec_tool()
        process_tool = create_adk_process_tool()

        exec_adk = exec_tool.as_adk_tool()
        process_adk = process_tool.as_adk_tool()

        assert exec_adk.type == "function"
        assert process_adk.type == "function"

        assert "description" in exec_adk.function.__dataclass_fields__
        assert "parameters" in exec_adk.function.__dataclass_fields__


class TestAdkToolEnumValues:
    """测试 ADK Tool 枚举值"""

    def test_host_enum_values(self):
        """测试 host 参数枚举值"""
        tool = GoogleAdkExecTool()
        adk_tool = tool.as_adk_tool()

        host_param = adk_tool.function.parameters["properties"]["host"]
        assert "enum" in host_param
        assert host_param["enum"] == ["local", "docker", "pty", "browser"]

    def test_security_enum_values(self):
        """测试 security 参数枚举值"""
        tool = GoogleAdkExecTool()
        adk_tool = tool.as_adk_tool()

        security_param = adk_tool.function.parameters["properties"]["security"]
        assert "enum" in security_param
        assert security_param["enum"] == ["deny", "allowlist", "full"]

    def test_ask_enum_values(self):
        """测试 ask 参数枚举值"""
        tool = GoogleAdkExecTool()
        adk_tool = tool.as_adk_tool()

        ask_param = adk_tool.function.parameters["properties"]["ask"]
        assert "enum" in ask_param
        assert ask_param["enum"] == ["off", "on-miss", "always"]

    def test_process_action_enum_values(self):
        """测试 process action 参数枚举值"""
        tool = GoogleAdkProcessTool()
        adk_tool = tool.as_adk_tool()

        action_param = adk_tool.function.parameters["properties"]["action"]
        assert "enum" in action_param
        expected_actions = [
            "list", "poll", "log", "write", "send-keys",
            "submit", "paste", "kill", "clear", "remove",
        ]
        assert action_param["enum"] == expected_actions
