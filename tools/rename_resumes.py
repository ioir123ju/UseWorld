import os
import re
import shutil
from pathlib import Path
import logging
from datetime import datetime
import json
import pdfplumber

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ResumeRenamer:
    def __init__(self):
        self.source_dir = Path("cache/Resumes/")
        self.target_dir = Path("cache/resumes_renamed/")
        
        # 确保目标目录存在
        self.target_dir.mkdir(parents=True, exist_ok=True)
        
        # 针对你的简历格式的正则表达式
        self.patterns = {
            'name': [
                # 英文名格式：Alex Davis
                r'^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\s*$',
                r'Name[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
                r'姓名[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
                # 中文名格式：张三
                r'^([\u4e00-\u9fa5]{2,4})\s*$',
                r'姓名[:\s]+([\u4e00-\u9fa5]{2,4})',
                r'Name[:\s]+([\u4e00-\u9fa5]{2,4})',
            ],
            'position': [
                # Position: Machine Learning Engineer
                r'Position[:\s]+([^|\n]+)',
                r'职位[:\s]+([^|\n]+)',
                r'Position[:\s]+(.+?)(?:\s*\||\s*$)',
                r'应聘职位[:\s]+([^\n]+)',
                r'求职意向[:\s]+([^\n]+)',
                r'申请职位[:\s]+([^\n]+)',
                # 从工作经历中提取
                r'([A-Z][a-zA-Z\s]+Engineer)',
                r'([A-Z][a-zA-Z\s]+Developer)',
                r'([A-Z][a-zA-Z\s]+Scientist)',
                r'([A-Z][a-zA-Z\s]+Analyst)',
                r'([A-Z][a-zA-Z\s]+Manager)',
            ],
            'school': [
                # School: Fictional Tech University (优先匹配，格式：... | School: School Name)
                r'School:\s*([^|\n]+)',
                r'学校[:\s]+([^|\n]+)',
                r'毕业院校[:\s]+([^\n]+)',
                # 从教育经历中提取（格式：School Name — B.S. in ...）
                r'([A-Z][a-zA-Z\s&]+(?:University|College|Institute|Tech|Academy))\s*[—\-]',
                # 匹配已知的学校名称
                r'(Fictional Tech University|Sample Institute of Technology|Mockup Polytechnic College|Demo State University|Prototype Engineering University|Example Science Institute|Sandbox University|Imaginary College of Computing|Simulated Data Academy|Synthetic AI University)',
                # 通用模式：University/College/Institute/Tech/Academy
                r'([A-Z][a-zA-Z\s&]+(?:University|College|Institute|Tech|Academy))',
                # 中文学校格式
                r'([\u4e00-\u9fa5]+大学)',
                r'([\u4e00-\u9fa5]+学院)',
            ]
        }
        
        # 关键词映射，用于规范化职位名称
        self.position_keywords = {
            'ml': 'Machine Learning',
            'machine learning': 'Machine Learning',
            'ai': 'AI',
            'data': 'Data',
            'software': 'Software',
            'backend': 'Backend',
            'frontend': 'Frontend',
            'fullstack': 'Full Stack',
            'engineer': 'Engineer',
            'developer': 'Developer',
            'scientist': 'Scientist',
            'analyst': 'Analyst',
            'architect': 'Architect',
        }
        
        # 学校缩写映射
        self.school_abbreviations = {
            'ftu': 'Fictional Tech University',
            'mit': 'MIT',
            'stanford': 'Stanford University',
            'harvard': 'Harvard University',
            'tsinghua': 'Tsinghua University',
            'pku': 'Peking University',
        }
    
    def read_file_content(self, file_path):
        """读取文件内容，支持 PDF 和文本文件"""
        # 如果是 PDF 文件，使用 pdfplumber 提取文本
        if file_path.suffix.lower() == '.pdf':
            try:
                with pdfplumber.open(file_path) as pdf:
                    text = ""
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
                return text
            except Exception as e:
                logger.error(f"Failed to read PDF {file_path}: {e}")
                return ""
        
        # 文本文件处理
        encodings = ['utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'gb18030', 'latin-1']
        
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        
        # 如果所有编码都失败，尝试二进制读取
        try:
            with open(file_path, 'rb') as f:
                content = f.read()
                # 尝试解码为utf-8，忽略错误
                return content.decode('utf-8', errors='ignore')
        except:
            return ""
    
    def extract_info_from_resume(self, content):
        """从简历内容中提取信息"""
        info = {
            'name': 'Unknown',
            'position': 'Unknown', 
            'school': 'Unknown',
            'raw_content': content[:500]  # 保存部分原始内容用于调试
        }
        
        # 分割内容为行
        lines = content.split('\n')
        
        # 方法1: 逐行解析提取
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            
            # 提取姓名（通常在第一行，格式：FirstName LastName）
            if i == 0 and re.match(r'^[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+$', line):
                info['name'] = line
                continue
            
            # 提取职位信息（格式：Position: Job Title | ...）
            if 'Position:' in line:
                match = re.search(r'Position:\s*([^|\n]+)', line)
                if match:
                    info['position'] = match.group(1).strip()
            
            # 提取学校信息（格式：School: University Name 或 ... | School: ...）
            if 'School:' in line:
                # 优先匹配 "School: " 后面的内容（直到 | 或换行）
                match = re.search(r'School:\s*([^|\n]+)', line, re.IGNORECASE)
                if match:
                    school_text = match.group(1).strip()
                    # 清理可能的 HTML 标签或多余空格
                    school_text = re.sub(r'<[^>]+>', '', school_text)  # 移除 HTML 标签
                    school_text = re.sub(r'\s+', ' ', school_text).strip()
                    if school_text:
                        info['school'] = school_text
            
            # 从教育部分提取学校（格式：School Name — B.S. in ...）
            if 'Education' in line and i + 1 < len(lines):
                # 查看接下来的几行
                for j in range(i + 1, min(i + 5, len(lines))):
                    next_line = lines[j].strip()
                    # 查找大学名称（格式：School Name — Degree，支持 Tech/Academy）
                    school_match = re.search(r'([A-Z][a-zA-Z\s&]+(?:University|College|Institute|Tech|Academy))\s*[—\-]', next_line)
                        if school_match:
                            info['school'] = school_match.group(1).strip()
                        break
                    # 也尝试匹配完整的学校名称（没有破折号的情况）
                    school_match2 = re.search(r'([A-Z][a-zA-Z\s&]+(?:University|College|Institute|Tech|Academy))', next_line)
                    if school_match2:
                        info['school'] = school_match2.group(1).strip()
                        break
        
        # 方法2: 使用正则表达式从整个内容中提取
        if info['name'] == 'Unknown':
            for pattern in self.patterns['name']:
                match = re.search(pattern, content, re.MULTILINE)
                if match:
                    info['name'] = match.group(1).strip()
                    break
        
        if info['position'] == 'Unknown':
            for pattern in self.patterns['position']:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    # 取第一个匹配，并清理
                    position = matches[0] if isinstance(matches[0], str) else matches[0][0]
                    info['position'] = position.strip()
                    break
        
        if info['school'] == 'Unknown':
            # 优先尝试从 "School:" 行提取
            school_match = re.search(r'School:\s*([^|\n<]+)', content, re.IGNORECASE)
            if school_match:
                school_text = school_match.group(1).strip()
                school_text = re.sub(r'<[^>]+>', '', school_text)  # 移除 HTML 标签
                school_text = re.sub(r'\s+', ' ', school_text).strip()
                if school_text:
                    info['school'] = school_text
            
            # 如果还是 Unknown，尝试其他模式
        if info['school'] == 'Unknown':
            for pattern in self.patterns['school']:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    # 取第一个匹配，并清理
                    school = matches[0] if isinstance(matches[0], str) else matches[0][0]
                        school = re.sub(r'<[^>]+>', '', school)  # 移除 HTML 标签
                    info['school'] = school.strip()
                    break
        
        # 清理和规范化提取的信息
        info = self.normalize_info(info)
        
        return info
    
    def normalize_info(self, info):
        """规范化提取的信息"""
        # 清理姓名
        if info['name'] != 'Unknown':
            info['name'] = info['name'].split()[0]  # 只取第一个名字
        
        # 清理职位
        if info['position'] != 'Unknown':
            # 移除多余的空格和特殊字符
            info['position'] = re.sub(r'\s+', ' ', info['position'])
            info['position'] = re.sub(r'[^\w\s&/-]', '', info['position'])
            
            # 规范化职位名称
            position_lower = info['position'].lower()
            for keyword, replacement in self.position_keywords.items():
                if keyword in position_lower:
                    # 保留原大小写格式，但确保关键词规范化
                    info['position'] = info['position'].replace(keyword, replacement)
        
        # 清理学校
        if info['school'] != 'Unknown':
            # 移除多余的空格
            info['school'] = re.sub(r'\s+', ' ', info['school'])
            
            # 检查是否是缩写
            school_lower = info['school'].lower()
            for abbr, full_name in self.school_abbreviations.items():
                if abbr == school_lower:
                    info['school'] = full_name
                    break
            
            # 提取学校名称中的核心部分
            # 例如: "Fictional Tech University — B.S. in Computer Science" -> "Fictional Tech University"
            if '—' in info['school']:
                info['school'] = info['school'].split('—')[0].strip()
            if '-' in info['school']:
                info['school'] = info['school'].split('-')[0].strip()
        
        return info
    
    def generate_filename(self, info, original_filename):
        """生成文件名"""
        # 获取各部分
        name = info['name']
        position = info['position']
        school = info['school']
        
        # 如果信息缺失，使用原始文件名的一部分
        if name == 'Unknown':
            # 尝试从原始文件名提取
            name_match = re.search(r'([A-Z][a-z]+)', original_filename)
            if name_match:
                name = name_match.group(1)
        
        if position == 'Unknown':
            # 尝试从文件名中提取职位关键词
            filename_lower = original_filename.lower()
            for keyword in self.position_keywords:
                if keyword in filename_lower:
                    position = self.position_keywords[keyword]
                    break
        
        if school == 'Unknown':
            # 尝试从文件名中提取学校关键词
            filename_lower = original_filename.lower()
            for abbr in self.school_abbreviations:
                if abbr in filename_lower:
                    school = self.school_abbreviations[abbr]
                    break
        
        # 清理各部分，确保适合作为文件名
        name_clean = self.clean_for_filename(name)
        position_clean = self.clean_for_filename(position)
        school_clean = self.clean_for_filename(school)
        
        # 构建文件名
        if name_clean != 'Unknown' and position_clean != 'Unknown' and school_clean != 'Unknown':
            new_filename = f"{name_clean}_{position_clean}_{school_clean}"
        elif name_clean != 'Unknown' and position_clean != 'Unknown':
            new_filename = f"{name_clean}_{position_clean}"
        elif name_clean != 'Unknown':
            new_filename = f"{name_clean}_Resume"
        else:
            new_filename = original_filename.rsplit('.', 1)[0]  # 去掉扩展名
        
        # 添加扩展名
        extension = original_filename.rsplit('.', 1)[-1] if '.' in original_filename else 'txt'
        new_filename = f"{new_filename}.{extension}"
        
        return new_filename
    
    def clean_for_filename(self, text):
        """清理文本，使其适合作为文件名"""
        if text == 'Unknown':
            return 'Unknown'
        
        # 移除非法字符
        illegal_chars = r'[<>:"/\\|?*]'
        cleaned = re.sub(illegal_chars, '', text)
        
        # 替换空格为下划线
        cleaned = cleaned.replace(' ', '_')
        
        # 限制长度
        if len(cleaned) > 50:
            cleaned = cleaned[:50]
        
        # 移除首尾的下划线
        cleaned = cleaned.strip('_')
        
        return cleaned
    
    def process_resume(self, file_path, stats):
        """处理单个简历文件"""
        try:
            filename = file_path.name
            logger.info(f"处理文件: {filename}")
            
            # 读取文件内容
            content = self.read_file_content(file_path)
            
            if not content:
                logger.warning(f"文件内容为空: {filename}")
                stats['empty_files'] += 1
                return False, None
            
            # 提取信息
            info = self.extract_info_from_resume(content)
            
            # 生成新文件名
            new_filename = self.generate_filename(info, filename)
            
            # 确保文件名唯一
            counter = 1
            final_filename = new_filename
            base_name, extension = os.path.splitext(new_filename)
            
            while (self.target_dir / final_filename).exists():
                final_filename = f"{base_name}_{counter}{extension}"
                counter += 1
            
            # 复制文件
            target_path = self.target_dir / final_filename
            shutil.copy2(file_path, target_path)
            
            # 更新统计
            stats['processed'] += 1
            stats['files'].append({
                'original': filename,
                'new': final_filename,
                'info': info
            })
            
            logger.info(f"  重命名为: {final_filename}")
            logger.info(f"  提取信息: 姓名={info['name']}, 职位={info['position']}, 学校={info['school']}")
            
            return True, info
            
        except Exception as e:
            logger.error(f"处理文件失败 {file_path}: {str(e)}")
            stats['failed'] += 1
            return False, None
    
    def generate_detailed_report(self, stats):
        """生成详细报告"""
        report_path = self.target_dir / "rename_report.txt"
        json_path = self.target_dir / "extracted_info.json"
        
        # 文本报告
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("简历文件重命名报告\n")
            f.write("=" * 80 + "\n\n")
            
            f.write(f"处理时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"源目录: {self.source_dir}\n")
            f.write(f"目标目录: {self.target_dir}\n")
            f.write(f"总文件数: {stats['total']}\n")
            f.write(f"成功处理: {stats['processed']}\n")
            f.write(f"处理失败: {stats['failed']}\n")
            f.write(f"空文件: {stats.get('empty_files', 0)}\n\n")
            
            f.write("文件重命名详情:\n")
            f.write("-" * 80 + "\n")
            
            for file_info in stats['files']:
                f.write(f"\n原文件名: {file_info['original']}\n")
                f.write(f"新文件名: {file_info['new']}\n")
                f.write(f"提取信息:\n")
                f.write(f"  姓名: {file_info['info']['name']}\n")
                f.write(f"  职位: {file_info['info']['position']}\n")
                f.write(f"  学校: {file_info['info']['school']}\n")
                f.write("-" * 40 + "\n")
            
            # 统计信息
            f.write("\n\n提取统计:\n")
            f.write("-" * 80 + "\n")
            
            names_extracted = sum(1 for f in stats['files'] if f['info']['name'] != 'Unknown')
            positions_extracted = sum(1 for f in stats['files'] if f['info']['position'] != 'Unknown')
            schools_extracted = sum(1 for f in stats['files'] if f['info']['school'] != 'Unknown')
            
            f.write(f"姓名提取成功率: {names_extracted}/{stats['processed']} ({names_extracted/stats['processed']*100:.1f}%)\n")
            f.write(f"职位提取成功率: {positions_extracted}/{stats['processed']} ({positions_extracted/stats['processed']*100:.1f}%)\n")
            f.write(f"学校提取成功率: {schools_extracted}/{stats['processed']} ({schools_extracted/stats['processed']*100:.1f}%)\n")
            
            # 常见的职位和学校
            f.write("\n常见职位:\n")
            positions = {}
            for file_info in stats['files']:
                pos = file_info['info']['position']
                if pos != 'Unknown':
                    positions[pos] = positions.get(pos, 0) + 1
            
            for pos, count in sorted(positions.items(), key=lambda x: x[1], reverse=True)[:10]:
                f.write(f"  {pos}: {count}次\n")
            
            f.write("\n常见学校:\n")
            schools = {}
            for file_info in stats['files']:
                school = file_info['info']['school']
                if school != 'Unknown':
                    schools[school] = schools.get(school, 0) + 1
            
            for school, count in sorted(schools.items(), key=lambda x: x[1], reverse=True)[:10]:
                f.write(f"  {school}: {count}次\n")
        
        # JSON报告（用于进一步处理）
        json_data = {
            'summary': {
                'total': stats['total'],
                'processed': stats['processed'],
                'failed': stats['failed'],
                'empty_files': stats.get('empty_files', 0)
            },
            'files': [
                {
                    'original': f['original'],
                    'new': f['new'],
                    'info': f['info']
                }
                for f in stats['files']
            ]
        }
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"详细报告已保存到: {report_path}")
        logger.info(f"JSON数据已保存到: {json_path}")
    
    def run(self):
        """运行主程序"""
        logger.info("开始处理简历文件")
        logger.info(f"源目录: {self.source_dir}")
        logger.info(f"目标目录: {self.target_dir}")
        
        # 获取所有文件
        files = list(self.source_dir.iterdir())
        logger.info(f"找到 {len(files)} 个文件")
        
        # 初始化统计
        stats = {
            'total': len(files),
            'processed': 0,
            'failed': 0,
            'empty_files': 0,
            'files': []
        }
        
        # 处理每个文件
        for i, file_path in enumerate(files, 1):
            if file_path.is_file():
                logger.info(f"\n[{i}/{len(files)}] 处理: {file_path.name}")
                self.process_resume(file_path, stats)
        
        # 生成报告
        self.generate_detailed_report(stats)
        
        # 打印摘要
        logger.info("\n" + "=" * 80)
        logger.info("处理完成!")
        logger.info(f"总计: {stats['total']} 个文件")
        logger.info(f"成功: {stats['processed']} 个")
        logger.info(f"失败: {stats['failed']} 个")
        logger.info(f"空文件: {stats['empty_files']} 个")
        logger.info(f"输出目录: {self.target_dir}")
        logger.info("=" * 80)
        
        return stats

# 测试函数
def test_extraction():
    """测试提取函数"""
    test_content = """Alex Davis
Position: Machine Learning Engineer | Date: 2024-03-09 | Experience: 3 years
Phone: 555-101-1007 | Email: alex.davis@example.com | School: Fictional Tech University
Technical Skills
MySQL, PyTorch, Transformers, Docker, PostgreSQL
Education
Fictional Tech University — B.S. in Computer Science
Graduation: 2017
Work Experience
2020–Present — ABC Tech Inc. — Senior Software Engineer
Led backend architecture design and mentored junior engineers.
2018–2020 — XYZ Software LLC — Software Engineer
Developed core product features and optimized system performance.
Project Experience
Log Analytics and Alerting System (2020–2022)
• Designed prompt templates and evaluation pipeline for LLM-based assistants
• Fine-tuned large language models (LLMs) for internal Q&A; and document search
AI-powered Report Generator (2018–2018)
• Fine-tuned large language models (LLMs) for internal Q&A; and document search
• Implemented vector search and semantic retrieval over enterprise documents
Internal LLM Assistant for Engineers (2020–2021)
• Designed prompt templates and evaluation pipeline for LLM-based assistants
• Implemented vector search and semantic retrieval over enterprise documents"""
    
    renamer = ResumeRenamer()
    info = renamer.extract_info_from_resume(test_content)
    
    print("测试提取结果:")
    print(f"姓名: {info['name']}")
    print(f"职位: {info['position']}")
    print(f"学校: {info['school']}")
    
    # 测试文件名生成
    filename = renamer.generate_filename(info, "test_resume.txt")
    print(f"生成的文件名: {filename}")
    
    return info

# 批量创建测试文件
def create_test_files():
    """创建测试文件"""
    test_dir = Path("/home/user/Resumes_test/")
    test_dir.mkdir(parents=True, exist_ok=True)
    
    test_resumes = [
        {
            'name': 'Alex Davis',
            'position': 'Machine Learning Engineer',
            'school': 'Fictional Tech University',
            'content': """Alex Davis
Position: Machine Learning Engineer | Date: 2024-03-09 | Experience: 3 years
Phone: 555-101-1007 | Email: alex.davis@example.com | School: Fictional Tech University"""
        },
        {
            'name': 'Sarah Chen',
            'position': 'Data Scientist',
            'school': 'Stanford University',
            'content': """Sarah Chen
Position: Data Scientist | Experience: 5 years
Email: sarah.chen@example.com | School: Stanford University"""
        },
        {
            'name': '王明',
            'position': '软件工程师',
            'school': '清华大学',
            'content': """王明
职位: 软件工程师 | 经验: 4年
邮箱: wangming@example.com | 学校: 清华大学"""
        }
    ]
    
    for i, resume in enumerate(test_resumes):
        filename = f"resume_{i+1}.txt"
        filepath = test_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(resume['content'])
        
        print(f"创建测试文件: {filename}")
    
    print(f"\n测试文件已创建到: {test_dir}")

# 主程序
def main():
    print("简历文件重命名工具")
    print("=" * 80)
    
    # 检查源目录
    if not Path("cache/Resumes/").exists():
        print(f"错误: 源目录不存在: /home/user/Resumes/")
        print("请创建目录或将简历文件放入该目录")
        
        # 询问是否创建测试文件
        response = input("\n是否创建测试文件? (y/n): ")
        if response.lower() == 'y':
            create_test_files()
            return
        else:
            return
    
    # 运行重命名程序
    renamer = ResumeRenamer()
    renamer.run()

if __name__ == "__main__":
    # 先测试提取功能
    print("测试简历信息提取...")
    test_result = test_extraction()
    print("\n" + "=" * 80)
    
    # 运行主程序
    main()