import sqlite3
from pathlib import Path

db_path = Path("C:/Users/lucas/Projects/FinancialCouple/Database.db")
conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

# Get all tables
try:
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print("Tables in database:")
    for table in tables:
        print(f"  {table[0]}")
except Exception as e:
    print(f"Error checking tables: {e}")

conn.close()
