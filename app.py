"""Inventory and Sales Dashboard — run with: python app.py"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
DATA_FILE = ROOT / "data.json"

DEFAULT_DATA = {
    "products": [
        {"id": 1, "name": "Wireless Mouse", "category": "Accessories", "price": 24.99, "stock": 18},
        {"id": 2, "name": "Mechanical Keyboard", "category": "Accessories", "price": 79.99, "stock": 7},
        {"id": 3, "name": "USB-C Hub", "category": "Electronics", "price": 39.99, "stock": 25},
    ],
    "sales": [
        {"id": 1, "product_id": 1, "quantity": 2, "created_at": "2026-07-26T10:00:00+00:00"},
        {"id": 2, "product_id": 3, "quantity": 1, "created_at": "2026-07-27T14:30:00+00:00"},
    ],
}


def read_data():
    if not DATA_FILE.exists():
        write_data(DEFAULT_DATA)
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def write_data(data):
    DATA_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def summary(data):
    lookup = {p["id"]: p for p in data["products"]}
    revenue = sum(lookup.get(s["product_id"], {"price": 0})["price"] * s["quantity"] for s in data["sales"])
    return {
        "products": len(data["products"]),
        "units_in_stock": sum(p["stock"] for p in data["products"]),
        "low_stock": [p for p in data["products"] if p["stock"] <= 10],
        "sales_count": len(data["sales"]),
        "revenue": round(revenue, 2),
    }


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", len(body)); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            body = (ROOT / "index.html").read_bytes()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", len(body)); self.end_headers(); self.wfile.write(body)
        elif path == "/api/dashboard":
            data = read_data(); self.send_json(200, {**data, "summary": summary(data)})
        else: self.send_error(404)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0)); payload = json.loads(self.rfile.read(length) or "{}")
            data = read_data(); path = urlparse(self.path).path
            if path == "/api/products":
                for field in ("name", "category", "price", "stock"):
                    if field not in payload: raise ValueError(f"Missing {field}")
                product = {"id": max([p["id"] for p in data["products"]], default=0) + 1, "name": str(payload["name"]), "category": str(payload["category"]), "price": float(payload["price"]), "stock": int(payload["stock"])}
                if product["price"] < 0 or product["stock"] < 0: raise ValueError("Price and stock must be non-negative")
                data["products"].append(product); write_data(data); self.send_json(201, product)
            elif path == "/api/sales":
                product = next((p for p in data["products"] if p["id"] == int(payload.get("product_id", -1))), None)
                quantity = int(payload.get("quantity", 0))
                if not product: raise ValueError("Product not found")
                if quantity < 1 or quantity > product["stock"]: raise ValueError("Quantity exceeds available stock")
                product["stock"] -= quantity
                sale = {"id": max([s["id"] for s in data["sales"]], default=0) + 1, "product_id": product["id"], "quantity": quantity, "created_at": datetime.now(timezone.utc).isoformat()}
                data["sales"].append(sale); write_data(data); self.send_json(201, sale)
            else: self.send_error(404)
        except (ValueError, TypeError, json.JSONDecodeError) as exc: self.send_json(400, {"error": str(exc)})

    def log_message(self, format, *args): pass


if __name__ == "__main__":
    print("Inventory dashboard: http://localhost:8000")
    ThreadingHTTPServer(("", 8000), Handler).serve_forever()
