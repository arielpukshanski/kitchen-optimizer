import sqlite3

def init_db():
    conn = sqlite3.connect('kitchen.db')
    cursor = conn.cursor()
    
    # טבלת מלאי: מה יש במטבח וכמה מינימום צריך שיהיה
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL,
            category TEXT,
            current_qty INTEGER DEFAULT 0,
            min_threshold INTEGER DEFAULT 5
        )
    ''')
    
    # טבלת היסטוריית הזמנות: מה מנהלת המשרד הזמינה ומתי
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER,
            amount_ordered INTEGER,
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (item_id) REFERENCES inventory (id)
        )
    ''')
    
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()