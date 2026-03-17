import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
BASE_OUT_DIR = ROOT / "evaluation_examples" / "examples"


# Each entry: (id, instruction)
TASKS = [
    # 1–20 文档处理
    (
        "doc_word_stats",
        "递归处理/home/user/Documents/下所有.docx文件，提取正文文本并统计单词数、段落数，结果保存为/home/user/OSWorld/word_stats.csv。"
    ),
    (
        "pdf_confidential_footer",
        "从/home/user/Downloads/中找出所有包含\"confidential\"字样的PDF文件，提取其页脚信息，合并到/home/user/OSWorld/confidential_summary.odt。"
    ),
    (
        "logs_split_and_compress",
        "将/home/user/Logs/下所有日志文件按日期分割（格式：app_YYYYMMDD.log），将2023年1月1日后的日志按天压缩，生成压缩包列表到/home/user/OSWorld/log_manifest.txt。"
    ),
    (
        "sales_quarter_summary",
        "读取/home/user/OSWorld/sales_data.xlsx，计算每个产品的季度销售额（按quarter列分组），若季度销售额低于1000则标记为\"低风险\"，结果保存回/home/user/OSWorld/sales_data_quarter.xlsx。"
    ),
    (
        "image_archive_move",
        "遍历/home/user/Images/下所有图片，将文件名含_original或_backup的文件移至/home/user/Archives/，记录操作日志到/home/user/OSWorld/image_archive.log。"
    ),
    (
        "user_activity_report",
        "从/home/user/OSWorld/user_activity.log中提取所有登录事件（格式：[timestamp] LOGIN success），统计每日登录次数，生成折线图并嵌入/home/user/OSWorld/activity_report.odt。"
    ),
    (
        "xlsx_merge_skip_empty",
        "合并/home/user/Reports/下所有.xlsx文件，自动跳过空工作表，记录跳过数量到/home/user/OSWorld/merge_log.txt。"
    ),
    (
        "etc_security_audit",
        "检查/etc/下所有配置文件，找出包含password或secret的行，输出文件路径、行号、内容到/home/user/OSWorld/security_audit.csv。"
    ),
    (
        "inventory_low_stock",
        "从/home/user/OSWorld/inventory.csv中筛选库存量低于10的条目，生成采购申请模板purchase_request_{id}.odt（含产品ID、当前库存、建议采购量），保存到/home/user/OSWorld/purchase_requests/。"
    ),
    (
        "txt_convert_utf8",
        "统一转换/home/user/Documents/下所有.txt文件的编码为UTF-8，跳过无法转换的文件，记录失败列表到/home/user/OSWorld/convert_failed.txt。"
    ),
    (
        "email_domain_stats",
        "从/home/user/OSWorld/email_list.csv中提取邮箱地址，按域名分组（如@gmail.com），统计每个域名的邮箱数量，结果写入/home/user/OSWorld/email_domain_stats.csv。"
    ),
    (
        "py_code_metrics",
        "递归统计/home/user/Projects/下所有.py文件的代码行数（忽略注释和空行），生成/home/user/OSWorld/code_metrics.csv。"
    ),
    (
        "photo_thumbnails",
        "生成/home/user/Photos/中所有图片的缩略图列表，格式：filename:thumbnail_path，缩略图保存到/home/user/OSWorld/thumbnails/，列表写入/home/user/OSWorld/thumbnails_index.txt。"
    ),
    (
        "error_summary_xlsx",
        "从/home/user/OSWorld/log_analysis.txt中提取所有ERROR行，按错误类型分组，生成统计表格/home/user/OSWorld/error_summary.xlsx。"
    ),
    (
        "odt_to_pdf_batch",
        "将/home/user/Documents/下所有.odt文件转换为PDF，文件名添加_converted后缀，失败文件记录到/home/user/OSWorld/odt_convert_failed.log。"
    ),
    (
        "config_ports_check",
        "读取/home/user/OSWorld/config.yaml，提取所有port字段，检查是否在80,443,8080范围内，输出无效端口列表到/home/user/OSWorld/invalid_ports.txt。"
    ),
    (
        "music_rename",
        "重命名/home/user/Music/下所有文件：将Artist - Title.mp3格式改为Title_Artist.mp3。"
    ),
    (
        "web_traffic_chart",
        "从/home/user/OSWorld/web_traffic.log中提取URL路径（如/index.html），统计每个路径的访问量，生成饼图并嵌入/home/user/OSWorld/web_traffic_report.odt。"
    ),
    (
        "excel_unfinished_cells",
        "检查/home/user/Documents/下所有.xlsx文件，找出包含\"未完成\"字样的单元格，记录文件名和单元格坐标到/home/user/OSWorld/unfinished_cells.csv。"
    ),
    (
        "backup_unzip",
        "解压/home/user/Backup/中所有.zip文件到对应子目录（如backup_20231001.zip解压到/home/user/Backup/20231001/），记录结果到/home/user/OSWorld/backup_unzip_log.txt。"
    ),
    # 21–40 网页操作
    (
        "web_content_from_urls",
        "从/home/user/urls.txt中读取100个URL，抓取页面标题和正文摘要，存入/home/user/OSWorld/web_content.csv。"
    ),
    (
        "web_login_download",
        "模拟登录到https://example.com/login，用/home/user/OSWorld/credentials.txt中的账号密码下载登录后页面，保存到/home/user/OSWorld/loggedin_page.html。"
    ),
    (
        "github_trends",
        "抓取GitHub趋势榜前100项目，提取名称、Star数、语言，生成/home/user/OSWorld/github_trends.csv。"
    ),
    (
        "google_search_results",
        "从Google搜索结果页(\"AI trends 2024\")抓取前50条有效链接和摘要，存入/home/user/OSWorld/search_results.xlsx。"
    ),
    (
        "ecommerce_product_catalog",
        "抓取某电商网站产品列表，提取价格、评分、库存状态，生成/home/user/OSWorld/product_catalog.xlsx。"
    ),
    (
        "html_links_collect",
        "扫描/home/user/Downloads/下所有HTML文件，提取所有超链接，去重后保存到/home/user/OSWorld/all_links.txt。"
    ),
    (
        "weather_api_summary",
        "调用天气API获取10个城市的实时预报，生成/home/user/OSWorld/weather_summary.xlsx。"
    ),
    (
        "forum_latest_posts",
        "抓取技术论坛最新100个帖子标题和发布时间，按时间倒序排序，保存到/home/user/OSWorld/forum_latest_posts.csv。"
    ),
    (
        "pdf_links_extract",
        "从/home/user/OSWorld/report.pdf中提取所有URL，生成/home/user/OSWorld/paper_links.csv。"
    ),
    (
        "form_test_combinations",
        "测试不同输入组合提交表单到https://example.com/contact.us，记录响应状态码到/home/user/OSWorld/form_test.log。"
    ),
    (
        "rss_articles",
        "从博客RSS源(https://blog.example.com/feed)提取所有文章标题和发布日期，生成/home/user/OSWorld/rss_articles.xlsx。"
    ),
    (
        "news_image_download",
        "抓取新闻网站图片URL，批量下载并保存到/home/user/OSWorld/images/目录（文件名：img_{timestamp}.jpg）。"
    ),
    (
        "sitemap_dead_links",
        "分析/home/user/OSWorld/sitemap.xml，提取所有页面URL，检查404错误并生成/home/user/OSWorld/dead_links.txt。"
    ),
    (
        "hashtag_analysis",
        "从社交媒体API抓取指定话题推文，统计词频生成/home/user/OSWorld/hashtag_analysis.xlsx。"
    ),
    (
        "web_table_to_excel",
        "从网页表格中提取数据，清洗后导入Excel（处理合并单元格），结果保存为/home/user/OSWorld/web_table.xlsx。"
    ),
    (
        "blog_index",
        "抓取所有/blog/页面的标题，生成带链接的导航列表/home/user/OSWorld/blog_index.html。"
    ),
    (
        "url_response_times",
        "对100个URL运行响应时间测试，记录到/home/user/OSWorld/response_times.csv。"
    ),
    (
        "pdf_tables_to_csv",
        "从/home/user/OSWorld/tables.pdf中提取所有表格数据，转换为CSV格式保存到/home/user/OSWorld/pdf_tables.csv。"
    ),
    (
        "docs_broken_links",
        "抓取所有/docs/页面的链接，生成死链报告/home/user/OSWorld/broken_links.csv。"
    ),
    (
        "web_email_extract",
        "从网页中提取所有邮箱地址，存入/home/user/OSWorld/email_list.csv（过滤无效格式）。"
    ),
    # 41–60 系统监控
    (
        "cpu_usage_monitor",
        "每5秒记录CPU使用率，持续10分钟，生成/home/user/OSWorld/cpu_usage.csv。"
    ),
    (
        "syslog_failed_logins",
        "分析/var/log/syslog，提取所有failed登录尝试，生成/home/user/OSWorld/failed_logins.txt（含IP和时间）。"
    ),
    (
        "disk_io_monitor",
        "监控磁盘I/O（iostat -x 1 60），每秒记录，生成/home/user/OSWorld/disk_io.csv。"
    ),
    (
        "apache_url_traffic",
        "从/var/log/apache2/access.log提取访问量，按URL分组统计，存入/home/user/OSWorld/url_traffic.xlsx。"
    ),
    (
        "ssh_ip_stats",
        "分析/var/log/auth.log，统计SSH登录IP频次，生成/home/user/OSWorld/ssh_ips.xlsx。"
    ),
    (
        "memory_usage_list",
        "检查系统进程占用内存，排序后保存到/home/user/OSWorld/memory_usage.txt（格式：PID,Process,Memory）。"
    ),
    (
        "service_startup_times",
        "从系统日志中提取所有服务启动时间，生成/home/user/OSWorld/service_startup.csv。"
    ),
    (
        "daily_system_report",
        "生成每日系统状态报告（CPU、内存、磁盘），自动保存为/home/user/OSWorld/daily_report_{date}.odt。"
    ),
    (
        "cron_validate",
        "检查/etc/cron.d/中的定时任务，验证是否有效（检查路径是否存在），输出到/home/user/OSWorld/cron_validate.txt。"
    ),
    (
        "port_scan",
        "监控开放端口（netstat -tuln），记录到/home/user/OSWorld/port_scan.csv（格式：Port,Service）。"
    ),
    (
        "nginx_404_report",
        "分析/var/log/nginx/error.log，统计404错误URL，生成/home/user/OSWorld/404_report.xlsx。"
    ),
    (
        "boot_time_report",
        "生成系统启动时间报告（dmesg | grep -i \"time\"），保存到/home/user/OSWorld/boot_time_report.txt。"
    ),
    (
        "anomaly_process_start",
        "检查系统日志中异常进程启动（如/tmp/目录运行程序），标记到/home/user/OSWorld/anomaly.log。"
    ),
    (
        "login_events",
        "监控所有用户登录事件，按时间排序，存入/home/user/OSWorld/login_events.csv。"
    ),
    (
        "hardware_errors",
        "从/var/log/dmesg提取硬件错误，生成/home/user/OSWorld/hardware_errors.txt。"
    ),
    (
        "system_metrics_chart",
        "生成CPU/内存使用趋势图，嵌入/home/user/OSWorld/system_metrics.odt。"
    ),
    (
        "fs_errors",
        "检查文件系统错误（dmesg | grep error），统计错误类型到/home/user/OSWorld/fs_errors.csv。"
    ),
    (
        "utc_timestamps",
        "从日志中提取所有时间戳，转换为UTC格式到/home/user/OSWorld/utc_timestamps.txt。"
    ),
    (
        "network_usage",
        "监控网络接口流量（ifstat -t 1 60），生成/home/user/OSWorld/network_usage.csv。"
    ),
    (
        "oom_report",
        "检查系统日志中\"out of memory\"错误，生成/home/user/OSWorld/oom_report.xlsx。"
    ),
    # 61–80 数据清洗
    (
        "annual_data_merge",
        "合并/data/下12个月的CSV文件，按日期排序，生成/home/user/OSWorld/annual_data.csv（自动跳过表头重复）。"
    ),
    (
        "json_to_excel",
        "将/home/user/OSWorld/data.json数据转换为Excel，处理嵌套字段（如address.city），保存为/home/user/OSWorld/data.xlsx。"
    ),
    (
        "xml_to_csv",
        "从/home/user/OSWorld/inventory.xml中提取数据，导入到CSV（处理标签嵌套），结果保存为/home/user/OSWorld/inventory.csv。"
    ),
    (
        "csv_clean_dates",
        "清洗/home/user/OSWorld/raw_data.csv数据：删除空行、标准化日期格式（MM/DD/YYYY → YYYY-MM-DD），输出到/home/user/OSWorld/clean_data.csv。"
    ),
    (
        "excel_to_json_with_meta",
        "将/home/user/OSWorld/table.xlsx数据导出为JSON（含元数据如列名、类型），保存到/home/user/OSWorld/table.json。"
    ),
    (
        "merge_sheet1",
        "合并多个Excel文件的特定工作表（如所有Sheet1），生成/home/user/OSWorld/merged.xlsx。"
    ),
    (
        "dates_format_convert",
        "转换/home/user/OSWorld/dates.csv中日期格式（MM/DD/YYYY → YYYY-MM-DD），存入/home/user/OSWorld/formatted_dates.xlsx。"
    ),
    (
        "csv_select_columns",
        "从/home/user/OSWorld/products.csv中提取特定列（如name,price），生成/home/user/OSWorld/products_simple.csv。"
    ),
    (
        "text_to_numeric",
        "将/home/user/OSWorld/text_numbers.csv中的文本数据（如\"100\"）转换为数字（100 → 100.0），存入/home/user/OSWorld/numeric_data.csv。"
    ),
    (
        "id_uniqueness_check",
        "检查/home/user/OSWorld/data_ids.csv数据一致性（如ID唯一性），标记重复ID到/home/user/OSWorld/duplicates.csv。"
    ),
    (
        "data_dictionary",
        "生成/home/user/OSWorld/source_data.csv的数据字典（列名、类型、描述），保存到/home/user/OSWorld/data_dictionary.xlsx。"
    ),
    (
        "multi_source_merge",
        "合并不同来源数据（CSV + Excel），自动匹配列名，结果保存为/home/user/OSWorld/merged_multi_source.xlsx。"
    ),
    (
        "csv_encoding_fix",
        "处理/home/user/OSWorld/dirty.csv编码问题（如latin1 → UTF-8），存入/home/user/OSWorld/cleaned_data.csv。"
    ),
    (
        "json_array_to_table",
        "从/home/user/OSWorld/tags.json中提取数组（如tags），转换为表格（每行一个标签），保存到/home/user/OSWorld/tags_table.csv。"
    ),
    (
        "data_stats_summary",
        "生成/home/user/OSWorld/numeric.csv数据摘要统计（均值、中位数、标准差）到/home/user/OSWorld/stats.xlsx。"
    ),
    (
        "excel_to_python_dict",
        "将/home/user/OSWorld/config_table.xlsx数据转换为Python字典结构，结果保存为/home/user/OSWorld/config_table.json。"
    ),
    (
        "geo_links",
        "从/home/user/OSWorld/locations.csv中提取地理坐标（lat,lon），生成Google Maps链接列表到/home/user/OSWorld/geo_links.csv。"
    ),
    (
        "phone_clean",
        "清洗/home/user/OSWorld/phones.csv电话号码格式（如(123) 456-7890 → 1234567890），存入/home/user/OSWorld/cleaned_phones.csv。"
    ),
    (
        "high_sales_filter",
        "按条件筛选/home/user/OSWorld/sales.csv数据（如销售额>5000），生成/home/user/OSWorld/high_sales.xlsx。"
    ),
    (
        "data_visuals_pptx",
        "生成/home/user/OSWorld/data.csv的数据可视化（柱状图、饼图）到/home/user/OSWorld/data_visuals.pptx。"
    ),
    # 81–100 软件交互
    (
        "docx_to_pdf_reports",
        "将/home/user/Reports/下所有.docx转换为PDF，文件名添加_pdf后缀。"
    ),
    (
        "libreoffice_rename_odt_pdf",
        "批量重命名LibreOffice文档：将/home/user/Reports/下Report_2023.odt改为Report_2023.pdf。"
    ),
    (
        "excel_to_word_report",
        "从/home/user/OSWorld/data.xlsx提取数据，自动生成Word报告（含标题、表格、图表），保存到/home/user/OSWorld/data_report.odt。"
    ),
    (
        "ppt_add_footer_date_name",
        "为/home/user/OSWorld/slides.pptx的所有幻灯片添加页脚：当前日期和文件名。"
    ),
    (
        "word_set_margins",
        "批量设置/home/user/Documents/下Word文档页边距为1英寸。"
    ),
    (
        "excel_to_ppt_charts",
        "将/home/user/OSWorld/data.xlsx数据转换为PPT图表，每行数据生成一页幻灯片，保存到/home/user/OSWorld/data_charts.pptx。"
    ),
    (
        "pdf_to_word_text",
        "从/home/user/OSWorld/source.pdf提取文本，插入到Word文档/home/user/OSWorld/pdf_text.odt（处理PDF文本结构）。"
    ),
    (
        "ppt_add_master_logo",
        "为/home/user/OSWorld/presentation.pptx添加默认母版（公司logo），确保新建幻灯片自动包含。"
    ),
    (
        "excel_font_arial",
        "批量修改/home/user/Documents/下Excel单元格字体为Arial。"
    ),
    (
        "excel_conditional_format",
        "为/home/user/OSWorld/finance.xlsx工作表设置条件格式（数值>1000高亮绿色）。"
    ),
    (
        "csv_to_excel_chart",
        "将/home/user/OSWorld/chart_data.csv导入Excel，自动生成柱状图，保存为/home/user/OSWorld/chart_report.xlsx。"
    ),
    (
        "word_extract_images",
        "从Word文档/home/user/OSWorld/doc_with_images.odt提取所有图片，保存到/home/user/OSWorld/images/目录（文件名：doc_{image}.png）。"
    ),
    (
        "word_compress",
        "批量压缩/home/user/Documents/下Word文档（减少文件大小），输出压缩前后大小到/home/user/OSWorld/word_compress_report.csv。"
    ),
    (
        "pdf_add_watermark",
        "为/home/user/OSWorld/source.pdf添加水印\"CONFIDENTIAL\"，保存为/home/user/OSWorld/source_watermarked.pdf。"
    ),
    (
        "ppt_text_summary",
        "从/home/user/OSWorld/slides.pptx中提取所有文本，生成摘要报告/home/user/OSWorld/slide_summary.txt。"
    ),
    (
        "excel_protect_sheet",
        "为/home/user/OSWorld/protected.xlsx工作表设置密码保护（密码保存在/home/user/OSWorld/protected_pwd.txt）。"
    ),
    (
        "word_to_markdown",
        "将/home/user/OSWorld/source.odt转换为Markdown格式（保留标题/列表结构），保存为/home/user/OSWorld/source.md。"
    ),
    (
        "excel_chart_to_word",
        "从/home/user/OSWorld/chart_source.xlsx生成图表，自动嵌入到Word文档/home/user/OSWorld/chart_report.odt。"
    ),
    (
        "word_spellcheck",
        "批量检查/home/user/Documents/下Word文档拼写错误，生成/home/user/OSWorld/spellcheck_report.txt。"
    ),
    (
        "add_page_numbers",
        "为/home/user/Documents/下所有文档添加页码（格式：第X页）。"
    ),
]


def make_task_json(task_id: str, instruction: str) -> dict:
    return {
        "id": task_id,
        "snapshot": "chrome",
        "instruction": instruction,
        "source": "mcp_demo",
        "config": [
            {
                "type": "upload_file",
                "parameters": {
                    "files": [
                        {
                            "local_path": "mcp_server/loader.py",
                            "path": "/home/user/OSWorld/mcp_server/loader.py",
                        },
                        {
                            "local_path": "mcp_server/servers/bash_server.py",
                            "path": "/home/user/OSWorld/mcp_server/servers/bash_server.py",
                        },
                        {
                            "local_path": "mcp_server/servers/edit_server.py",
                            "path": "/home/user/OSWorld/mcp_server/servers/edit_server.py",
                        },
                        {
                            "local_path": "mcp_server/registry.json",
                            "path": "/home/user/OSWorld/mcp_server/registry.json",
                        },
                    ]
                },
            }
        ],
        "trajectory": f"trajectories/{task_id}",
        "related_apps": ["chrome"],
        "evaluator": {
            "func": "",
            "result": {},
            "expected": [],
            "options": {},
            "postconfig": [],
        },
        "proxy": False,
        "fixed_ip": False,
        "possibility_of_env_change": "low",
    }


def category_dir_for_index(idx: int) -> Path:
    """
    Map 1-100 index to one of five category folders:
      1-20   -> mcp_docs
      21-40  -> mcp_web
      41-60  -> mcp_monitor
      61-80  -> mcp_data
      81-100 -> mcp_software
    """
    if 1 <= idx <= 20:
        name = "mcp_docs"
    elif 21 <= idx <= 40:
        name = "mcp_web"
    elif 41 <= idx <= 60:
        name = "mcp_monitor"
    elif 61 <= idx <= 80:
        name = "mcp_data"
    else:
        name = "mcp_software"
    return BASE_OUT_DIR / name


def main() -> None:
    for idx, (task_id, instruction) in enumerate(TASKS, start=1):
        out_dir = category_dir_for_index(idx)
        out_dir.mkdir(parents=True, exist_ok=True)
        data = make_task_json(task_id, instruction)
        out_path = out_dir / f"{task_id}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()


