# Browser Tool Spec - FZ-Claw 浏览器自动化工具

## Why

用户希望将 browser-use 的浏览器自动化功能集成到 FZ-Claw 项目中，使 Agent 能够控制浏览器执行自动化任务。

## What Changes

- 添加 Browser Tool：使用 Playwright 实现浏览器控制
- 支持 browser-use CLI 风格的操作：open/click/type/screenshot/close 等
- 与现有的 Exec Tool 集成，支持浏览器操作的自动化

## Impact

- 受影响的规格：
  - 新增 Browser Tool
  - Exec Tool 增加 host="browser" 模式
- 受影响的代码：
  - `fz_claw/tools/browser_tool.py` (新增)
  - `fz_claw/runners/browser.py` (新增)
  - `fz_claw/integrations/langchain.py` (更新)
  - `fz_claw/integrations/google_adk.py` (更新)

## ADDED Requirements

### Requirement: Browser Tool
系统应提供浏览器自动化工具，支持以下操作：

#### Scenario: 打开网页
- **WHEN** 用户调用 browser(action="open", url="https://example.com")
- **THEN** 浏览器导航到指定 URL 并返回页面标题

#### Scenario: 点击元素
- **WHEN** 用户调用 browser(action="click", element="5")
- **THEN** 点击指定索引的元素并返回结果

#### Scenario: 输入文本
- **WHEN** 用户调用 browser(action="type", element="5", text="Hello")
- **THEN** 向指定元素输入文本

#### Scenario: 截图
- **WHEN** 用户调用 browser(action="screenshot", path="page.png")
- **THEN** 保存页面截图到指定路径

#### Scenario: 关闭浏览器
- **WHEN** 用户调用 browser(action="close")
- **THEN** 关闭浏览器

## 支持的 Actions

| Action | 说明 | 参数 |
|--------|------|------|
| open | 打开 URL | url, wait_until |
| click | 点击元素 | element (索引) |
| type | 输入文本 | element, text |
| screenshot | 截图 | path, full_page |
| close | 关闭浏览器 | - |
| state | 获取页面状态 | - |
| go_back | 后退 | - |
| go_forward | 前进 | - |
| reload | 刷新 | - |
| evaluate | 执行 JS | script |

## REMOVED Requirements

无
