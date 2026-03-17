# 导入所需的库
import requests
from bs4 import BeautifulSoup
import csv
import time
import re

# 定义爬取函数
def scrape_papers(url):
    """
    从指定的 OpenReview 论文列表 URL 爬取论文信息（标题、作者、摘要）。
    
    参数:
    url (str): 目标 OpenReview 论文列表页面的URL。
    
    返回:
    list: 包含论文信息的字典列表。
    """
    papers_data = []
    headers = {
        # 模拟浏览器用户代理，避免被网站拦截
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    print(f"开始爬取URL: {url}")
    try:
        # 发送HTTP GET请求
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status() # 检查请求是否成功

    except requests.exceptions.RequestException as e:
        print(f"请求失败: {e}")
        return papers_data

    # 使用BeautifulSoup解析HTML内容
    soup = BeautifulSoup(response.text, 'html.parser')

    # --- 核心解析逻辑: 针对 OpenReview 网站结构进行修改 ---
    # OpenReview 的论文条目通常在 class 为 'note_content' 或 'note_row' 的容器中。
    # 我们尝试查找主要的论文内容容器。
    paper_containers = soup.find_all('div', class_='note_content') 
    
    if not paper_containers:
        # 尝试查找包含论文条目的 li 标签
        paper_containers = soup.find_all('li', class_='note_row') 

    if not paper_containers:
        print("未找到论文容器。请检查目标网站的HTML结构是否匹配选择器。")
        return papers_data

    for i, container in enumerate(paper_containers):
        print(f"正在处理第 {i + 1} 篇论文...")
        
        # 1. 提取标题 (OpenReview 标题通常在 h4.note_content_title 标签内)
        # 查找 h4 标签，并确保它包含链接
        title_tag = container.find('h4', class_='note_content_title')
        if title_tag and title_tag.a:
            title = title_tag.a.get_text(strip=True)
        else:
            title = "N/A"

        # 2. 提取作者 (OpenReview 作者通常在 div.note-authors 标签内)
        authors_tag = container.find('div', class_='note-authors')
        authors = authors_tag.get_text(strip=True).replace('\n', ', ') if authors_tag else "N/A"
        # 简单清理作者列表中的多余空格或换行
        authors = re.sub(r'\s{2,}', ' ', authors).strip()

        # 3. 提取摘要 (OpenReview 列表页通常不直接显示完整摘要，或者摘要在特定标签内)
        # 尝试查找列表页中可能出现的摘要标签，如果没有，则标记为需要二次请求。
        abstract_tag = container.find('span', class_='note_abstract') or container.find('p', class_='note_abstract')
        if abstract_tag:
            abstract = abstract_tag.get_text(strip=True)
        else:
            abstract = "摘要可能需要进入论文详情页获取，列表页中未找到。"
        
        # 提示: 如果摘要需要点击链接进入二级页面才能获取，则需要在此处添加二次请求逻辑

        papers_data.append({
            '标题': title,
            '作者': authors,
            '摘要': abstract
        })

        # 暂停 0.1 秒，遵守爬虫礼仪，避免给目标网站造成压力
        time.sleep(0.1) 

    return papers_data

def save_to_csv(data, filename):
    """
    将论文数据保存到CSV文件。
    """
    if not data:
        print("没有数据可供保存。")
        return
        
    print(f"\n正在保存 {len(data)} 条数据到 {filename}...")
    keys = data[0].keys()
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as output_file:
            dict_writer = csv.DictWriter(output_file, fieldnames=keys)
            dict_writer.writeheader()
            dict_writer.writerows(data)
        print("数据保存成功。")
    except Exception as e:
        print(f"保存CSV文件失败: {e}")

# 主执行块
if __name__ == "__main__":
    # --- 替换为您希望爬取的AI顶会论文列表页URL ---
    # 这里的URL已替换为 OpenReview 风格的演示地址。
    # 例子: 'https://openreview.net/group?id=ICLR/2024/Conference/Accepted_Papers'
    TARGET_URL = 'https://openreview.net/group?id=ICLR.cc/2026/Conference#tab-active-submissions' 
    OUTPUT_FILE = 'ai_conference_papers.csv'

    print("--- AI 顶会论文爬虫启动 ---")
    print("注意: 目标已设置为 OpenReview 结构。请务必将 TARGET_URL 替换为实际的论文列表页URL。")
    
    # 开始爬取
    scraped_data = scrape_papers(TARGET_URL)
    
    # 保存结果
    save_to_csv(scraped_data, OUTPUT_FILE)
    
    print("--- 爬虫任务完成 ---")