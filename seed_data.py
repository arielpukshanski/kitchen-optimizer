import sqlite3
import random
from datetime import datetime, timedelta

def seed_database():
    conn = sqlite3.connect('kitchen.db')
    cursor = conn.cursor()

    # 1. Clean existing data
    cursor.execute('DELETE FROM orders')
    cursor.execute('DELETE FROM inventory')

    # 2. Insert inventory items
    products = [
        ('Oat Milk', 'Dairy', 10, 5),
        ('Coffee Capsules', 'Beverages', 50, 20),
        ('Apples', 'Fruits', 15, 5),
        ('Protein Bars', 'Snacks', 20, 10),
        ('Soda Water', 'Beverages', 30, 10),
        ('Avocado', 'Fruits', 8, 3),
        ('Cereal', 'Snacks', 10, 4)
    ]
    
    cursor.executemany(
        'INSERT INTO inventory (item_name, category, current_qty, min_threshold) VALUES (?, ?, ?, ?)',
        products
    )
    
    # Get IDs
    cursor.execute('SELECT id FROM inventory')
    product_ids = [row[0] for row in cursor.fetchall()]

    # 3. Generate History: ~12 weeks of realistic office consumption
    #    - each product has its own base demand (units/day) and a trend (growth/decline)
    #    - office days matter: busy Mon/Wed, quiet Fri, closed weekends
    #    - a fixed seed keeps the demo data identical between runs
    rng = random.Random(42)
    weeks = 12
    now = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)

    cursor.execute('SELECT id, item_name FROM inventory')
    ids = {name: pid for pid, name in cursor.fetchall()}

    # name: (base units per working day, trend per week as a fraction)
    demand = {
        'Oat Milk':        (2.5,  0.04),
        'Coffee Capsules': (9.0,  0.02),
        'Apples':          (3.0,  0.00),
        'Protein Bars':    (2.5,  0.06),
        'Soda Water':      (4.0, -0.05),
        'Avocado':         (1.2,  0.03),
        'Cereal':          (1.8, -0.02),
    }
    dow_weight = {0: 1.3, 1: 1.0, 2: 1.2, 3: 1.0, 4: 0.6}  # Mon..Fri, weekends skipped

    orders = []
    for days_back in range(weeks * 7, -1, -1):
        day = now - timedelta(days=days_back)
        weight = dow_weight.get(day.weekday())
        if weight is None:
            continue
        weeks_ago = days_back / 7
        for name, (base, trend) in demand.items():
            expected = base * weight * max(0.2, 1 + trend * (weeks - weeks_ago))
            amount = round(expected * rng.uniform(0.6, 1.4))
            if amount > 0 and rng.random() < 0.8:  # not every item every day
                when = day + timedelta(minutes=rng.randint(0, 480))
                orders.append((ids[name], amount, when.strftime('%Y-%m-%d %H:%M:%S')))

    cursor.executemany(
        'INSERT INTO orders (item_id, amount_ordered, order_date) VALUES (?, ?, ?)',
        orders
    )

    conn.commit()
    conn.close()
    print(f"✅ Demo data generated: {len(orders)} orders over {weeks} weeks!")

if __name__ == "__main__":
    seed_database()