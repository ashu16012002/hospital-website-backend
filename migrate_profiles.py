from sqlalchemy import create_engine, text
import urllib.parse
import datetime

raw_password = "Laxmikant@123"
safe_password = urllib.parse.quote_plus(raw_password)
SQLALCHEMY_DATABASE_URL = f"postgresql+psycopg2://postgres:{safe_password}@localhost:5432/fastapi_db"

engine = create_engine(SQLALCHEMY_DATABASE_URL)

def migrate_to_profiles():
    with engine.connect() as conn:
        print("Starting profile migration...")
        
        # 1. Create 'patients' table if not exists (metadata.create_all usually handles this but we'll be safe)
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS patients (
                id SERIAL PRIMARY KEY,
                user_id INTEGER UNIQUE NOT NULL REFERENCES users(id),
                age INTEGER,
                phone VARCHAR(20),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """))
        conn.commit()

        # 2. Migrate age/phone from 'users' to 'patients'
        # We create a patient profile for every user who doesn't have one yet
        print("Creating patient profiles for existing users...")
        users = conn.execute(text("SELECT id, age, phone FROM users WHERE id NOT IN (SELECT user_id FROM patients)"))
        for user_id, age, phone in users:
            conn.execute(text("INSERT INTO patients (user_id, age, phone) VALUES (:u, :a, :p)"), {"u": user_id, "a": age, "p": phone})
        conn.commit()

        # 3. Add 'patient_id' column to 'appointments' if it doesn't exist
        print("Updating appointments table structure...")
        try:
            conn.execute(text("ALTER TABLE appointments ADD COLUMN IF NOT EXISTS patient_id INTEGER REFERENCES patients(id);"))
            conn.commit()
        except Exception as e:
            print(f"Note: Column patient_id might already exist: {e}")

        # 4. Link existing appointments to patients
        print("Linking existing appointments to new patient profiles...")
        # Get appointments that still use user_id
        appts = conn.execute(text("SELECT id, user_id FROM appointments WHERE patient_id IS NULL AND user_id IS NOT NULL"))
        for appt_id, user_id in appts:
            # Find the patient_id for this user_id
            patient = conn.execute(text("SELECT id FROM patients WHERE user_id = :u"), {"u": user_id}).fetchone()
            if patient:
                conn.execute(text("UPDATE appointments SET patient_id = :p WHERE id = :a"), {"p": patient[0], "a": appt_id})
        conn.commit()

        print("Migration complete!")

if __name__ == "__main__":
    migrate_to_profiles()
