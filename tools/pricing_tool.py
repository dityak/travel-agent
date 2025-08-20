from typing import Dict

def get_offers(params: Dict) -> Dict:
    """
    Hardcoded pricing logic.
    Input: {flight_id, base_price, promo_code?}
    Returns: final price + discount details.
    """
    base = float(params.get("base_price", 0.0))
    promo = (params.get("promo_code") or "").strip().upper()

    discount = 0.0
    offer_applied = None

    # Demo rules
    if base >= 700:
        discount = base * 0.10
        offer_applied = {"type": "High-bucket promo", "value": "10% off (>= $700)"}
    elif base >= 350:
        discount = base * 0.05
        offer_applied = {"type": "Mid-bucket promo", "value": "5% off (>= $350)"}

    # Promo code overrides/adds
    if promo == "TRAVEL10":
        extra = base * 0.10
        discount += extra
        offer_applied = {"type": "Promo code", "value": "TRAVEL10 (10% off)"}

    final_price = round(base - discount, 2)
    return {
        "base_price": round(base, 2),
        "discount": round(discount, 2),
        "final_price": final_price,
        "offer": offer_applied or {"type": "None", "value": "No offers applicable"}
    }
