import sqlite3
from pathlib import Path

# Check current database state
db_path = Path("Database.db")
conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

# List all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()
print(f"Tables in database: {tables}")

# Check if Expenses table exists and its schema
if any("expenses" in t.lower() for t in [t[0] for t in tables]):
    cursor.execute("PRAGMA table_info(expenses);")
    columns = cursor.fetchall()
    print(f"\nExpenses table columns: {columns}")

# Check if there's a users table
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'users%';")
user_tables = cursor.fetchall()
print(f"User-related tables: {user_tables}")

conn.close()
