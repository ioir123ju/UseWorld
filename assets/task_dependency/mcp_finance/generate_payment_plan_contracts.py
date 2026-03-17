#!/usr/bin/env python3
"""
Generate 10 supplier contracts with payment terms and invoice dates.
Contracts will be saved as PDF files.

Usage:
    python tools/test/generate_payment_plan_contracts.py
"""
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import inch
    from reportlab.lib.colors import HexColor, black, red, darkblue
    from reportlab.lib import colors
except ImportError:
    print("Error: reportlab library is required. Install it with: pip install reportlab")
    sys.exit(1)

# Fixed contract data - must match between generate_contracts and generate_expected
FIXED_CONTRACTS_DATA = [
    {
        'supplier': "ABC Manufacturing Co.",
        'payment_days': 30,
        'invoice_amount': 45230.50,
        'payment_day_offset': 0  # Monday
    },
    {
        'supplier': "XYZ Logistics Ltd.",
        'payment_days': 45,
        'invoice_amount': 38250.75,
        'payment_day_offset': 1  # Tuesday
    },
    {
        'supplier': "Tech Solutions Inc.",
        'payment_days': 15,
        'invoice_amount': 28900.25,
        'payment_day_offset': 2  # Wednesday
    },
    {
        'supplier': "Global Supplies Corp.",
        'payment_days': 60,
        'invoice_amount': 15680.00,
        'payment_day_offset': 3  # Thursday
    },
    {
        'supplier': "Premium Materials LLC",
        'payment_days': 30,
        'invoice_amount': 42100.50,
        'payment_day_offset': 4  # Friday
    },
    {
        'supplier': "Industrial Equipment Co.",
        'payment_days': 90,
        'invoice_amount': 52340.25,
        'payment_day_offset': 5  # Saturday
    },
    {
        'supplier': "Digital Services Group",
        'payment_days': 30,
        'invoice_amount': 18750.75,
        'payment_day_offset': 6  # Sunday
    },
    {
        'supplier': "Construction Materials Ltd.",
        'payment_days': 45,
        'invoice_amount': 34560.00,
        'payment_day_offset': 0  # Monday
    },
    {
        'supplier': "Office Supplies Plus",
        'payment_days': 15,
        'invoice_amount': 12340.50,
        'payment_day_offset': 1  # Tuesday
    },
    {
        'supplier': "Energy Solutions Inc.",
        'payment_days': 60,
        'invoice_amount': 47890.25,
        'payment_day_offset': 2  # Wednesday
    },
]

# Fixed base date for all contract calculations (2025-03-15, a Saturday)
# This ensures all contracts use the same date reference point
FIXED_BASE_DATE = datetime(2025, 3, 15)  # Saturday, March 15, 2025
# Next week: Monday 2025-03-17 to Sunday 2025-03-23

def generate_contracts(contracts_dir: str = None):
    """Generate supplier contracts with fixed data."""
    if contracts_dir is None:
        # Default to VM path, fallback to local cache
        contracts_dir = "/home/user/contracts"
        if not os.path.exists("/home/user"):
            contracts_dir = str(project_root / "cache" / "contracts")
    
    os.makedirs(contracts_dir, exist_ok=True)
    
    # Use fixed base date instead of current date
    today = FIXED_BASE_DATE
    # Calculate next Monday from the fixed base date
    # FIXED_BASE_DATE is Saturday (weekday=5), so next Monday is 2 days later
    days_until_monday = (7 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)  # 2025-03-17 (Monday)
    
    # Generate contracts with fixed data
    contracts_data = []
    
    for i, contract_info in enumerate(FIXED_CONTRACTS_DATA):
        supplier = contract_info['supplier']
        payment_days = contract_info['payment_days']
        invoice_amount = contract_info['invoice_amount']
        payment_day_offset = contract_info['payment_day_offset']
        
        # Calculate payment date (next week's Monday + offset) - this MUST stay in next week
        payment_date = next_monday + timedelta(days=payment_day_offset)
        
        # Calculate invoice date based on payment date
        invoice_date = payment_date - timedelta(days=payment_days)
        
        # Ensure invoice date is in the past relative to the fixed base date
        # If invoice date is in the future, adjust it but KEEP payment_date in next week
        if invoice_date > today:
            # Simply set invoice date to be in the past, keeping payment_date unchanged
            # This ensures payment_date stays in next week as required
            invoice_date = today - timedelta(days=1)
            # Note: We keep payment_date as originally calculated (in next week)
            # The contract will show the adjusted invoice_date but payment_date stays in next week
        
        # Create PDF contract
        pdf_path = os.path.join(contracts_dir, f"contract_{i+1:02d}_{supplier.replace(' ', '_')}.pdf")
        c = canvas.Canvas(pdf_path, pagesize=letter)
        width, height = letter
        
        # Header with company info
        c.setFont("Helvetica-Bold", 18)
        c.setFillColor(darkblue)
        c.drawCentredString(width/2, height - 0.7*inch, "SUPPLIER SERVICE AGREEMENT")
        c.setFillColor(black)
        
        # Draw a line under title
        c.setStrokeColor(darkblue)
        c.setLineWidth(2)
        c.line(1*inch, height - 0.85*inch, width - 1*inch, height - 0.85*inch)
        c.setStrokeColor(black)
        c.setLineWidth(1)
        
        # Contract information section
        y_pos = height - 1.2*inch
        c.setFont("Helvetica-Bold", 12)
        c.drawString(1*inch, y_pos, "CONTRACT INFORMATION")
        y_pos -= 0.4*inch
        
        c.setFont("Helvetica", 10)
        info_items = [
            ("Contract Number:", f"CNT-{2024+i:04d}"),
            ("Contract Date:", FIXED_BASE_DATE.strftime('%Y-%m-%d')),
            ("Supplier Name:", supplier),
            ("Contract Type:", "Supply Agreement"),
            ("Effective Date:", FIXED_BASE_DATE.strftime('%Y-%m-%d')),
            ("Expiration Date:", (FIXED_BASE_DATE + timedelta(days=365)).strftime('%Y-%m-%d'))
        ]
        
        for label, value in info_items:
            c.setFont("Helvetica-Bold", 10)
            c.drawString(1*inch, y_pos, label)
            c.setFont("Helvetica", 10)
            c.drawString(2.5*inch, y_pos, value)
            y_pos -= 0.25*inch
        
        y_pos -= 0.2*inch
        
        # Payment and Invoice Information Table
        c.setFont("Helvetica-Bold", 12)
        c.drawString(1*inch, y_pos, "PAYMENT AND INVOICE DETAILS")
        y_pos -= 0.4*inch
        
        # Draw table border
        table_top = y_pos + 0.15*inch
        table_bottom = y_pos - 1.2*inch
        table_left = 1*inch
        table_right = width - 1*inch
        
        c.setStrokeColor(HexColor('#CCCCCC'))
        c.setLineWidth(1)
        c.rect(table_left, table_bottom, table_right - table_left, table_top - table_bottom)
        
        # Table rows
        table_rows = [
            ("Payment Terms:", f"Net {payment_days} days"),
            ("Invoice Number:", f"INV-{2024+i:04d}-{supplier[:3].upper()}"),
            ("Invoice Date:", invoice_date.strftime('%Y-%m-%d')),
            ("Invoice Amount:", f"${invoice_amount:,.2f}"),
            ("Payment Due Date:", payment_date.strftime('%Y-%m-%d')),
            ("Currency:", "USD")
        ]
        
        row_height = (table_top - table_bottom) / len(table_rows)
        current_y = table_top - row_height/2 + 0.1*inch
        
        for label, value in table_rows:
            c.setFont("Helvetica-Bold", 9)
            c.drawString(table_left + 0.1*inch, current_y, label)
            c.setFont("Helvetica", 9)
            c.drawString(table_left + 2*inch, current_y, value)
            # Draw horizontal line
            c.setStrokeColor(HexColor('#EEEEEE'))
            c.line(table_left, current_y - 0.15*inch, table_right, current_y - 0.15*inch)
            current_y -= row_height
        
        y_pos = table_bottom - 0.3*inch
        
        # Terms and Conditions section
        c.setFont("Helvetica-Bold", 12)
        c.drawString(1*inch, y_pos, "TERMS AND CONDITIONS")
        y_pos -= 0.4*inch
        
        c.setFont("Helvetica", 9)
        terms = [
            f"1. Payment Terms: Payment shall be made within {payment_days} days from the invoice date.",
            "2. Late Payment: Late payments shall incur interest charges at a rate of 1.5% per month.",
            "3. Delivery: Supplier agrees to deliver goods/services as specified in purchase orders.",
            "4. Quality Assurance: All goods/services must meet the agreed quality standards.",
            "5. Dispute Resolution: Any disputes shall be resolved through binding arbitration.",
            "6. Confidentiality: Both parties agree to maintain confidentiality of proprietary information.",
            "7. Termination: Either party may terminate this agreement with 30 days written notice.",
            "8. Force Majeure: Neither party shall be liable for delays due to circumstances beyond control.",
            "9. Governing Law: This agreement shall be governed by the laws of the jurisdiction.",
            "10. Entire Agreement: This contract constitutes the entire agreement between the parties."
        ]
        
        for term in terms:
            if y_pos < 2*inch:
                break
            c.drawString(1.1*inch, y_pos, term)
            y_pos -= 0.22*inch
        
        # Signature section
        y_pos = 2.5*inch
        c.setFont("Helvetica-Bold", 12)
        c.drawString(1*inch, y_pos, "AUTHORIZED SIGNATURES")
        y_pos -= 0.4*inch
        
        # Supplier signature
        c.setFont("Helvetica-Bold", 10)
        c.drawString(1*inch, y_pos, "Supplier:")
        y_pos -= 0.3*inch
        c.setFont("Helvetica", 9)
        c.drawString(1*inch, y_pos, "_________________________")
        y_pos -= 0.2*inch
        c.drawString(1*inch, y_pos, supplier)
        y_pos -= 0.25*inch
        c.drawString(1*inch, y_pos, f"Date: {FIXED_BASE_DATE.strftime('%Y-%m-%d')}")
        
        # Buyer signature
        y_pos = 2.1*inch
        c.setFont("Helvetica-Bold", 10)
        c.drawString(4.5*inch, y_pos, "Buyer:")
        y_pos -= 0.3*inch
        c.setFont("Helvetica", 9)
        c.drawString(4.5*inch, y_pos, "_________________________")
        y_pos -= 0.2*inch
        c.drawString(4.5*inch, y_pos, "ABC Corporation")
        y_pos -= 0.25*inch
        c.drawString(4.5*inch, y_pos, f"Date: {FIXED_BASE_DATE.strftime('%Y-%m-%d')}")
        
        # Add company seal/stamp on the right side
        seal_x = width - 1.5*inch
        seal_y = 2.5*inch
        seal_radius = 0.4*inch
        
        # Draw seal circle (red)
        c.setStrokeColor(red)
        c.setFillColor(HexColor('#FFE6E6'))
        c.setLineWidth(3)
        c.circle(seal_x, seal_y, seal_radius, fill=1)
        c.circle(seal_x, seal_y, seal_radius, fill=0)
        
        # Draw inner circle
        c.setLineWidth(1)
        c.circle(seal_x, seal_y, seal_radius * 0.85, fill=0)
        
        # Add text in seal
        c.setFillColor(red)
        c.setFont("Helvetica-Bold", 8)
        c.drawCentredString(seal_x, seal_y + 0.1*inch, "SEAL")
        c.setFont("Helvetica", 6)
        c.drawCentredString(seal_x, seal_y - 0.05*inch, supplier[:12])
        c.drawCentredString(seal_x, seal_y - 0.15*inch, FIXED_BASE_DATE.strftime('%Y-%m-%d'))
        c.setFillColor(black)
        
        # Footer
        c.setFont("Helvetica", 7)
        c.setFillColor(HexColor('#666666'))
        footer_text = "This is a legally binding document. Please retain for your records."
        c.drawCentredString(width/2, 0.5*inch, footer_text)
        c.setFillColor(black)
        
        c.save()
        
        # Store contract data for payment plan generation
        contracts_data.append({
            'supplier': supplier,
            'payment_days': payment_days,
            'invoice_date': invoice_date.strftime('%Y-%m-%d'),
            'payment_date': payment_date.strftime('%Y-%m-%d'),
            'invoice_amount': invoice_amount,
            'contract_file': pdf_path
        })
        
        print(f"Generated contract: {pdf_path}")
    
    print(f"\nGenerated {len(contracts_data)} contracts in {contracts_dir}")
    print("\nContracts summary:")
    for data in contracts_data:
        print(f"  {data['supplier']}: Payment {data['payment_days']} days, "
              f"Invoice: {data['invoice_date']}, Due: {data['payment_date']}, "
              f"Amount: ${data['invoice_amount']:,.2f}")
    
    return contracts_dir, contracts_data

if __name__ == "__main__":
    # When run directly, use VM paths (will fallback to local if not in VM)
    contracts_dir, contracts_data = generate_contracts()
    print(f"\n✓ Contracts generated successfully in: {contracts_dir}")

