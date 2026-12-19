
import sqlite3
from pathlib import Path

# Store the database inside the backend folder
DATABASE_PATH = Path(__file__).resolve().parent / "promises.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_connection() as connection:

        # Create the promises table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS promises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                order_id TEXT NOT NULL,
                promise_description TEXT NOT NULL,
                promised_by TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                status_updated_at TEXT
            )
        """)

        # Migration for existing databases
        columns = connection.execute(
            "PRAGMA table_info(promises)"
        ).fetchall()

        column_names = [column["name"] for column in columns]

        if "status_updated_at" not in column_names:
            connection.execute("""
                ALTER TABLE promises
                ADD COLUMN status_updated_at TEXT
            """)


def add_promise(customer_id, order_id, description, promised_by):
    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO promises (
                customer_id,
                order_id,
                promise_description,
                promised_by
            )
            VALUES (?, ?, ?, ?)
        """, (
            customer_id,
            order_id,
            description,
            promised_by
        ))

        return cursor.lastrowid


def get_customer_promises(customer_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM promises
            WHERE customer_id = ?
            ORDER BY promised_by ASC
        """, (customer_id,)).fetchall()

        return [dict(row) for row in rows]


def update_promise_status(promise_id, status):
    with get_connection() as connection:
        cursor = connection.execute("""
            UPDATE promises
            SET status = ?,
                status_updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (status, promise_id))

        return cursor.rowcount


def get_promise_by_id(promise_id):
    with get_connection() as connection:
        row = connection.execute("""
            SELECT *
            FROM promises
            WHERE id = ?
        """, (promise_id,)).fetchone()

        return dict(row) if row else None


def get_promise_history(customer_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM promises
            WHERE customer_id = ?
            ORDER BY created_at DESC
        """, (customer_id,)).fetchall()

        return [dict(row) for row in rows]
if __name__ == "__main__":
    initialize_database()

    with get_connection() as connection:
        columns = connection.execute(
            "PRAGMA table_info(promises)"
        ).fetchall()

        print("Database columns:")
        for column in columns:
            print(column["name"])    