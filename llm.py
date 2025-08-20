
# import json
# import os
# import re
# from datetime import date
# from typing import Optional, Dict, Any

# from config import settings

# # ---------- client & helpers ----------

# _client = None
# def _get_anthropic_client():
#     global _client
#     if _client is not None:
#         return _client
#     api_key = os.getenv("ANTHROPIC_API_KEY")
#     if not api_key:
#         return None
#     try:
#         from anthropic import Anthropic
#         _client = Anthropic(api_key=api_key)
#         return _client
#     except Exception:
#         return None

# def llm_available() -> bool:
#     return bool(settings.LLM_ENABLED and _get_anthropic_client())

# def _extract_json(text: str):
#     if not text:
#         return None
#     s = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE | re.MULTILINE)
#     try:
#         return json.loads(s)
#     except Exception:
#         pass
#     m = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", s)
#     if m:
#         try:
#             return json.loads(m.group(1))
#         except Exception:
#             return None
#     return None

# def _call_claude(system_prompt: str, user_prompt: str, max_tokens: int = None, temperature: float = None) -> Optional[str]:
#     client = _get_anthropic_client()
#     if not client:
#         return None
#     try:
#         resp = client.messages.create(
#             model=settings.LLM_MODEL,
#             max_tokens=max_tokens or settings.LLM_MAX_TOKENS,
#             temperature=temperature if temperature is not None else settings.LLM_TEMPERATURE,
#             system=system_prompt,
#             messages=[{"role": "user", "content": user_prompt}],
#         )
#         out = []
#         for block in resp.content:
#             if getattr(block, "type", "") == "text":
#                 out.append(block.text)
#         return "".join(out) if out else None
#     except Exception:
#         return None

# # ---------- OPTIONAL: direct parsers (kept for reuse if you want) ----------

# def parse_from_to_codes_with_llm(user_text: str) -> Optional[Dict[str, str]]:
#     if not llm_available():
#         return None
#     system_prompt = (
#         "You are a strict travel normalizer. "
#         "Given a free-text origin and destination, output IATA airport codes (3 letters, UPPERCASE). "
#         "If the user gives only a country, choose the country's most common international gateway airport. "
#         "Return ONLY valid JSON with keys 'from_code' and 'to_code'."
#     )
#     user_prompt = f"User text: {user_text}\nExample output: {{\"from_code\": \"DEL\", \"to_code\": \"DXB\"}}"
#     text = _call_claude(system_prompt, user_prompt, max_tokens=128, temperature=0.0)
#     data = _extract_json(text or "")
#     if not isinstance(data, dict):
#         return None
#     f = str(data.get("from_code", "")).strip().upper()
#     t = str(data.get("to_code", "")).strip().upper()
#     if re.fullmatch(r"[A-Z]{3}", f) and re.fullmatch(r"[A-Z]{3}", t):
#         return {"from_code": f, "to_code": t}
#     return None

# def parse_dates_with_llm(user_text: str, today: Optional[date] = None) -> Optional[Dict[str, str]]:
#     if not llm_available():
#         return None
#     if today is None:
#         today = date.today()
#     system_prompt = (
#         "You are a strict date normalizer for travel. "
#         "Interpret the user's range relative to the provided 'today' date. "
#         "Return ONLY JSON with 'start_date' and 'end_date' in YYYY-MM-DD."
#     )
#     user_prompt = (
#         f"Today: {today.isoformat()}\n"
#         f"User text: {user_text}\n"
#         "Example: {\"start_date\": \"2025-09-10\", \"end_date\": \"2025-09-15\"}"
#     )
#     text = _call_claude(system_prompt, user_prompt, max_tokens=128, temperature=0.0)
#     data = _extract_json(text or "")
#     if isinstance(data, dict) and "start_date" in data and "end_date" in data:
#         sd = str(data["start_date"]).strip()
#         ed = str(data["end_date"]).strip()
#         if re.fullmatch(r"\d{4}-\d{2}-\d{2}", sd) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", ed):
#             return {"start_date": sd, "end_date": ed}
#     return None



# _TOOL_SPEC = """
# You may request ONE of these tools per step:

# 1) flights.search
#    input: {"from": "IATA", "to": "IATA", "start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD"}
#    saves in memory: flight_options (list of flights)

# 2) pricing.get_offers
#    input: {"flight_id": "string", "base_price": number, "promo_code": "string?"}
#    saves in memory: price (number), offer (object)

# 3) payments.options
#    input: {"price": number, "country": "string"}
#    saves in memory: payment_methods (list)

# 4) export.generate
#    input: {"format": "PDF|CSV|EXCEL"}
#    effect: returns a file path; saves in memory: exported=true, export_path=...
# """

# _SCHEMA = """
# Return ONLY JSON in this shape:

# {
#   "action": "ask_user" | "call_tool" | "finish",
#   "say": "string",                // user-facing message (YOU write the structure)
#   "memory_updates": { ... },      // optional: keys to set in memory
#   "tool": { "name": "flights.search|pricing.get_offers|payments.options|export.generate",
#             "args": { ... } }     // required if action == "call_tool"
# }

# Mapping & Flow Rules (very important):
# - If origin/destination are missing, parse them from user's text into IATA codes (e.g., DXB, BLR)
#   and include in memory_updates as {"from":"DXB","to":"BLR"}; then ask for dates.
# - If dates missing, parse/normalize to YYYY-MM-DD and put them in memory_updates; then proceed.

# - Once you have from, to, start_date, end_date and NO flight_options, set action=call_tool -> flights.search.

# - If the user replies with a NUMBER and flight_options exist and selected_flight is not set:
#   * Map N (1-based) to memory.flight_options[N-1] and set memory_updates.selected_flight to that object.
#   * Then ask for cabin class with numbered options.

# - If the user replies with a NUMBER and selected_flight exists and selected_fare_index is not set:
#   * Map N (1-based) to the selected_flight.fares[N-1] and set memory_updates.selected_fare_index = N-1.
#   * Immediately set action=call_tool -> pricing.get_offers with base_price = that fare's price.

# - After pricing, ask 'PROMO <code>' or 'continue'. On PROMO, re-call pricing.get_offers with promo_code.
# - On 'continue', call payments.options with the current price.

# - If the user replies with a NUMBER and payment_methods exist and payment_method is not set:
#   * Map N to payment_methods[N-1].method and set memory_updates.payment_method.

# - After payment_method is set, ask the user for export format (PDF/CSV/Excel). When provided, call export.generate.
# - When export is done, set action=finish with 'say' containing the file path from memory export_path.

# Be concise, deterministic, and ALWAYS return valid JSON only.
# """


# def plan_step(state: Dict[str, Any], user_message: str) -> Optional[Dict[str, Any]]:
#     """
#     Main planner. Claude decides what to say and whether to call a tool.
#     """
#     if not llm_available():
#         return None
#     system_prompt = (
#         "You are the sole orchestrator for a single-agent travel planner. "
#         "You control the conversation structure and decide next steps.\n"
#         + _TOOL_SPEC + "\n" + _SCHEMA
#     )
#     user_prompt = json.dumps({
#         "memory": state,
#         "user_message": user_message,
#     })
#     text = _call_claude(system_prompt, user_prompt, max_tokens=1100, temperature=0.0)
#     data = _extract_json(text or "")
#     return data or None
# llm.py
import json
import os
import re
from datetime import date
from typing import Optional, Dict, Any

import requests  # for Ollama HTTP
from config import settings

# ----------------------------- JSON helper -----------------------------

def _extract_json(text: str):
    if not text:
        return None
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(),
               flags=re.IGNORECASE | re.MULTILINE)
    try:
        return json.loads(s)
    except Exception:
        pass
    m = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", s)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            return None
    return None

# ------------------------- Anthropic (Claude) --------------------------

_client = None
def _get_anthropic_client():
    global _client
    if _client is not None:
        return _client
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    try:
        from anthropic import Anthropic
        _client = Anthropic(api_key=api_key)
        return _client
    except Exception:
        return None

def _call_claude(system_prompt: str,
                 user_prompt: str,
                 max_tokens: int = None,
                 temperature: float = None) -> Optional[str]:
    client = _get_anthropic_client()
    if not client:
        return None
    try:
        resp = client.messages.create(
            model=settings.LLM_MODEL,
            max_tokens=max_tokens or settings.LLM_MAX_TOKENS,
            temperature=settings.LLM_TEMPERATURE if temperature is None else temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        out = []
        for block in resp.content:
            if getattr(block, "type", "") == "text":
                out.append(block.text)
        return "".join(out) if out else None
    except Exception:
        return None

# ----------------------------- Ollama ----------------------------------

def _call_ollama(system_prompt: str,
                 user_prompt: str,
                 max_tokens: int = None,
                 temperature: float = None) -> Optional[str]:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    try:
        payload = {
            "model": settings.LLM_MODEL,   # e.g., "gpt-oss-20b"
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "options": {
                # Ollama uses num_predict instead of max tokens; optional
                # "num_predict": settings.LLM_MAX_TOKENS if max_tokens is None else max_tokens,
                "temperature": settings.LLM_TEMPERATURE if temperature is None else temperature,
            },
            "stream": False
        }
        r = requests.post(f"{base_url}/api/chat", json=payload, timeout=120)
        r.raise_for_status()
        data = r.json()
        return (data.get("message") or {}).get("content", "")
    except Exception:
        return None

# ------------------------ Provider switchboard -------------------------

def _call_model(system_prompt: str,
                user_prompt: str,
                max_tokens: int = None,
                temperature: float = None) -> Optional[str]:
    prov = (settings.LLM_PROVIDER or "").lower()
    if prov == "ollama":
        return _call_ollama(system_prompt, user_prompt, max_tokens, temperature)
    if prov == "anthropic":
        return _call_claude(system_prompt, user_prompt, max_tokens, temperature)
    return None

def llm_available() -> bool:
    if not settings.LLM_ENABLED:
        return False
    prov = (settings.LLM_PROVIDER or "").lower()
    if prov == "anthropic":
        return _get_anthropic_client() is not None
    if prov == "ollama":
        # Assume available when enabled; connectivity is checked at call-time.
        return True
    return False

# ----------------------- Optional direct helpers -----------------------

def parse_from_to_codes_with_llm(user_text: str) -> Optional[Dict[str, str]]:
    if not llm_available():
        return None
    system_prompt = (
        "You are a strict travel normalizer. "
        "Given a free-text origin and destination, output IATA airport codes (3 letters, UPPERCASE). "
        "If the user gives only a country, choose the country's most common international gateway airport. "
        "Return ONLY valid JSON with keys 'from_code' and 'to_code'."
    )
    user_prompt = f"User text: {user_text}\nExample output: {{\"from_code\": \"DEL\", \"to_code\": \"DXB\"}}"
    text = _call_model(system_prompt, user_prompt, max_tokens=128, temperature=0.0)
    data = _extract_json(text or "")
    if not isinstance(data, dict):
        return None
    f = str(data.get("from_code", "")).strip().upper()
    t = str(data.get("to_code", "")).strip().upper()
    if re.fullmatch(r"[A-Z]{3}", f) and re.fullmatch(r"[A-Z]{3}", t):
        return {"from_code": f, "to_code": t}
    return None

def parse_dates_with_llm(user_text: str, today: Optional[date] = None) -> Optional[Dict[str, str]]:
    if not llm_available():
        return None
    if today is None:
        today = date.today()
    system_prompt = (
        "You are a strict date normalizer for travel. "
        "Interpret the user's range relative to the provided 'today' date. "
        "Return ONLY JSON with 'start_date' and 'end_date' in YYYY-MM-DD."
    )
    user_prompt = (
        f"Today: {today.isoformat()}\n"
        f"User text: {user_text}\n"
        "Example: {\"start_date\": \"2025-09-10\", \"end_date\": \"2025-09-15\"}"
    )
    text = _call_model(system_prompt, user_prompt, max_tokens=128, temperature=0.0)
    data = _extract_json(text or "")
    if isinstance(data, dict) and "start_date" in data and "end_date" in data:
        sd = str(data["start_date"]).strip()
        ed = str(data["end_date"]).strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", sd) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", ed):
            return {"start_date": sd, "end_date": ed}
    return None

# ---------------------------- Planner prompt ---------------------------

_TOOL_SPEC = """
You may request ONE of these tools per step:

1) flights.search
   input: {"from": "IATA", "to": "IATA", "start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD"}
   saves in memory: flight_options (list of flights)

2) pricing.get_offers
   input: {"flight_id": "string", "base_price": number, "promo_code": "string?"}
   saves in memory: price (number), offer (object)

3) payments.options
   input: {"price": number, "country": "string"}
   saves in memory: payment_methods (list)

4) export.generate
   input: {"format": "PDF|CSV|EXCEL"}
   effect: returns a file path; saves in memory: exported=true, export_path=...
"""

_SCHEMA = """
Return ONLY JSON in this shape:

{
  "action": "ask_user" | "call_tool" | "finish",
  "say": "string",                // user-facing message (YOU write the structure)
  "memory_updates": { ... },      // optional: keys to set in memory
  "tool": { "name": "flights.search|pricing.get_offers|payments.options|export.generate",
            "args": { ... } }     // required if action == "call_tool"
}

Mapping & Flow Rules (very important):
- If origin/destination are missing, parse them from user's text into IATA codes (e.g., DXB, BLR)
  and include in memory_updates as {"from":"DXB","to":"BLR"}; then ask for dates.
- If dates missing, parse/normalize to YYYY-MM-DD and put them in memory_updates; then proceed.

- Once you have from, to, start_date, end_date and NO flight_options, set action=call_tool -> flights.search.

- If the user replies with a NUMBER and flight_options exist and selected_flight is not set:
  * Map N (1-based) to memory.flight_options[N-1] and set memory_updates.selected_flight to that object.
  * Then ask for cabin class with numbered options.

- If the user replies with a NUMBER and selected_flight exists and selected_fare_index is not set:
  * Map N (1-based) to the selected_flight.fares[N-1] and set memory_updates.selected_fare_index = N-1.
  * Immediately set action=call_tool -> pricing.get_offers with base_price = that fare's price.

- After pricing, ask 'PROMO <code>' or 'continue'. On PROMO, re-call pricing.get_offers with promo_code.
- On 'continue', call payments.options with the current price.

- If the user replies with a NUMBER and payment_methods exist and payment_method is not set:
  * Map N to payment_methods[N-1].method and set memory_updates.payment_method.

- After payment_method is set, ask the user for export format (PDF/CSV/Excel). When provided, call export.generate.
- When export is done, set action=finish with 'say' containing the file path from memory export_path.

Be concise, deterministic, and ALWAYS return valid JSON only.
"""

def plan_step(state: Dict[str, Any], user_message: str) -> Optional[Dict[str, Any]]:
    """
    Main planner. The LLM (Claude or Ollama) decides what to say and whether to call a tool.
    """
    if not llm_available():
        return None
    system_prompt = (
        "You are the sole orchestrator for a single-agent travel planner. "
        "You control the conversation structure and decide next steps.\n"
        + _TOOL_SPEC + "\n" + _SCHEMA
    )
    user_prompt = json.dumps({
        "memory": state,
        "user_message": user_message,
    })
    text = _call_model(system_prompt, user_prompt, max_tokens=1100, temperature=0.0)
    data = _extract_json(text or "")
    return data or None
