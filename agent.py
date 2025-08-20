import json
from typing import Any, Dict, List, Optional

from memory import MemoryStore
# Use the LLM-backed flight tool (or swap to tools.flights_tool for procedural generation).
from tools.flights_tool_llm import search_flights
from tools.pricing_tool import get_offers
from tools.payments_tool import payment_options
from tools.export_tool import export
from config import settings
from llm import plan_step, llm_available

class TravelAgent:
    """
    LLM-orchestrated agent:
      - LLM returns {action, say, memory_updates, tool?}
      - Python applies memory updates and executes exactly one tool if requested
      - To avoid loops when the LLM forgets to set memory, we add tiny "selection" guardrails:
        * If user sends a number and we have flight_options but no selected_flight -> set it.
        * If user sends a number and we have selected_flight but no selected_fare_index -> set it + price.
        * If user sends "PROMO ..." -> reprice with promo.
        * If user sends "continue" and priced but no payment_methods -> fetch payment options.
        * If user sends a number and payment_methods exist but payment_method not set -> set it.
      - After any guardrail action, we still call plan_step so the LLM writes the next prompt.
    """
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.mem = MemoryStore(session_id=session_id)

    # ----- Utilities -----
    def _apply_updates(self, updates: Dict[str, Any]) -> None:
        for k, v in (updates or {}).items():
            self.mem.set(k, v)

    def _call_tool_once(self, name: str, args: Dict[str, Any]) -> str:
        """
        Calls one tool, updates memory, and returns a short status string.
        """
        if name == "flights.search":
            _args = {
                "from": args.get("from") or self.mem.get("from"),
                "to": args.get("to") or self.mem.get("to"),
                "start_date": args.get("start_date") or self.mem.get("start_date"),
                "end_date": args.get("end_date") or self.mem.get("end_date"),
            }
            flights = search_flights(_args)
            self.mem.set("flight_options", flights)
            return "flights_ok"

        if name == "pricing.get_offers":
            base = args.get("base_price")
            if base is None:
                sel = self.mem.get("selected_flight")
                fare_idx = self.mem.get("selected_fare_index")
                if sel and isinstance(fare_idx, int) and sel.get("fares"):
                    base = sel["fares"][fare_idx]["price"]
            pricing = get_offers({
                "flight_id": args.get("flight_id") or (self.mem.get("selected_flight") or {}).get("id"),
                "base_price": base,
                "promo_code": args.get("promo_code"),
            })
            self.mem.set("price", pricing["final_price"])
            self.mem.set("offer", pricing["offer"])
            self.mem.set("last_pricing", pricing)
            return "pricing_ok"

        if name == "payments.options":
            methods = payment_options({
                "price": args.get("price") or self.mem.get("price"),
                "country": args.get("country") or "US",
            })
            self.mem.set("payment_methods", methods)
            return "payments_ok"

        if name == "export.generate":
            fmt = (args.get("format") or settings.DEFAULT_EXPORT_FORMAT).upper()
            payload = self.mem.all()
            payload["session_id"] = self.session_id
            path = export(payload, settings.DEFAULT_EXPORT_DIR, fmt)
            self.mem.set("exported", True)
            self.mem.set("export_path", path)
            return f"export_ok:{path}"

        return "unknown_tool"

    # ----- Conversation API -----
    def kickoff(self) -> str:
        if not llm_available():
            return ("LLM is not available. Set ANTHROPIC_API_KEY and ensure LLM_ENABLED=True in config.py.")
        plan = plan_step(self.mem.all(), "<INIT>")
        if not plan:
            return "Sorry, couldn't initialize. Check your LLM setup."
        self._apply_updates(plan.get("memory_updates") or {})
        if plan.get("action") == "call_tool":
            status = self._call_tool_once(plan["tool"]["name"], plan["tool"].get("args") or {})
            plan = plan_step(self.mem.all(), f"<TOOL:{status}>") or {}
        return plan.get("say") or "Hello! How can I help with your trip?"

    def handle(self, user_text: str) -> str:
        txt = (user_text or "").strip()

        # Resets
        if txt.lower() == "reset":
            self.mem.reset()
            return self.kickoff()
        if txt.lower() == "exit":
            return "Goodbye!"

        if not llm_available():
            return ("LLM is not available. Set ANTHROPIC_API_KEY and ensure LLM_ENABLED=True in config.py.")

        # ---------------- Guardrails: implicit intent handling ----------------
        did_guardrail = False

        # 1) Flight selection by number
        if txt.isdigit() and self.mem.get("flight_options") and not self.mem.get("selected_flight"):
            options: List[Dict] = self.mem.get("flight_options", [])
            idx = int(txt)
            if 1 <= idx <= len(options):
                self.mem.set("selected_flight", options[idx - 1])
                did_guardrail = True

        # 2) Cabin class selection by number -> set index + price now
        elif txt.isdigit() and self.mem.get("selected_flight") and self.mem.get("selected_fare_index") is None:
            sel = self.mem.get("selected_flight") or {}
            fares = sel.get("fares") or []
            idx = int(txt)
            if 1 <= idx <= len(fares):
                self.mem.set("selected_fare_index", idx - 1)
                # price immediately so LLM can proceed without re-asking
                pricing = get_offers({
                    "flight_id": sel.get("id"),
                    "base_price": fares[idx - 1]["price"],
                })
                self.mem.set("price", pricing["final_price"])
                self.mem.set("offer", pricing["offer"])
                self.mem.set("last_pricing", pricing)
                did_guardrail = True

        # 3) PROMO code -> reprice
        elif txt.upper().startswith("PROMO"):
            code = txt.split(maxsplit=1)[1].strip() if len(txt.split()) > 1 else ""
            sel = self.mem.get("selected_flight") or {}
            fare_idx = self.mem.get("selected_fare_index")
            base = None
            if sel and isinstance(fare_idx, int) and sel.get("fares"):
                base = sel["fares"][fare_idx]["price"]
            pricing = get_offers({
                "flight_id": sel.get("id"),
                "base_price": base,
                "promo_code": code,
            })
            self.mem.set("price", pricing["final_price"])
            self.mem.set("offer", pricing["offer"])
            self.mem.set("last_pricing", pricing)
            did_guardrail = True

        # 4) Continue -> fetch payments if we have a price but no methods yet
        elif txt.lower() == "continue" and self.mem.get("price") and not self.mem.get("payment_methods"):
            methods = payment_options({"price": self.mem.get("price"), "country": "US"})
            self.mem.set("payment_methods", methods)
            did_guardrail = True

        # 5) Payment method by number
        elif txt.isdigit() and self.mem.get("payment_methods") and not self.mem.get("payment_method"):
            methods: List[Dict] = self.mem.get("payment_methods", [])
            idx = int(txt)
            if 1 <= idx <= len(methods):
                self.mem.set("payment_method", methods[idx - 1]["method"])
                did_guardrail = True

        # 6) Export format
        elif txt.upper() in {"PDF", "CSV", "EXCEL", "XLSX"} and not self.mem.get("exported"):
            path_status = self._call_tool_once("export.generate", {"format": txt.upper()})
            did_guardrail = True

        # ---------------------------------------------------------------------

        # Ask LLM what to do next (after any guardrail updates)
        plan = plan_step(self.mem.all(), txt if not did_guardrail else f"<GUARDRAIL:{txt}>")
        if not plan:
            return "Sorry, I couldn't generate the next step."

        self._apply_updates(plan.get("memory_updates") or {})

        if plan.get("action") == "call_tool":
            status = self._call_tool_once(plan["tool"]["name"], plan["tool"].get("args") or {})
            plan2 = plan_step(self.mem.all(), f"<TOOL:{status}>")
            if plan2:
                self._apply_updates(plan2.get("memory_updates") or {})
                return plan2.get("say") or ""
            return "Done."

        if plan.get("action") in {"ask_user", "finish"}:
            return plan.get("say") or ""

        return plan.get("say") or "..."
