import asyncio
import re
import os
import random
import aiohttp
import aiofiles
from datetime import datetime
from crawl4ai import AsyncWebCrawler
from bs4 import BeautifulSoup
from pypinyin import lazy_pinyin
from db_utils import db_utils

# 存放 PDF 的目录
DOWNLOAD_DIR = "./gov_reports"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

async def download_pdf(session, url, filename, semaphore, max_retries=3):
    """异步下载 PDF 的函数"""
    # 检查文件是否已存在
    filepath = os.path.join(DOWNLOAD_DIR, filename)
    if os.path.exists(filepath):
        file_size = os.path.getsize(filepath)
        print(f"⏭️ 文件已存在 ({file_size} bytes)，跳过下载: {filename}")
        return True
    
    async with semaphore:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Referer': 'https://fec.mofcom.gov.cn/article/gbdqzn/index.shtml',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'same-origin',
            'Cache-Control': 'max-age=0',
        }
        
        for attempt in range(max_retries):
            try:
                # 添加随机延迟，避免被检测为爬虫
                if attempt > 0:
                    delay = random.uniform(2, 5)
                    print(f"⏳ 等待 {delay:.1f} 秒后重试...")
                    await asyncio.sleep(delay)
                
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=60, connect=30)) as response:
                    if response.status == 200:
                        async with aiofiles.open(filepath, mode='wb') as f:
                            await f.write(await response.read())
                        print(f"✅ 下载成功: {filename}")
                        
                        # 数据入库
                        spider_data = {
                            'title': filename[:-4],  # 去掉.pdf后缀
                            'date': datetime.now().date(),
                            'url': url,
                            'category': '商务部国别指南',
                            'secondary_category': 'PDF文档',
                            'page_no': 1,
                            'content_plain': '',
                            'content_rich': '',
                            'status': 0,
                            'remark': '',
                            'pdf_filename': filename,
                            'pdf_path': filepath,
                            'create_by': 'spider',
                            'create_time': datetime.now()
                        }
                        
                        if db_utils.insert_spider_data(spider_data):
                            print(f"✅ 数据入库成功: {filename}")
                        else:
                            print(f"❌ 数据入库失败: {filename}")
                        
                        return True
                    else:
                        print(f"❌ 下载失败 ({response.status}): {url}")
                        return False
            except asyncio.TimeoutError:
                print(f"⚠️ 超时 ({attempt + 1}/{max_retries}): {url}")
                if attempt < max_retries - 1:
                    delay = random.uniform(3, 6)
                    await asyncio.sleep(delay)
            except Exception as e:
                print(f"⚠️ 出错 ({attempt + 1}/{max_retries}): {e} - {url}")
                if attempt < max_retries - 1:
                    delay = random.uniform(3, 6)
                    await asyncio.sleep(delay)
        return False

async def main():
    # 示例：图片里的商务部国别指南页面
    target_url = "https://fec.mofcom.gov.cn/article/gbdqzn/index.shtml"
    
    # 1. 使用 Crawl4AI 渲染页面并提取所有链接
    print(f"🕵️ 正在分析页面: {target_url}")
    async with AsyncWebCrawler(verbose=False) as crawler:
        result = await crawler.arun(url=target_url)
        
        # 检查 Crawl4AI 的 result 对象
        print(f"📋 Result 对象属性: {dir(result)}")
        
        # 尝试获取页面内容
        page_content = ""
        if hasattr(result, '_results'):
            print(f"📋 _results 属性类型: {type(result._results)}")
            print(f"📋 _results 内容: {result._results}")
        
        # 检查是否有其他方式获取页面内容
        if hasattr(result, 'text'):
            page_content = result.text
        elif hasattr(result, 'html'):
            page_content = result.html
        
        print(f"📋 页面内容长度: {len(page_content)}")
        
        # 从页面内容中提取所有span元素并转换为拼音
        country_pinyin_list = []
        if page_content:
            soup = BeautifulSoup(page_content, 'html.parser')
            
            # 搜索所有span元素
            all_spans = soup.find_all('span')
            print(f"📋 页面中共有 {len(all_spans)} 个span元素")
            
            # 遍历所有span元素，提取有id的span
            for span in all_spans:
                span_id = span.get('id')
                if span_id:
                    # 检查父元素是否是<a>标签
                    parent = span.parent
                    if parent and parent.name == 'a':
                        # 获取父元素的文本（中文国家/地区名称）
                        parent_text = parent.text.strip()
                        
                        # 跳过空文本或过短的文本
                        if parent_text and len(parent_text) >= 2:
                            # 直接使用span的id作为拼音
                            pinyin_text = span_id
                            
                            print(f"📋 找到span id='{span_id}', 父元素文本: '{parent_text}', 拼音: '{pinyin_text}'")
                            
                            # 添加到列表
                            country_pinyin_list.append({
                                'chinese': parent_text,
                                'pinyin': pinyin_text,
                                'span_id': span_id
                            })
            
            print(f"✅ 共找到 {len(country_pinyin_list)} 个国家/地区")
        
        # 如果没有找到任何span元素，给出提示
        if not country_pinyin_list:
            print("⚠️ 未找到任何有效的span元素，无法自动提取PDF链接")
            return
        
        # 我们过滤出 .pdf 结尾的链接
        pdf_links = []
        
        # 检查 result.links 的类型并处理
        if isinstance(result.links, dict):
            # 合并内部和外部链接列表
            all_links = result.links.get('internal', []) + result.links.get('external', [])
            
            for link_dict in all_links:
                # 从字典中获取 href
                href = link_dict.get('href', '')
                text = link_dict.get('text', '')
                
                # 这里的判断逻辑可以根据实际情况调整，比如有些是 .PDF 或带有参数
                if href and href.lower().endswith('.pdf'):
                    # 处理相对路径
                    if not href.startswith('http'):
                        # 简单拼接，实际可能需要 urljoin
                        base_url = "https://fec.mofcom.gov.cn" 
                        href = base_url + href if href.startswith('/') else f"{base_url}/{href}"
                    
                    # 优先使用链接文本作为文件名，如果没有则使用 URL 的一部分
                    name = text.strip() or href.split('/')[-1]
                    # 清洗文件名中的非法字符和可能的参数
                    name = re.sub(r'[\\/*?:"<>|]', "", name)
                    # 确保文件名以 .pdf 结尾
                    if not name.lower().endswith('.pdf'):
                        name += ".pdf"
                    pdf_links.append((href, name))
        else:
            print("⚠️ 无法识别的链接格式")

        # 根据提取的国家/地区拼音列表，批量生成PDF下载链接
        for country_info in country_pinyin_list:
            pinyin = country_info['pinyin']
            chinese = country_info['chinese']
            
            # 拼接PDF URL
            pdf_url = f"http://www.mofcom.gov.cn/dl/gbdqzn/upload/{pinyin}.pdf"
            # 生成文件名（使用中文国家/地区名称）
            pdf_filename = f"{chinese}.pdf"
            # 添加到下载列表
            pdf_links.append((pdf_url, pdf_filename))
            print(f"🔍 添加 PDF 到下载列表: {pdf_url} -> {pdf_filename}")
    
    # 预处理：检查文件存在状态
    print(f"🔍 发现 {len(pdf_links)} 个 PDF 文件")
    
    # 过滤出需要下载的文件（不存在的）
    files_to_download = []
    existing_files = []
    
    for url, name in pdf_links:
        filepath = os.path.join(DOWNLOAD_DIR, name)
        if not os.path.exists(filepath):
            files_to_download.append((url, name))
        else:
            file_size = os.path.getsize(filepath)
            existing_files.append((name, file_size))
    
    print(f"📁 已存在 {len(existing_files)} 个文件，需要下载 {len(files_to_download)} 个文件")
    
    if existing_files:
        print("\n已存在的文件:")
        for name, size in existing_files[:10]:  # 只显示前10个
            print(f"  ⏭️ {name} ({size} bytes)")
        if len(existing_files) > 10:
            print(f"  ... 等{len(existing_files) - 10}个文件")
    
    if not files_to_download:
        print("\n✅ 所有文件都已存在，无需下载")
        return
    
    print(f"\n🔍 准备下载 {len(files_to_download)} 个文件...")

    # 2. 使用 aiohttp 串行下载 (避免被拦截)
    # 创建信号量，限制并发请求数量为1（串行下载）
    semaphore = asyncio.Semaphore(1)
    
    async with aiohttp.ClientSession() as session:
        success_count = 0
        fail_count = 0
        
        for idx, (url, name) in enumerate(files_to_download, 1):
            print(f"\n📥 [{idx}/{len(files_to_download)}] 正在下载: {name}")
            result = await download_pdf(session, url, name, semaphore)
            
            if result:
                success_count += 1
            else:
                fail_count += 1
                
                # 尝试拼音推测
                if 'upload/' in url:
                    # 提取中文国家名称
                    chinese_name = name[:-4]  # 移除 .pdf 后缀
                    
                    # 生成不同的拼音格式
                    pinyin_variations = []
                    
                    # 标准拼音
                    standard_pinyin = ''.join(lazy_pinyin(chinese_name))
                    pinyin_variations.append(standard_pinyin)
                    
                    # 尝试简化拼音（去掉中间部分）
                    if len(standard_pinyin) > 8:
                        # 比如 乌兹别克斯坦 -> wuzibieke
                        simplified = standard_pinyin[:4] + standard_pinyin[-4:]
                        pinyin_variations.append(simplified)
                        
                        # 尝试更短的版本
                        very_simplified = standard_pinyin[:3] + standard_pinyin[-3:]
                        pinyin_variations.append(very_simplified)
                    
                    # 尝试不同的拼音格式
                    print(f"🔍 尝试拼音推测: {chinese_name}")
                    
                    for variation in pinyin_variations:
                        if variation != standard_pinyin:  # 跳过已经尝试过的标准拼音
                            # 构造新的URL
                            new_url = f"http://www.mofcom.gov.cn/dl/gbdqzn/upload/{variation}.pdf"
                            print(f"  尝试: {new_url}")
                            
                            # 下载
                            new_result = await download_pdf(session, new_url, name, semaphore)
                            
                            if new_result:
                                success_count += 1
                                fail_count -= 1  # 减去之前的失败计数
                                print(f"✅ 拼音推测成功!")
                                break
        
            # 每次下载后添加随机延迟，避免被检测为爬虫
            if idx < len(files_to_download):
                delay = random.uniform(3, 8)
                print(f"⏳ 等待 {delay:.1f} 秒后继续...")
                await asyncio.sleep(delay)
        
        print(f"\n📊 下载完成: 成功 {success_count} 个, 失败 {fail_count} 个")
        print(f"📁 总计: 已存在 {len(existing_files)} 个, 新下载 {success_count} 个, 失败 {fail_count} 个")

if __name__ == "__main__":
    asyncio.run(main())