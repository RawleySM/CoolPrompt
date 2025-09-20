import sqlite3
import os

DB_FILE = "ai_responses.db"

def setup_database():
    """
    Initializes the SQLite database and creates the 'responses' table
    if it doesn't already exist.
    """
    # Check if the database file already exists to avoid overwriting.
    db_exists = os.path.exists(DB_FILE)

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # SQL to create the table
    create_table_query = """
    CREATE TABLE IF NOT EXISTS responses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        prompt TEXT NOT NULL,
        service TEXT NOT NULL,
        response_markdown TEXT NOT NULL,
        latency_seconds REAL,
        estimated_tokens INTEGER,
        timestamp TEXT NOT NULL
    );
    """

    cursor.execute(create_table_query)
    conn.commit()
    conn.close()

    if not db_exists:
        print(f"Database '{DB_FILE}' created successfully.")
    else:
        print(f"Database '{DB_FILE}' already exists. Table 'responses' ensured.")

if __name__ == "__main__":
    setup_database()
