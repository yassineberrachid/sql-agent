import sqlite3
from typing import List, Dict, Any, Optional

DB_PATH = "Chinook.db"

def get_connection():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    # Return rows as dictionaries for easier usage
    conn.row_factory = sqlite3.Row
    return conn

def list_tables() -> List[str]:
    """Returns a list of all table names in the database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()
    return tables

def get_table_schema(table_name: str) -> str:
    """Returns the CREATE TABLE statement for a given table, which serves as its schema."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?;", (table_name,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return result[0]
    return f"Table '{table_name}' not found."

def execute_query(query: str) -> List[Dict[str, Any]] | str:
    """
    Executes a SELECT query and returns the results.
    Returns a list of dictionaries (rows) or an error string.
    """
    # Basic safety check to prevent simple SQL injection or destructive commands for this demo
    if not query.strip().lower().startswith("select"):
        return "Error: Only SELECT queries are allowed."

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(query)
        rows = cursor.fetchall()
        # Convert sqlite3.Row objects to standard dicts
        results = [dict(row) for row in rows]
        conn.close()
        return results
    except sqlite3.Error as e:
        conn.close()
        return f"Database Error: {e}"

if __name__ == "__main__":
    # Test the functions
    print("Tables:", list_tables())
    print("\nSchema for 'Artist':")
    print(get_table_schema("Artist"))
    print("\nSample Query (Select top 2 artists):")
    print(execute_query("SELECT * FROM Artist LIMIT 2"))
