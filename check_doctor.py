from sqlalchemy import create_engine, text
import urllib.parse
import security # To verify password

raw_password = "Laxmikant@123"
safe_password = urllib.parse.quote_plus(raw_password)
SQLALCHEMY_DATABASE_URL = f"postgresql+psycopg2://postgres:{safe_password}@localhost:5432/fastapi_db"

engine = create_engine(SQLALCHEMY_DATABASE_URL)

def check_doctor_login():
    email = "ashutoshtamrakar57@gmail.com"
    with engine.connect() as conn:
        result = conn.execute(text("SELECT email, role, hashed_password FROM users WHERE email = :email"), {"email": email})
        user = result.fetchone()
        
        if not user:
            print(f"❌ ERROR: No user found with email {email}")
        else:
            print(f"✅ User found!")
            print(f"Email: {user[0]}")
            print(f"Role: {user[1]}")
            
            # Verify the default password 'doctor123'
            is_correct = security.verify_password("doctor123", user[2])
            print(f"Password 'doctor123' is correct: {is_correct}")

if __name__ == "__main__":
    check_doctor_login()
