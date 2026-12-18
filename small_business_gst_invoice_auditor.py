"""Small Business GST Invoice Auditor - stdlib only."""
import re
from dataclasses import dataclass, field

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
VALID_RATES = {0, 5, 12, 18, 28}

@dataclass
class Invoice:
    number: str
    seller_state: str
    buyer_state: str
    buyer_gstin: str
    taxable: float
    rate: float
    cgst: float = 0.0
    sgst: float = 0.0
    igst: float = 0.0
    hsn: str = ""
    total: float = 0.0

def expected_tax(inv):
    tax = round(inv.taxable * inv.rate / 100.0, 2)
    if inv.seller_state == inv.buyer_state:
        return {"cgst": round(tax / 2, 2), "sgst": round(tax - round(tax / 2, 2), 2), "igst": 0.0}
    return {"cgst": 0.0, "sgst": 0.0, "igst": tax}

def audit(inv):
    issues = []  # (severity, message)
    if inv.rate not in VALID_RATES:
        issues.append(("HIGH", f"GST rate {inv.rate}% is not a standard slab"))
    if inv.buyer_gstin and not GSTIN_RE.match(inv.buyer_gstin):
        issues.append(("HIGH", f"Buyer GSTIN {inv.buyer_gstin} has invalid format"))
    if inv.buyer_gstin and inv.buyer_gstin[:2] != inv.buyer_state:
        issues.append(("MEDIUM", "GSTIN state code does not match buyer state"))
    if len(inv.hsn) not in (4, 6, 8) or not inv.hsn.isdigit():
        issues.append(("MEDIUM", f"HSN '{inv.hsn}' should be 4/6/8 digits"))
    exp = expected_tax(inv)
    for key in ("cgst", "sgst", "igst"):
        actual = getattr(inv, key)
        if abs(actual - exp[key]) > 0.51:
            kind = "intra-state (CGST+SGST)" if inv.seller_state == inv.buyer_state else "inter-state (IGST)"
            issues.append(("HIGH", f"{key.upper()} is Rs{actual:,.2f}, expected Rs{exp[key]:,.2f} for {kind} supply"))
    expected_total = round(inv.taxable + exp["cgst"] + exp["sgst"] + exp["igst"], 2)
    if inv.total and abs(inv.total - expected_total) > 1.0:
        issues.append(("HIGH", f"Invoice total Rs{inv.total:,.2f} != expected Rs{expected_total:,.2f}"))
    if inv.taxable <= 0:
        issues.append(("HIGH", "Taxable value must be positive"))
    return issues

def audit_batch(invoices):
    results = {inv.number: audit(inv) for inv in invoices}
    clean = [n for n, iss in results.items() if not iss]
    return results, clean

def summarise(results):
    counts = {"HIGH": 0, "MEDIUM": 0}
    for issues in results.values():
        for sev, _ in issues:
            counts[sev] = counts.get(sev, 0) + 1
    return counts

def demo():
    invoices = [
        Invoice("INV-001", "27", "27", "27ABCDE1234F1Z5", 10000, 18, cgst=900, sgst=900, hsn="998314", total=11800),
        Invoice("INV-002", "27", "29", "29ABCDE1234F1Z5", 50000, 18, cgst=4500, sgst=4500, hsn="847130", total=59000),
        Invoice("INV-003", "08", "08", "08XYZAB9876K1Z2", 20000, 12, cgst=1200, sgst=1200, hsn="6109", total=22500),
        Invoice("INV-004", "08", "27", "BADGSTIN", 7500, 15, igst=1125, hsn="99", total=8625),
        Invoice("INV-005", "08", "08", "", 3000, 5, cgst=75, sgst=75, hsn="0401", total=3150),
    ]
    results, clean = audit_batch(invoices)
    for number, issues in results.items():
        if issues:
            print(f"{number}:")
            for sev, msg in issues:
                print(f"  [{sev}] {msg}")
        else:
            print(f"{number}: OK")
    print("\nClean invoices:", ", ".join(clean) or "none")
    print("Issue counts:", summarise(results))
    print("Fix HIGH issues before GSTR-1 filing to avoid ITC mismatch for buyers.")


# --- Extra utilities (usable when importing this module) ---

def format_inr(amount):
    """Format a number in Indian style, e.g. 1234567 -> Rs12,34,567."""
    sign = "-" if amount < 0 else ""
    whole = str(int(abs(round(amount))))
    if len(whole) <= 3:
        grouped = whole
    else:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        grouped = ",".join(parts + [tail])
    return f"{sign}Rs{grouped}"

def pct(part, whole, decimals=1):
    """Safe percentage helper that never divides by zero."""
    if not whole:
        return 0.0
    return round(part / whole * 100, decimals)

def clamp(value, low, high):
    """Keep a value inside an inclusive range."""
    return max(low, min(high, value))

def bar(value, maximum, width=24):
    """Small ASCII bar for terminal reports."""
    if maximum <= 0:
        return ""
    filled = int(clamp(value / maximum, 0, 1) * width)
    return "#" * filled + "-" * (width - filled)

def validate_positive(**values):
    """Raise ValueError listing any non-positive numeric inputs."""
    bad = [name for name, v in values.items() if isinstance(v, (int, float)) and v < 0]
    if bad:
        raise ValueError("Negative values not allowed: " + ", ".join(bad))
    return True

if __name__ == "__main__":
    demo()
