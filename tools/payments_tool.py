from typing import Dict, List

def payment_options(params: Dict) -> List[Dict]:
    """
    Hardcoded list of payment methods with demo offers.
    Input: {price, country?}
    """
    price = float(params.get("price", 0.0))
    country = (params.get("country") or "US").upper()

    methods = [
        {"method": "Credit Card (Visa)", "offer": "5% cashback up to $25"},
        {"method": "Credit Card (Mastercard)", "offer": "Flat $10 off on $200+"},
        {"method": "WalletPay", "offer": "2% instant discount"},
        {"method": "UPI", "offer": "₹250 off on ₹10,000+ (India only)"},
        {"method": "Pay on Delivery", "offer": "No offer"}
    ]
    # Filter country-specific
    if country != "IN":
        methods = [m for m in methods if m["method"] != "UPI"]

    # Add a simple conditional perk for high price
    if price >= 600:
        methods.append({"method": "No-Cost EMI (BankX)", "offer": "0% EMI for 3 months"})
    return methods
