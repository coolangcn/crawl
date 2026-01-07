import asyncio
from playwright.async_api import async_playwright
import aiohttp
import urllib.parse
import os
import json
import time
import pinyin
from datetime import datetime
from db_utils import db_utils

async def download_pdf_with_session(country_name, country_pinyin, output_dir, max_retries=3):
    base_url = "https://odsc.chinamerger.com"
    
    save_path = os.path.join(output_dir, f"{country_name}.pdf")
    
    if os.path.exists(save_path):
        file_size = os.path.getsize(save_path)
        print(f"⏭️ {country_name} - 文件已存在 ({file_size} bytes)，跳过下载")
        return True
    
    for attempt in range(max_retries):
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=False)
                context = await browser.new_context()
                page = await context.new_page()
                
                print(f"🔍 访问首页: {base_url}/area/list")
                
                try:
                    await page.goto(f"{base_url}/area/list", wait_until="networkidle", timeout=30000)
                    await page.wait_for_timeout(3000)
                except Exception as e:
                    print(f"⚠️ 访问首页失败: {e}")
                    await browser.close()
                    if attempt < max_retries - 1:
                        print(f"🔄 重试 {attempt + 1}/{max_retries}...")
                        await asyncio.sleep(5)
                        continue
                    else:
                        return False
                
                print(f"\n🔍 查找 {country_name} 元素...")
                
                countries = await page.query_selector_all('.country')
                
                target_element = None
                
                for country in countries:
                    text = await country.text_content()
                    if text and country_name in text:
                        target_element = country
                        print(f"✅ 找到目标国家: {country_name}")
                        break
                
                if target_element:
                    print(f"\n🖱️ 点击 {country_name}...")
                    
                    await target_element.click()
                    await page.wait_for_timeout(3000)
                    
                    pages = context.pages
                    
                    if len(pages) > 1:
                        print(f"\n📄 切换到新页面...")
                        new_page = pages[1]
                        await new_page.bring_to_front()
                        print(f"新页面URL: {new_page.url}")
                        
                        await new_page.wait_for_timeout(3000)
                        
                        if '/chinamergerImage/hq/pdf/' in new_page.url:
                            print(f"\n✅ 直接跳转到PDF URL")
                            
                            print(f"\n🔍 直接下载PDF...")
                            
                            async with aiohttp.ClientSession() as session:
                                try:
                                    async with session.get(new_page.url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                                        content_type = response.headers.get('content-type', '')
                                        content_length = response.headers.get('content-length', '0')
                                        
                                        print(f"响应状态: {response.status}")
                                        print(f"Content-Type: {content_type}")
                                        print(f"Content-Length: {content_length}")
                                        
                                        if response.status == 200:
                                            pdf_content = await response.read()
                                            
                                            print(f"实际下载内容长度: {len(pdf_content)} bytes")
                                            
                                            if len(pdf_content) > 0:
                                                with open(save_path, 'wb') as f:
                                                    f.write(pdf_content)
                                                
                                                print(f"✅ {country_name} - 下载成功 ({len(pdf_content)} bytes)")
                                                print(f"   文件已保存到: {save_path}")
                                                
                                                # 数据入库
                                                spider_data = {
                                                    'title': country_name,
                                                    'date': datetime.now().date(),
                                                    'url': new_page.url,
                                                    'category': '中国并购公会',
                                                    'secondary_category': '国家风险报告',
                                                    'page_no': 1,
                                                    'content_plain': '',
                                                    'content_rich': '',
                                                    'status': 0,
                                                    'remark': '',
                                                    'pdf_filename': f"{country_name}.pdf",
                                                    'pdf_path': save_path,
                                                    'create_by': 'spider',
                                                    'create_time': datetime.now()
                                                }
                                                
                                                if db_utils.insert_spider_data(spider_data):
                                                    print(f"✅ 数据入库成功: {country_name}")
                                                else:
                                                    print(f"❌ 数据入库失败: {country_name}")
                                                
                                                await browser.close()
                                                return True
                                            else:
                                                print(f"❌ {country_name} - 下载内容为空")
                                                await browser.close()
                                                return False
                                        else:
                                            print(f"❌ {country_name} - HTTP {response.status}")
                                            await browser.close()
                                            return False
                                except Exception as e:
                                    print(f"⚠️ 下载PDF失败: {e}")
                                    await browser.close()
                                    if attempt < max_retries - 1:
                                        print(f"🔄 重试 {attempt + 1}/{max_retries}...")
                                        await asyncio.sleep(5)
                                        continue
                                    else:
                                        return False
                        else:
                            print(f"\n🔍 跳转到国家详情页")
                            
                            print(f"\n🔍 获取cookies...")
                            cookies = await context.cookies()
                            print(f"找到 {len(cookies)} 个cookies")
                            
                            cookie_dict = {cookie['name']: cookie['value'] for cookie in cookies}
                            
                            print(f"\n🔍 尝试不同的文件名格式...")
                            
                            file_name_patterns = [
                                f"{country_name}_agenting.pdf",
                                f"{country_name}_{country_pinyin}.pdf",
                                f"{country_name}.pdf",
                            ]
                            
                            for file_name in file_name_patterns:
                                print(f"  尝试: {file_name}")
                                
                                timestamp = int(time.time() * 1000)
                                url = f"https://odsc.chinamerger.com/api/cms/download?_={timestamp}"
                                
                                file_name_encoded = urllib.parse.quote(file_name)
                                
                                headers = {
                                    'Accept': 'application/json, text/plain, */*',
                                    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
                                    'Cache-Control': 'no-cache',
                                    'Connection': 'keep-alive',
                                    'Content-Type': 'application/x-www-form-urlencoded',
                                    'Origin': 'https://odsc.chinamerger.com',
                                    'Pragma': 'no-cache',
                                    'Referer': f'https://odsc.chinamerger.com/area/%E7%BE%8E%E6%B4%B2/{urllib.parse.quote(country_name)}',
                                    'Sec-Fetch-Dest': 'empty',
                                    'Sec-Fetch-Mode': 'cors',
                                    'Sec-Fetch-Site': 'same-origin',
                                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0',
                                    'deviceId': '33aa394d1df76fb5ce85a0c3cde7ed14',
                                }
                                
                                data = f'fileName={file_name_encoded}'
                                
                                async with aiohttp.ClientSession(cookies=cookie_dict) as session:
                                    try:
                                        async with session.post(url, headers=headers, data=data, timeout=aiohttp.ClientTimeout(total=30)) as response:
                                            if response.status == 200:
                                                pdf_content = await response.read()
                                                
                                                if len(pdf_content) > 0:
                                                    with open(save_path, 'wb') as f:
                                                        f.write(pdf_content)
                                                    
                                                    print(f"✅ {country_name} - 下载成功 ({len(pdf_content)} bytes)")
                                                    print(f"   文件名: {file_name}")
                                                    print(f"   文件已保存到: {save_path}")
                                                    
                                                    # 数据入库
                                                    spider_data = {
                                                        'title': country_name,
                                                        'date': datetime.now().date(),
                                                        'url': new_page.url,
                                                        'category': '中国并购公会',
                                                        'secondary_category': '国家风险报告',
                                                        'page_no': 1,
                                                        'content_plain': '',
                                                        'content_rich': '',
                                                        'status': 0,
                                                        'remark': '',
                                                        'pdf_filename': f"{country_name}.pdf",
                                                        'pdf_path': save_path,
                                                        'create_by': 'spider',
                                                        'create_time': datetime.now()
                                                    }
                                                    
                                                    if db_utils.insert_spider_data(spider_data):
                                                        print(f"✅ 数据入库成功: {country_name}")
                                                    else:
                                                        print(f"❌ 数据入库失败: {country_name}")
                                                    
                                                    await browser.close()
                                                    return True
                                    except Exception as e:
                                        print(f"  ⚠️ 下载失败: {e}")
                                        continue
                            
                            print(f"❌ {country_name} - 所有文件名格式都失败")
                            await browser.close()
                            return False
                    else:
                        print(f"❌ 没有打开新页面")
                        await browser.close()
                        return False
                else:
                    print(f"❌ 未找到目标国家: {country_name}")
                    await browser.close()
                    return False
                    
        except Exception as e:
            print(f"❌ 错误: {e}")
            import traceback
            traceback.print_exc()
            if attempt < max_retries - 1:
                print(f"🔄 重试 {attempt + 1}/{max_retries}...")
                await asyncio.sleep(5)
                continue
            else:
                return False
    
    return False

async def extract_countries():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        try:
            print(f"🔍 访问首页...")
            await page.goto("https://odsc.chinamerger.com/area/list", wait_until="networkidle", timeout=30000)
            await page.wait_for_timeout(3000)
            
            print(f"\n🔍 提取国家元素...")
            countries = await page.query_selector_all('.country')
            
            print(f"✅ 找到 {len(countries)} 个国家元素")
            
            country_list = []
            
            for country in countries:
                text = await country.text_content()
                if text and text.strip():
                    country_name = text.strip()
                    # 实时生成拼音
                    country_pinyin = pinyin.get(country_name, format='strip', delimiter='')
                    country_list.append((country_name, country_pinyin))
                    print(f"  📍 {country_name} -> {country_pinyin}")
            
            await browser.close()
            return country_list
            
        except Exception as e:
            print(f"❌ 提取国家失败: {e}")
            await browser.close()
            return []

async def batch_download_with_session():
    # 直接从页面提取国家列表
    country_list = await extract_countries()
    
    if not country_list:
        print(f"❌ 无法提取国家列表")
        return
    
    output_dir = "downloads"
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"\n📁 输出目录: {output_dir}")
    print(f"📊 总共需要下载 {len(country_list)} 个国家的PDF文件\n")
    
    success_count = 0
    fail_count = 0
    
    for i, (country_name, country_pinyin) in enumerate(country_list, 1):
        print(f"\n{'='*60}")
        print(f"📊 进度: {i}/{len(country_list)} - {country_name}")
        print(f"{'='*60}")
        
        success = await download_pdf_with_session(country_name, country_pinyin, output_dir)
        
        if success:
            success_count += 1
        else:
            fail_count += 1
        
        await asyncio.sleep(3)
    
    print(f"\n{'='*60}")
    print(f"📊 下载完成!")
    print(f"✅ 成功: {success_count}")
    print(f"❌ 失败: {fail_count}")
    print(f"📁 文件保存在: {output_dir}")
    print(f"{'='*60}")

async def test_single_download():
    country_name = "巴西"
    country_pinyin = "baxi"
    
    output_dir = "downloads"
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"🧪 测试下载: {country_name}\n")
    
    success = await download_pdf_with_session(country_name, country_pinyin, output_dir)
    
    if success:
        print(f"\n✅ 测试成功! 可以开始批量下载")
    else:
        print(f"\n❌ 测试失败!")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        print("🧪 运行测试模式...")
        asyncio.run(test_single_download())
    else:
        print("🚀 开始批量下载...")
        asyncio.run(batch_download_with_session())
