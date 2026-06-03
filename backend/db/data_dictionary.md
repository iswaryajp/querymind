# Data Dictionary — QueryMind E-commerce Database

Plain-English description of every table and column. The Schema Linker in Phase 5 reads this file so the AI knows what each column **means** (not just what it's called).

---

## customers
One row per registered shopper.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER | Unique customer identifier (auto-incrementing primary key). |
| `name` | TEXT | Full name of the customer. |
| `email` | TEXT | Email address. Unique across all customers. |
| `country` | TEXT | Country of residence (free-text, e.g. "United States", "India"). |
| `created_at` | DATE | Date the customer registered their account. |

---

## categories
Hierarchical product taxonomy. Top-level categories (Electronics, Clothing, etc.) have `parent_id = NULL`; their children point back to them.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER | Unique category identifier. |
| `name` | TEXT | Display name (e.g. "Phones", "Fiction"). |
| `parent_id` | INTEGER | FK → `categories.id`. NULL for top-level categories. |

---

## products
Every product belongs to exactly one **leaf** category (not a top-level parent).

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER | Unique product identifier. |
| `name` | TEXT | Display name of the product. |
| `category_id` | INTEGER | FK → `categories.id`. Always points to a leaf category. |
| `price` | REAL | **Current list price** in USD. May differ from historical `order_items.unit_price`. |
| `stock` | INTEGER | Units currently on hand. Zero means out of stock. |
| `created_at` | DATE | Date the product was added to the catalogue. |

---

## orders
One row per shopping cart that was checked out. An order is composed of 1–5 line items (see `order_items`).

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER | Unique order identifier. |
| `customer_id` | INTEGER | FK → `customers.id`. The buyer. |
| `order_date` | DATE | Date the order was placed. |
| `status` | TEXT | One of `'pending'`, `'shipped'`, `'delivered'`, `'cancelled'`. |
| `total_amount` | REAL | **Final billed amount** in USD, after discounts. This is the source of truth for "revenue". |

---

## order_items
Many-to-many bridge between `orders` and `products`. One row per product line in an order.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER | Unique line-item identifier. |
| `order_id` | INTEGER | FK → `orders.id`. |
| `product_id` | INTEGER | FK → `products.id`. |
| `quantity` | INTEGER | Number of units of this product in the order. |
| `unit_price` | REAL | **Price at the moment of purchase.** Snapshot of `products.price` at order time; may have drifted since. |

---

## reviews
Customer-written product reviews.

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER | Unique review identifier. |
| `product_id` | INTEGER | FK → `products.id`. Product being reviewed. |
| `customer_id` | INTEGER | FK → `customers.id`. Author of the review. |
| `rating` | INTEGER | Star rating 1–5 (5 is best). |
| `comment` | TEXT | Free-text review body. Nullable. |
| `review_date` | DATE | Date the review was posted. |

---

## Synonyms — common English phrases → schema mappings

These are the aliases the AI is likely to encounter from users. The Schema Linker should resolve them.

| User says | Means |
|---|---|
| "revenue", "sales", "income" | `SUM(orders.total_amount)` |
| "gross sales", "GMV", "pre-discount sales" | `SUM(order_items.quantity * order_items.unit_price)` |
| "customer", "buyer", "shopper", "user" | `customers` |
| "order count", "number of orders" | `COUNT(*) FROM orders` |
| "best-selling product" | Product with highest `SUM(order_items.quantity)` |
| "top product by revenue" | Product with highest `SUM(order_items.quantity * order_items.unit_price)` |
| "average rating" | `AVG(reviews.rating)` |
| "in stock" | `products.stock > 0` |
| "this month / last month / last quarter" | Filter on `orders.order_date` using SQLite date functions |

---

## Intentional ambiguity (you'll exploit this in evaluation)

There are **two ways** to compute "the total an order is worth":

1. `orders.total_amount` — the actual billed amount **after** any discount. This is the official, customer-facing revenue figure.
2. `SUM(order_items.quantity * order_items.unit_price)` — the pre-discount line-item subtotal.

The seed script applies a 5–15% discount to ~20% of orders, so the two values diverge. A well-built Text-to-SQL system should use `orders.total_amount` for "revenue" questions and the items expression for "gross sales" questions. Phase 5's Schema Linker and Phase 9's evaluation harness will both test this.

---

## Sensitive fields (excluded from LLM context — Phase 8 Admin UI)

None in this schema. (In a real e-commerce DB you'd flag `customers.email` and any payment_method columns as sensitive.)
