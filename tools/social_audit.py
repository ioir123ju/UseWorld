import pandas as pd
import pdfplumber
import re
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font
import logging
from datetime import datetime

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SocialSecurityAuditor:
    def __init__(self):
        # 文件路径
        self.payroll_excel = "assets/task_dependency/mcp_hr/payroll.xlsx"
        self.bank_pdf = "assets/task_dependency/mcp_hr/bank_statement.pdf"
        self.output_excel = "cache/payroll_audit.xlsx"
        self.report_file = "cache/audit_report.txt"
        
        # 颜色定义
        self.red_fill = PatternFill(start_color="FFFF0000", end_color="FFFF0000", fill_type="solid")
        self.red_font = Font(color="FF0000", bold=True)
        
        # 确保输出目录存在
        Path("assets/task_dependency/mcp_hr").mkdir(parents=True, exist_ok=True)
    
    def extract_data_from_pdf(self):
        """从PDF银行流水提取数据"""
        logger.info("开始提取PDF银行流水数据...")
        
        try:
            with pdfplumber.open(self.bank_pdf) as pdf:
                all_text = ""
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        all_text += text + "\n"
                
                logger.info(f"PDF提取完成，文本长度: {len(all_text)} 字符")
                
                # 解析银行流水数据
                bank_data = self.parse_bank_statement(all_text)
                return bank_data
                
        except Exception as e:
            logger.error(f"提取PDF失败: {e}")
            return {}
    
    def parse_bank_statement(self, text):
        """解析银行流水文本"""
        bank_data = {}
        
        # 分割为行
        lines = text.strip().split('\n')
        
        # 查找数据开始位置（跳过标题行）
        data_start = 0
        for i, line in enumerate(lines):
            if re.match(r'^E\d{3}\s+', line.strip()):
                data_start = i
                break
        
        if data_start == 0:
            # 如果没有找到E开头的行，尝试其他模式
            for i, line in enumerate(lines):
                if re.search(r'\bAlice\b|\bBob\b|\bCharlie\b', line, re.IGNORECASE):
                    data_start = i
                    break
        
        logger.info(f"数据从第 {data_start} 行开始")
        
        # 解析数据行
        for i in range(data_start, len(lines)):
            line = lines[i].strip()
            if not line:
                continue
            
            # 匹配银行流水格式: Employee ID Name Social Security Housing Fund Total
            pattern = r'^(E\d{3})\s+([A-Za-z\s]+?)\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})$'
            match = re.match(pattern, line)
            
            if not match:
                # 尝试其他格式
                parts = re.split(r'\s{2,}', line)  # 按多个空格分割
                if len(parts) >= 5:
                    employee_id = parts[0].strip()
                    name = parts[1].strip()
                    social_security = parts[2].replace(',', '').strip()
                    housing_fund = parts[3].replace(',', '').strip()
                    total = parts[4].replace(',', '').strip()
                    
                    try:
                        bank_data[employee_id] = {
                            'name': name,
                            'bank_social_security': float(social_security),
                            'bank_housing_fund': float(housing_fund),
                            'bank_total': float(total)
                        }
                        logger.info(f"解析银行数据: {employee_id} - {name}")
                    except ValueError as e:
                        logger.warning(f"解析银行数据行失败: {line}, 错误: {e}")
                continue
            
            # 使用正则匹配的结果
            employee_id = match.group(1)
            name = match.group(2).strip()
            social_security = match.group(3).replace(',', '')
            housing_fund = match.group(4).replace(',', '')
            total = match.group(5).replace(',', '')
            
            try:
                bank_data[employee_id] = {
                    'name': name,
                    'bank_social_security': float(social_security),
                    'bank_housing_fund': float(housing_fund),
                    'bank_total': float(total)
                }
                logger.info(f"解析银行数据: {employee_id} - {name}")
            except ValueError as e:
                logger.warning(f"解析银行数据行失败: {line}, 错误: {e}")
        
        logger.info(f"共解析 {len(bank_data)} 条银行记录")
        return bank_data
    
    def load_payroll_data(self):
        """加载Excel工资表数据"""
        logger.info("开始加载Excel工资表数据...")
        
        try:
            df = pd.read_excel(self.payroll_excel)
            logger.info(f"工资表加载成功，共 {len(df)} 条记录")
            logger.info(f"列名: {list(df.columns)}")
            
            # 标准化列名
            df.columns = [col.lower().strip().replace(' ', '_') for col in df.columns]
            
            # 确保必要的列存在
            required_cols = ['employee_id', 'name', 'social_security', 'housing_fund', 'total_contrib']
            missing_cols = [col for col in required_cols if col not in df.columns]
            
            if missing_cols:
                logger.error(f"工资表缺少必要的列: {missing_cols}")
                return None
            
            return df
            
        except Exception as e:
            logger.error(f"加载工资表失败: {e}")
            return None
    
    def compare_and_mark_differences(self, payroll_df, bank_data):
        """比较数据并标记差异"""
        logger.info("开始比较工资表和银行流水数据...")
        
        # 创建结果DataFrame的副本
        result_df = payroll_df.copy()
        
        # 添加比较列
        result_df['bank_social_security'] = 0.0
        result_df['bank_housing_fund'] = 0.0
        result_df['bank_total'] = 0.0
        result_df['social_security_diff'] = 0.0
        result_df['housing_fund_diff'] = 0.0
        result_df['total_diff'] = 0.0
        result_df['has_difference'] = False
        result_df['difference_note'] = ''
        
        # 记录有差异的员工
        employees_with_differences = []
        differences_details = []
        
        # 比较每条记录
        for idx, row in result_df.iterrows():
            employee_id = str(row['employee_id']).strip()
            
            if employee_id in bank_data:
                bank_record = bank_data[employee_id]
                
                # 获取银行数据
                bank_social = bank_record['bank_social_security']
                bank_fund = bank_record['bank_housing_fund']
                bank_total = bank_record['bank_total']
                
                # 获取工资表数据
                payroll_social = float(row['social_security'])
                payroll_fund = float(row['housing_fund'])
                payroll_total = float(row['total_contrib'])
                
                # 更新结果DataFrame
                result_df.at[idx, 'bank_social_security'] = bank_social
                result_df.at[idx, 'bank_housing_fund'] = bank_fund
                result_df.at[idx, 'bank_total'] = bank_total
                result_df.at[idx, 'social_security_diff'] = payroll_social - bank_social
                result_df.at[idx, 'housing_fund_diff'] = payroll_fund - bank_fund
                result_df.at[idx, 'total_diff'] = payroll_total - bank_total
                
                # 检查差异
                social_diff = abs(payroll_social - bank_social)
                fund_diff = abs(payroll_fund - bank_fund)
                total_diff = abs(payroll_total - bank_total)
                
                tolerance = 0.01  # 允许的误差范围
                
                if social_diff > tolerance or fund_diff > tolerance:
                    result_df.at[idx, 'has_difference'] = True
                    employees_with_differences.append(employee_id)
                    
                    # 记录差异详情
                    diff_note = []
                    if social_diff > tolerance:
                        diff_note.append(f"社保差异: {payroll_social} vs {bank_social}")
                    if fund_diff > tolerance:
                        diff_note.append(f"公积金差异: {payroll_fund} vs {bank_fund}")
                    
                    result_df.at[idx, 'difference_note'] = '; '.join(diff_note)
                    
                    differences_details.append({
                        'employee_id': employee_id,
                        'name': row['name'],
                        'social_security_payroll': payroll_social,
                        'social_security_bank': bank_social,
                        'social_security_diff': payroll_social - bank_social,
                        'housing_fund_payroll': payroll_fund,
                        'housing_fund_bank': bank_fund,
                        'housing_fund_diff': payroll_fund - bank_fund,
                        'total_payroll': payroll_total,
                        'total_bank': bank_total,
                        'total_diff': payroll_total - bank_total
                    })
                    
                    logger.info(f"发现差异: {employee_id} - {row['name']}")
                    if social_diff > tolerance:
                        logger.info(f"  社保: 工资表 {payroll_social} ≠ 银行 {bank_social}")
                    if fund_diff > tolerance:
                        logger.info(f"  公积金: 工资表 {payroll_fund} ≠ 银行 {bank_fund}")
            
            else:
                # 银行记录缺失
                result_df.at[idx, 'has_difference'] = True
                result_df.at[idx, 'difference_note'] = '银行记录缺失'
                employees_with_differences.append(employee_id)
                
                differences_details.append({
                    'employee_id': employee_id,
                    'name': row['name'],
                    'note': '银行记录缺失'
                })
                
                logger.warning(f"银行记录缺失: {employee_id} - {row['name']}")
        
        # 检查银行有但工资表没有的记录
        bank_only_ids = set(bank_data.keys()) - set(result_df['employee_id'].astype(str))
        if bank_only_ids:
            logger.warning(f"银行有但工资表没有的员工: {bank_only_ids}")
        
        logger.info(f"比较完成，共发现 {len(employees_with_differences)} 个有差异的员工")
        
        return result_df, employees_with_differences, differences_details
    
    def mark_red_in_excel(self, payroll_df, employees_with_differences):
        """在Excel中将有差异的员工姓名标红"""
        logger.info("开始在Excel中标记差异员工...")
        
        try:
            # 加载工作簿
            wb = load_workbook(self.payroll_excel)
            ws = wb.active
            
            # 查找姓名列的索引
            name_col_idx = None
            emp_id_col_idx = None
            
            # 查找列索引（从第一行）
            for col in range(1, ws.max_column + 1):
                cell_value = str(ws.cell(row=1, column=col).value).lower().strip()
                if 'name' in cell_value:
                    name_col_idx = col
                elif 'employee_id' in cell_value or 'emp_id' in cell_value:
                    emp_id_col_idx = col
            
            # 如果没有找到特定的列名，尝试默认位置
            if name_col_idx is None:
                name_col_idx = 2  # 假设姓名在第2列
            if emp_id_col_idx is None:
                emp_id_col_idx = 1  # 假设员工ID在第1列
            
            logger.info(f"姓名列: {name_col_idx}, 员工ID列: {emp_id_col_idx}")
            
            # 标记有差异的员工
            marked_count = 0
            for row in range(2, ws.max_row + 1):  # 从第2行开始（跳过标题行）
                emp_id_cell = ws.cell(row=row, column=emp_id_col_idx)
                emp_id_value = str(emp_id_cell.value).strip()
                
                if emp_id_value in employees_with_differences:
                    name_cell = ws.cell(row=row, column=name_col_idx)
                    
                    # 应用红色填充
                    name_cell.fill = self.red_fill
                    name_cell.font = self.red_font
                    marked_count += 1
                    
                    logger.info(f"标记: 行{row}, 员工 {emp_id_value}")
            
            # 保存为新的Excel文件
            wb.save(self.output_excel)
            logger.info(f"Excel标记完成，共标记 {marked_count} 个员工")
            
            return True
            
        except Exception as e:
            logger.error(f"标记Excel失败: {e}")
            return False
    
    def generate_audit_report(self, result_df, differences_details):
        """生成审计报告"""
        logger.info("正在生成审计报告...")
        
        try:
            with open(self.report_file, 'w', encoding='utf-8') as f:
                f.write("=" * 80 + "\n")
                f.write("社保公积金审计报告\n")
                f.write("=" * 80 + "\n\n")
                
                f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"工资表文件: {self.payroll_excel}\n")
                f.write(f"银行流水文件: {self.bank_pdf}\n")
                f.write(f"输出文件: {self.output_excel}\n\n")
                
                # 总体统计
                total_employees = len(result_df)
                employees_with_diff = result_df['has_difference'].sum()
                
                f.write("一、总体统计\n")
                f.write("-" * 80 + "\n")
                f.write(f"总员工数: {total_employees}\n")
                f.write(f"有差异的员工数: {employees_with_diff}\n")
                f.write(f"差异比例: {employees_with_diff/total_employees*100:.1f}%\n\n")
                
                # 差异详情
                f.write("二、差异详情\n")
                f.write("-" * 80 + "\n")
                
                if employees_with_diff == 0:
                    f.write("✓ 所有员工社保公积金金额核对一致，无差异。\n\n")
                else:
                    f.write("以下员工社保公积金金额存在差异:\n\n")
                    
                    for diff in differences_details:
                        f.write(f"员工ID: {diff['employee_id']}\n")
                        f.write(f"姓名: {diff['name']}\n")
                        
                        if 'note' in diff and diff['note'] == '银行记录缺失':
                            f.write(f"状态: {diff['note']}\n")
                        else:
                            # 显示详细差异
                            if 'social_security_diff' in diff:
                                social_diff = diff['social_security_diff']
                                if abs(social_diff) > 0.01:
                                    f.write(f"社保差异: {diff['social_security_payroll']} (工资表) vs {diff['social_security_bank']} (银行) = {social_diff:+.2f}\n")
                            
                            if 'housing_fund_diff' in diff:
                                fund_diff = diff['housing_fund_diff']
                                if abs(fund_diff) > 0.01:
                                    f.write(f"公积金差异: {diff['housing_fund_payroll']} (工资表) vs {diff['housing_fund_bank']} (银行) = {fund_diff:+.2f}\n")
                            
                            if 'total_diff' in diff:
                                total_diff = diff['total_diff']
                                if abs(total_diff) > 0.01:
                                    f.write(f"总额差异: {diff['total_payroll']} (工资表) vs {diff['total_bank']} (银行) = {total_diff:+.2f}\n")
                        
                        f.write("-" * 40 + "\n\n")
                
                # 详细对比表
                f.write("三、详细对比表\n")
                f.write("-" * 80 + "\n")
                
                # 简化的对比表
                for idx, row in result_df.iterrows():
                    if row['has_difference']:
                        status = "⚠️ 有差异"
                    else:
                        status = "✓ 正常"
                    
                    f.write(f"{row['employee_id']} | {row['name']} | 社保: {row['social_security']} vs {row['bank_social_security']:.2f} | "
                           f"公积金: {row['housing_fund']} vs {row['bank_housing_fund']:.2f} | {status}\n")
                
                f.write("\n四、处理建议\n")
                f.write("-" * 80 + "\n")
                f.write("1. 标红姓名的员工需要重点核对\n")
                f.write("2. 建议与银行和HR部门确认正确金额\n")
                f.write("3. 更新工资表中的错误数据\n")
                f.write("4. 保留此报告作为审计依据\n")
            
            logger.info(f"审计报告已生成: {self.report_file}")
            return True
            
        except Exception as e:
            logger.error(f"生成审计报告失败: {e}")
            return False
    
    def create_comparison_csv(self, result_df):
        """生成详细的对比CSV文件"""
        output_csv = "assets/task_dependency/mcp_hr/comparison_details.csv"
        
        try:
            # 选择需要的列
            comparison_df = result_df[[
                'employee_id', 'name', 
                'social_security', 'bank_social_security', 'social_security_diff',
                'housing_fund', 'bank_housing_fund', 'housing_fund_diff',
                'total_contrib', 'bank_total', 'total_diff',
                'has_difference', 'difference_note'
            ]]
            
            # 重命名列以更清晰
            comparison_df = comparison_df.rename(columns={
                'social_security': 'payroll_social_security',
                'housing_fund': 'payroll_housing_fund',
                'total_contrib': 'payroll_total',
                'has_difference': 'difference_flag',
                'difference_note': 'notes'
            })
            
            # 保存CSV
            comparison_df.to_csv(output_csv, index=False, encoding='utf-8-sig')
            logger.info(f"详细对比CSV已生成: {output_csv}")
            
            return output_csv
            
        except Exception as e:
            logger.error(f"生成对比CSV失败: {e}")
            return None
    
    def run(self):
        """运行审计流程"""
        logger.info("=" * 80)
        logger.info("开始社保公积金审计")
        logger.info("=" * 80)
        
        # 1. 从PDF提取银行数据
        bank_data = self.extract_data_from_pdf()
        if not bank_data:
            logger.error("无法提取银行数据，审计终止")
            return False
        
        # 2. 加载工资表数据
        payroll_df = self.load_payroll_data()
        if payroll_df is None:
            logger.error("无法加载工资表数据，审计终止")
            return False
        
        # 3. 比较数据
        result_df, diff_employees, diff_details = self.compare_and_mark_differences(payroll_df, bank_data)
        
        # 4. 在Excel中标记差异
        if diff_employees:
            success = self.mark_red_in_excel(payroll_df, diff_employees)
            if not success:
                logger.error("标记Excel失败")
        
        # 5. 生成审计报告
        self.generate_audit_report(result_df, diff_details)
        
        # 6. 生成详细对比CSV
        self.create_comparison_csv(result_df)
        
        # 打印总结
        logger.info("\n" + "=" * 80)
        logger.info("审计完成!")
        logger.info("=" * 80)
        logger.info(f"工资表员工数: {len(payroll_df)}")
        logger.info(f"银行记录数: {len(bank_data)}")
        logger.info(f"有差异的员工数: {len(diff_employees)}")
        logger.info(f"输出文件:")
        logger.info(f"  1. 标红后的Excel: {self.output_excel}")
        logger.info(f"  2. 审计报告: {self.report_file}")
        logger.info(f"  3. 详细对比CSV: assets/task_dependency/mcp_hr/comparison_details.csv")
        
        if diff_employees:
            logger.info("\n有差异的员工:")
            for emp_id in diff_employees:
                employee_name = payroll_df[payroll_df['employee_id'] == emp_id]['name'].iloc[0]
                logger.info(f"  - {emp_id}: {employee_name}")
        
        return True

# 安装所需库的函数
def install_requirements():
    """安装必要的Python库"""
    import subprocess
    import sys
    
    requirements = [
        'pandas',
        'pdfplumber',
        'openpyxl'
    ]
    
    print("检查并安装必要的库...")
    for package in requirements:
        try:
            __import__(package.replace('-', '_'))
            print(f"✓ {package} 已安装")
        except ImportError:
            print(f"正在安装 {package}...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package])
                print(f"✓ {package} 安装成功")
            except:
                print(f"✗ {package} 安装失败")
    
    print("\n所有必要的库已准备就绪。")

# 主程序
def main():
    print("=" * 80)
    print("社保公积金核对系统")
    print("=" * 80)
    
    # 检查并安装依赖
    install_requirements()
    
    print("\n" + "=" * 80)
    print("开始审计流程...")
    print("=" * 80)
    
    # 创建审计器实例并运行
    auditor = SocialSecurityAuditor()
    
    try:
        success = auditor.run()
        
        if success:
            print("\n✅ 审计流程完成！")
            print("请查看以下文件:")
            print(f"  1. 标红后的工资表: {auditor.output_excel}")
            print(f"  2. 详细审计报告: {auditor.report_file}")
            print(f"  3. 数据对比表: assets/task_dependency/mcp_hr/comparison_details.csv")
        else:
            print("\n❌ 审计流程失败，请检查日志和错误信息。")
            
    except Exception as e:
        print(f"\n❌ 审计过程中发生错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()