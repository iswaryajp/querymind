-- ============================================================================
-- QueryMind — E-commerce schema
-- Dialect: SQLite
-- Tables: customers, categories, products, orders, order_items, reviews (6)
-- ============================================================================

-- SQLite gotcha: FK enforcement is off by default. Turn it on for every
-- connection that touches this DB. Our seed.py also re-sets this.
PRAGMA foreign_keys = ON;

-- Drop in reverse-dependency order so re-running the seed is safe.
DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS customers;

-- ----------------------------------------------------------------------------
-- customers
-- One row per registered shopper.
-- ----------------------------------------------------------------------------
CREATE TABLE customers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    email       TEXT    NOT NULL UNIQUE,
    country     TEXT    NOT NULL,
    created_at  DATE    NOT NULL
);

-- ----------------------------------------------------------------------------
-- categories
-- Hierarchical: a category can belong to a parent category.
-- Top-level categories have parent_id = NULL.
-- ----------------------------------------------------------------------------
CREATE TABLE categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    parent_id   INTEGER REFERENCES categories(id)
);

-- ----------------------------------------------------------------------------
-- products
-- Every product lives under exactly one (leaf) category.
-- ----------------------------------------------------------------------------
CREATE TABLE products (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    category_id  INTEGER NOT NULL REFERENCES categories(id),
    price        REAL    NOT NULL CHECK (price >= 0),
    stock        INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    created_at   DATE    NOT NULL
);

-- ----------------------------------------------------------------------------
-- orders
-- One row per shopping cart that was checked out.
-- total_amount may differ slightly from SUM(items.qty * items.unit_price)
-- because of discounts. This is the intentional "ambiguity" the AI must learn:
--   "revenue"     → SUM(orders.total_amount)        ← source of truth
--   "gross sales" → SUM(order_items.qty * unit_price) ← pre-discount
-- ----------------------------------------------------------------------------
CREATE TABLE orders (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id   INTEGER NOT NULL REFERENCES customers(id),
    order_date    DATE    NOT NULL,
    status        TEXT    NOT NULL
                   CHECK (status IN ('pending','shipped','delivered','cancelled')),
    total_amount  REAL    NOT NULL CHECK (total_amount >= 0)
);

-- ----------------------------------------------------------------------------
-- order_items
-- Many-to-many bridge between orders and products.
-- unit_price is snapshot-at-order-time (products.price can drift later).
-- ----------------------------------------------------------------------------
CREATE TABLE order_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    INTEGER NOT NULL REFERENCES orders(id),
    product_id  INTEGER NOT NULL REFERENCES products(id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    unit_price  REAL    NOT NULL CHECK (unit_price >= 0)
);

-- ----------------------------------------------------------------------------
-- reviews
-- One review per (product, customer) pair (we'll enforce uniqueness lightly).
-- ----------------------------------------------------------------------------
CREATE TABLE reviews (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id   INTEGER NOT NULL REFERENCES products(id),
    customer_id  INTEGER NOT NULL REFERENCES customers(id),
    rating       INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment      TEXT,
    review_date  DATE    NOT NULL
);

-- ----------------------------------------------------------------------------
-- Indexes — speed up the WHERE/JOIN patterns the AI will generate.
-- ----------------------------------------------------------------------------
CREATE INDEX idx_products_category   ON products(category_id);
CREATE INDEX idx_orders_customer     ON orders(customer_id);
CREATE INDEX idx_orders_date         ON orders(order_date);
CREATE INDEX idx_orders_status       ON orders(status);
CREATE INDEX idx_items_order         ON order_items(order_id);
CREATE INDEX idx_items_product       ON order_items(product_id);
CREATE INDEX idx_reviews_product     ON reviews(product_id);
CREATE INDEX idx_reviews_customer    ON reviews(customer_id);
