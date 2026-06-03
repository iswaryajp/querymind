"""
Seed the QueryMind SQLite database with realistic synthetic data.

Run from anywhere — paths are resolved relative to this file:
    python backend/db/seed.py
or
    cd backend && python db/seed.py

Produces: <repo_root>/data/querymind.db
"""

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

# ----------------------------------------------------------------------------
# Paths — resolved from this script's location so cwd doesn't matter.
# ----------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent           # backend/db/
BACKEND = HERE.parent                            # backend/
REPO_ROOT = BACKEND.parent                       # capstone/
DATA_DIR = REPO_ROOT / "data"
DB_PATH = DATA_DIR / "querymind.db"
SCHEMA_PATH = HERE / "schema.sql"

# ----------------------------------------------------------------------------
# Tunable volumes — the brief requires "min 1,000 rows per primary table".
# We exceed that for customers / orders so aggregates are interesting.
# ----------------------------------------------------------------------------
NUM_CUSTOMERS = 1200
NUM_PRODUCTS = 300
NUM_ORDERS = 4000
NUM_REVIEWS = 1500

# Country mix — skewed so "top countries" queries return meaningful results.
COUNTRY_WEIGHTS = [
    ("United States", 35),
    ("India", 20),
    ("United Kingdom", 10),
    ("Germany", 8),
    ("Canada", 6),
    ("Australia", 5),
    ("France", 5),
    ("Brazil", 4),
    ("Japan", 4),
    ("Mexico", 3),
]

# Category hierarchy: parents → children (leaves). Products attach to leaves.
CATEGORY_TREE = {
    "Electronics":  ["Phones", "Laptops", "Headphones", "TVs", "Cameras"],
    "Clothing":     ["Men's Apparel", "Women's Apparel", "Kids' Apparel", "Shoes"],
    "Books":        ["Fiction", "Non-fiction", "Children's Books"],
    "Home":         ["Furniture", "Kitchen", "Decor", "Bedding"],
    "Sports":       ["Fitness Equipment", "Outdoor Gear", "Team Sports"],
    "Toys":         ["Board Games", "Action Figures", "Educational Toys"],
    "Beauty":       ["Skincare", "Makeup", "Fragrance"],
    "Grocery":      ["Snacks", "Beverages", "Pantry"],
}

# Per-leaf-category price range so prices look realistic.
PRICE_RANGES = {
    "Phones":              (200, 1500),
    "Laptops":             (400, 2500),
    "Headphones":          (20, 400),
    "TVs":                 (250, 2000),
    "Cameras":             (150, 2200),
    "Men's Apparel":       (15, 200),
    "Women's Apparel":     (15, 220),
    "Kids' Apparel":       (8, 80),
    "Shoes":               (25, 250),
    "Fiction":             (6, 30),
    "Non-fiction":         (10, 45),
    "Children's Books":    (4, 25),
    "Furniture":           (80, 1200),
    "Kitchen":             (10, 300),
    "Decor":               (8, 200),
    "Bedding":             (25, 250),
    "Fitness Equipment":   (20, 600),
    "Outdoor Gear":        (15, 500),
    "Team Sports":         (10, 200),
    "Board Games":         (10, 80),
    "Action Figures":      (8, 60),
    "Educational Toys":    (10, 100),
    "Skincare":            (5, 120),
    "Makeup":              (5, 80),
    "Fragrance":           (15, 200),
    "Snacks":              (2, 25),
    "Beverages":           (1, 30),
    "Pantry":              (2, 40),
}

ORDER_STATUS_WEIGHTS = [
    ("delivered", 70),
    ("shipped",   15),
    ("pending",   10),
    ("cancelled", 5),
]

random.seed(42)
Faker.seed(42)
fake = Faker()


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def weighted_choice(pairs):
    """Pick from [(value, weight), ...]."""
    values, weights = zip(*pairs)
    return random.choices(values, weights=weights, k=1)[0]


def product_name(leaf_category: str) -> str:
    """Generate a brand-y product name like 'Aurora Pro 5 Phone'."""
    brands = ["Aurora", "Nova", "Zenith", "Pulse", "Echo", "Apex", "Lumen",
              "Vega", "Orion", "Halo", "Iris", "Quartz", "Onyx", "Tide"]
    suffixes = ["Pro", "Max", "Lite", "Mini", "Air", "Plus", "Ultra", "X", "Edge"]
    brand = random.choice(brands)
    suffix = random.choice(suffixes)
    model = random.randint(1, 9)
    # Tail the leaf-category name so the product is identifiable.
    tail = leaf_category.split()[0]   # "Men's Apparel" -> "Men's"
    return f"{brand} {suffix} {model} {tail}"


# ----------------------------------------------------------------------------
# Seed functions — each returns the list of ids it inserted, so later steps
# can reference them as foreign keys.
# ----------------------------------------------------------------------------
def seed_customers(con) -> list[int]:
    rows = []
    today = date.today()
    for _ in range(NUM_CUSTOMERS):
        name = fake.name()
        email = fake.unique.email()
        country = weighted_choice(COUNTRY_WEIGHTS)
        created = fake.date_between(start_date="-3y", end_date=today)
        rows.append((name, email, country, created.isoformat()))
    con.executemany(
        "INSERT INTO customers (name, email, country, created_at) VALUES (?, ?, ?, ?)",
        rows,
    )
    print(f"  customers       {len(rows):>5}")
    return [r[0] for r in con.execute("SELECT id FROM customers")]


def seed_categories(con) -> dict[str, int]:
    """Returns dict mapping leaf category name -> id (for product assignment)."""
    leaf_ids: dict[str, int] = {}
    for parent_name, children in CATEGORY_TREE.items():
        cur = con.execute(
            "INSERT INTO categories (name, parent_id) VALUES (?, NULL)",
            (parent_name,),
        )
        parent_id = cur.lastrowid
        for child in children:
            cur = con.execute(
                "INSERT INTO categories (name, parent_id) VALUES (?, ?)",
                (child, parent_id),
            )
            leaf_ids[child] = cur.lastrowid
    total = sum(1 for _ in con.execute("SELECT 1 FROM categories"))
    print(f"  categories      {total:>5}  ({len(leaf_ids)} leaves)")
    return leaf_ids


def seed_products(con, leaf_ids: dict[str, int]) -> list[tuple[int, float]]:
    """Returns [(product_id, price), ...] — price needed later for order_items."""
    rows = []
    today = date.today()
    leaf_names = list(leaf_ids.keys())
    for _ in range(NUM_PRODUCTS):
        leaf_name = random.choice(leaf_names)
        lo, hi = PRICE_RANGES[leaf_name]
        price = round(random.uniform(lo, hi), 2)
        stock = random.randint(0, 250)
        created = fake.date_between(start_date="-2y", end_date=today)
        rows.append((
            product_name(leaf_name),
            leaf_ids[leaf_name],
            price,
            stock,
            created.isoformat(),
        ))
    con.executemany(
        """INSERT INTO products (name, category_id, price, stock, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        rows,
    )
    print(f"  products        {NUM_PRODUCTS:>5}")
    return list(con.execute("SELECT id, price FROM products"))


def seed_orders_and_items(con, customer_ids, product_price_pairs) -> None:
    today = date.today()
    products = product_price_pairs
    items_inserted = 0

    for _ in range(NUM_ORDERS):
        customer_id = random.choice(customer_ids)
        order_date = fake.date_between(start_date="-2y", end_date=today)
        status = weighted_choice(ORDER_STATUS_WEIGHTS)

        # Pick 1–5 distinct products for this order.
        line_count = random.randint(1, 5)
        picks = random.sample(products, k=line_count)

        items = []
        gross = 0.0
        for product_id, list_price in picks:
            qty = random.randint(1, 4)
            # Order-time unit price drifts ±10% from the product's list price.
            unit_price = round(list_price * random.uniform(0.9, 1.1), 2)
            items.append((product_id, qty, unit_price))
            gross += qty * unit_price

        # Apply a discount sometimes — this creates the intentional ambiguity
        # between orders.total_amount and SUM(qty * unit_price).
        discount = random.choices([0.0, 0.0, 0.0, 0.05, 0.10, 0.15],
                                  weights=[55, 15, 10, 10, 7, 3])[0]
        total_amount = round(gross * (1 - discount), 2)

        cur = con.execute(
            """INSERT INTO orders (customer_id, order_date, status, total_amount)
               VALUES (?, ?, ?, ?)""",
            (customer_id, order_date.isoformat(), status, total_amount),
        )
        order_id = cur.lastrowid

        con.executemany(
            """INSERT INTO order_items (order_id, product_id, quantity, unit_price)
               VALUES (?, ?, ?, ?)""",
            [(order_id, pid, qty, up) for (pid, qty, up) in items],
        )
        items_inserted += len(items)

    print(f"  orders          {NUM_ORDERS:>5}")
    print(f"  order_items     {items_inserted:>5}")


def seed_reviews(con, customer_ids, product_price_pairs) -> None:
    product_ids = [p for p, _ in product_price_pairs]
    today = date.today()
    rows = []
    seen = set()  # (product_id, customer_id) — avoid duplicates lightly
    attempts = 0
    while len(rows) < NUM_REVIEWS and attempts < NUM_REVIEWS * 5:
        attempts += 1
        product_id = random.choice(product_ids)
        customer_id = random.choice(customer_ids)
        key = (product_id, customer_id)
        if key in seen:
            continue
        seen.add(key)
        # Skew toward positive reviews — realistic for e-commerce.
        rating = random.choices([1, 2, 3, 4, 5], weights=[3, 5, 12, 35, 45])[0]
        comment = fake.sentence(nb_words=random.randint(6, 18))
        review_date = fake.date_between(start_date="-2y", end_date=today)
        rows.append((product_id, customer_id, rating, comment, review_date.isoformat()))

    con.executemany(
        """INSERT INTO reviews (product_id, customer_id, rating, comment, review_date)
           VALUES (?, ?, ?, ?, ?)""",
        rows,
    )
    print(f"  reviews         {len(rows):>5}")


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()  # start clean

    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON;")

    print(f"Applying schema: {SCHEMA_PATH}")
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        con.executescript(f.read())

    print("Inserting:")
    customer_ids = seed_customers(con)
    leaf_ids = seed_categories(con)
    product_price_pairs = seed_products(con, leaf_ids)
    seed_orders_and_items(con, customer_ids, product_price_pairs)
    seed_reviews(con, customer_ids, product_price_pairs)

    con.commit()
    con.close()
    print(f"\nDone -> {DB_PATH}")


if __name__ == "__main__":
    main()
