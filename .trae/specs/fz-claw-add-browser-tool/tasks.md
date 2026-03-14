# Tasks - Browser Tool 实现

## 阶段 1: Browser Tool 核心实现

- [ ] Task 1.1: 创建 Browser Tool 核心类 (fz_claw/tools/browser_tool.py)
  - [ ] 定义 BrowserAction 枚举
  - [ ] 定义 BrowserResult 数据类
  - [ ] 实现 BrowserTool.execute 方法

- [ ] Task 1.2: 创建 Browser Runner (fz_claw/runners/browser.py)
  - [ ] 实现 Playwright 浏览器控制
  - [ ] 支持 open/click/type/screenshot/close 等操作
  - [ ] 支持元素状态获取

## 阶段 2: 与 Exec Tool 集成

- [ ] Task 2.1: 更新 ExecTool 支持 host="browser"
  - [ ] 在 execute 方法中添加浏览器模式路由
  - [ ] 添加 BrowserRunner 初始化

## 阶段 3: 框架集成

- [ ] Task 3.1: 更新 LangChain 集成
  - [ ] 在 langchain.py 中添加 BrowserTool 支持
  - [ ] 添加 create_langchain_browser_tool 函数

- [ ] Task 3.2: 更新 Google ADK 集成
  - [ ] 在 google_adk.py 中添加 BrowserTool 支持
  - [ ] 添加 create_adk_browser_tool 函数

## 阶段 4: 测试

- [ ] Task 4.1: 添加 Browser Tool 单元测试
- [ ] Task 4.2: 添加集成测试

# Task Dependencies

- Task 1.2 依赖 Task 1.1
- Task 2.1 依赖 Task 1.2
- Task 3.1 依赖 Task 2.1
- Task 3.2 依赖 Task 2.1
- Task 4.1 依赖 Task 3.1
