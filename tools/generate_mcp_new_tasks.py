import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
BASE_OUT = ROOT / "evaluation_examples" / "examples"


MCP_FILES = [
    {"local_path": "mcp_server/loader.py", "path": "/home/user/OSWorld/mcp_server/loader.py"},
    {"local_path": "mcp_server/servers/bash_server.py", "path": "/home/user/OSWorld/mcp_server/servers/bash_server.py"},
    {"local_path": "mcp_server/servers/edit_server.py", "path": "/home/user/OSWorld/mcp_server/servers/edit_server.py"},
    {"local_path": "mcp_server/registry.json", "path": "/home/user/OSWorld/mcp_server/registry.json"},
]


TASKS = [
    # HR & Recruitment
    ("mcp_hr", "hr_resume_filter", "我在 /home/user/Resumes/ 放了 500 份简历，帮我挑人。我要找熟悉 Python 并且有 5 年以上经验的。你把符合条件的简历都挑出来，放到一个新文件夹里。最好能把简历里这两个关键词标黄，我打开看的时候一眼就能看到。"),
    ("mcp_hr", "hr_candidate_import", "这 100 份简历通过初筛了。帮我把他们的姓名、邮箱、手机号和毕业院校都提取出来，整理成我们招聘系统能识别的 Excel 格式。整理好之后，你登录系统网页，帮我把这个文件导入进去。"),
    ("mcp_hr", "hr_offer_batch", "根据 candidates.xlsx 里的名单和薪资，用咱们的 Word 模板生成 50 份 Offer。生成完之后，你帮我写个脚本检查一下，看看有没有谁的薪资数字格式错了（比如多写了个零）。把有问题的 Offer 单独列出来给我看，没问题的就转成 PDF 准备发。"),
    ("mcp_hr", "hr_interview_schedule", "要安排一个 5 个面试官都参加的群面。你看看他们的日历文件（.ics），找出下周他们都空闲的 3 个时间段。然后帮我草拟一封邮件，把这 3 个时间选项和 Zoom 链接放进去，准备发给候选人。"),
    ("mcp_hr", "hr_offboarding", "resignation_list.csv 里的人今天离职。你去系统设置里把他们的账号禁用了。然后把他们电脑 /home/user/ 目录下的文件全部打包压缩，移到冷备份服务器上去。别一个个弄，写个自动化流程。"),
    ("mcp_hr", "hr_social_security_audit", "财务导出了工资表 payroll.csv，银行发来了流水单 PDF。你帮我核对一下这两个文件里的社保公积金金额。如果有对不上的，在工资表里把那些人标红，再给我出一份差异报告，我得知道差在哪。"),
    ("mcp_hr", "hr_resume_attachments", "我的 Thunderbird 邮箱里堆了 200 封求职邮件，附件名字乱七八糟的。帮我把所有附件简历都下载下来，用‘姓名_岗位_日期’的格式重命名好，放到一个文件夹里给我。"),
    ("mcp_hr", "hr_jobsite_active_contact", "去招聘网站后台看看，把刚才活跃的那 50 个候选人找出来。根据他们是做开发的还是做产品的，用我准备好的不同话术（在 scripts.txt 里），给他们每个人发一条打招呼的消息。"),
    ("mcp_hr", "hr_birthday_cards", "看看 employee_info.xlsx 里这月谁过生日。用咱们的贺卡模板，给他们每个人做一张带名字的电子贺卡。做完之后，帮我把祝福邮件的草稿拟好，附件带上贺卡。"),
    ("mcp_hr", "hr_background_material", "这 10 个候选人要背调。你去搜一下他们的 LinkedIn 和 GitHub 主页，把关键信息截图保存下来。然后把这些截图按人头整理好，插入到我们的 Word 背调报告模板里去。"),

    # Sales & Marketing
    ("mcp_sales", "sales_price_radar", "帮我盯着 Amazon、eBay 和淘宝上这 5 个竞品的动向。抓取它们前 3 页所有商品的价格、销量和评分数据。把数据整理到 Excel 里，再给我画个‘价格-销量’的散点图，我要看看市场行情。"),
    ("mcp_sales", "sales_expo_leads", "这个展会网站上有几百个参展商。帮我把他们的公司名都记下来，然后去地图上查查他们的地址和电话。最后给我一个包含这些信息的 CSV 文件，方便销售去联系。"),
    ("mcp_sales", "sales_cold_email_personalize", "我有 50 个潜在客户的官网列表。我想给他们发邮件套近乎。你帮我写个脚本，抓取他们官网首页的 Slogan，然后在邮件开头引用一下，比如‘看到贵司致力于[Slogan]...’。把这些个性化的邮件草稿准备好。"),
    ("mcp_sales", "sales_social_sentiment", "我们新品发布视频下面的评论太多了，全是表情包。你帮我把那些没营养的水贴过滤掉，把剩下的长评论按好评差评理出来。把差评的内容汇总到一个 Word 文档里，公关部要看。"),
    ("mcp_sales", "sales_inventory_sync", "仓库的 ERP 系统里库存更新了。你帮我把最新的库存数据读取出来，然后同步到我们那三个电商平台的后台去。别让我一个个后台手动改，太慢了。"),
    ("mcp_sales", "sales_businesscard_ocr", "文件夹里那 50 张名片扫描件，你用 OCR 识别一下，把姓名、电话、公司存到 Excel 里。对于那些识别得不确定的、模糊的地方，在 Excel 里标黄，我回头人工对一下。"),
    ("mcp_sales", "sales_contract_diff", "客户发回了 10 份改过的合同。你帮我对比一下原版，看看他们有没有动过‘赔偿金额’或者‘交付日期’这些关键条款。把动过的合同挑出来，放到 Review_Urgent 文件夹里，我优先看。"),
    ("mcp_sales", "sales_ppt_update", "上个月的销售数据在 sales_data.xlsx 里出来了。帮我把 PPT 模板里的那 5 张图表更新一下数据。对了，还要把本月销售冠军的照片（在 /photos/ 里找）放到 PPT 的最后一页表彰一下。"),
    ("mcp_sales", "sales_invoicing_batch", "根据 to_invoice.csv 里的客户和金额，去开票软件里把这几十张发票都开了。开好后导成 PDF，文件名改成客户名字，然后给每个客户准备好发送发票的邮件草稿。"),
    ("mcp_sales", "sales_kol_filter", "这儿有个 200 个博主的名单。你帮我分析一下他们最近 5 条内容的平均点赞数。把那些点赞数大于 1000 的‘真大V’挑出来，截取他们的主页简介，汇总到一个 Word 文档里。"),

    # Finance & Admin
    ("mcp_finance", "fin_invoice_archive", "下载文件夹里那 100 个文件名乱七八糟的 PDF 发票，看着就心烦。帮我识别一下里面的发票号和日期，重命名成‘日期_发票号’的格式，然后按月份整理到不同的子文件夹里。"),
    ("mcp_finance", "fin_bank_reconcile", "我这有银行流水和内部账两个 Excel 表。你帮我用 VLOOKUP 之类的方法对一下账。把那些金额或日期对不上的记录找出来，在内部账的表格里高亮标出来，再给我列个差异清单，我好去查。"),
    ("mcp_finance", "fin_expense_precheck", "这是员工提交的报销单 Excel。你帮我先审一遍，看看有没有晚上 10 点前打车还超过 50 块的。把这些可能违规的记录截图下来，贴到一个 Word 文档里，我发邮件去问他们。"),
    ("mcp_finance", "fin_scan_report_ocr", "老板给了我一份扫描版的 PDF 财务报表，让我做分析。你帮我用 OCR 把它转成 Excel，记得把那些识别错的空格、错位的列都清洗干净，我要的是能直接用公式计算的表格。"),
    ("mcp_finance", "fin_tax_filing_assist", "把这三个月的销售数据汇总一下，算出总收入和进项税。然后你登录税务申报网页（模拟），帮我把这两个数填进去，点击‘预计算’，把算出来的结果截图给我确认一下。"),
    ("mcp_finance", "fin_asset_labels", "根据 assets.csv 里的资产信息，帮我批量生成对应的二维码。然后把这些二维码和资产名称填到我们的 Word 标签模板里，一页排 10 个，排好版我直接打印。"),
    ("mcp_finance", "fin_payment_plan", "文件夹里有 20 份供应商合同。你帮我看看它们的付款账期是多久（比如 30 天结）。结合发票日期，帮我算一下下周需要给哪些供应商付款，生成一张按金额排序的付款计划表。"),
    ("mcp_finance", "fin_payslip_encrypt", "这是这个月的总工资表。你帮我按人头拆分成每个人独立的 Excel 文件。然后用他们身份证后 6 位给每个文件加密。最后准备好分发邮件，别发错了。"),
    ("mcp_finance", "fin_procurement_compare", "公司要买 10 台笔记本。你去 Amazon、Dell 官网和 BestBuy 比比价。把同型号的价格都记下来，截图留底。给我出一份比价 Excel，把最低价给我标绿。"),
    ("mcp_finance", "fin_meeting_room_coord", "这里有一堆会议预定需求。你去日历系统里看看，如果大会议室被占了，就自动看看有没有两个相邻的小会议室空闲，帮他们拆分一下时间段预定上，然后发邮件通知发起人。"),

    # Dev & Ops
    ("mcp_devops", "devops_log_extract", "服务器出了个大问题，日志文件爆到 5GB 了。你帮我用 grep 啥的，把所有 'NullPointerException' 的报错和它前后 5 行的内容都找出来。汇总到一个 TXT 里，我好去 Jira 提单。"),
    ("mcp_devops", "devops_code_refactor", "项目里那个旧的 auth_v1 函数不能用了，得全部替换成 auth_v2，参数要保留。你帮我写个脚本批量替换一下。替换完运行一遍测试，把失败的 Test Case 截图发我。"),
    ("mcp_devops", "devops_db_migration_check", "刚做完数据库迁移，我怕丢数据。你帮我对比一下新旧两个库导出来的 CSV 文件，看看那 100 万行数据是不是完全一样。如果有不一样的，把那几行数据在数据库客户端里查出来给我看。"),
    ("mcp_devops", "devops_deploy_smoke", "去把最新的代码部署到 Staging 服务器上。部署完之后，你帮我打开浏览器访问一下 Staging 页面，检查一下底部的版本号对不对，截个图发到 Slack 群里。"),
    ("mcp_devops", "devops_vuln_scan", "扫描一下 /Projects/ 下面那 10 个项目的 package.json，看看有没有用什么有安全漏洞的包。对比一下 CVE 数据库，给我出一份包含高危漏洞的升级建议报告。"),
    ("mcp_devops", "devops_api_doc_test", "根据后端代码里的注解，帮我生成一份 Swagger/OpenAPI 文档。生成完之后，你用 Postman（模拟 GUI）随便测几个 GET 接口，看看是不是能通，确保文档是可用的。"),
    ("mcp_devops", "devops_branch_cleanup", "Git 仓库里分支太多了。帮我找出那些已经合并过，并且 3 个月都没动静的分支。在 Git 客户端里把它们标记一下，然后把本地和远程的都删了，清理一下环境。"),
    ("mcp_devops", "devops_alarm_analysis", "收到 CPU 99% 的报警了。你上去看看是哪个进程在搞鬼，截个 top 的图。然后把那个进程相关的日志最后 100 行打出来，给我一份分析报告。"),
    ("mcp_devops", "devops_image_compress_upload", "前端项目里那 50 张大图太占带宽了。帮我用工具把它们压缩一下，体积至少减一半。压缩完检查没问题的话，就帮我上传到 S3 存储桶里去。"),
    ("mcp_devops", "devops_slow_query", "最近数据库有点慢。你帮我分析一下 MySQL 的慢查询日志，把执行时间最长的 10 条 SQL 找出来。在 Word 里列出来，顺便把它们的 EXPLAIN 执行计划截图附上，我看看怎么优化。"),

    # Personal / Job Seeker
    ("mcp_personal", "personal_job_apply", "我想找产品经理的工作。你去招聘网站上看看，帮我把前 20 个职位里明确写了‘双休’的挑出来。帮我投递一下简历（模拟点击），然后把投递的公司、职位和时间记录到一个 Excel 里。"),
    ("mcp_personal", "personal_rent_route", "我要租房，预算 5000，离地铁近点。你帮我在租房网上筛选出 5 套符合条件的房子。然后帮我规划一条路线，让我能一次性把这 5 套房都看完，路线图截个屏给我。"),
    ("mcp_personal", "personal_trip_plan", "我计划去京都玩 5 天。你帮我搜一下 Top 10 必去景点。然后根据它们的位置，帮我安排一个合理的行程表，每天在同一个区域玩，别东奔西跑的。顺便把那几天的天气也查好填进去。"),
    ("mcp_personal", "personal_bill_clean", "这是我支付宝和微信的年度账单 CSV。里面好多转账、红包之类的干扰项。你帮我把这些剔除掉，只保留真正的消费。然后按餐饮、交通这些类别统计一下，给我画个年度消费饼图。"),
    ("mcp_personal", "personal_ebook_sort", "我下载的那 200 本电子书文件名乱七八糟的。你帮我根据文件名里的作者信息，给每个作者建个文件夹，把他们的书都归类进去。整理得清清爽爽的。"),
    ("mcp_personal", "personal_photo_archive", "手机里导出来 1000 张照片，太乱了。你帮我读取一下照片里的 GPS 信息，按‘年份/城市’的结构把它们整理到不同的文件夹里。没 GPS 的就放到 ‘Unknown’ 文件夹。"),
    ("mcp_personal", "personal_video_notes", "我下载了个没字幕的英文编程教程。你帮我用 Whisper 把它转成带时间戳的字幕。然后每隔 5 分钟截一张视频的图，把对应的文字和截图合并成一份图文笔记文档给我。"),
    ("mcp_personal", "personal_resell_prepare", "我有 10 件闲置物品要卖。你帮我把它们的照片都加上‘9成新’的水印。然后帮我写 10 段吸引人的商品描述。最后模拟打开二手交易网页，把照片和描述填进去，准备发布。"),
    ("mcp_personal", "personal_document_expiry", "这是我们全家的证件扫描件。你帮我识别一下上面的过期日期。然后去我的日历里设置提醒，在过期前 3 个月和 1 个月分别提醒我一次，省得忘了。"),
    ("mcp_personal", "personal_course_submit", "文件夹里这 10 个 PDF 是我的网课作业。你帮我登录网课平台（模拟），去到对应的 10 个课程单元里，把这些文件分别上传上去。别让我一个个点，太累了。"),

    # Legal
    ("mcp_legal", "legal_clause_audit", "这 50 份合同你帮我过一遍，看看里面有没有‘无条件终止’这种对我们不利的条款。把包含这些条款的页面都找出来，标红高亮，然后截图发给我汇总。"),
    ("mcp_legal", "legal_dossier_index", "这个案件文件夹里文件太多了。你帮我遍历一下所有文件，生成一份带页码索引的 PDF 目录页，放在最前面，方便查阅。"),
    ("mcp_legal", "legal_law_diff", "新版《公司法》出来了。你帮我把它和旧版做个全文对比，生成一份详细的变更对照表，把增加、删除、修改的地方都标清楚。"),
    ("mcp_legal", "legal_anonymize", "这批法院判决书要对外发布，得脱敏。你帮我把里面的当事人姓名都替换成‘某某’，具体的地址都替换成‘xx市’，保护隐私。"),
    ("mcp_legal", "legal_evidence_rename", "根据这个证据清单 Excel，把文件夹里那些乱七八糟的证据图片文件都重命名一下，格式统一成‘证据1-合同.jpg’这样，方便法庭展示。"),

    # E-commerce
    ("mcp_ecommerce", "ec_slice_compress", "设计给了一张超长的详情页设计稿。你帮我把它按高度平均切成 10 张小图，然后压缩一下大小，放到‘上架图’文件夹里，准备上传。"),
    ("mcp_ecommerce", "ec_watermark_main", "618 大促要来了。帮我给这 200 个商品的主图批量加上‘618 大促’的角标水印。处理好后给我看一眼效果。"),
    ("mcp_ecommerce", "ec_reviews_wordcloud", "把这个爆款商品近 30 天的 1000 条评价抓下来看看。帮我分析一下用户最不满意的地方是啥，生成一个词云图给我，我要向产品部反馈。"),
    ("mcp_ecommerce", "ec_orders_merge", "把我们三个淘宝店今天的订单 CSV 都导出来，合并到一起。记得去重，别发重了。给我生成一份总的待发货清单，我去仓库打单。"),
    ("mcp_ecommerce", "ec_stock_monitor", "帮我盯着这个竞品的所有颜色和尺码组合。每天抓一下它们的价格和库存状态。如果发现哪个 SKU 缺货了，就给我发个通知，我们好跟进策略。"),

    # Academic
    ("mcp_academic", "acad_pdf_rename", "我的 Zotero 文献库里好多 PDF 附件的文件名是乱码。你帮我根据文献的标题，把这些 PDF 文件都重命名一下，让它们和标题对上号。"),
    ("mcp_academic", "acad_dat_visual_report", "我有 50 个实验数据 .dat 文件。你帮我用 Python把它们都画成图表。然后把这 50 张图按顺序插入到 Word 实验报告里，每张图下面写上对应的文件名。"),
    ("mcp_academic", "acad_ccf_deadlines", "帮我搜一下今年 CCF A 类会议的截稿日期。把这些日期整理好，导入到我的 Google Calendar 里，设置好提醒，别让我错过了。"),
    ("mcp_academic", "acad_formula_ocr", "我看这篇 PDF 论文里的公式很复杂，不想自己敲。你帮我把这些公式截图下来，用 OCR 转成 LaTeX 代码，存到我的 Markdown 笔记里。"),
    ("mcp_academic", "acad_citation_convert", "我这篇论文要投 IEEE 的会，但我现在的引用全是 APA 格式。帮我把这 20 篇引用都转成 IEEE 格式。顺便帮我检查一下有没有缺页码、缺作者的情况。"),

    # Content Creation
    ("mcp_content", "cc_video_packaging", "这 20 个短视频剪好了。你帮我给它们每个都加上统一的 Logo 片头和求关注的片尾，合成好之后放到发布文件夹里。"),
    ("mcp_content", "cc_podcast_clean", "刚录了 1 小时的播客素材，里面好多废话和停顿。你帮我自动把那些静音片段切掉，然后把音量标准化一下，处理好给我听听。"),
    ("mcp_content", "cc_cover_ab", "我要给这个视频做封面 A/B 测试。你帮我截一张精彩的图，然后用三种不同的字体和颜色加上标题，生成 3 张备选封面给我。"),
    ("mcp_content", "cc_obs_scene", "我要从‘聊天直播’切换到‘游戏直播’了。你帮我把 OBS 里的背景图换成游戏的，然后把场景集合文件也替换掉，一键帮我配置好。"),
    ("mcp_content", "cc_image_search", "客户给了张样图，说想要这种风格的。你从我那 10G 的本地素材库里，帮我找出风格、色调最接近的 10 张图片来，给我个列表。"),

    # Geek & Power User
    ("mcp_geek", "geek_docker_cleanup", "服务器上跑了太多 Docker 容器了。帮我找出那些已经停止运行超过一周的容器，把它们都清理掉。然后把剩下正在运行的容器的日志都备份到 S3 上。"),
    ("mcp_geek", "geek_nas_media", "我 NAS 下载盘里堆满了各种电影、剧集文件。帮我用刮削器识别一下它们，按‘电影/年份/片名’的结构整理好，把文件名也规范一下。"),
    ("mcp_geek", "geek_homeassistant", "我新买了几个智能家居设备。你帮我扫描一下局域网，识别出这些设备，然后自动生成 HomeAssistant 的 YAML 配置文件，让我能直接接入。"),
    ("mcp_geek", "geek_router_firmware", "我要给路由器刷第三方固件。你帮我下载最新的固件包，校验一下 MD5 值确保没下错。然后帮我把刷机要在命令行里输的几条命令准备好。"),
    ("mcp_geek", "geek_links_health", "我的 Obsidian 笔记里引用了好多外链。你帮我扫描一下全部笔记，看看有哪些链接已经失效（404）了，给我出一份死链报告。"),
    ("mcp_geek", "geek_github_star_sort", "我在 Github 上 Star 了几千个项目，太乱了。帮我根据项目的语言和标签，自动把它们分类整理到不同的 Star 列表中去。"),
    ("mcp_geek", "geek_ssl_renew", "我那几个网站的 SSL 证书快到期了。你帮我用 Certbot 自动续期一下，然后把 Nginx 重启一下让它生效。搞定后给我发个通知。"),
    ("mcp_geek", "geek_password_audit", "导出了我的密码库 CSV。你帮我检查一下里面有没有弱密码或者重复使用的密码。给我出一份安全审计报告，告诉我哪些需要改。"),
    ("mcp_geek", "geek_hotkey_binding", "我写了个清理垃圾文件的 Python 脚本。你帮我把它绑定到一个全局快捷键上（比如 Ctrl+Alt+C），让我随时按一下就能运行它，并弹个窗告诉我清理了多少。"),
    ("mcp_geek", "geek_rss_dedup", "我订阅了几十个科技博客的 RSS。每天内容太多看不过来。帮我把它们聚合起来，去掉重复的文章，然后按主题给我生成一份简报。"),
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
                    "files": MCP_FILES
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


def main() -> None:
    for category, task_id, instruction in TASKS:
        out_dir = BASE_OUT / category
        out_dir.mkdir(parents=True, exist_ok=True)
        data = make_task_json(task_id, instruction)
        out_path = out_dir / f"{task_id}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()


