import os
import pandas as pd
from docx import Document
import re
import warnings
from pathlib import Path
import subprocess
import sys

warnings.filterwarnings('ignore')

class OfferGenerator:
    def __init__(self):
        # 文件路径
        self.excel_path = "assets/task_dependency/mcp_hr/candidates.xlsx"
        self.template_path = "assets/task_dependency/mcp_hr/offer_template.docx"
        self.output_dir = "/home/user/Offers"
        
        # 模板中的占位符映射
        self.placeholders = {
            'name': '{{name}}',
            'position': '{{position}}', 
            'salary': '{{salary}}',
            'currency': '{{currency}}'
        }
        
        # 确保输出目录存在
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
        
        # 检查系统环境
        self.system = sys.platform
        print(f"操作系统: {self.system}")
    
    def check_libreoffice(self):
        """检查是否安装了LibreOffice（用于PDF转换）"""
        try:
            if self.system.startswith('linux'):
                result = subprocess.run(['which', 'libreoffice'], 
                                      capture_output=True, text=True)
                if result.returncode == 0:
                    print("✓ LibreOffice已安装")
                    return True
                else:
                    print("⚠️ LibreOffice未安装，将无法生成PDF")
                    return False
            else:
                # Windows系统
                import win32com.client
                print("✓ Windows系统，可使用COM接口")
                return True
        except Exception as e:
            print(f"检查LibreOffice时出错: {e}")
            return False
    
    def convert_to_pdf_libreoffice(self, word_path):
        """使用LibreOffice将Word转换为PDF（Linux/Mac）"""
        try:
            pdf_path = word_path.replace('.docx', '.pdf')
            
            # 使用LibreOffice命令行转换
            cmd = [
                'libreoffice', '--headless', '--convert-to', 'pdf',
                '--outdir', os.path.dirname(pdf_path),
                word_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0 and os.path.exists(pdf_path):
                print(f"  ✓ PDF已生成: {os.path.basename(pdf_path)}")
                return pdf_path, True
            else:
                print(f"  ✗ LibreOffice转换失败: {result.stderr}")
                return None, False
                
        except Exception as e:
            print(f"  ✗ PDF转换失败: {e}")
            return None, False
    
    def convert_to_pdf_windows(self, word_path):
        """使用win32com将Word转换为PDF（Windows）"""
        try:
            import win32com.client
            pdf_path = word_path.replace('.docx', '.pdf')
            
            word = win32com.client.Dispatch("Word.Application")
            word.Visible = False
            
            doc = word.Documents.Open(os.path.abspath(word_path))
            doc.SaveAs(os.path.abspath(pdf_path), FileFormat=17)  # 17是PDF格式
            doc.Close()
            word.Quit()
            
            if os.path.exists(pdf_path):
                print(f"  ✓ PDF已生成: {os.path.basename(pdf_path)}")
                return pdf_path, True
            else:
                print(f"  ✗ PDF生成失败")
                return None, False
                
        except Exception as e:
            print(f"  ✗ Windows PDF转换失败: {e}")
            return None, False
    
    def convert_to_pdf_fallback(self, word_path):
        """备选方案：如果不能生成PDF，提供其他选项"""
        print(f"\n⚠️ 无法生成PDF文件")
        print(f"Word文档已保存: {word_path}")
        print("\n备选方案:")
        print("1. 手动使用Word或在线工具转换为PDF")
        print("2. 在Windows系统上运行此脚本")
        print("3. 安装LibreOffice: sudo apt-get install libreoffice")
        
        return None, False
    
    def convert_to_pdf(self, word_path):
        """主PDF转换函数"""
        try:
            if self.system.startswith('linux') or self.system.startswith('darwin'):
                # Linux或Mac系统
                if self.check_libreoffice():
                    return self.convert_to_pdf_libreoffice(word_path)
                else:
                    return self.convert_to_pdf_fallback(word_path)
            elif self.system.startswith('win'):
                # Windows系统
                return self.convert_to_pdf_windows(word_path)
            else:
                return self.convert_to_pdf_fallback(word_path)
                
        except Exception as e:
            print(f"  ✗ PDF转换异常: {e}")
            return self.convert_to_pdf_fallback(word_path)
    
    def read_candidates_data(self):
        """读取候选人数据"""
        try:
            df = pd.read_excel(self.excel_path)
            print(f"✓ 成功读取 {len(df)} 个候选人数据")
            
            # 检查必要的列是否存在（不区分大小写）
            required_columns = ['name', 'position', 'salary', 'currency']
            
            # 创建大小写不敏感的列名映射
            df_columns_lower = [str(col).lower() for col in df.columns]
            
            for required in required_columns:
                if required not in df_columns_lower:
                    print(f"⚠️ 警告: 找不到列 '{required}'")
                    print(f"现有列: {df.columns.tolist()}")
                    
                    # 尝试寻找相似的列名
                    similar = [col for col in df.columns if required in str(col).lower()]
                    if similar:
                        print(f"相似的列: {similar}")
            
            return df
        except Exception as e:
            print(f"✗ 读取Excel文件时出错: {e}")
            return None
    
    def validate_salary_format(self, salary):
        """验证薪资格式"""
        try:
            salary_str = str(salary).strip()
            
            # 移除千位分隔符和货币符号
            salary_clean = re.sub(r'[^\d.]', '', salary_str)
            
            if not salary_clean:
                return False, None, "薪资为空"
            
            # 转换为数值
            salary_num = float(salary_clean)
            
            # 检查常见错误
            if salary_num > 500000:  # 月薪超过50万
                possible_correct = salary_num / 10
                if 5000 <= possible_correct <= 200000:
                    return False, salary_num, f"可能多写了一个零: {salary_num:,} -> {possible_correct:,}"
                else:
                    return False, salary_num, f"薪资异常高: {salary_num:,}"
            
            if salary_num < 1000:  # 月薪低于1000
                possible_correct = salary_num * 10
                if 5000 <= possible_correct <= 200000:
                    return False, salary_num, f"可能少写了一个零: {salary_num:,} -> {possible_correct:,}"
            
            return True, salary_num, "格式正确"
            
        except ValueError:
            return False, None, f"无法转换为数字: {salary}"
        except Exception as e:
            return False, None, f"检查薪资格式时出错: {e}"
    
    def format_salary_for_document(self, salary):
        """格式化薪资用于文档显示"""
        try:
            if isinstance(salary, str):
                # 尝试从字符串中提取数字
                numbers = re.findall(r'[\d,]+\.?\d*', salary)
                if numbers:
                    # 移除逗号并转换为float
                    salary_num = float(numbers[0].replace(',', ''))
                else:
                    return salary
            else:
                salary_num = float(salary)
            
            # 格式化为千位分隔符格式
            if salary_num >= 1000:
                formatted = f"{salary_num:,.2f}".rstrip('0').rstrip('.')
                if formatted.endswith('.00'):
                    formatted = formatted[:-3]
                return formatted
            else:
                return str(salary_num)
        except:
            return str(salary)
    
    def generate_offer_document(self, candidate):
        """生成Offer文档"""
        try:
            doc = Document(self.template_path)
            
            # 准备数据
            name = str(candidate.get('name', '')).strip()
            position = str(candidate.get('position', '')).strip()
            salary = self.format_salary_for_document(candidate.get('salary', ''))
            currency = str(candidate.get('currency', 'RMB')).strip()
            
            if not currency:
                currency = "RMB"
            
            # 替换占位符 - 需要遍历所有段落和runs
            for paragraph in doc.paragraphs:
                for run in paragraph.runs:
                    val = run.text
                    if '{{name}}' in val or '{{position}}' in val or '{{salary}}' in val or '{{currency}}' in val:
                        # 顺序替换，始终基于当前 val
                        val = val.replace('{{name}}', name)
                        val = val.replace('{{position}}', position)
                        val = val.replace('{{salary}}', salary)
                        val = val.replace('{{currency}}', currency)
                        run.text = val
            
            # 保存Word文档
            safe_name = re.sub(r'[^\w\s-]', '', name).strip().replace(' ', '_')
            word_filename = f"Offer_{safe_name}.docx"
            word_path = os.path.join(self.output_dir, word_filename)
            doc.save(word_path)
            
            print(f"  ✓ Word文档: {word_filename}")
            return word_path, True
            
        except Exception as e:
            print(f"  ✗ 生成文档时出错: {e}")
            return None, False
    
    def process_candidates(self, limit=10):
        """处理候选人数据"""
        print("=" * 60)
        print("开始处理Offer生成任务")
        print("=" * 60)
        
        # 读取数据
        df = self.read_candidates_data()
        if df is None:
            return []
        
        # 限制数量
        if limit > 0:
            df = df.head(limit)
        
        print(f"\n准备为 {len(df)} 个候选人生成Offer")
        
        # 检查PDF转换能力
        can_generate_pdf = self.check_libreoffice()
        if not can_generate_pdf:
            print("\n⚠️ 警告: 系统未检测到PDF转换工具")
            print("将只生成Word文档，请手动转换为PDF或安装LibreOffice")
            response = input("是否继续? (y/n): ")
            if response.lower() != 'y':
                return []
        
        # 薪资格式检查
        print("\n" + "=" * 40)
        print("薪资格式检查")
        print("=" * 40)
        
        salary_issues = []
        
        for idx, row in df.iterrows():
            candidate = row.to_dict()
            name = candidate.get('name', f'候选人_{idx+1}')
            salary = candidate.get('salary', 0)
            
            is_valid, salary_num, message = self.validate_salary_format(salary)
            
            if is_valid:
                print(f"✓ {name}: {self.format_salary_for_document(salary)} - {message}")
            else:
                print(f"⚠️  {name}: {self.format_salary_for_document(salary)} - {message}")
                salary_issues.append({
                    'name': name,
                    'original_salary': salary,
                    'message': message
                })
        
        # 生成Offer
        print("\n" + "=" * 40)
        print("生成Offer文档")
        print("=" * 40)
        
        successful_offers = []
        
        for idx, row in df.iterrows():
            candidate = row.to_dict()
            name = candidate.get('name', f'候选人_{idx+1}')
            
            print(f"\n处理: {name}")
            
            # 生成Word
            word_path, word_success = self.generate_offer_document(candidate)
            
            if word_success:
                # 转换为PDF
                pdf_path, pdf_success = self.convert_to_pdf(word_path)
                
                if pdf_success:
                    successful_offers.append({
                        'name': name,
                        'position': candidate.get('position', ''),
                        'salary': candidate.get('salary', ''),
                        'currency': candidate.get('currency', 'RMB'),
                        'word_path': word_path,
                        'pdf_path': pdf_path
                    })
                else:
                    # 即使PDF失败，也记录Word文档
                    successful_offers.append({
                        'name': name,
                        'position': candidate.get('position', ''),
                        'salary': candidate.get('salary', ''),
                        'currency': candidate.get('currency', 'RMB'),
                        'word_path': word_path,
                        'pdf_path': None,
                        'note': '需要手动转换为PDF'
                    })
        
        # 生成报告
        self.generate_report(successful_offers, salary_issues)
        
        return successful_offers
    
    def generate_report(self, offers, salary_issues):
        """生成处理报告"""
        report_path = os.path.join(self.output_dir, "生成报告.txt")
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("OFFER生成报告\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"生成时间: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"总处理数量: {len(offers)}\n")
            
            # 统计PDF生成情况
            pdf_success = sum(1 for o in offers if o.get('pdf_path') and os.path.exists(o.get('pdf_path')))
            f.write(f"成功生成PDF: {pdf_success}\n")
            
            if salary_issues:
                f.write(f"\n⚠️ 薪资格式警告 ({len(salary_issues)}个):\n")
                for issue in salary_issues:
                    f.write(f"  - {issue['name']}: {issue['message']}\n")
            
            f.write(f"\n生成的Offer文件:\n")
            for offer in offers:
                f.write(f"\n  - {offer['name']}\n")
                f.write(f"    职位: {offer['position']}\n")
                f.write(f"    薪资: {offer['salary']} {offer['currency']}\n")
                f.write(f"    Word文件: {os.path.basename(offer['word_path'])}\n")
                
                if offer.get('pdf_path') and os.path.exists(offer['pdf_path']):
                    f.write(f"    PDF文件: {os.path.basename(offer['pdf_path'])}\n")
                else:
                    f.write(f"    PDF状态: 需要手动转换\n")
                    if offer.get('note'):
                        f.write(f"    说明: {offer['note']}\n")
        
        print("\n" + "=" * 60)
        print("任务完成!")
        print("=" * 60)
        print(f"\n✓ 成功生成 {len(offers)} 份Offer文档")
        print(f"✓ 文件保存在: {self.output_dir}")
        print(f"✓ 详细报告: {report_path}")


def main():
    """主函数"""
    print("OFFER文档生成工具")
    print("=" * 60)
    
    # 创建生成器实例
    generator = OfferGenerator()
    
    # 处理候选人数据
    offers = generator.process_candidates(limit=10)
    
    # 显示完成信息
    if offers:
        print("\n所有文件已生成完毕！")
    else:
        print("\n没有成功生成任何Offer文件")


if __name__ == "__main__":
    # 检查依赖
    try:
        from docx import Document
    except ImportError:
        print("请先安装所需的Python库:")
        print("pip install pandas python-docx")
        print("如果需要PDF转换，请安装LibreOffice: sudo apt-get install libreoffice")
        exit(1)
    
    # 运行主程序
    main()