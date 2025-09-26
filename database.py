import sqlite3
import os
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

DB_FILE = "ai_responses.db"

def setup_database():
    """
    Initializes the SQLite database and creates the 'responses' table
    if it doesn't already exist. This function is idempotent.
    """
    try:
        db_exists = os.path.exists(DB_FILE)
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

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
            logging.info(f"Database '{DB_FILE}' created successfully.")
        else:
            logging.info(f"Database '{DB_FILE}' already exists. Table 'responses' schema ensured.")
        return True
    except sqlite3.Error as e:
        logging.error(f"Database error: {e}")
        return False

if __name__ == "__main__":
    logging.info("Running database setup...")
    if setup_database():
        logging.info("Database setup complete.")
    else:
        logging.error("Database setup failed.")