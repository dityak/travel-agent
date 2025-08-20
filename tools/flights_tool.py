# # tools/flights_tool.py
# import json
# from pathlib import Path
# from typing import Dict, List

# CATALOG = Path("sample_data/flights_catalog.json")

# # Demo multipliers for fare classes
# FARE_CLASSES = [
#     {"cabin": "Economy", "multiplier": 1.00},
#     {"cabin": "Premium Economy", "multiplier": 1.35},
#     {"cabin": "Business", "multiplier": 2.20},
# ]

# def search_flights(params: Dict) -> List[Dict]:
#     """
#     Hardcoded (stub) search.
#     Input params: {from, to, start_date, end_date}
#     Returns flights, each enriched with 'fares': [{cabin, price}]
#     """
#     src = (params.get("from") or "").strip().upper()
#     dst = (params.get("to") or "").strip().upper()
#     sdt = (params.get("start_date") or "").strip()
#     edt = (params.get("end_date") or "").strip()

#     catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
#     results = [
#         f for f in catalog
#         if f["from"].upper() == src
#         and f["to"].upper() == dst
#         and f["depart_date"] == sdt
#         and f["return_date"] == edt
#     ]
#     if not results:
#         results = catalog[:3]

#     # Enrich each flight with fare options computed from base_price
#     enriched = []
#     for i, r in enumerate(results, 1):
#         base = float(r["base_price"])
#         fares = []
#         for fc in FARE_CLASSES:
#             fares.append({
#                 "cabin": fc["cabin"],
#                 "price": round(base * fc["multiplier"], 2),
#             })
#         r2 = dict(r)
#         r2["rank"] = i
#         r2["fares"] = fares
#         enriched.append(r2)

#     return enriched[:5]
# tools/flights_tool.py
import hashlib
import math
import random
from datetime import datetime, timedelta
from typing import Dict, List

# Fare class multipliers
FARE_CLASSES = [
    {"cabin": "Economy", "multiplier": 1.00},
    {"cabin": "Premium Economy", "multiplier": 1.35},
    {"cabin": "Business", "multiplier": 2.20},
]

# A small list of airlines to sample from (no external data)
AIRLINES = [
    "Emirates", "Qatar Airways", "Air India", "IndiGo", "Vistara",
    "United", "Lufthansa", "Delta", "Alaska", "British Airways"
]

def _stable_rng_seed(s: str) -> int:
    """Stable integer seed from a string (so same inputs => same outputs)."""
    h = hashlib.sha256(s.encode("utf-8")).hexdigest()
    # take 16 hex digits => 64-bit int
    return int(h[:16], 16)

def _pick_airlines(seed: str, k: int = 3) -> List[str]:
    rng = random.Random(_stable_rng_seed("airlines-" + seed))
    return rng.sample(AIRLINES, k)

def _duration_hours(src: str, dst: str) -> float:
    """
    Make up a duration based on the route in a stable, sensible way.
    (purely deterministic heuristic)
    """
    def code_val(c):  # map IATA letters to numbers
        return sum((ord(ch) - 64) for ch in c.upper()[:3] if ch.isalpha())

    base = abs(code_val(src) - code_val(dst)) / 10.0  # 0..~8
    base = max(1.5, min(base + 2.0, 9.5))             # clamp to 1.5..9.5 hrs
    return round(base, 1)

def _base_price_usd(src: str, dst: str, start_date: str, end_date: str) -> float:
    """
    Make up a base price in a stable, sensible way:
    - longer 'distance' => higher price
    - longer stay => slight discount
    """
    dur = _duration_hours(src, dst)
    try:
        sd = datetime.strptime(start_date, "%Y-%m-%d")
        ed = datetime.strptime(end_date, "%Y-%m-%d")
        stay_days = max(1, (ed - sd).days)
    except Exception:
        stay_days = 5

    # distance factor ~ duration
    base = 60 + dur * 55  # 60 + (1.5..9.5)*55 ≈ 142..583

    # stay-length discount (longer stay ⇒ lower per-flight base)
    base *= (0.98 ** min(stay_days, 14))  # cap effect at ~2 weeks

    # round to nearest 5
    return float(int((base + 2.5) / 5) * 5)

def _time_str(h: int, m: int) -> str:
    return f"{h:02d}:{m:02d}"

def _flight_times(seed: str, duration_hr: float) -> (str, str):
    """
    Generate a plausible depart/arrive time deterministically from seed and duration.
    """
    rng = random.Random(_stable_rng_seed("times-" + seed))
    depart_hour = rng.randint(6, 20)       # between 06:00 and 20:xx
    depart_min = rng.choice([0, 10, 15, 20, 30, 40, 45, 50])
    depart_dt = datetime(2000, 1, 1, depart_hour, depart_min)
    arrive_dt = depart_dt + timedelta(minutes=int(duration_hr * 60))
    return _time_str(depart_dt.hour, depart_dt.minute), _time_str(arrive_dt.hour, arrive_dt.minute)

def _flight_id(seed: str, i: int) -> str:
    rng = random.Random(_stable_rng_seed("id-" + seed + f"-{i}"))
    return f"F{rng.randint(100,999)}"

def search_flights(params: Dict) -> List[Dict]:
    """
    Procedurally generate 2-3 flight options for ANY route and dates.
    Inputs: {from, to, start_date, end_date} with IATA codes (e.g., DEL/DXB).
    Output flights each enriched with 'fares': [{cabin, price}].
    """
    src = (params.get("from") or "").strip().upper()
    dst = (params.get("to") or "").strip().upper()
    sdt = (params.get("start_date") or "").strip()
    edt = (params.get("end_date") or "").strip()

    # Seed string ensures stable outputs for same query
    seed = f"{src}-{dst}-{sdt}-{edt}"

    # Determine core characteristics
    dur = _duration_hours(src, dst)
    base_price = _base_price_usd(src, dst, sdt, edt)
    carriers = _pick_airlines(seed, k=3)

    results: List[Dict] = []
    for i, airline in enumerate(carriers, 1):
        # Slight per-flight variation (± up to ~10%)
        rng = random.Random(_stable_rng_seed(f"var-{seed}-{i}"))
        var_factor = 1.0 + rng.uniform(-0.08, 0.10)
        this_base = float(int(((base_price * var_factor) + 2.5) / 5) * 5)

        dep, arr = _flight_times(seed + airline, dur)
        fid = _flight_id(seed, i)

        # Build fares from this_base
        fares = [{"cabin": f["cabin"], "price": round(this_base * f["multiplier"], 2)}
                 for f in FARE_CLASSES]

        results.append({
            "id": fid,
            "from": src,
            "to": dst,
            "depart_date": sdt,
            "return_date": edt,
            "airline": airline,
            "depart_time": dep,
            "arrive_time": arr,
            "base_price": this_base,  
            "fares": fares,
            "rank": i
        })

    return results
