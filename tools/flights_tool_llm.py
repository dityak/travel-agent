# tools/flights_tool_llm.py
import json
import hashlib
import random
from typing import Dict, List

from llm import _call_model, _extract_json
from config import settings

# Fare multipliers (fallback if the LLM omits fares)
FARE_MULTIPLIERS = {
    "Economy": 1.00,
    "Premium Economy": 1.35,
    "Business": 2.20,
}

AIRLINES = [
    "Emirates", "Etihad Airways", "Qatar Airways", "KLM Royal Dutch Airlines",
    "Lufthansa", "IndiGo", "Air India", "British Airways", "United", "Vistara"
]

def _fallback_generate(params: Dict) -> List[Dict]:
    """
    Deterministic, seeded fallback when the LLM is unavailable or returns bad JSON.
    Ensures demos never break.
    """
    from_code = (params.get("from") or "").upper()
    to_code   = (params.get("to") or "").upper()
    sdt       = (params.get("start_date") or "")
    edt       = (params.get("end_date") or "")

    seed_key = f"{from_code}-{to_code}-{sdt}-{edt}"
    seed = int(hashlib.sha256(seed_key.encode()).hexdigest(), 16) % (10**8)
    rng = random.Random(seed)

    flights: List[Dict] = []
    rng.shuffle(AIRLINES)
    for i in range(3):
        base = round(rng.uniform(260, 820), 2)
        depart_hour = rng.choice([6, 8, 9, 12, 14, 17, 20, 23])
        depart_min  = rng.choice([0, 10, 15, 20, 30, 40, 45, 50])
        duration_m  = rng.randint(120, 600)  # 2–10 hours
        total_dep_m = depart_hour * 60 + depart_min
        total_arr_m = total_dep_m + duration_m
        arrive_hour = (total_arr_m // 60) % 24
        arrive_min  = total_arr_m % 60

        fares = [
            {"cabin": "Economy",         "price": round(base * FARE_MULTIPLIERS["Economy"], 2)},
            {"cabin": "Premium Economy", "price": round(base * FARE_MULTIPLIERS["Premium Economy"], 2)},
            {"cabin": "Business",        "price": round(base * FARE_MULTIPLIERS["Business"], 2)},
        ]

        flights.append({
            "id": f"{from_code}-{to_code}-{i+1:03d}",
            "from": from_code,
            "to": to_code,
            "depart_date": sdt,
            "return_date": edt,
            "airline": AIRLINES[i % len(AIRLINES)],
            "depart_time": f"{depart_hour:02d}:{depart_min:02d}",
            "arrive_time": f"{arrive_hour:02d}:{arrive_min:02d}",
            "base_price": float(base),
            "fares": fares,
            "rank": i + 1,
        })
    return flights

def search_flights(params: Dict) -> List[Dict]:
    """
    LLM-backed flight generator (Claude or Ollama via _call_model).
    Input:  {from, to, start_date, end_date} (IATA codes)
    Output: list of 3 flight dicts, each with 'fares' [{cabin, price}]
    """
    from_code = (params.get("from") or "").upper()
    to_code   = (params.get("to") or "").upper()
    sdt       = (params.get("start_date") or "")
    edt       = (params.get("end_date") or "")

    # Stable seed hint for reproducible options per route/dates
    seed = hashlib.sha256(f"{from_code}-{to_code}-{sdt}-{edt}".encode()).hexdigest()[:8]

    system_prompt = (
        "You are a flight option synthesizer for a demo. "
        "Return ONLY strict JSON with a top-level key 'flights' = array of 3 items. "
        "Each item must include: id (string), from, to (IATA codes), depart_date, return_date (YYYY-MM-DD), "
        "airline (string), depart_time, arrive_time (HH:MM 24h), base_price (number, USD), "
        "fares (array of objects with keys 'cabin' and 'price'). "
        "Use three cabin classes: Economy, Premium Economy, Business. "
        "Set fares using multipliers of the base_price: 1.00, 1.35, 2.20 respectively. "
        "Ensure all numeric fields are numbers (no currency symbols). No extra commentary."
    )

    user_prompt = json.dumps({
        "seed_hint": seed,
        "route": {"from": from_code, "to": to_code},
        "dates": {"depart_date": sdt, "return_date": edt},
        "constraints": {
            "num_options": 3,
            "price_range_usd": [120, 1200],
            "time_format": "HH:MM",
            "cabins": ["Economy", "Premium Economy", "Business"]
        }
    })

    # Call model (Ollama or Claude) via shared entrypoint
    text = _call_model(system_prompt, user_prompt, max_tokens=700, temperature=0.2)
    data = _extract_json(text or "")

    if not isinstance(data, dict) or "flights" not in data or not isinstance(data["flights"], list):
        return _fallback_generate(params)

    flights: List[Dict] = []
    for i, f in enumerate(data["flights"][:3], 1):
        # Normalize/validate fields with safe defaults
        fid     = str(f.get("id") or f"{from_code}-{to_code}-{i:03d}")
        airline = str(f.get("airline") or "Demo Air")
        dep_t   = str(f.get("depart_time") or "09:00")
        arr_t   = str(f.get("arrive_time") or "12:00")
        try:
            base = float(f.get("base_price", 300.0))
        except Exception:
            base = 300.0

        fares = f.get("fares")
        if not isinstance(fares, list) or len([x for x in fares if "cabin" in x and "price" in x]) < 3:
            fares = [
                {"cabin": "Economy",         "price": round(base * FARE_MULTIPLIERS["Economy"], 2)},
                {"cabin": "Premium Economy", "price": round(base * FARE_MULTIPLIERS["Premium Economy"], 2)},
                {"cabin": "Business",        "price": round(base * FARE_MULTIPLIERS["Business"], 2)},
            ]

        flights.append({
            "id": fid,
            "from": from_code,
            "to": to_code,
            "depart_date": sdt,
            "return_date": edt,
            "airline": airline,
            "depart_time": dep_t,
            "arrive_time": arr_t,
            "base_price": round(base, 2),
            "fares": fares,
            "rank": i
        })

    return flights
