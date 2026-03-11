import sqlite3
import os
import sys
from datetime import datetime

# Determine robust path for DB to avoid PermissionError if installed in Program Files
if sys.platform == "win32":
    app_data_dir = os.path.join(os.environ.get('APPDATA', os.path.expanduser("~")), 'PowerfulDownloader')
else:
    app_data_dir = os.path.join(os.path.expanduser("~"), '.powerful_downloader')

os.makedirs(app_data_dir, exist_ok=True)
DB_FILE = os.path.join(app_data_dir, "download_history.db")

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS downloads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT,
            url TEXT,
            save_path TEXT,
            status TEXT,
            date_added TEXT,
            file_size_mb REAL
        )
    """)
    conn.commit()
    conn.close()

def add_download(file_name, url, save_path, status, file_size_mb=0.0):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    date_added = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO downloads (file_name, url, save_path, status, date_added, file_size_mb)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (file_name, url, save_path, status, date_added, file_size_mb))
    download_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return download_id

def update_status(download_id, new_status, file_size_mb=None):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    if file_size_mb is not None:
        cursor.execute("UPDATE downloads SET status = ?, file_size_mb = ? WHERE id = ?", (new_status, file_size_mb, download_id))
    else:
        cursor.execute("UPDATE downloads SET status = ? WHERE id = ?", (new_status, download_id))
    conn.commit()
    conn.close()

def update_filename(download_id, new_file_name):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE downloads SET file_name = ? WHERE id = ?", (new_file_name, download_id))
    conn.commit()
    conn.close()

def get_all_downloads():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT id, file_name, status, date_added, file_size_mb, save_path, url FROM downloads ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return rows

def delete_download(download_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM downloads WHERE id = ?", (download_id,))
    conn.commit()
    conn.close()

def clear_history():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("DELETE FROM downloads")
    conn.commit()
    conn.close()
