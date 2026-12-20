
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import sqlite3

app = FastAPI()

def db():
    return sqlite3.connect("products.db")


with db() as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            price REAL,
            stock INTEGER
        )
    """)


class Product(BaseModel):
    name: str
    price: float
    stock: int


# Add product
@app.post("/products")
def add_product(p: Product):
    with db() as conn:
        conn.execute(
            "INSERT INTO products(name, price, stock) VALUES(?,?,?)",
            (p.name, p.price, p.stock)
        )
    return {"message": "Product added"}


# View products
@app.get("/products")
def get_products():
    with db() as conn:
        conn.row_factory = sqlite3.Row
        products = conn.execute("SELECT * FROM products").fetchall()
        return [dict(p) for p in products]


# Update product
@app.put("/products/{id}")
def update_product(id: int, p: Product):
    with db() as conn:
        result = conn.execute(
            "UPDATE products SET name=?, price=?, stock=? WHERE id=?",
            (p.name, p.price, p.stock, id)
        )
        if result.rowcount == 0:
            raise HTTPException(404, "Product not found")

    return {"message": "Product updated"}


# Delete product
@app.delete("/products/{id}")
def delete_product(id: int):
    with db() as conn:
        result = conn.execute("DELETE FROM products WHERE id=?", (id,))
        if result.rowcount == 0:
            raise HTTPException(404, "Product not found")

    return {"message": "Product deleted"}


# Check stock
@app.get("/products/{id}/stock")
def check_stock(id: int):
    with db() as conn:
        product = conn.execute(
            "SELECT stock FROM products WHERE id=?", (id,)
        ).fetchone()

    if product is None:
        raise HTTPException(404, "Product not found")

    if product[0] == 0:
        return {"status": "Out of Stock"}

    return {"stock": product[0], "status": "Available"}


# Reduce stock
@app.post("/products/{id}/reduce")
def reduce_stock(id: int, quantity: int):
    with db() as conn:
        result = conn.execute(
            """UPDATE products SET stock = stock - ?
               WHERE id = ? AND stock >= ?""",
            (quantity, id, quantity)
        )

        if result.rowcount == 0:
            raise HTTPException(400, "Out of Stock or insufficient stock")

    return {"message": "Stock reduced"}


# Restore stock
@app.post("/products/{id}/restore")
def restore_stock(id: int, quantity: int):
    with db() as conn:
        result = conn.execute(
            "UPDATE products SET stock = stock + ? WHERE id = ?",
            (quantity, id)
        )

        if result.rowcount == 0:
            raise HTTPException(404, "Product not found")

    return {"message": "Stock restored"}
