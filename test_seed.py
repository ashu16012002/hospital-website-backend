import crud
import schemas
import models
from database import SessionLocal

def diagnostic_seed():
    db = SessionLocal()
    try:
        print("Starting Diagnostic Seed...")
        # 1. Create Default Admin if it doesn't exist
        admin_email = "admin@hospital.com"
        existing_admin = crud.get_user_by_email(db, email=admin_email)
        print(f"Existing admin search result: {existing_admin}")
        
        if not existing_admin:
            print("Creating default admin...")
            new_user_schema = schemas.UserCreate(
                email=admin_email,
                password="adminpassword123",
                full_name="System Administrator",
                role=models.UserRole.ADMIN
            )
            crud.create_user(db, user=new_user_schema)
            print("Admin created successfully.")
        
        # 2. Seed Doctors if none exist
        existing_doctors = crud.get_doctors(db)
        print(f"Existing doctors count: {len(existing_doctors)}")
        
        if not existing_doctors:
            print("Seeding doctors...")
            sample_doctors = [
                {"name": "Dr. Rajesh Sharma", "speciality": "Cardiologist", "experience": 15},
                {"name": "Dr. Priya Patel", "speciality": "Pediatrician", "experience": 12},
                {"name": "Dr. Amit Kumar", "speciality": "Neurologist", "experience": 18},
                {"name": "Dr. Sneha Desai", "speciality": "Orthopedic Surgeon", "experience": 14},
            ]
            
            for doc in sample_doctors:
                crud.create_doctor(db=db, doctor=schemas.DoctorCreate(**doc))
            print("Doctors seeded successfully.")
            
        print("Diagnostic Seed finished successfully.")
    except Exception as e:
        import traceback
        print("--- TRACEBACK START ---")
        traceback.print_exc()
        print("--- TRACEBACK END ---")
    finally:
        db.close()

if __name__ == "__main__":
    diagnostic_seed()
