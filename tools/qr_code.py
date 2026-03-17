import pandas as pd
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers import RoundedModuleDrawer
from qrcode.image.styles.colormasks import RadialGradiantColorMask
from docx import Document
from docx.shared import Inches, Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL
import os
from pathlib import Path
from PIL import Image
import logging
from datetime import datetime

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AssetQRCodeGenerator:
    def __init__(self):
        # 文件路径
        self.assets_csv = "assets.csv"
        self.template_docx = "label_template.docx"  # Word标签模板
        self.output_docx = "asset_labels_output.docx"
        
        # 目录设置
        self.qr_code_dir = "qr_codes"
        self.output_dir = "output"
        
        # 标签设置
        self.labels_per_page = 10  # 每页10个标签
        self.label_width = Cm(4.5)  # 标签宽度
        self.label_height = Cm(2.5)  # 标签高度
        self.margin = Cm(0.5)  # 页边距
        
        # 二维码设置
        self.qr_size = 200  # 二维码像素大小
        self.qr_border = 2  # 二维码边框
        
        # 确保目录存在
        Path(self.qr_code_dir).mkdir(parents=True, exist_ok=True)
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
        
        # 如果没有模板文件，创建一个默认模板
        if not os.path.exists(self.template_docx):
            self.create_default_template()
    
    def create_default_template(self):
        """Create default English Word label template"""
        logger.info("Creating default label template (English)...")
        doc = Document()
        
        # Set page
        section = doc.sections[0]
        section.page_height = Cm(29.7)  # A4 height
        section.page_width = Cm(21)     # A4 width
        section.top_margin = Cm(1.5)
        section.bottom_margin = Cm(1.5)
        section.left_margin = Cm(1.5)
        section.right_margin = Cm(1.5)
        
        # Add title
        doc.add_heading('Asset Label Template', 0)
        doc.add_paragraph('This is an asset label template with 10 labels per page.')
        
        # Create label table (2 columns × 5 rows = 10 labels)
        table = doc.add_table(rows=5, cols=2)
        table.autofit = False
        
        # Set table style
        for row in table.rows:
            row.height = self.label_height
            for cell in row.cells:
                cell.width = self.label_width
                # Add placeholders
                cell.text = "Asset: {{asset_name}}\n\nQR Code: {{qr_code}}"
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        doc.save(self.template_docx)
        logger.info(f"Default template created: {self.template_docx}")
    
    def load_assets_data(self):
        """加载资产数据"""
        try:
            # 尝试不同的编码
            encodings = ['utf-8', 'gbk', 'gb2312', 'utf-8-sig']
            
            for encoding in encodings:
                try:
                    df = pd.read_csv(self.assets_csv, encoding=encoding)
                    logger.info(f"资产数据加载成功，编码: {encoding}")
                    logger.info(f"共 {len(df)} 条资产记录")
                    logger.info(f"列名: {list(df.columns)}")
                    return df
                except UnicodeDecodeError:
                    continue
            
            # 如果都失败，使用错误忽略
            df = pd.read_csv(self.assets_csv, encoding='utf-8', errors='ignore')
            logger.warning("使用错误忽略模式加载资产数据")
            return df
            
        except Exception as e:
            logger.error(f"加载资产数据失败: {e}")
            
            # 创建示例数据用于测试
            logger.info("创建示例资产数据...")
            sample_data = {
                'asset_id': ['IT-001', 'IT-002', 'IT-003', 'IT-004', 'IT-005',
                            'IT-006', 'IT-007', 'IT-008', 'IT-009', 'IT-010',
                            'IT-011', 'IT-012', 'IT-013', 'IT-014', 'IT-015'],
                'asset_name': ['Laptop-Dell XPS 15', 'Desktop-HP EliteDesk', 'Monitor-LG 27UL850',
                            'Printer-Canon imageCLASS', 'Scanner-Epson WorkForce',
                            'Projector-BenQ MH535', 'Server-HPE ProLiant', 
                            'Switch-Cisco SG350', 'Router-Netgear Nighthawk',
                            'IP Phone-Polycom VVX', 'Webcam-Logitech Brio',
                            'Conference System-Jabra Speak', 'External SSD-Samsung T7',
                            'USB Drive-SanDisk Extreme', 'Shredder-AmazonBasics'],
                'category': ['Electronics', 'Electronics', 'Electronics', 'Office Equipment', 'Office Equipment',
                            'Office Equipment', 'IT Equipment', 'Networking', 'Networking', 'Telecom',
                            'Electronics', 'Conference', 'Storage', 'Storage', 'Office Equipment'],
                'location': ['Room 101', 'Room 102', 'Room 103', 'Room 201', 'Room 202',
                            'Conference Room', 'Server Room', 'Server Room', 'IT Office', 'Reception',
                            'Meeting Room', 'Conference Room', 'Storage Room', 'IT Department', 'Admin Office'],
                'purchase_date': ['2023-01-15', '2023-02-20', '2023-03-10', '2023-01-25', '2023-04-05',
                                '2023-05-12', '2023-06-18', '2023-07-22', '2023-08-30', '2023-09-05',
                                '2023-10-11', '2023-11-15', '2023-12-20', '2024-01-08', '2024-02-14'],
                'value': [1800, 1200, 600, 400, 350, 900, 3500, 800, 200, 300,
                        250, 1200, 150, 80, 120],
                'responsible_person': ['John Smith', 'Emma Johnson', 'Michael Brown', 'Sarah Davis', 'David Wilson',
                                    'Lisa Miller', 'Robert Taylor', 'Jennifer Anderson', 'Thomas Martinez', 'Maria Garcia',
                                    'William Rodriguez', 'Jessica Lee', 'James Thomas', 'Patricia Jackson', 'Charles White']
            }
            
            df = pd.DataFrame(sample_data)
            # 保存示例数据
            df.to_csv(self.assets_csv, index=False, encoding='utf-8-sig')
            logger.info(f"示例资产数据已保存到: {self.assets_csv}")
            
            return df
    
    def generate_qr_code(self, asset_data, asset_id):
        """为单个资产生成二维码"""
        try:
            # 准备二维码内容
            qr_content = self.prepare_qr_content(asset_data, asset_id)
            
            # 创建二维码
            qr = qrcode.QRCode(
                version=3,  # 版本号，控制二维码大小
                error_correction=qrcode.constants.ERROR_CORRECT_H,  # 高容错率
                box_size=10,  # 每个小格子的像素大小
                border=self.qr_border,  # 边框格子数
            )
            
            qr.add_data(qr_content)
            qr.make(fit=True)
            
            # 创建美化版的二维码
            img = qr.make_image(
                image_factory=StyledPilImage,
                module_drawer=RoundedModuleDrawer(),  # 圆角模块
                color_mask=RadialGradiantColorMask(
                    back_color=(255, 255, 255),  # 白色背景
                    center_color=(0, 102, 204),  # 中心蓝色
                    edge_color=(0, 51, 102)  # 边缘深蓝色
                )
            )
            
            # 调整大小
            img = img.resize((self.qr_size, self.qr_size), Image.Resampling.LANCZOS)
            
            # 保存二维码图片
            qr_filename = f"{asset_id}_qr.png"
            qr_path = os.path.join(self.qr_code_dir, qr_filename)
            img.save(qr_path, 'PNG')
            
            logger.info(f"生成二维码: {qr_path}")
            return qr_path, qr_content
            
        except Exception as e:
            logger.error(f"生成二维码失败 {asset_id}: {e}")
            return None, None
    
    def prepare_qr_content(self, asset_data, asset_id):
        """准备二维码内容"""
        # 可以根据需求调整二维码内容格式
        content_lines = [
        f"=== ASSET INFORMATION ===",
        f"Asset ID: {asset_id}",
        f"Asset Name: {asset_data.get('asset_name', 'N/A')}",
        f"Category: {asset_data.get('category', 'N/A')}",
        f"Location: {asset_data.get('location', 'N/A')}",
        f"Responsible Person: {asset_data.get('responsible_person', 'N/A')}",
        f"Purchase Date: {asset_data.get('purchase_date', 'N/A')}",
        f"Value: ${asset_data.get('value', 0):,.2f}",
        f"Updated: {datetime.now().strftime('%Y-%m-%d')}"
    ]
        
        return "\n".join(content_lines)
    
    def generate_all_qr_codes(self, assets_df):
        """为所有资产生成二维码"""
        qr_data = {}
        
        logger.info("开始生成所有资产二维码...")
        
        for idx, row in assets_df.iterrows():
            asset_id = str(row.get('asset_id', f'ASSET-{idx+1:03d}')).strip()
            
            logger.info(f"处理资产 {idx+1}/{len(assets_df)}: {asset_id}")
            
            qr_path, qr_content = self.generate_qr_code(row.to_dict(), asset_id)
            
            if qr_path:
                qr_data[asset_id] = {
                    'qr_path': qr_path,
                    'qr_content': qr_content,
                    'asset_data': row.to_dict()
                }
        
        logger.info(f"二维码生成完成，共生成 {len(qr_data)} 个二维码")
        return qr_data
    
    def create_labels_document(self, qr_data):
        """创建标签文档"""
        logger.info("开始创建标签文档...")
        
        try:
            # 加载模板文档
            if os.path.exists(self.template_docx):
                doc = Document(self.template_docx)
                logger.info(f"使用模板: {self.template_docx}")
            else:
                doc = Document()
                logger.info("创建新文档")
            
            # 清空文档内容（如果是新模板）
            if len(doc.paragraphs) > 0 and "资产标签模板" in doc.paragraphs[0].text:
                # 清空模板内容
                for element in doc.element.body:
                    if element.tag.endswith('p') or element.tag.endswith('tbl'):
                        doc.element.body.remove(element)
                logger.info("已清空模板内容")
            
            # 设置页面
            section = doc.sections[0]
            section.page_height = Cm(29.7)  # A4高度
            section.page_width = Cm(21)     # A4宽度
            section.top_margin = self.margin
            section.bottom_margin = self.margin
            section.left_margin = self.margin
            section.right_margin = self.margin
            
            # 计算每页能放多少个标签
            assets_list = list(qr_data.items())
            total_assets = len(assets_list)
            
            # 分页处理
            page_count = 0
            start_idx = 0
            
            while start_idx < total_assets:
                page_count += 1
                end_idx = min(start_idx + self.labels_per_page, total_assets)
                page_assets = assets_list[start_idx:end_idx]
                
                logger.info(f"创建第 {page_count} 页: 资产 {start_idx+1} 到 {end_idx}")
                
                # 添加页码（如果不是第一页）
                if page_count > 1:
                    doc.add_page_break()
                    # 添加页脚
                    footer_para = doc.add_paragraph(f"第 {page_count} 页")
                    footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    footer_para.runs[0].font.size = Pt(9)
                    footer_para.runs[0].font.color.rgb = RGBColor(128, 128, 128)
                
                # 创建标签表格
                # 计算行列：每页10个，可以是2×5或5×2
                if self.labels_per_page == 10:
                    rows, cols = 5, 2  # 5行2列
                else:
                    # 自动计算最佳布局
                    cols = min(4, self.labels_per_page)  # 最多4列
                    rows = (self.labels_per_page + cols - 1) // cols
                
                table = doc.add_table(rows=rows, cols=cols)
                table.autofit = False
                table.allow_autofit = False
                
                # 设置表格样式
                for row in table.rows:
                    row.height = self.label_height
                    for cell in row.cells:
                        cell.width = self.label_width
                
                # 填充标签
                asset_index = 0
                for row_idx in range(rows):
                    for col_idx in range(cols):
                        if asset_index < len(page_assets):
                            asset_id, asset_info = page_assets[asset_index]
                            self.fill_label_cell(
                                table.cell(row_idx, col_idx),
                                asset_id,
                                asset_info
                            )
                            asset_index += 1
                        else:
                            # 空单元格
                            cell = table.cell(row_idx, col_idx)
                            cell.text = ""
                
                start_idx = end_idx
            
            # 保存文档
            output_path = os.path.join(self.output_dir, self.output_docx)
            doc.save(output_path)
            logger.info(f"标签文档已保存: {output_path}")
            
            return output_path
            
        except Exception as e:
            logger.error(f"创建标签文档失败: {e}")
            return None
    
    def fill_label_cell(self, cell, asset_id, asset_info):
        """Fill a single label cell (English)"""
        try:
            # Clear cell content
            cell.text = ""
            
            # Add asset name
            asset_name = asset_info['asset_data'].get('asset_name', asset_id)
            
            # Name paragraph
            name_para = cell.paragraphs[0]
            name_run = name_para.add_run(f"{asset_name}")
            name_run.font.size = Pt(11)
            name_run.font.bold = True
            name_run.font.color.rgb = RGBColor(0, 0, 0)  # Black
            name_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Add empty line
            cell.add_paragraph()
            
            # Add QR code image
            qr_path = asset_info['qr_path']
            if os.path.exists(qr_path):
                # Calculate image size (fit to cell)
                qr_size_cm = 1.8  # QR code size in cm
                qr_size_inches = qr_size_cm / 2.54  # Convert to inches
                
                qr_para = cell.add_paragraph()
                qr_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                
                try:
                    qr_run = qr_para.add_run()
                    qr_run.add_picture(qr_path, width=Inches(qr_size_inches))
                except Exception as e:
                    logger.warning(f"Failed to add QR code image {asset_id}: {e}")
                    # Add text alternative
                    alt_run = qr_para.add_run("[QR Code]")
                    alt_run.font.size = Pt(8)
                    alt_run.font.color.rgb = RGBColor(128, 128, 128)
            
            # Add asset ID
            id_para = cell.add_paragraph()
            id_run = id_para.add_run(f"Asset ID: {asset_id}")
            id_run.font.size = Pt(8)
            id_run.font.color.rgb = RGBColor(64, 64, 64)  # Dark gray
            id_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Add other information (if space allows)
            asset_data = asset_info['asset_data']
            if 'location' in asset_data:
                loc_para = cell.add_paragraph()
                loc_run = loc_para.add_run(f"Location: {asset_data['location']}")
                loc_run.font.size = Pt(8)
                loc_run.font.color.rgb = RGBColor(64, 64, 64)
                loc_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Set cell vertical alignment
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            
        except Exception as e:
            logger.error(f"Failed to fill label cell {asset_id}: {e}")
            # Add simple text as fallback
            cell.text = f"Asset: {asset_name}\nID: {asset_id}"
    
    def generate_summary_report(self, assets_df, qr_data):
        """生成汇总报告"""
        report_path = os.path.join(self.output_dir, "asset_qr_summary.csv")
        
        try:
            # 创建汇总数据
            summary_data = []
            
            for idx, row in assets_df.iterrows():
                asset_id = str(row.get('asset_id', f'ASSET-{idx+1:03d}')).strip()
                
                if asset_id in qr_data:
                    qr_info = qr_data[asset_id]
                    summary_data.append({
                        'asset_id': asset_id,
                        'asset_name': row.get('asset_name', ''),
                        'category': row.get('category', ''),
                        'location': row.get('location', ''),
                        'responsible_person': row.get('responsible_person', ''),
                        'qr_file': os.path.basename(qr_info['qr_path']),
                        'qr_content_preview': qr_info['qr_content'][:100] + "..." if len(qr_info['qr_content']) > 100 else qr_info['qr_content']
                    })
                else:
                    summary_data.append({
                        'asset_id': asset_id,
                        'asset_name': row.get('asset_name', ''),
                        'category': row.get('category', ''),
                        'location': row.get('location', ''),
                        'responsible_person': row.get('responsible_person', ''),
                        'qr_file': '生成失败',
                        'qr_content_preview': 'N/A'
                    })
            
            # 保存为CSV
            summary_df = pd.DataFrame(summary_data)
            summary_df.to_csv(report_path, index=False, encoding='utf-8-sig')
            
            logger.info(f"汇总报告已保存: {report_path}")
            
            # 同时生成文本报告
            txt_report_path = os.path.join(self.output_dir, "asset_qr_summary.txt")
            with open(txt_report_path, 'w', encoding='utf-8') as f:
                f.write("资产二维码生成汇总报告\n")
                f.write("=" * 80 + "\n\n")
                f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"总资产数: {len(assets_df)}\n")
                f.write(f"成功生成二维码: {len(qr_data)}\n")
                f.write(f"失败: {len(assets_df) - len(qr_data)}\n\n")
                
                f.write("详细信息:\n")
                f.write("-" * 80 + "\n")
                for item in summary_data:
                    f.write(f"资产ID: {item['asset_id']}\n")
                    f.write(f"资产名称: {item['asset_name']}\n")
                    f.write(f"二维码文件: {item['qr_file']}\n")
                    f.write("-" * 40 + "\n")
            
            logger.info(f"文本报告已保存: {txt_report_path}")
            
            return report_path
            
        except Exception as e:
            logger.error(f"生成汇总报告失败: {e}")
            return None
    
    def run(self):
        """运行主程序"""
        logger.info("=" * 80)
        logger.info("资产二维码标签生成系统")
        logger.info("=" * 80)
        
        # 1. 加载资产数据
        logger.info("\n1. 加载资产数据...")
        assets_df = self.load_assets_data()
        if assets_df is None:
            logger.error("无法加载资产数据，程序终止")
            return False
        
        # 2. 生成所有二维码
        logger.info("\n2. 生成二维码...")
        qr_data = self.generate_all_qr_codes(assets_df)
        
        if not qr_data:
            logger.error("没有生成任何二维码，程序终止")
            return False
        
        # 3. 创建标签文档
        logger.info("\n3. 创建标签文档...")
        doc_path = self.create_labels_document(qr_data)
        
        if not doc_path:
            logger.error("创建标签文档失败")
            return False
        
        # 4. 生成汇总报告
        logger.info("\n4. 生成汇总报告...")
        self.generate_summary_report(assets_df, qr_data)
        
        # 5. 输出结果
        logger.info("\n" + "=" * 80)
        logger.info("任务完成!")
        logger.info("=" * 80)
        logger.info(f"✓ 资产总数: {len(assets_df)}")
        logger.info(f"✓ 二维码生成数: {len(qr_data)}")
        logger.info(f"✓ 二维码保存目录: {self.qr_code_dir}")
        logger.info(f"✓ 标签文档: {os.path.join(self.output_dir, self.output_docx)}")
        logger.info(f"✓ 汇总报告: {os.path.join(self.output_dir, 'asset_qr_summary.csv')}")
        logger.info(f"✓ 每页标签数: {self.labels_per_page}")
        
        # 打印标签布局信息
        logger.info("\n标签布局:")
        logger.info(f"  页面大小: A4 (21cm × 29.7cm)")
        logger.info(f"  标签尺寸: {self.label_width} × {self.label_height}")
        logger.info(f"  每页排列: 5行 × 2列 = 10个标签")
        
        return True

# 安装所需库
def install_dependencies():
    """安装必要的Python库"""
    import subprocess
    import sys
    
    requirements = [
        'pandas',
        'qrcode[pil]',  # 包含PIL支持的二维码库
        'python-docx',
        'pillow'  # 图像处理库
    ]
    
    print("检查并安装必要的库...")
    for package in requirements:
        try:
            if '[' in package:
                base_package = package.split('[')[0]
                __import__(base_package.replace('-', '_'))
            else:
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

# 示例assets.csv结构
def create_sample_assets_csv():
    """创建示例assets.csv文件"""
    sample_data = {
        'asset_id': ['IT-001', 'IT-002', 'IT-003', 'IT-004', 'IT-005',
                    'IT-006', 'IT-007', 'IT-008', 'IT-009', 'IT-010',
                    'IT-011', 'IT-012', 'IT-013', 'IT-014', 'IT-015'],
        'asset_name': ['Laptop-Dell XPS 15', 'Desktop-HP EliteDesk', 'Monitor-LG 27UL850',
                      'Printer-Canon imageCLASS', 'Scanner-Epson WorkForce',
                      'Projector-BenQ MH535', 'Server-HPE ProLiant', 
                      'Switch-Cisco SG350', 'Router-Netgear Nighthawk',
                      'IP Phone-Polycom VVX', 'Webcam-Logitech Brio',
                      'Conference System-Jabra Speak', 'External SSD-Samsung T7',
                      'USB Drive-SanDisk Extreme', 'Shredder-AmazonBasics'],
        'category': ['Electronics', 'Electronics', 'Electronics', 'Office Equipment', 'Office Equipment',
                    'Office Equipment', 'IT Equipment', 'Networking', 'Networking', 'Telecom',
                    'Electronics', 'Conference', 'Storage', 'Storage', 'Office Equipment'],
        'location': ['Room 101', 'Room 102', 'Room 103', 'Room 201', 'Room 202',
                    'Conference Room', 'Server Room', 'Server Room', 'IT Office', 'Reception',
                    'Meeting Room', 'Conference Room', 'Storage Room', 'IT Department', 'Admin Office'],
        'purchase_date': ['2023-01-15', '2023-02-20', '2023-03-10', '2023-01-25', '2023-04-05',
                         '2023-05-12', '2023-06-18', '2023-07-22', '2023-08-30', '2023-09-05',
                         '2023-10-11', '2023-11-15', '2023-12-20', '2024-01-08', '2024-02-14'],
        'value': [1800, 1200, 600, 400, 350, 900, 3500, 800, 200, 300,
                  250, 1200, 150, 80, 120],
        'responsible_person': ['John Smith', 'Emma Johnson', 'Michael Brown', 'Sarah Davis', 'David Wilson',
                              'Lisa Miller', 'Robert Taylor', 'Jennifer Anderson', 'Thomas Martinez', 'Maria Garcia',
                              'William Rodriguez', 'Jessica Lee', 'James Thomas', 'Patricia Jackson', 'Charles White']
    }
    
    df = pd.DataFrame(sample_data)
    df.to_csv("assets.csv", index=False, encoding='utf-8-sig')
    print("✓ 示例assets.csv已创建")

# 主程序
def main():
    print("=" * 80)
    print("资产二维码标签批量生成系统")
    print("=" * 80)
    
    # 检查并安装依赖
    install_dependencies()
    
    # 如果assets.csv不存在，创建示例文件
    if not os.path.exists("assets.csv"):
        print("\nassets.csv文件不存在，创建示例文件...")
        create_sample_assets_csv()
        print("请根据需要修改assets.csv文件，然后重新运行程序。")
        print("示例文件已创建，你可以:")
        print("  1. 直接运行程序查看效果")
        print("  2. 修改assets.csv后重新运行")
        response = input("\n是否继续使用示例文件运行? (y/n): ")
        if response.lower() != 'y':
            return
    
    print("\n" + "=" * 80)
    print("开始生成资产二维码标签...")
    print("=" * 80)
    
    # 创建生成器实例并运行
    generator = AssetQRCodeGenerator()
    
    try:
        success = generator.run()
        
        if success:
            print("\n✅ 资产二维码标签生成完成！")
            print("\n生成的文件:")
            print(f"  1. 二维码图片: {generator.qr_code_dir}/")
            print(f"  2. Word标签文档: {generator.output_dir}/{generator.output_docx}")
            print(f"  3. 汇总报告: {generator.output_dir}/asset_qr_summary.csv")
            print(f"  4. 汇总文本: {generator.output_dir}/asset_qr_summary.txt")
            print("\n📋 使用说明:")
            print("  1. 直接打印Word标签文档")
            print("  2. 使用不干胶纸打印标签")
            print("  3. 裁剪后粘贴到对应资产上")
        else:
            print("\n❌ 生成过程中发生错误，请检查日志。")
            
    except Exception as e:
        print(f"\n❌ 程序运行错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()