"""
FZ-Claw Browser Runner
使用 Playwright 控制浏览器
"""

import asyncio
import base64
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class BrowserState(str, Enum):
    """浏览器状态"""
    IDLE = "idle"
    RUNNING = "running"
    CLOSED = "closed"


@dataclass
class BrowserSession:
    """浏览器会话"""

    id: str
    page: Any = None
    browser: Any = None
    context: Any = None
    state: BrowserState = BrowserState.IDLE
    current_url: str = ""
    title: str = ""
    elements: List[Dict[str, Any]] = field(default_factory=list)


class BrowserRunner:
    """浏览器运行器 - 使用 Playwright 控制浏览器"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self._config = config or {}
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._session: Optional[BrowserSession] = None
        self._headless = self._config.get("headless", True)
        self._viewport = self._config.get("viewport", {"width": 1280, "height": 720})

    async def _ensure_playwright(self):
        """确保 Playwright 已初始化"""
        if self._playwright is None:
            try:
                from playwright.async_api import async_playwright
                self._playwright = await async_playwright().start()
            except ImportError:
                raise RuntimeError("Playwright is not installed. Run: pip install playwright && playwright install chromium")

    async def _ensure_browser(self):
        """确保浏览器已启动"""
        await self._ensure_playwright()
        if self._browser is None:
            self._browser = await self._playwright.chromium.launch(
                headless=self._headless,
                args=["--no-sandbox", "--disable-setuid-sandbox"]
            )

    async def _ensure_context(self):
        """确保浏览器上下文已创建"""
        await self._ensure_browser()
        if self._context is None:
            self._context = await self._browser.new_context(viewport=self._viewport)

    async def _ensure_page(self):
        """确保页面已创建"""
        await self._ensure_context()
        if self._page is None:
            pages = self._context.pages
            if pages:
                self._page = pages[0]
            else:
                self._page = await self._context.new_page()

    async def open(self, url: str) -> BrowserSession:
        """打开 URL"""
        await self._ensure_page()
        await self._page.goto(url, wait_until="domcontentloaded")
        await self._update_session()
        return self._session

    async def click(self, index: int) -> BrowserSession:
        """点击元素 (按索引)"""
        await self._ensure_page()
        elements = await self._get_clickable_elements()
        if 0 <= index < len(elements):
            element = elements[index]
            selector = element.get("selector")
            if selector:
                try:
                    await self._page.click(selector, timeout=5000)
                except Exception as e:
                    await self._page.evaluate(f"""
                        () => {{
                            const el = document.querySelector('{selector}');
                            if (el) el.click();
                        }}
                    """)
        await self._update_session()
        return self._session

    async def type(self, index: int, text: str, clear: bool = True) -> BrowserSession:
        """输入文本到元素"""
        await self._ensure_page()
        elements = await self._get_clickable_elements()
        if 0 <= index < len(elements):
            element = elements[index]
            selector = element.get("selector")
            if selector:
                try:
                    if clear:
                        await self._page.fill(selector, text)
                    else:
                        await self._page.type(selector, text)
                except Exception as e:
                    await self._page.evaluate(f"""
                        (args) => {{
                            const el = document.querySelector(args.selector);
                            if (el) {{
                                if (args.clear) el.value = '';
                                el.value += args.text;
                                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            }}
                        }}
                    """, {"selector": selector, "text": text, "clear": clear})
        await self._update_session()
        return self._session

    async def screenshot(self, full_page: bool = False) -> str:
        """截图"""
        await self._ensure_page()
        screenshot_bytes = await self._page.screenshot(full_page=full_page)
        return base64.b64encode(screenshot_bytes).decode("utf-8")

    async def get_state(self) -> BrowserSession:
        """获取页面状态"""
        await self._ensure_page()
        await self._update_session()
        return self._session

    async def _get_clickable_elements(self) -> List[Dict[str, Any]]:
        """获取页面可点击元素"""
        if not self._page:
            return []

        elements = await self._page.evaluate("""
            () => {
                const results = [];
                const seen = new Set();

                const selectors = [
                    'a', 'button', 'input', 'select', 'textarea',
                    '[role="button"]', '[role="link"]', '[tabindex]'
                ];

                let idx = 0;
                for (const sel of selectors) {
                    const els = document.querySelectorAll(sel);
                    for (const el of els) {
                        if (idx >= 20) break;

                        const rect = el.getBoundingClientRect();
                        if (rect.width < 5 || rect.height < 5) continue;
                        if (rect.right < 0 || rect.bottom < 0) continue;

                        const style = window.getComputedStyle(el);
                        if (style.display === 'none' || style.visibility === 'hidden') continue;

                        let selector = '';
                        if (el.id) {
                            selector = '#' + el.id;
                        } else if (el.className && typeof el.className === 'string') {
                            selector = el.tagName.toLowerCase() + '.' + el.className.trim().split(' ')[0];
                        } else {
                            selector = el.tagName.toLowerCase() + ':nth-of-type(' + idx + ')';
                        }

                        const key = selector + '|' + el.textContent.substring(0, 50);
                        if (seen.has(key)) continue;
                        seen.add(key);

                        const tagName = el.tagName.toLowerCase();
                        let tagType = '';
                        if (tagName === 'input') {
                            tagType = el.type || 'text';
                        }

                        let placeholder = '';
                        if (el.placeholder) {
                            placeholder = el.placeholder;
                        }

                        results.push({
                            index: idx,
                            selector: selector,
                            tag: tagName,
                            type: tagType,
                            text: el.textContent.substring(0, 100).trim(),
                            placeholder: placeholder,
                            href: el.href || '',
                            rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height }
                        });
                        idx++;
                    }
                }
                return results.slice(0, 20);
            }
        """)
        return elements

    async def _update_session(self):
        """更新会话状态"""
        if self._page:
            try:
                url = self._page.url
            except Exception:
                url = ""

            try:
                title = await self._page.title()
            except Exception:
                title = ""

            elements = await self._get_clickable_elements()

            self._session = BrowserSession(
                id="browser",
                page=self._page,
                browser=self._browser,
                context=self._context,
                state=BrowserState.RUNNING,
                current_url=url,
                title=title,
                elements=elements,
            )

    async def go_back(self) -> BrowserSession:
        """后退"""
        await self._ensure_page()
        await self._page.go_back()
        await self._update_session()
        return self._session

    async def go_forward(self) -> BrowserSession:
        """前进"""
        await self._ensure_page()
        await self._page.go_forward()
        await self._update_session()
        return self._session

    async def reload(self) -> BrowserSession:
        """刷新"""
        await self._ensure_page()
        await self._page.reload()
        await self._update_session()
        return self._session

    async def evaluate(self, script: str) -> Any:
        """执行 JavaScript"""
        await self._ensure_page()
        return await self._page.evaluate(script)

    async def close(self):
        """关闭浏览器"""
        if self._page:
            await self._page.close()
            self._page = None
        if self._context:
            await self._context.close()
            self._context = None
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        self._session = None

    @property
    def session(self) -> Optional[BrowserSession]:
        """获取当前会话"""
        return self._session


def create_browser_runner(config: Optional[Dict[str, Any]] = None) -> BrowserRunner:
    """创建浏览器运行器"""
    return BrowserRunner(config)
