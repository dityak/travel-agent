# airports.py
from typing import Optional

# Minimal demo dictionary. Add more as needed.
AIRPORT_MAP = {
    # US
    "new york": "JFK", "nyc": "JFK", "jfk": "JFK",
    "newark": "EWR", "ewr": "EWR",
    "san francisco": "SFO", "sf": "SFO", "sfo": "SFO",
    # India
    "mumbai": "BOM", "bombay": "BOM", "bom": "BOM",
    "delhi": "DEL", "new delhi": "DEL", "del": "DEL",
    "bengaluru": "BLR", "bangalore": "BLR", "blr": "BLR",
    # UK
    "london": "LHR", "lhr": "LHR",
}

def resolve_airport(term: str) -> Optional[str]:
    if not term:
        return None
    t = term.strip().lower()
    return AIRPORT_MAP.get(t)
