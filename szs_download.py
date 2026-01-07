import asyncio
from playwright.async_api import async_playwright
import aiohttp
import os
import time
from datetime import datetime
from db_utils import db_utils

# 输出目录
OUTPUT_DIR = "szs_downloads"
os.makedirs(OUTPUT_DIR, exist_ok=True)

async def analyze_page():
    """分析页面结构"""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        try:
            url = "https://szs.jszwfw.gov.cn:8089/szbsdt/szzwdt/tzslactivityinfo/before_event/invest_index.html"
            print(f"🔍 访问页面: {url}")
            
            await page.goto(url, wait_until="networkidle", timeout=60000)
            await page.wait_for_timeout(10000)  # 等待Vue.js应用加载
            
            # 获取页面标题
            title = await page.title()
            print(f"📄 页面标题: {title}")
            
            # 查找国家卡片
            print("\n🔍 查找国家卡片...")
            country_cards = await page.query_selector_all('.em-each')
            print(f"找到 {len(country_cards)} 个国家卡片")
            
            pdf_links = []
            
            # 遍历国家卡片
            for i, card in enumerate(country_cards, 1):  # 处理所有国家
                try:
                    # 获取国家名称
                    country_element = await card.query_selector('.em-country')
                    if not country_element:
                        continue
                    
                    country_name = await country_element.text_content()
                    country_name = country_name.strip() if country_name else f"Country_{i}"
                    
                    print(f"\n🔍 处理国家: {country_name}")
                    
                    # 点击国家卡片
                    print(f"🖱️ 点击国家卡片...")
                    await card.click()
                    await page.wait_for_timeout(3000)
                    
                    # 查找新打开的标签页
                    pages = context.pages
                    if len(pages) > 1:
                        new_page = pages[-1]
                        await new_page.bring_to_front()
                        await new_page.wait_for_timeout(3000)
                        
                        new_url = new_page.url
                        print(f"📄 新页面URL: {new_url}")
                        
                        # 检查当前页面是否是PDF
                        
                        # 如果直接打开了PDF，直接添加到下载列表
                        if '.pdf' in new_url.lower():
                            pdf_links.append({
                                'href': new_url,
                                'text': country_name
                            })
                            print(f"  📎 找到PDF链接: {country_name} -> {new_url}")
                        else:
                            # 查找PDF链接
                            new_page_links = await new_page.query_selector_all('a')
                            print(f"找到 {len(new_page_links)} 个链接")
                            
                            for link in new_page_links:
                                try:
                                    href = await link.get_attribute('href')
                                    text = await link.text_content()
                                    
                                    if href and ('.pdf' in href.lower() or 'pdf' in text.lower()):
                                        pdf_links.append({
                                            'href': href,
                                            'text': f"{country_name}_{text.strip()}" if text else country_name
                                        })
                                        print(f"  📎 找到PDF链接: {text.strip()} -> {href}")
                                except Exception as e:
                                    continue
                        
                        # 关闭新标签页
                        await new_page.close()
                        await page.bring_to_front()
                    else:
                        # 查找当前页面的PDF链接
                        current_links = await page.query_selector_all('a')
                        for link in current_links:
                            try:
                                href = await link.get_attribute('href')
                                text = await link.text_content()
                                
                                if href and ('.pdf' in href.lower() or 'pdf' in text.lower()):
                                    pdf_links.append({
                                        'href': href,
                                        'text': f"{country_name}_{text.strip()}" if text else country_name
                                    })
                                    print(f"  📎 找到PDF链接: {text.strip()} -> {href}")
                            except Exception as e:
                                continue
                except Exception as e:
                    print(f"⚠️ 处理国家卡片失败: {e}")
                    continue
            
            print(f"\n✅ 共找到 {len(pdf_links)} 个PDF链接")
            
            return pdf_links
            
        except Exception as e:
            print(f"❌ 分析页面失败: {e}")
            import traceback
            traceback.print_exc()
            return []
        finally:
            await browser.close()

async def download_pdf(session, url, filename, max_retries=3):
    """下载PDF文件"""
    save_path = os.path.join(OUTPUT_DIR, filename)
    
    # 检查文件是否已存在
    if os.path.exists(save_path):
        file_size = os.path.getsize(save_path)
        print(f"⏭️ 文件已存在 ({file_size} bytes): {filename}")
        return True
    
    for attempt in range(max_retries):
        try:
            print(f"📥 下载: {filename}")
            
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as response:
                if response.status == 200:
                    pdf_content = await response.read()
                    
                    if len(pdf_content) > 0:
                        with open(save_path, 'wb') as f:
                            f.write(pdf_content)
                        
                        print(f"✅ 下载成功 ({len(pdf_content)} bytes): {filename}")
                        
                        # 数据入库
                        spider_data = {
                            'title': filename[:-4],
                            'date': datetime.now().date(),
                            'url': url,
                            'category': '江苏省政务服务',
                            'secondary_category': '投资指南',
                            'page_no': 1,
                            'content_plain': '',
                            'content_rich': '',
                            'status': 0,
                            'remark': '',
                            'pdf_filename': filename,
                            'pdf_path': save_path,
                            'create_by': 'spider',
                            'create_time': datetime.now()
                        }
                        
                        if db_utils.insert_spider_data(spider_data):
                            print(f"✅ 数据入库成功: {filename}")
                        else:
                            print(f"❌ 数据入库失败: {filename}")
                        
                        return True
                    else:
                        print(f"❌ 下载内容为空: {filename}")
                        return False
                else:
                    print(f"❌ HTTP {response.status}: {filename}")
                    return False
        except Exception as e:
            print(f"⚠️ 下载失败 ({attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                await asyncio.sleep(3)
                continue
            else:
                return False
    
    return False

async def main():
    print("🚀 开始分析和下载SZS网站的PDF文件")
    print("="*60)
    
    # 分析页面
    pdf_links = await analyze_page()
    
    if not pdf_links:
        print("❌ 未找到PDF链接")
        return
    
    # 下载PDF文件
    print("\n" + "="*60)
    print(f"🚀 开始下载 {len(pdf_links)} 个PDF文件")
    print("="*60)
    
    async with aiohttp.ClientSession() as session:
        success_count = 0
        fail_count = 0
        
        for i, link_info in enumerate(pdf_links, 1):
            href = link_info['href']
            text = link_info['text']
            
            # 处理相对路径
            if not href.startswith('http'):
                base_url = "https://szs.jszwfw.gov.cn:8089"
                if href.startswith('/'):
                    href = base_url + href
                else:
                    href = base_url + '/' + href
            
            # 生成文件名
            if text:
                filename = f"{text}.pdf"
            else:
                # 从URL提取文件名
                filename = href.split('/')[-1]
                if not filename.endswith('.pdf'):
                    filename = f"file_{i}.pdf"
            
            # 清理文件名
            filename = ''.join(c for c in filename if c.isalnum() or c in '._-')
            
            print(f"\n📥 [{i}/{len(pdf_links)}] 处理: {text}")
            
            result = await download_pdf(session, href, filename)
            
            if result:
                success_count += 1
            else:
                fail_count += 1
            
            # 避免过快请求
            await asyncio.sleep(2)
        
        print("\n" + "="*60)
        print(f"📊 下载完成!")
        print(f"✅ 成功: {success_count}")
        print(f"❌ 失败: {fail_count}")
        print(f"📁 文件保存在: {OUTPUT_DIR}")
        print("="*60)

if __name__ == "__main__":
    asyncio.run(main())
