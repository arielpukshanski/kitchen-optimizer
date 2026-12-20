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

    # 3. Generate History (Smart distribution)
    orders = []
    now = datetime.now()

    # Helper to create orders in specific time windows
    def create_random_orders(num_orders, days_back_start, days_back_end):
        for _ in range(num_orders):
            item_id = random.choice(product_ids)
            amount = random.randint(5, 15)
            # Pick a random day within the range
            random_days = random.randint(days_back_start, days_back_end)
            order_date = now - timedelta(days=random_days)
            orders.append((item_id, amount, order_date.strftime('%Y-%m-%d %H:%M:%S')))

    # Orders from 2 weeks ago (14-20 days ago)
    create_random_orders(8, 14, 20)
    
    # Orders from last week (7-13 days ago)
    create_random_orders(10, 7, 13)
    
    # Orders from this week (0-6 days ago)
    create_random_orders(7, 0, 6)

    cursor.executemany(
        'INSERT INTO orders (item_id, amount_ordered, order_date) VALUES (?, ?, ?)',
        orders
    )

    conn.commit()
    conn.close()
    print("✅ Demo data generated: 3 weeks of history added!")

if __name__ == "__main__":
    seed_database()