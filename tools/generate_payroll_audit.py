#!/usr/bin/env python3
"""
Generate payroll.xlsx and bank_statement.pdf for hr_social_security_audit task.
"""
import os
import pandas as pd
from pathlib import Path

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False
    print("Warning: reportlab not available, will create text file instead")

def generate_payroll_files():
    """Generate payroll.xlsx with some incorrect values and bank_statement.pdf."""
    base_dir = Path(__file__).parent.parent / "assets" / "task_dependency" / "mcp_hr"
    base_dir.mkdir(parents=True, exist_ok=True)
    
    # Define employees
    employees = [
        {'employee_id': 'E001', 'name': 'Alice Smith'},
        {'employee_id': 'E002', 'name': 'Bob Johnson'},
        {'employee_id': 'E003', 'name': 'Charlie Davis'},
        {'employee_id': 'E004', 'name': 'Diana Lee'},
        {'employee_id': 'E005', 'name': 'Ethan Brown'},
        {'employee_id': 'E006', 'name': 'Fiona Chen'},
        {'employee_id': 'E007', 'name': 'George Wilson'},
        {'employee_id': 'E008', 'name': 'Helen Taylor'},
    ]
    
    # Generate correct bank statement amounts
    bank_data = []
    for i, emp in enumerate(employees):
        ss = 3000 + i * 100  # Social security
        hf = 2000 + i * 80   # Housing fund
        bank_data.append({
            'employee_id': emp['employee_id'],
            'name': emp['name'],
            'social_security': float(ss),
            'housing_fund': float(hf),
            'total_contrib': float(ss + hf),
        })
    
    # Create payroll.xlsx with some incorrect entries
    # E002: social_security wrong (+150)
    # E004: housing_fund wrong (-200)
    # E006: social_security wrong (+50)
    payroll_data = []
    for row in bank_data:
        r = row.copy()
        if r['employee_id'] == 'E002':
            r['social_security'] = r['social_security'] + 150
        elif r['employee_id'] == 'E004':
            r['housing_fund'] = r['housing_fund'] - 200
        elif r['employee_id'] == 'E006':
            r['social_security'] = r['social_security'] + 50
        r['total_contrib'] = r['social_security'] + r['housing_fund']
        payroll_data.append(r)
    
    # Create DataFrame and save
    payroll_df = pd.DataFrame(payroll_data)
    payroll_path = base_dir / 'payroll.xlsx'
    payroll_df.to_excel(payroll_path, index=False)
    print(f"Generated: {payroll_path}")
    
    # Create bank_statement.pdf
    pdf_path = base_dir / 'bank_statement.pdf'
    
    if HAS_REPORTLAB:
        c = canvas.Canvas(str(pdf_path), pagesize=A4)
        width, height = A4
        
        y = height - 50
        c.setFont('Helvetica-Bold', 16)
        c.drawString(50, y, 'Bank Social Security & Housing Fund Statement')
        y -= 30
        
        c.setFont('Helvetica-Bold', 11)
        header_y = y - 20
        c.drawString(50, header_y, 'Employee ID')
        c.drawString(150, header_y, 'Name')
        c.drawString(300, header_y, 'Social Security')
        c.drawString(450, header_y, 'Housing Fund')
        c.drawString(550, header_y, 'Total')
        y = header_y - 25
        
        c.setFont('Helvetica', 10)
        for row in bank_data:
            if y < 80:
                c.showPage()
                y = height - 50
                c.setFont('Helvetica', 10)
            
            c.drawString(50, y, row['employee_id'])
            c.drawString(150, y, row['name'])
            c.drawString(300, y, f"{row['social_security']:.2f}")
            c.drawString(450, y, f"{row['housing_fund']:.2f}")
            c.drawString(550, y, f"{row['total_contrib']:.2f}")
            y -= 20
        
        c.showPage()
        c.save()
        print(f"Generated: {pdf_path}")
    else:
        # Fallback: create a simple text file (can be converted to PDF later)
        txt_path = base_dir / 'bank_statement.txt'
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write("Bank Social Security & Housing Fund Statement\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"{'Employee ID':<15} {'Name':<20} {'Social Security':<18} {'Housing Fund':<15} {'Total':<10}\n")
            f.write("-" * 80 + "\n")
            for row in bank_data:
                f.write(f"{row['employee_id']:<15} {row['name']:<20} {row['social_security']:<18.2f} {row['housing_fund']:<15.2f} {row['total_contrib']:<10.2f}\n")
        print(f"Generated: {txt_path} (text file, convert to PDF manually if needed)")
        # Also create a simple PDF using fpdf if available
        try:
            from fpdf import FPDF
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font('Arial', 'B', 16)
            pdf.cell(0, 10, 'Bank Social Security & Housing Fund Statement', 0, 1)
            pdf.set_font('Arial', 'B', 11)
            pdf.cell(30, 10, 'Employee ID', 1)
            pdf.cell(40, 10, 'Name', 1)
            pdf.cell(40, 10, 'Social Security', 1)
            pdf.cell(35, 10, 'Housing Fund', 1)
            pdf.cell(30, 10, 'Total', 1)
            pdf.ln()
            pdf.set_font('Arial', '', 10)
            for row in bank_data:
                pdf.cell(30, 10, row['employee_id'], 1)
                pdf.cell(40, 10, row['name'], 1)
                pdf.cell(40, 10, f"{row['social_security']:.2f}", 1)
                pdf.cell(35, 10, f"{row['housing_fund']:.2f}", 1)
                pdf.cell(30, 10, f"{row['total_contrib']:.2f}", 1)
                pdf.ln()
            pdf.output(str(pdf_path))
            print(f"Generated: {pdf_path} (using fpdf)")
        except ImportError:
            print("Note: fpdf not available, created text file instead")
    
    # Also create payroll_gold.xlsx (corrected version)
    payroll_gold_df = pd.DataFrame(bank_data)
    payroll_gold_path = base_dir / 'payroll_gold.xlsx'
    payroll_gold_df.to_excel(payroll_gold_path, index=False)
    print(f"Generated: {payroll_gold_path}")
    
    print("\nSummary:")
    print(f"  payroll.xlsx: Contains incorrect values for E002, E004, E006")
    print(f"  payroll_gold.xlsx: Contains all correct values")
    print(f"  bank_statement.pdf: Contains correct values from bank")

if __name__ == "__main__":
    generate_payroll_files()

