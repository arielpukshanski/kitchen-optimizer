import sqlite3
import random
from datetime import datetime, timedelta

WEEKS = 14          # weeks of order history
ORDER_HOUR = 10     # weekly order, placed on Sunday morning


def q(*pairs):
    """Quantity choices as (value, weight) pairs."""
    return list(pairs)


# name, category, probability the product is in a given weekly order, quantity choices
# Staples are in every order. Occasional products only in some of them.
# Products that have no number in the real list (yes / no / empty) are always bought as 1.
STAPLES = [
    ("Caesar Lettuce",    "Vegetables",   q((1, 9), (2, 1))),
    ("Cucumbers",         "Vegetables",   q((5, 1), (6, 2), (7, 5), (8, 2))),
    ("Sweet Potato",      "Vegetables",   q((1, 7), (2, 3))),
    ("Pumpkin",           "Vegetables",   q((1, 2), (2, 6), (3, 2))),
    ("Tomatoes",          "Vegetables",   q((3, 2), (4, 6), (5, 2))),
    ("Soy Milk",          "Dairy & Eggs", q((1, 1), (2, 8), (3, 1))),
    ("Lactose-Free Milk", "Dairy & Eggs", q((1, 1))),
    ("Banana",            "Fruit",        q((1, 1))),
]

OCCASIONAL = [
    # with a quantity in the real list
    ("Zucchini",          "Vegetables",   0.35, q((2, 5), (3, 3), (4, 1))),
    ("Broccoli",          "Vegetables",   0.45, q((1, 7), (2, 3))),
    ("Onion",             "Vegetables",   0.50, q((2, 5), (3, 3), (4, 1))),
    ("Lemon",             "Fruit",        0.40, q((2, 4), (3, 3), (4, 2))),
    ("Eggs",              "Dairy & Eggs", 0.45, q((1, 6), (2, 4))),
    ("Tofu",              "Protein",      0.55, q((3, 2), (4, 6), (5, 2))),
    ("Chicken Breast (kg)", "Protein",    0.65, q((1, 2), (2, 7), (3, 2))),
    ("Yogurt 0-1.7%",     "Dairy & Eggs", 0.60, q((4, 2), (6, 6), (8, 2))),
    ("Cottage Cheese",    "Dairy & Eggs", 0.60, q((2, 3), (3, 6), (4, 1))),
    # yes / no / empty in the real list: at most 1 per order
    ("Mushrooms",         "Vegetables",   0.50, q((1, 1))),
    ("Seasonal Fruit",    "Fruit",        0.80, q((1, 1))),
    ("Potatoes",          "Vegetables",   0.25, q((1, 1))),
    ("Carrots",           "Vegetables",   0.30, q((1, 1))),
    ("Fish",              "Protein",      0.50, q((1, 1))),
    ("Ground Beef",       "Protein",      0.50, q((1, 1))),
    ("Salmon",            "Protein",      0.20, q((1, 1))),
    ("Smoked Salmon",     "Protein",      0.08, q((1, 1))),
    ("Canned Tuna",       "Pantry",       0.15, q((1, 1))),
    ("Frozen Fruit",      "Frozen",       0.15, q((1, 1))),
    ("Cream",             "Dairy & Eggs", 0.15, q((1, 1))),
    ("Rice",              "Pantry",       0.10, q((1, 1))),
    ("Tahini",            "Pantry",       0.10, q((1, 1))),
    ("Mayonnaise",        "Pantry",       0.08, q((1, 1))),
    ("Rolls",             "Pantry",       0.10, q((1, 1))),
    ("Rice Crackers",     "Pantry",       0.15, q((1, 1))),
    ("Sesame Oil",        "Pantry",       0.05, q((1, 1))),
    ("Olive Oil",         "Pantry",       0.08, q((1, 1))),
    ("Canola Oil",        "Pantry",       0.05, q((1, 1))),
    ("Buckwheat Spaghetti", "Pantry",     0.10, q((1, 1))),
    ("Skinny Pasta",      "Pantry",       0.15, q((1, 1))),
    ("Tomato Paste",      "Pantry",       0.10, q((1, 1))),
    ("Noodles",           "Pantry",       0.10, q((1, 1))),
    ("Almonds",           "Pantry",       0.12, q((1, 1))),
    ("Beans",             "Pantry",       0.08, q((1, 1))),
    ("Peas",              "Pantry",       0.08, q((1, 1))),
    ("Popcorn",           "Pantry",       0.10, q((1, 1))),
    ("Quaker Oats",       "Pantry",       0.10, q((1, 1))),
    ("Spices",            "Pantry",       0.10, q((1, 1))),
    ("Cleaning Supplies", "Household",    0.12, q((1, 1))),
    ("Hygiene",           "Household",    0.12, q((1, 1))),
]

# The most recent weekly order is a real one (what was actually bought)
LAST_ORDER = {
    "Caesar Lettuce": 1, "Cucumbers": 7, "Sweet Potato": 1, "Pumpkin": 2, "Tomatoes": 4,
    "Soy Milk": 2, "Lactose-Free Milk": 1, "Banana": 1,
    "Mushrooms": 1, "Broccoli": 1, "Seasonal Fruit": 1, "Tofu": 4, "Fish": 1,
    "Chicken Breast (kg)": 2, "Yogurt 0-1.7%": 6, "Cottage Cheese": 3, "Ground Beef": 1,
}

PERISHABLE = {"Vegetables", "Fruit", "Dairy & Eggs", "Protein"}


def pick(rng, choices):
    values, weights = zip(*choices)
    return rng.choices(values, weights=weights)[0]


def last_sunday(now):
    return (now - timedelta(days=(now.weekday() + 1) % 7)).replace(
        hour=ORDER_HOUR, minute=0, second=0, microsecond=0)


def seed_database():
    conn = sqlite3.connect('kitchen.db')
    cursor = conn.cursor()

    # 1. Clean existing data
    cursor.execute('DELETE FROM orders')
    cursor.execute('DELETE FROM inventory')

    rng = random.Random(42)   # fixed seed: the demo looks the same on every run

    # 2. Products. Staples keep a minimum level of 1, occasional ones 0.
    catalog = [(n, c, 1.0, qs, True) for n, c, qs in STAPLES] + \
              [(n, c, p, qs, False) for n, c, p, qs in OCCASIONAL]
    for name, cat, _, _, is_staple in catalog:
        if is_staple:
            stock = rng.choice([0, 0, 1])
        elif cat in PERISHABLE:
            stock = 0
        else:
            stock = 1    # pantry and household items usually sit in the cupboard
        cursor.execute(
            'INSERT INTO inventory (item_name, category, current_qty, min_threshold) VALUES (?, ?, ?, ?)',
            (name, cat, stock, 1 if is_staple else 0))
    cursor.execute('SELECT id, item_name FROM inventory')
    ids = {name: pid for pid, name in cursor.fetchall()}

    # 3. Weekly orders, one batch per Sunday, oldest first; the newest is the real order
    newest = last_sunday(datetime.now())
    baskets = {}   # weeks_back -> {product: amount}
    for weeks_back in range(WEEKS - 1, 0, -1):
        baskets[weeks_back] = {name: pick(rng, qs) for name, _, prob, qs, _ in catalog
                               if rng.random() < prob}
    baskets[0] = dict(LAST_ORDER)

    # every product in the catalog should show up at least once in the history
    bought = {n for b in baskets.values() for n in b}
    for name, _, _, qs, _ in catalog:
        if name not in bought:
            baskets[rng.randint(1, WEEKS - 1)][name] = pick(rng, qs)

    rows = []
    for weeks_back in range(WEEKS - 1, -1, -1):
        when = (newest - timedelta(weeks=weeks_back)).strftime('%Y-%m-%d %H:%M:%S')
        rows += [(ids[n], amount, when) for n, amount in baskets[weeks_back].items()]

    cursor.executemany(
        'INSERT INTO orders (item_id, amount_ordered, order_date) VALUES (?, ?, ?)', rows)

    conn.commit()
    conn.close()
    print(f"✅ Demo data generated: {len(catalog)} products, {len(rows)} order lines over {WEEKS} weekly orders!")


if __name__ == "__main__":
    seed_database()
