#!/usr/bin/env python3
"""
Generate expected payment plan Excel file.
This script generates the expected payment_plan_gold.xlsx by reading
the actual contract PDFs from the cache and filtering for a specific date range
(2026-01-10 to 2026-01-16).

Usage:
    python assets/task_dependency/mcp_finance/generate_payment_plan_expected.py
"""
import sys
import os
import re
from pathlib import Path
from datetime import datetime
import pandas as pd
import PyPDF2
import logging

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def extract_payment_info_from_pdf(pdf_path: str) -> dict:
    """
    Extract payment information from a contract PDF.
    """
    try:
        with open(pdf_path, 'rb') as f:
            pdf_reader = PyPDF2.PdfReader(f)
            text = ""
            for page in pdf_reader.pages:
                text += page.extract_text()
            
            # Extract supplier name
            # Try to find "Supplier Name:" from Contract Information section first
            supplier_match = re.search(r'Supplier Name:\s*(.+)', text)
            if not supplier_match:
                # Fallback to signature section but be careful of underscores
                supplier_match = re.search(r'Supplier:\s*(.+)', text)
            
            supplier = supplier_match.group(1).strip() if supplier_match else None
            
            # If we captured underscores, try to find the next line or just ignore
            if supplier and '_' in supplier:
                    # Try to use a more specific regex for the header section
                    header_match = re.search(r'Supplier Name:\s*([^\n\r]+)', text)
                    if header_match:
                        supplier = header_match.group(1).strip()
            
            # Extract payment terms
            payment_match = re.search(r'Payment Terms:\s*Net\s+(\d+)\s+days', text)
            payment_days = int(payment_match.group(1)) if payment_match else None
            
            # Extract invoice date
            invoice_match = re.search(r'Invoice Date:\s*(\d{4}-\d{2}-\d{2})', text)
            invoice_date_str = invoice_match.group(1) if invoice_match else None
            
            # Extract invoice amount
            amount_match = re.search(r'Invoice Amount:\s*\$?([\d,]+\.?\d*)', text)
            invoice_amount = float(amount_match.group(1).replace(',', '')) if amount_match else None
            
            # Extract payment due date
            due_match = re.search(r'Payment Due Date:\s*(\d{4}-\d{2}-\d{2})', text)
            due_date_str = due_match.group(1) if due_match else None
            
            if supplier and payment_days and invoice_date_str and invoice_amount is not None and due_date_str:
                return {
                    'Supplier': supplier,
                    'Payment Terms (days)': payment_days,
                    'Invoice Date': invoice_date_str,
                    'Payment Due Date': due_date_str,
                    'Amount': invoice_amount
                }
    except Exception as e:
        logger.error(f"Error reading PDF {pdf_path}: {e}")
    
    return None

def generate_expected_payment_plan(output_file: str = None):
    """Generate expected payment plan (golden file) by parsing contracts and filtering."""
    
    # Define paths
    contracts_dir = "/data2/juzheng/code/OSWorld/cache/contracts"
    if output_file is None:
        output_file = "/data2/juzheng/code/OSWorld/cache/payment_plan_gold.xlsx"
    
    # Fallback for local testing if not on VM
    if not os.path.exists("/home/user") and not os.path.exists("/data2"):
        contracts_dir = str(project_root / "cache" / "contracts")
        output_file = str(project_root / "cache" / "payment_plan_gold.xlsx")
    elif not os.path.exists(contracts_dir) and os.path.exists(str(project_root / "cache" / "contracts")):
         contracts_dir = str(project_root / "cache" / "contracts")

    logger.info(f"Reading contracts from: {contracts_dir}")
    contracts_path = Path(contracts_dir)
    
    if not contracts_path.exists():
        logger.error(f"Contracts directory not found: {contracts_path}")
        return
    
    # Define date range
    start_date = datetime(2025, 3, 15)
    end_date = datetime(2025, 3, 20)
    logger.info(f"Filtering for payments due between {start_date.strftime('%Y-%m-%d')} and {end_date.strftime('%Y-%m-%d')}")
    
    payments = []
    pdf_files = sorted([f for f in contracts_path.iterdir() if f.is_file() and f.suffix.lower() == '.pdf'])
    
    for pdf_file in pdf_files:
        info = extract_payment_info_from_pdf(str(pdf_file))
        if info:
            due_date = datetime.strptime(info['Payment Due Date'], '%Y-%m-%d')
            if start_date <= due_date <= end_date:
                payments.append(info)
                logger.info(f"  include: {info['Supplier']} (Due: {info['Payment Due Date']})")
            else:
                logger.debug(f"  exclude: {info['Supplier']} (Due: {info['Payment Due Date']})")
    
    # Sort and save
    if not payments:
        logger.warning("No payments found in range.")
        payments_df = pd.DataFrame(columns=['Supplier', 'Payment Terms (days)', 'Invoice Date', 'Payment Due Date', 'Amount'])
    else:
        payments_df = pd.DataFrame(payments)
        payments_df = payments_df.sort_values('Amount', ascending=False)
        payments_df = payments_df.reset_index(drop=True)
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payments_df.to_excel(str(output_path), index=False, engine='openpyxl')
    
    logger.info(f"Generated {output_path} with {len(payments_df)} rows.")
    return str(output_path)

if __name__ == "__main__":
    generate_expected_payment_plan()

