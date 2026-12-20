
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import sqlite3
import requests

app = FastAPI()

PRODUCT_API = "http://127.0.0.1:8000"


def db():
    return sqlite3.connect("orders.db")


with db() as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer TEXT,
            product_id INTEGER,
            quantity INTEGER,
            total REAL,
            status TEXT
        )
    """)


class Order(BaseModel):
    customer: str
    product_id: int
    quantity: int = Field(gt=0)


# Place order
@app.post("/orders")
def place_order(o: Order):

    try:
        response = requests.get(
            f"{PRODUCT_API}/products"
        )
        response.raise_for_status()
        products = response.json()

    except requests.RequestException:
        raise HTTPException(503, "Product API unavailable")

    product = next(
        (p for p in products if p["id"] == o.product_id),
        None
    )

    if product is None:
        raise HTTPException(404, "Product not found")

    total = product["price"] * o.quantity

    try:
        response = requests.post(
            f"{PRODUCT_API}/products/{o.product_id}/reduce",
            params={"quantity": o.quantity}
        )
        response.raise_for_status()

    except requests.HTTPError:
        raise HTTPException(400, "Out of Stock or insufficient stock")

    except requests.RequestException:
        raise HTTPException(503, "Product API unavailable")

    try:
        with db() as conn:
            cursor = conn.execute(
                """INSERT INTO orders
                   (customer, product_id, quantity, total, status)
                   VALUES (?, ?, ?, ?, ?)""",
                (o.customer, o.product_id, o.quantity, total, "Pending")
            )
            order_id = cursor.lastrowid

    except Exception:
        # Restore stock if order saving fails
        try:
            requests.post(
                f"{PRODUCT_API}/products/{o.product_id}/restore",
                params={"quantity": o.quantity}
            )
        except requests.RequestException:
            pass

        raise HTTPException(500, "Order could not be saved")

    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "total": total,
        "status": "Pending"
    }


# View orders
@app.get("/orders")
def get_orders():
    with db() as conn:
        conn.row_factory = sqlite3.Row
        orders = conn.execute("SELECT * FROM orders").fetchall()
        return [dict(o) for o in orders]


# Cancel order
@app.delete("/orders/{id}")
def cancel_order(id: int):

    with db() as conn:
        conn.row_factory = sqlite3.Row
        order = conn.execute(
            "SELECT * FROM orders WHERE id=?", (id,)
        ).fetchone()

    if order is None:
        raise HTTPException(404, "Order not found")

    if order["status"] == "Cancelled":
        raise HTTPException(400, "Order already cancelled")

    try:
        response = requests.post(
            f"{PRODUCT_API}/products/{order['product_id']}/restore",
            params={"quantity": order["quantity"]}
        )
        response.raise_for_status()

    except requests.RequestException:
        raise HTTPException(503, "Could not restore product stock")

    with db() as conn:
        conn.execute(
            "UPDATE orders SET status='Cancelled' WHERE id=?",
            (id,)
        )

    return {"message": "Order cancelled and stock restored"}
