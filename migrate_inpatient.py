import sqlite3
import os

DB_PATH = "hospital.db"

def migrate():
    if not os.path.exists(DB_PATH):
        print(f"Database {DB_PATH} not found.")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    print("Creating new tables for Inpatient Management...")

    # Create Nurses table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS nurses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        specialty TEXT,
        phone TEXT,
        is_busy BOOLEAN DEFAULT 0
    )
    """)

    # Create Beds table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS beds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bed_number TEXT UNIQUE NOT NULL,
        is_occupied BOOLEAN DEFAULT 0
    )
    """)

    # Create Admissions table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS admissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL,
        doctor_id INTEGER NOT NULL,
        bed_id INTEGER NOT NULL,
        nurse_id INTEGER NOT NULL,
        admitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        discharged_at TIMESTAMP,
        status TEXT DEFAULT 'Active',
        FOREIGN KEY (patient_id) REFERENCES patients (id),
        FOREIGN KEY (doctor_id) REFERENCES doctors (id),
        FOREIGN KEY (bed_id) REFERENCES beds (id),
        FOREIGN KEY (nurse_id) REFERENCES nurses (id)
    )
    """)

    # Pre-populate 100 beds
    cursor.execute("SELECT COUNT(*) FROM beds")
    count = cursor.fetchone()[0]
    
    if count == 0:
        print("Pre-populating 100 hospital beds...")
        for i in range(1, 101):
            bed_num = f"BED-{i:03d}"
            cursor.execute("INSERT INTO beds (bed_number, is_occupied) VALUES (?, 0)", (bed_num,))
    else:
        print(f"Beds table already has {count} records. Skipping pre-population.")

    conn.commit()
    conn.close()
    print("Migration completed successfully.")

if __name__ == "__main__":
    migrate()
