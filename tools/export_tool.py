import os
from pathlib import Path
from typing import Dict, List
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas
import pandas as pd

def ensure_dir(d: str) -> Path:
    p = Path(d)
    p.mkdir(parents=True, exist_ok=True)
    return p

def export_pdf(payload: Dict, out_dir: str) -> str:
    out = ensure_dir(out_dir) / f"itinerary_{payload.get('session_id','demo')}.pdf"
    c = canvas.Canvas(str(out), pagesize=LETTER)
    width, height = LETTER

    y = height - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "Trip Itinerary")
    y -= 30

    c.setFont("Helvetica", 11)
    for k, v in [
        ("From", payload.get("from")),
        ("To", payload.get("to")),
        ("Start Date", payload.get("start_date")),
        ("End Date", payload.get("end_date")),
    ]:
        c.drawString(50, y, f"{k}: {v}")
        y -= 16

    y -= 10
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Selected Flight")
    y -= 16
    sel = payload.get("selected_flight", {})
    for k in ["id", "airline", "depart_time", "arrive_time"]:
        c.setFont("Helvetica", 11)
        c.drawString(60, y, f"{k.capitalize()}: {sel.get(k)}")
        y -= 16

    y -= 6
    price = payload.get("price", 0)
    offer = payload.get("offer", {})
    c.drawString(60, y, f"Final Price: {price}")
    y -= 16
    c.drawString(60, y, f"Offer: {offer.get('type')} - {offer.get('value')}")
    y -= 24

    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, f"Payment Method: {payload.get('payment_method','(not chosen)')}")
    y -= 24

    c.setFont("Helvetica-Oblique", 9)
    c.drawString(50, 40, "Demo export • No real booking was made.")
    c.showPage()
    c.save()
    return str(out)

def export_csv(payload: Dict, out_dir: str) -> str:
    out = ensure_dir(out_dir) / f"itinerary_{payload.get('session_id','demo')}.csv"
    rows: List[Dict] = [{
        "from": payload.get("from"),
        "to": payload.get("to"),
        "start_date": payload.get("start_date"),
        "end_date": payload.get("end_date"),
        "flight_id": payload.get("selected_flight", {}).get("id"),
        "airline": payload.get("selected_flight", {}).get("airline"),
        "depart_time": payload.get("selected_flight", {}).get("depart_time"),
        "arrive_time": payload.get("selected_flight", {}).get("arrive_time"),
        "final_price": payload.get("price"),
        "offer_type": payload.get("offer", {}).get("type"),
        "offer_value": payload.get("offer", {}).get("value"),
        "payment_method": payload.get("payment_method")
    }]
    pd.DataFrame(rows).to_csv(out, index=False)
    return str(out)

def export_excel(payload: Dict, out_dir: str) -> str:
    out = ensure_dir(out_dir) / f"itinerary_{payload.get('session_id','demo')}.xlsx"
    rows: List[Dict] = [{
        "from": payload.get("from"),
        "to": payload.get("to"),
        "start_date": payload.get("start_date"),
        "end_date": payload.get("end_date"),
        "flight_id": payload.get("selected_flight", {}).get("id"),
        "airline": payload.get("selected_flight", {}).get("airline"),
        "depart_time": payload.get("selected_flight", {}).get("depart_time"),
        "arrive_time": payload.get("selected_flight", {}).get("arrive_time"),
        "final_price": payload.get("price"),
        "offer_type": payload.get("offer", {}).get("type"),
        "offer_value": payload.get("offer", {}).get("value"),
        "payment_method": payload.get("payment_method")
    }]
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        pd.DataFrame(rows).to_excel(xw, sheet_name="Itinerary", index=False)
    return str(out)

def export(payload: Dict, out_dir: str, fmt: str = "PDF") -> str:
    fmt = (fmt or "PDF").upper()
    if fmt == "CSV":
        return export_csv(payload, out_dir)
    if fmt in ("XLSX", "EXCEL"):
        return export_excel(payload, out_dir)
    return export_pdf(payload, out_dir)
