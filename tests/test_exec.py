"""
FZ-Claw 单元测试
"""

import pytest
import asyncio
import os
import tempfile
from unittest.mock import Mock, AsyncMock, patch, MagicMock

from fz_claw import create_exec_tool, create_process_tool
from fz_claw.tools.exec_tool import (
    ExecTool, ExecResult, ExecStatus, SecurityMode, 
    ExecHost, get_supervisor, ProcessSupervisor
)
from fz_claw.tools.process_tool import ProcessTool, ProcessAction
from fz_claw.runners.local import LocalRunner, LocalSession


class TestExecTool:
    """ExecTool 测试类"""

    @pytest.mark.asyncio
    async def test_simple_command(self):
        """测试简单命令执行"""
        tool = create_exec_tool()
        result = await tool.execute("echo hello")
        
        assert result.status in ["completed", "failed"]
        assert len(result.content) > 0
        assert "hello" in result.content[0]["text"].lower()

    @pytest.mark.asyncio
    async def test_command_with_env(self):
        """测试带环境变量的命令"""
        tool = create_exec_tool()
        result = await tool.execute(
            command="echo $TEST_VAR",
            env={"TEST_VAR": "test_value"}
        )
        
        assert result.status == "completed"
        assert "test_value" in result.content[0]["text"]

    @pytest.mark.asyncio
    async def test_command_with_workdir(self):
        """测试指定工作目录"""
        tool = create_exec_tool()
        result = await tool.execute(
            command="pwd",
            workdir="/tmp"
        )
        
        assert result.status == "completed"
        assert "/tmp" in result.content[0]["text"]

    @pytest.mark.asyncio
    async def test_command_with_timeout(self):
        """测试超时设置"""
        tool = create_exec_tool()
        
        result = await tool.execute(
            command="sleep 10",
            timeout=1,
            yield_ms=0
        )
        
        assert result.status == "failed"

    @pytest.mark.asyncio
    async def test_background_command(self):
        """测试后台执行"""
        tool = create_exec_tool()
        
        result = await tool.execute(
            command="sleep 5 && echo done",
            background=True
        )
        
        assert result.status == "running"
        assert "session_id" in result.details

    @pytest.mark.asyncio
    async def test_yield_ms(self):
        """测试自动后台化"""
        tool = create_exec_tool()
        
        result = await tool.execute(
            command="sleep 100",
            yield_ms=100
        )
        
        assert result.status == "running"
        assert "session_id" in result.details

    @pytest.mark.asyncio
    async def test_invalid_command(self):
        """测试无效命令"""
        tool = create_exec_tool()
        result = await tool.execute("nonexistent_command_12345")
        
        assert result.status == "failed"

    @pytest.mark.asyncio
    async def test_dangerous_env_var(self):
        """测试危险环境变量被阻止"""
        tool = create_exec_tool()
        
        with pytest.raises(Exception) as exc_info:
            await tool.execute(
                command="echo test",
                env={"LD_PRELOAD": "/path/to/evil.so"}
            )
        
        assert "forbidden" in str(exc_info.value).lower() or "security" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_dangerous_env_var_dyld(self):
        """测试 DYLD 危险环境变量被阻止"""
        tool = create_exec_tool()
        
        with pytest.raises(Exception) as exc_info:
            await tool.execute(
                command="echo test",
                env={"DYLD_INSERT_LIBRARIES": "/path/to/evil.dylib"}
            )
        
        assert "forbidden" in str(exc_info.value).lower() or "security" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_multiple_dangerous_env_vars(self):
        """测试多个危险环境变量"""
        tool = create_exec_tool()
        
        with pytest.raises(Exception):
            await tool.execute(
                command="echo test",
                env={"LD_LIBRARY_PATH": "/path/to/lib"}
            )

    @pytest.mark.asyncio
    async def test_get_definition(self):
        """测试获取 Tool 定义"""
        tool = create_exec_tool()
        definition = tool.get_definition()
        
        assert "name" in definition
        assert "description" in definition
        assert "parameters" in definition
        assert definition["name"] == "exec"

    @pytest.mark.asyncio
    async def test_empty_command(self):
        """测试空命令"""
        tool = create_exec_tool()
        
        with pytest.raises(ValueError):
            await tool.execute("")

    @pytest.mark.asyncio
    async def test_command_with_stderr(self):
        """测试命令 stderr 输出"""
        tool = create_exec_tool()
        result = await tool.execute("echo error >&2")
        
        assert result.status == "completed"

    @pytest.mark.asyncio
    async def test_command_exit_code(self):
        """测试命令退出码"""
        tool = create_exec_tool()
        result = await tool.execute("exit 1")
        
        assert result.status == "failed"
        assert result.details.get("exit_code") == 1

    @pytest.mark.asyncio
    async def test_command_with_pipe(self):
        """测试管道命令"""
        tool = create_exec_tool()
        result = await tool.execute("echo 'hello' | wc -w")
        
        assert result.status == "completed"
        assert "1" in result.content[0]["text"]

    @pytest.mark.asyncio
    async def test_command_with_redirect(self):
        """测试输出重定向"""
        tool = create_exec_tool()
        result = await tool.execute("echo test > /tmp/fz_claw_test_redirect.txt && cat /tmp/fz_claw_test_redirect.txt")
        
        assert result.status == "completed"
        assert "test" in result.content[0]["text"]

    @pytest.mark.asyncio
    async def test_large_output_truncation(self):
        """测试大输出截断"""
        tool = create_exec_tool()
        result = await tool.execute(
            "python3 -c \"print('a' * 5000)\"",
            max_output=1000
        )
        
        assert "truncated" in result.content[0]["text"].lower()

    @pytest.mark.asyncio
    async def test_host_docker(self):
        """测试 Docker 主机模式"""
        from fz_claw.runners.docker import DOCKER_AVAILABLE
        
        if not DOCKER_AVAILABLE:
            pytest.skip("Docker SDK not available")
        
        tool = create_exec_tool()
        
        result = await tool.execute(
            command="echo docker_test",
            host="docker"
        )
        
        assert result.status in ["completed", "failed"]

    @pytest.mark.asyncio
    async def test_host_pty(self):
        """测试 PTY 主机模式"""
        from fz_claw.runners.pty import PTY_AVAILABLE
        
        if not PTY_AVAILABLE:
            pytest.skip("PTY not available")
        
        tool = create_exec_tool()
        
        result = await tool.execute(
            command="echo pty_test",
            host="pty"
        )
        
        assert result.status in ["completed", "failed"]

    @pytest.mark.asyncio
    async def test_security_allowlist_mode(self):
        """测试允许列表安全模式"""
        tool = create_exec_tool()
        
        result = await tool.execute(
            command="echo test",
            security="allowlist"
        )
        
        assert result.status == "completed"

    @pytest.mark.asyncio
    async def test_security_full_mode(self):
        """测试完全安全模式"""
        tool = create_exec_tool()
        
        result = await tool.execute(
            command="echo test",
            security="full"
        )
        
        assert result.status == "completed"

    @pytest.mark.asyncio
    async def test_on_output_callback(self):
        """测试输出回调"""
        tool = create_exec_tool()
        output_received = []
        
        def on_output(stream: str, text: str):
            output_received.append((stream, text))
        
        result = await tool.execute(
            "echo callback_test",
            on_output=on_output
        )
        
        assert len(output_received) > 0


class TestProcessTool:
    """ProcessTool 测试类"""

    @pytest.mark.asyncio
    async def test_list_empty(self):
        """测试列出空会话列表"""
        supervisor = ProcessSupervisor()
        tool = ProcessTool(supervisor)
        result = await tool.execute("list")
        
        assert result.status == "completed"
        assert "No running" in result.content[0]["text"]

    @pytest.mark.asyncio
    async def test_list_with_session(self):
        """测试列出有会话的列表"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        await exec_tool.execute("sleep 100", background=True)
        
        result = await process_tool.execute("list")
        
        assert result.status == "completed"
        assert len(result.details.get("sessions", [])) > 0

    @pytest.mark.asyncio
    async def test_poll_nonexistent_session(self):
        """测试轮询不存在的会话"""
        tool = create_process_tool()
        result = await tool.execute("poll", session_id="nonexistent")
        
        assert result.status == "failed"

    @pytest.mark.asyncio
    async def test_kill_session(self):
        """测试终止会话"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("sleep 100", background=True)
        session_id = result.details["session_id"]
        
        kill_result = await process_tool.execute("kill", session_id=session_id)
        
        assert kill_result.status == "completed"

    @pytest.mark.asyncio
    async def test_clear_session(self):
        """测试清除会话"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("sleep 100", background=True)
        session_id = result.details["session_id"]
        
        kill_result = await process_tool.execute("kill", session_id=session_id)
        assert kill_result.status == "completed"
        
        clear_result = await process_tool.execute("clear", session_id=session_id)
        assert clear_result.status == "completed"

    @pytest.mark.asyncio
    async def test_remove_session(self):
        """测试移除会话"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("sleep 100", background=True)
        session_id = result.details["session_id"]
        
        remove_result = await process_tool.execute("remove", session_id=session_id)
        
        assert remove_result.status == "completed"

    @pytest.mark.asyncio
    async def test_poll_running_session(self):
        """测试轮询运行中的会话"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("sleep 10", background=True)
        session_id = result.details["session_id"]
        
        poll_result = await process_tool.execute("poll", session_id=session_id, timeout=500)
        
        assert poll_result.status in ["running", "completed"]

    @pytest.mark.asyncio
    async def test_log_session(self):
        """测试查看会话日志"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("echo log_test", background=True)
        session_id = result.details["session_id"]
        
        await asyncio.sleep(0.5)
        
        log_result = await process_tool.execute("log", session_id=session_id)
        
        assert log_result.status in ["completed", "running"]

    @pytest.mark.asyncio
    async def test_log_with_offset_limit(self):
        """测试带偏移和限制的日志查看"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("echo line1 && echo line2 && echo line3", background=True)
        session_id = result.details["session_id"]
        
        await asyncio.sleep(0.5)
        
        log_result = await process_tool.execute("log", session_id=session_id, offset=1, limit=1)
        
        assert log_result.status in ["completed", "running"]

    @pytest.mark.asyncio
    async def test_write_session(self):
        """测试写入会话"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("cat", background=True)
        session_id = result.details["session_id"]
        
        write_result = await process_tool.execute("write", session_id=session_id, data="test_input")
        
        assert write_result.status in ["running", "failed"]

    @pytest.mark.asyncio
    async def test_send_keys(self):
        """测试发送按键"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("cat", background=True)
        session_id = result.details["session_id"]
        
        keys_result = await process_tool.execute("send-keys", session_id=session_id, keys=["Enter"])
        
        assert keys_result.status in ["running", "failed"]

    @pytest.mark.asyncio
    async def test_submit(self):
        """测试提交"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("cat", background=True)
        session_id = result.details["session_id"]
        
        submit_result = await process_tool.execute("submit", session_id=session_id)
        
        assert submit_result.status in ["running", "failed"]

    @pytest.mark.asyncio
    async def test_paste(self):
        """测试粘贴"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result = await exec_tool.execute("cat", background=True)
        session_id = result.details["session_id"]
        
        paste_result = await process_tool.execute("paste", session_id=session_id, text="pasted_text")
        
        assert paste_result.status in ["running", "failed"]

    @pytest.mark.asyncio
    async def test_session_id_required(self):
        """测试 session_id 为必填"""
        tool = create_process_tool()
        result = await tool.execute("poll")
        
        assert result.status == "failed"

    @pytest.mark.asyncio
    async def test_unknown_action(self):
        """测试未知操作"""
        tool = create_process_tool()
        result = await tool.execute("unknown_action")
        
        assert result.status == "failed"

    @pytest.mark.asyncio
    async def test_get_definition(self):
        """测试获取 Tool 定义"""
        tool = create_process_tool()
        definition = tool.get_definition()
        
        assert "name" in definition
        assert definition["name"] == "process"


class TestLocalRunner:
    """LocalRunner 测试类"""

    @pytest.mark.asyncio
    async def test_local_runner_basic(self):
        """测试 LocalRunner 基本执行"""
        runner = LocalRunner()
        
        session = await runner.run(
            command="echo local_runner_test",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        await session.wait()
        
        assert session.exit_code == 0
        assert "local_runner_test" in session.output

    @pytest.mark.asyncio
    async def test_local_runner_with_env(self):
        """测试 LocalRunner 环境变量"""
        runner = LocalRunner()
        
        session = await runner.run(
            command="echo $CUSTOM_ENV",
            workdir="/tmp",
            env={"CUSTOM_ENV": "custom_value"},
            timeout=30
        )
        
        await session.wait()
        
        assert session.exit_code == 0

    @pytest.mark.asyncio
    async def test_local_runner_workdir(self):
        """测试 LocalRunner 工作目录"""
        runner = LocalRunner()
        
        session = await runner.run(
            command="pwd",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        await session.wait()
        
        assert "/tmp" in session.output

    @pytest.mark.asyncio
    async def test_local_runner_kill(self):
        """测试 LocalRunner 终止"""
        runner = LocalRunner()
        
        session = await runner.run(
            command="sleep 100",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        session.kill()
        
        assert session.exited or session._process.returncode is not None

    @pytest.mark.asyncio
    async def test_local_runner_on_output(self):
        """测试 LocalRunner 输出回调"""
        runner = LocalRunner()
        output_lines = []
        
        def on_output(stream: str, text: str):
            output_lines.append((stream, text))
        
        session = await runner.run(
            command="echo output_test",
            workdir="/tmp",
            env={},
            timeout=30,
            on_output=on_output
        )
        
        await session.wait()
        
        assert len(output_lines) > 0

    @pytest.mark.asyncio
    async def test_local_session_properties(self):
        """测试 LocalSession 属性"""
        runner = LocalRunner()
        
        session = await runner.run(
            command="echo test",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        await session.wait()
        
        assert session.id is not None
        assert session.command == "echo test"
        assert session.workdir == "/tmp"
        assert session.pid is not None
        assert session.duration_ms >= 0

    @pytest.mark.asyncio
    async def test_local_runner_stderr(self):
        """测试 LocalRunner stderr"""
        runner = LocalRunner()
        
        session = await runner.run(
            command="echo stderr_test >&2",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        await session.wait()
        
        assert "stderr_test" in session.output

    @pytest.mark.asyncio
    async def test_local_runner_exit_code(self):
        """测试 LocalRunner 退出码"""
        runner = LocalRunner()
        
        session = await runner.run(
            command="exit 42",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        await session.wait()
        
        assert session.exit_code == 42


class TestDockerRunner:
    """DockerRunner 测试类 (需要真实 Docker 环境)"""

    @pytest.mark.skip(reason="需要真实 Docker 环境")
    @pytest.mark.asyncio
    async def test_docker_runner_basic(self):
        """测试 DockerRunner 基本执行"""
        from fz_claw.runners.docker import DockerRunner
        
        runner = DockerRunner()
        
        session = await runner.run(
            command="echo docker_test",
            workdir="/workspace",
            env={},
            timeout=30
        )
        
        assert session.exit_code == 0

    @pytest.mark.skip(reason="需要真实 Docker 环境")
    @pytest.mark.asyncio
    async def test_docker_runner_with_env(self):
        """测试 DockerRunner 环境变量"""
        from fz_claw.runners.docker import DockerRunner
        
        runner = DockerRunner()
        
        session = await runner.run(
            command="echo $TEST_VAR",
            workdir="/workspace",
            env={"TEST_VAR": "docker_env_value"},
            timeout=30
        )
        
        assert session.exit_code == 0

    @pytest.mark.skip(reason="需要真实 Docker 环境")
    @pytest.mark.asyncio
    async def test_docker_runner_config(self):
        """测试 DockerRunner 配置"""
        from fz_claw.runners.docker import DockerRunner
        
        config = {
            "container_name": "test-container",
            "image": "ubuntu:20.04",
            "mem_limit": "256m"
        }
        
        runner = DockerRunner(config)
        
        assert runner._docker_config.container_name == "test-container"

    @pytest.mark.asyncio
    async def test_docker_runner_not_available(self):
        """测试 Docker 不可用时的错误"""
        from fz_claw.runners.docker import DockerRunner, DOCKER_AVAILABLE
        
        if not DOCKER_AVAILABLE:
            runner = DockerRunner()
            with pytest.raises(RuntimeError):
                await runner.run(
                    command="echo test",
                    workdir="/",
                    env={},
                    timeout=30
                )


class TestPtyRunner:
    """PtyRunner 测试类 (需要真实 PTY 环境)"""

    @pytest.mark.skip(reason="需要真实 PTY 环境")
    @pytest.mark.asyncio
    async def test_pty_runner_basic(self):
        """测试 PtyRunner 基本执行"""
        from fz_claw.runners.pty import PtyRunner
        
        runner = PtyRunner()
        
        session = await runner.run(
            command="echo pty_test",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        await session.wait()
        
        assert session.exit_code == 0

    @pytest.mark.skip(reason="需要真实 PTY 环境")
    @pytest.mark.asyncio
    async def test_pty_runner_write(self):
        """测试 PtyRunner 写入"""
        from fz_claw.runners.pty import PtyRunner
        
        runner = PtyRunner()
        
        session = await runner.run(
            command="cat",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        result = await runner.write(session.id, "test_data")
        
        assert result is not None

    @pytest.mark.skip(reason="需要真实 PTY 环境")
    @pytest.mark.asyncio
    async def test_pty_runner_resize(self):
        """测试 PtyRunner 调整大小"""
        from fz_claw.runners.pty import PtyRunner
        
        runner = PtyRunner()
        
        session = await runner.run(
            command="echo test",
            workdir="/tmp",
            env={},
            timeout=30
        )
        
        result = runner.resize(session.id, rows=40, cols=120)
        
        assert result is not None

    @pytest.mark.asyncio
    async def test_pty_runner_not_available(self):
        """测试 PTY 不可用时的错误"""
        from fz_claw.runners.pty import PtyRunner, PTY_AVAILABLE
        
        if not PTY_AVAILABLE:
            runner = PtyRunner()
            with pytest.raises(RuntimeError):
                await runner.run(
                    command="echo test",
                    workdir="/",
                    env={},
                    timeout=30
                )


class TestProcessSupervisor:
    """ProcessSupervisor 测试类"""

    @pytest.mark.asyncio
    async def test_create_session(self):
        """测试创建会话"""
        supervisor = ProcessSupervisor()
        
        session = LocalSession(
            id="test-123",
            command="echo test",
            workdir="/tmp",
            env={}
        )
        
        session_id = await supervisor.create_session(
            command="echo test",
            workdir="/tmp",
            env={},
            session=session
        )
        
        assert session_id is not None

    @pytest.mark.asyncio
    async def test_get_session(self):
        """测试获取会话"""
        supervisor = ProcessSupervisor()
        
        session = LocalSession(
            id="test-456",
            command="echo test",
            workdir="/tmp",
            env={}
        )
        
        session_id = await supervisor.create_session(
            command="echo test",
            workdir="/tmp",
            env={},
            session=session
        )
        
        retrieved = supervisor.get_session(session_id)
        
        assert retrieved is not None

    @pytest.mark.asyncio
    async def test_list_sessions(self):
        """测试列出会话"""
        supervisor = ProcessSupervisor()
        
        session1 = LocalSession(id="s1", command="echo 1", workdir="/tmp", env={})
        session2 = LocalSession(id="s2", command="echo 2", workdir="/tmp", env={})
        
        await supervisor.create_session("echo 1", "/tmp", {}, session1)
        await supervisor.create_session("echo 2", "/tmp", {}, session2)
        
        sessions = supervisor.list_sessions()
        
        assert len(sessions) >= 2

    @pytest.mark.asyncio
    async def test_delete_session(self):
        """测试删除会话"""
        supervisor = ProcessSupervisor()
        
        session = LocalSession(id="delete-test", command="echo test", workdir="/tmp", env={})
        
        session_id = await supervisor.create_session("echo test", "/tmp", {}, session)
        
        result = supervisor.delete_session(session_id)
        
        assert result is True

    @pytest.mark.asyncio
    async def test_kill_session(self):
        """测试终止会话"""
        supervisor = ProcessSupervisor()
        
        session = LocalSession(id="kill-test", command="sleep 100", workdir="/tmp", env={})
        
        session_id = await supervisor.create_session("sleep 100", "/tmp", {}, session)
        
        result = supervisor.kill(session_id)
        
        assert result is True


class TestIntegration:
    """集成测试"""

    @pytest.mark.asyncio
    async def test_exec_and_process_workflow(self):
        """测试完整的执行和进程管理流程"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        exec_result = await exec_tool.execute("sleep 10 && echo done", background=True)
        session_id = exec_result.details["session_id"]
        
        poll_result = await process_tool.execute("poll", session_id=session_id, timeout=500)
        assert poll_result.status == "running"
        
        kill_result = await process_tool.execute("kill", session_id=session_id)
        assert kill_result.status == "completed"
        
        clear_result = await process_tool.execute("clear", session_id=session_id)
        assert clear_result.status == "completed"

    @pytest.mark.asyncio
    async def test_command_chain(self):
        """测试命令链"""
        tool = create_exec_tool()
        
        result1 = await tool.execute("echo first")
        assert result1.status == "completed"
        
        result2 = await tool.execute("echo second")
        assert result2.status == "completed"
        
        assert "first" in result1.content[0]["text"]
        assert "second" in result2.content[0]["text"]

    @pytest.mark.asyncio
    async def test_multiple_background_sessions(self):
        """测试多个后台会话"""
        exec_tool = create_exec_tool()
        process_tool = create_process_tool()
        
        result1 = await exec_tool.execute("sleep 50", background=True)
        result2 = await exec_tool.execute("sleep 50", background=True)
        result3 = await exec_tool.execute("sleep 50", background=True)
        
        list_result = await process_tool.execute("list")
        
        assert len(list_result.details.get("sessions", [])) >= 3
        
        for sid in [result1.details["session_id"], result2.details["session_id"], result3.details["session_id"]]:
            await process_tool.execute("kill", session_id=sid)
            await process_tool.execute("clear", session_id=sid)

    @pytest.mark.asyncio
    async def test_env_propagation(self):
        """测试环境变量传播"""
        tool = create_exec_tool()
        
        result = await tool.execute(
            "echo $PARENT_VAR:$CHILD_VAR",
            env={"PARENT_VAR": "parent", "CHILD_VAR": "child"}
        )
        
        assert result.status == "completed"
        assert "parent:child" in result.content[0]["text"]

    @pytest.mark.asyncio
    async def test_workdir_preservation(self):
        """测试工作目录保持"""
        tool = create_exec_tool()
        
        result1 = await tool.execute("pwd", workdir="/tmp")
        result2 = await tool.execute("pwd", workdir="/var")
        
        assert "/tmp" in result1.content[0]["text"]
        assert "/var" in result2.content[0]["text"]

    @pytest.mark.asyncio
    async def test_exec_tool_definition_format(self):
        """测试 ExecTool 定义格式"""
        tool = ExecTool()
        definition = tool.get_definition()
        
        assert definition["name"] == "exec"
        assert "parameters" in definition
        assert "command" in definition["parameters"]["properties"]
        
        required = definition["parameters"].get("required", [])
        assert "command" in required

    @pytest.mark.asyncio
    async def test_process_tool_definition_format(self):
        """测试 ProcessTool 定义格式"""
        tool = ProcessTool()
        definition = tool.get_definition()
        
        assert definition["name"] == "process"
        assert "parameters" in definition
        
        action_enum = definition["parameters"]["properties"]["action"]["enum"]
        assert "list" in action_enum
        assert "poll" in action_enum
        assert "kill" in action_enum

    @pytest.mark.asyncio
    async def test_exec_host_enum(self):
        """测试 ExecHost 枚举"""
        assert ExecHost.LOCAL.value == "local"
        assert ExecHost.DOCKER.value == "docker"
        assert ExecHost.PTY.value == "pty"

    @pytest.mark.asyncio
    async def test_security_mode_enum(self):
        """测试 SecurityMode 枚举"""
        assert SecurityMode.DENY.value == "deny"
        assert SecurityMode.ALLOWLIST.value == "allowlist"
        assert SecurityMode.FULL.value == "full"

    @pytest.mark.asyncio
    async def test_exec_status_enum(self):
        """测试 ExecStatus 枚举"""
        assert ExecStatus.RUNNING.value == "running"
        assert ExecStatus.COMPLETED.value == "completed"
        assert ExecStatus.FAILED.value == "failed"

    @pytest.mark.asyncio
    async def test_process_action_enum(self):
        """测试 ProcessAction 枚举"""
        assert ProcessAction.LIST.value == "list"
        assert ProcessAction.POLL.value == "poll"
        assert ProcessAction.KILL.value == "kill"
        assert ProcessAction.CLEAR.value == "clear"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
