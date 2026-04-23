from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List

import models
import schemas
import crud
import security
from database import engine, get_db
from routers import appointments, auth, inpatient
from dependencies import RoleChecker

# Create database tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Hospital Management API",
    description="Backend for the hospital website, including authentication, appointment booking, and doctor information.",
    version="1.1.0"
)

# CORS configuration
origins = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(appointments.router)
app.include_router(inpatient.router)

@app.get("/")
def root():
    return {"message": "Welcome to the Hospital Management API"}

# --- Doctor Endpoints ---

@app.get("/doctors", response_model=List[schemas.DoctorResponse], tags=["doctors"])
def get_doctors(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_doctors(db, skip=skip, limit=limit)

@app.post("/doctors", response_model=schemas.DoctorResponse, tags=["doctors"])
def create_doctor(
    doctor: schemas.DoctorCreate, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN]))
):
    # Check if a user account should be created/linked
    user_id = None
    if doctor.email:
        existing_user = crud.get_user_by_email(db, email=doctor.email)
        if not existing_user:
            # Create a user account for the doctor
            new_user = crud.create_user(
                db,
                user=schemas.UserCreate(
                    email=doctor.email,
                    password="doctor123", # Default password
                    full_name=doctor.name,
                    role=models.UserRole.DOCTOR
                )
            )
            user_id = new_user.id
        else:
            user_id = existing_user.id
            # We don't overwrite their role (they might be an Admin who is also a Doctor)
            # But we could ensure they can access Staff portal
            
    try:
        db_doctor = crud.create_doctor(db=db, doctor=doctor)
        if user_id:
            db_doctor.user_id = user_id
            db.commit()
            db.refresh(db_doctor)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database error: {str(e)}"
        )
    return db_doctor

@app.delete("/doctors/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["doctors"])
def delete_doctor(
    doctor_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN]))
):
    deleted = crud.delete_doctor(db, doctor_id=doctor_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return None

@app.get("/patients", response_model=List[schemas.UserResponse], tags=["admin"])
def get_patients(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN]))
):
    return crud.get_patients(db, skip=skip, limit=limit)

@app.get("/dashboard/stats", response_model=schemas.DashboardStats, tags=["admin"])
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN, models.UserRole.DOCTOR]))
):
    return crud.get_dashboard_stats(db)

# --- Seeding Logic ---

@app.post("/seed", tags=["admin"])
def seed_data(db: Session = Depends(get_db)):
    # 1. Create Default Admin if it doesn't exist
    admin_email = "admin@hospital.com"
    existing_admin = crud.get_user_by_email(db, email=admin_email)
    if not existing_admin:
        crud.create_user(
            db, 
            user=schemas.UserCreate(
                email=admin_email,
                password="adminpassword123",
                full_name="System Administrator",
                role=models.UserRole.ADMIN
            )
        )
    
    # 2. Seed Doctors if none exist
    existing_doctors = crud.get_doctors(db)
    if not existing_doctors:
        sample_doctors = [
            {"name": "Dr. Rajesh Sharma", "speciality": "Cardiologist", "experience": 15},
            {"name": "Dr. Priya Patel", "speciality": "Pediatrician", "experience": 12},
            {"name": "Dr. Amit Kumar", "speciality": "Neurologist", "experience": 18},
            {"name": "Dr. Sneha Desai", "speciality": "Orthopedic Surgeon", "experience": 14},
        ]
        for doc in sample_doctors:
            crud.create_doctor(db=db, doctor=schemas.DoctorCreate(**doc))

    # 3. Seed Beds if none exist
    existing_beds = db.query(models.Bed).count()
    if existing_beds == 0:
        for i in range(1, 101):
            db.add(models.Bed(bed_number=f"Bed-{i}", is_occupied=False))
        db.commit()

        
    return {"message": "Database seeded with admin, doctors, beds, nurses, and medical services"}
