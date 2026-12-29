#!/usr/bin/env python3
"""Parts Unlimited — интерактивное веб-приложение (stdlib Python + SQLite).

Запуск:
    python3 server.py --host 0.0.0.0 --port 18080 --db data/orders.db

Страницы:
    GET  /                — интерактивная форма расчёта заказа + история
    GET  /healthz         — проверка живости
    GET  /api/orders      — список заказов (JSON)
    POST /api/orders      — создать заказ (JSON: customer, prices, discount)
"""
import argparse
import html
import json
import socket
import sqlite3
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

DB_PATH = "orders.db"
DB_LOCK = threading.Lock()


class DualStackServer(ThreadingHTTPServer):
    """HTTP-сервер, принимающий и IPv4, и IPv6 (dual-stack)."""

    address_family = socket.AF_INET6
    allow_reuse_address = True

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


def make_server(host, port):
    if host in ("0.0.0.0", "::"):
        try:
            return DualStackServer(("::", port), Handler)
        except OSError:
            pass
    return ThreadingHTTPServer((host, port), Handler)


def db_connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with DB_LOCK, db_connect() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer TEXT NOT NULL,
                prices TEXT NOT NULL,
                discount REAL NOT NULL,
                total REAL NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def calc_total(prices, discount):
    if not 0 <= discount <= 100:
        raise ValueError("discount must be between 0 and 100")
    if any(p < 0 for p in prices):
        raise ValueError("prices must be non-negative")
    return round(sum(prices) * (1 - discount / 100), 2)


def parse_prices(raw):
    if isinstance(raw, list):
        items = raw
    else:
        items = [x for x in str(raw).replace(";", ",").replace(" ", ",").split(",") if x.strip()]
    prices = [float(x) for x in items]
    if not prices:
        raise ValueError("at least one price is required")
    return prices


def create_order(customer, raw_prices, discount):
    prices = parse_prices(raw_prices)
    discount = float(discount or 0)
    total = calc_total(prices, discount)
    customer = (customer or "Гость").strip()[:100] or "Гость"
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with DB_LOCK, db_connect() as conn:
        cur = conn.execute(
            "INSERT INTO orders(customer, prices, discount, total, created_at) VALUES (?,?,?,?,?)",
            (customer, json.dumps(prices), discount, total, created),
        )
        order_id = cur.lastrowid
    return {
        "id": order_id,
        "customer": customer,
        "prices": prices,
        "discount": discount,
        "total": total,
        "created_at": created,
    }


def list_orders(limit=50):
    with DB_LOCK, db_connect() as conn:
        rows = conn.execute(
            "SELECT id, customer, prices, discount, total, created_at FROM orders ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Parts Unlimited — калькулятор заказа</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; }
  label { display: block; margin-top: .8rem; }
  input { padding: .4rem; width: 100%; box-sizing: border-box; }
  button { margin-top: 1rem; padding: .5rem 1rem; cursor: pointer; }
  #result { margin-top: 1rem; font-weight: 600; }
  table { border-collapse: collapse; width: 100%; margin-top: 1.5rem; }
  td, th { border: 1px solid #ccc; padding: .3rem .5rem; text-align: left; }
</style>
</head>
<body>
<h1>Parts Unlimited</h1>
<p>Интерактивный расчёт стоимости заказа (развёрнут self-hosted раннером GitHub Actions).</p>
<form id="order-form">
  <label>Имя клиента: <input id="customer" value="Гость"></label>
  <label>Цены через запятую: <input id="prices" value="100, 200"></label>
  <label>Скидка, %: <input id="discount" type="number" min="0" max="100" value="10"></label>
  <button type="submit">Рассчитать и сохранить</button>
</form>
<div id="result"></div>
<h2>Последние заказы</h2>
<table>
  <thead><tr><th>#</th><th>Клиент</th><th>Цены</th><th>Скидка, %</th><th>Итого</th><th>Создан</th></tr></thead>
  <tbody id="orders"></tbody>
</table>
<script>
const money = n => Number(n).toFixed(2);
async function loadOrders() {
  const res = await fetch('/api/orders');
  const orders = await res.json();
  document.getElementById('orders').innerHTML = orders.map(o =>
    `<tr><td>${o.id}</td><td>${o.customer}</td><td>${o.prices.join(', ')}</td>` +
    `<td>${o.discount}</td><td>${money(o.total)}</td><td>${o.created_at}</td></tr>`).join('');
}
document.getElementById('order-form').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const prices = document.getElementById('prices').value.split(',').map(s => parseFloat(s.trim())).filter(n => !isNaN(n));
  const body = { customer: document.getElementById('customer').value, prices, discount: parseFloat(document.getElementById('discount').value || '0') };
  const res = await fetch('/api/orders', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await res.json();
  document.getElementById('result').textContent = res.ok ? `Заказ #${data.id} сохранён, итого: ${money(data.total)}` : `Ошибка: ${data.error}`;
  if (res.ok) loadOrders();
});
loadOrders();
</script>
</body>
</html>
"""

LIST_PAGE_HEAD = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Заказы — Parts Unlimited</title></head><body><h1>Заказы</h1><table border="1" cellpadding="4"><tr><th>#</th><th>Клиент</th><th>Цены</th><th>Скидка</th><th>Итого</th><th>Создан</th></tr>"""
LIST_PAGE_TAIL = "</table><p><a href='/'>На главную</a></p></body></html>"


class Handler(BaseHTTPRequestHandler):
    server_version = "PartsUnlimited/1.0"

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)

    def _send(self, status, body, content_type="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/healthz":
            self._json(200, {"status": "ok"})
        elif path in ("/", "/index.html"):
            self._send(200, PAGE)
        elif path == "/orders":
            rows = list_orders()
            body = LIST_PAGE_HEAD + "".join(
                "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                    r["id"], html.escape(r["customer"]), html.escape(r["prices"]),
                    r["discount"], r["total"], html.escape(r["created_at"]))
                for r in rows) + LIST_PAGE_TAIL
            self._send(200, body)
        elif path == "/api/orders":
            self._json(200, list_orders())
        else:
            self._send(404, "Not Found")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            if path == "/api/orders":
                data = json.loads(raw.decode("utf-8") or "{}")
                order = create_order(data.get("customer"), data.get("prices", ""), data.get("discount", 0))
                self._json(201, order)
            elif path == "/":
                fields = parse_qs(raw.decode("utf-8"))
                order = create_order(
                    fields.get("customer", ["Гость"])[0],
                    fields.get("prices", [""])[0],
                    fields.get("discount", ["0"])[0],
                )
                self.send_response(303)
                self.send_header("Location", "/")
                self.end_headers()
            else:
                self._send(404, "Not Found")
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            self._json(400, {"error": str(exc)})


def main():
    global DB_PATH
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--db", default="orders.db")
    args = parser.parse_args()
    DB_PATH = args.db
    init_db()
    srv = make_server(args.host, args.port)
    print(f"Parts Unlimited listening on {srv.server_address} (db={args.db})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
