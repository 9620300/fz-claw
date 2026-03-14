"""
FZ-Claw Browser Tool
使用 Playwright 控制浏览器
"""

import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

from ..runners.browser import BrowserRunner

logger = logging.getLogger(__name__)


class BrowserAction(str, Enum):
    """浏览器操作类型"""
    OPEN = "open"
    CLICK = "click"
    TYPE = "type"
    SCREENSHOT = "screenshot"
    STATE = "state"
    CLOSE = "close"
    GO_BACK = "go_back"
    GO_FORWARD = "go_forward"
    RELOAD = "reload"
    EVALUATE = "evaluate"


@dataclass
class BrowserResult:
    """浏览器操作结果"""
    status: str
    content: List[Dict[str, Any]]
    details: Dict[str, Any]


class BrowserTool:
    """
    浏览器控制工具

    特性:
    - 支持打开网页、点击元素、输入文本
    - 支持截图和页面状态获取
    - 支持前进/后退/刷新
    - 支持执行 JavaScript

    Example:
        >>> tool = BrowserTool()
        >>> result = await tool.execute(action="open", url="https://example.com")
        >>> result = await tool.execute(action="click", index=0)
        >>> result = await tool.execute(action="screenshot")
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self._config = config or {}
        self._runner: Optional[BrowserRunner] = None

    async def _get_runner(self) -> BrowserRunner:
        """获取或创建浏览器运行器"""
        if self._runner is None:
            self._runner = BrowserRunner(self._config)
        return self._runner

    async def execute(
        self,
        action: str,
        url: Optional[str] = None,
        index: Optional[int] = None,
        text: Optional[str] = None,
        clear: bool = True,
        full_page: bool = False,
        script: Optional[str] = None,
    ) -> BrowserResult:
        """
        执行浏览器操作

        Args:
            action: 操作类型 (open/click/type/screenshot/state/close/go_back/go_forward/reload/evaluate)
            url: 打开的 URL (open 操作需要)
            index: 元素索引 (click/type 操作需要)
            text: 输入文本 (type 操作需要)
            clear: 是否清空输入框 (type 操作)
            full_page: 是否截取整个页面 (screenshot 操作)
            script: JavaScript 脚本 (evaluate 操作需要)

        Returns:
            BrowserResult: 操作结果
        """
        try:
            action_enum = BrowserAction(action.lower())
        except ValueError:
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Invalid action: {action}"}],
                details={"error": f"Invalid action: {action}"}
            )

        runner = await self._get_runner()

        if action_enum == BrowserAction.OPEN:
            return await self._open(runner, url)
        elif action_enum == BrowserAction.CLICK:
            return await self._click(runner, index)
        elif action_enum == BrowserAction.TYPE:
            return await self._type(runner, index, text, clear)
        elif action_enum == BrowserAction.SCREENSHOT:
            return await self._screenshot(runner, full_page)
        elif action_enum == BrowserAction.STATE:
            return await self._state(runner)
        elif action_enum == BrowserAction.CLOSE:
            return await self._close(runner)
        elif action_enum == BrowserAction.GO_BACK:
            return await self._go_back(runner)
        elif action_enum == BrowserAction.GO_FORWARD:
            return await self._go_forward(runner)
        elif action_enum == BrowserAction.RELOAD:
            return await self._reload(runner)
        elif action_enum == BrowserAction.EVALUATE:
            return await self._evaluate(runner, script)
        else:
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Unknown action: {action}"}],
                details={"error": f"Unknown action: {action}"}
            )

    async def _open(self, runner: BrowserRunner, url: str) -> BrowserResult:
        """打开 URL"""
        if not url:
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": "URL is required for open action"}],
                details={"error": "URL is required"}
            )

        try:
            session = await runner.open(url)
            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": f"Opened: {url}"}],
                details={
                    "url": session.current_url,
                    "title": session.title,
                }
            )
        except Exception as e:
            logger.error(f"Failed to open URL: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to open URL: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _click(self, runner: BrowserRunner, index: Optional[int]) -> BrowserResult:
        """点击元素"""
        if index is None:
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": "Index is required for click action"}],
                details={"error": "Index is required"}
            )

        try:
            session = await runner.click(index)
            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": f"Clicked element at index {index}"}],
                details={
                    "url": session.current_url,
                    "title": session.title,
                }
            )
        except Exception as e:
            logger.error(f"Failed to click element: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to click element: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _type(
        self,
        runner: BrowserRunner,
        index: Optional[int],
        text: Optional[str],
        clear: bool,
    ) -> BrowserResult:
        """输入文本"""
        if index is None:
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": "Index is required for type action"}],
                details={"error": "Index is required"}
            )

        if text is None:
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": "Text is required for type action"}],
                details={"error": "Text is required"}
            )

        try:
            session = await runner.type(index, text, clear)
            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": f"Typed text into element at index {index}"}],
                details={
                    "url": session.current_url,
                    "title": session.title,
                }
            )
        except Exception as e:
            logger.error(f"Failed to type text: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to type text: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _screenshot(self, runner: BrowserRunner, full_page: bool) -> BrowserResult:
        """截图"""
        try:
            screenshot_b64 = await runner.screenshot(full_page)
            return BrowserResult(
                status="success",
                content=[{"type": "image", "data": screenshot_b64}],
                details={
                    "full_page": full_page,
                    "format": "base64",
                }
            )
        except Exception as e:
            logger.error(f"Failed to take screenshot: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to take screenshot: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _state(self, runner: BrowserRunner) -> BrowserResult:
        """获取页面状态"""
        try:
            session = await runner.get_state()
            elements_info = []
            for el in session.elements:
                elements_info.append({
                    "index": el.get("index"),
                    "tag": el.get("tag"),
                    "type": el.get("type"),
                    "text": el.get("text"),
                    "placeholder": el.get("placeholder"),
                })

            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": f"Page state: {session.title}"}],
                details={
                    "url": session.current_url,
                    "title": session.title,
                    "elements": elements_info,
                }
            )
        except Exception as e:
            logger.error(f"Failed to get page state: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to get page state: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _close(self, runner: BrowserRunner) -> BrowserResult:
        """关闭浏览器"""
        try:
            await runner.close()
            self._runner = None
            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": "Browser closed"}],
                details={}
            )
        except Exception as e:
            logger.error(f"Failed to close browser: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to close browser: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _go_back(self, runner: BrowserRunner) -> BrowserResult:
        """后退"""
        try:
            session = await runner.go_back()
            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": "Went back"}],
                details={
                    "url": session.current_url,
                    "title": session.title,
                }
            )
        except Exception as e:
            logger.error(f"Failed to go back: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to go back: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _go_forward(self, runner: BrowserRunner) -> BrowserResult:
        """前进"""
        try:
            session = await runner.go_forward()
            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": "Went forward"}],
                details={
                    "url": session.current_url,
                    "title": session.title,
                }
            )
        except Exception as e:
            logger.error(f"Failed to go forward: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to go forward: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _reload(self, runner: BrowserRunner) -> BrowserResult:
        """刷新"""
        try:
            session = await runner.reload()
            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": "Page reloaded"}],
                details={
                    "url": session.current_url,
                    "title": session.title,
                }
            )
        except Exception as e:
            logger.error(f"Failed to reload: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to reload: {str(e)}"}],
                details={"error": str(e)}
            )

    async def _evaluate(self, runner: BrowserRunner, script: Optional[str]) -> BrowserResult:
        """执行 JavaScript"""
        if not script:
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": "Script is required for evaluate action"}],
                details={"error": "Script is required"}
            )

        try:
            result = await runner.evaluate(script)
            return BrowserResult(
                status="success",
                content=[{"type": "text", "text": f"Script executed: {str(result)[:200]}"}],
                details={
                    "result": str(result)[:500],
                }
            )
        except Exception as e:
            logger.error(f"Failed to evaluate script: {e}")
            return BrowserResult(
                status="error",
                content=[{"type": "text", "text": f"Failed to evaluate script: {str(e)}"}],
                details={"error": str(e)}
            )

    def get_definition(self) -> Dict[str, Any]:
        """获取 Tool 定义 (用于 LLM)"""
        return {
            "name": "browser",
            "description": (
                "Control browser to navigate, click, type, and take screenshots. "
                "Use 'state' to get available clickable elements before interaction."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["open", "click", "type", "screenshot", "state", "close", "go_back", "go_forward", "reload", "evaluate"],
                        "description": "Browser action to perform"
                    },
                    "url": {
                        "type": "string",
                        "description": "URL to open (required for 'open' action)"
                    },
                    "index": {
                        "type": "integer",
                        "description": "Element index to click or type into (required for 'click' and 'type' actions)"
                    },
                    "text": {
                        "type": "string",
                        "description": "Text to type (required for 'type' action)"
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
                        "description": "JavaScript code to execute (required for 'evaluate' action)"
                    },
                },
                "required": ["action"],
            }
        }


def create_browser_tool(config: Optional[Dict[str, Any]] = None) -> BrowserTool:
    """创建浏览器工具"""
    return BrowserTool(config)
