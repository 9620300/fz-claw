"""
Browser Tool 测试 - 获取新浪新闻前两条标题和链接
"""

import asyncio
import json
import re
from fz_claw import BrowserTool


def parse_json_array(text):
    """解析可能截断的 JSON 数组"""
    text = text.strip()
    
    # 去除 "Script executed: " 前缀
    if "Script executed: " in text:
        text = text.split("Script executed: ", 1)[1]
    
    # 使用正则提取 JSON 对象，处理不完整的 JSON
    # 匹配 {"title":"...","href":"..."} 模式
    pattern = r'\{"title":"([^"]*(?:\\.[^"]*)*)","href":"([^"]*(?:\\.[^"]*)*)"\}'
    matches = re.findall(pattern, text, re.DOTALL)
    
    if matches:
        # 清理转义字符
        results = []
        for m in matches[:2]:
            title = m[0].replace('\\"', '"').replace('\\\\', '\\')
            href = m[1].replace('\\"', '"').replace('\\\\', '\\')
            results.append({"title": title, "href": href})
        return results
    
    return None


async def main():
    """获取新浪新闻前两条标题和链接"""
    
    print("=" * 60)
    print("Browser Tool 测试 - 获取新浪新闻")
    print("=" * 60)
    
    # 创建 Browser Tool
    browser = BrowserTool()
    
    try:
        # 1. 打开新浪新闻首页
        print("\n[1] 打开新浪新闻首页...")
        result = await browser.execute(action="open", url="https://news.sina.com.cn/")
        print(f"    状态: {result.status}")
        
        # 2. 等待页面加载
        print("\n[2] 等待页面加载...")
        await asyncio.sleep(3)
        
        # 3. 获取新闻标题
        print("\n[3] 获取新闻标题...")
        
        # 使用更精确的 JavaScript，只获取前两条
        js_code = """
        (function() {
            var news = [];
            
            // 尝试多种选择器
            var selectors = [
                '#safari .news-list:first-child a',
                '.news-list:first-child a',
                '.news-item a',
                '.left a[href*="news"]',
                '.tit a',
                'h1 a',
                '.title a',
                '.main-title a'
            ];
            
            for (var s = 0; s < selectors.length; s++) {
                var elements = document.querySelectorAll(selectors[s]);
                for (var i = 0; i < elements.length && news.length < 2; i++) {
                    var el = elements[i];
                    var text = el.textContent.trim();
                    var href = el.href;
                    if (text.length > 5 && text.length < 60 && 
                        href && href.indexOf('news.sina.com.cn') > -1) {
                        news.push({title: text, href: href});
                    }
                }
                if (news.length >= 2) break;
            }
            
            // 如果还没找到，取前两个链接
            if (news.length < 2) {
                var links = document.querySelectorAll('a');
                for (var i = 0; i < links.length && news.length < 2; i++) {
                    var link = links[i];
                    var text = link.textContent.trim();
                    var href = link.href;
                    if (text.length > 5 && text.length < 60 && 
                        href && 
                        (href.indexOf('sina.com.cn') > -1) &&
                        href.indexOf('javascript') === -1) {
                        var dup = false;
                        for (var j = 0; j < news.length; j++) {
                            if (news[j].title === text) { dup = true; break; }
                        }
                        if (!dup) news.push({title: text, href: href});
                    }
                }
            }
            
            return JSON.stringify(news.slice(0, 2));
        })()
        """
        
        result = await browser.execute(action="evaluate", script=js_code)
        
        if result.content:
            news_text = result.content[0].get("text", "")
            
            # 使用正则解析
            news_data = parse_json_array(news_text)
            
            if news_data:
                print("\n" + "=" * 60)
                print("新浪新闻 - 前两条")
                print("=" * 60)
                
                for i, news in enumerate(news_data[:2], 1):
                    print(f"\n【新闻 {i}】")
                    print(f"  标题: {news.get('title', 'N/A')}")
                    print(f"  链接: {news.get('href', 'N/A')}")
            else:
                print(f"    解析失败")
        
        # 4. 截图保存
        print("\n[4] 截图保存...")
        result = await browser.execute(action="screenshot", full_page=False)
        if result.status == "success" and result.content:
            import base64
            img_data = result.content[0].get("data", "")
            if img_data:
                with open("sina_news.png", "wb") as f:
                    f.write(base64.b64decode(img_data))
                print(f"    截图保存到: sina_news.png")
        
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        print("\n[5] 关闭浏览器...")
        result = await browser.execute(action="close")
        print(f"    状态: {result.status}")
    
    print("\n" + "=" * 60)
    print("完成!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
