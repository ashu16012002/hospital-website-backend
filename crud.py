from sqlalchemy.orm import Session
import datetime
import models
import schemas
import security
from notifications import NotificationService

# --- User CRUD ---

def get_user(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = security.get_password_hash(user.password)
    db_user = models.User(
        email=user.email,
        hashed_password=hashed_password,
        full_name=user.full_name,
        role=user.role,
        is_active=True
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    # Create patient profile if they are a patient
    if user.role == models.UserRole.PATIENT:
        get_or_create_patient(db, db_user.id, age=user.age, phone=user.phone)
        
    return db_user

def get_or_create_patient(db: Session, user_id: int, age: int = None, phone: str = None):
    patient = db.query(models.Patient).filter(models.Patient.user_id == user_id).first()
    if not patient:
        patient = models.Patient(user_id=user_id, age=age, phone=phone)
        db.add(patient)
        db.commit()
        db.refresh(patient)
    return patient

def authenticate_user(db: Session, email: str, password: str):
    user = get_user_by_email(db, email)
    if not user:
        return False
    if not security.verify_password(password, user.hashed_password):
        return False
    return user

def update_user_password(db: Session, user_id: int, new_password: str):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user:
        db_user.hashed_password = security.get_password_hash(new_password)
        db.commit()
        db.refresh(db_user)
    return db_user

# --- Doctor CRUD ---
def get_doctor(db: Session, doctor_id: int):
    return db.query(models.Doctor).filter(models.Doctor.id == doctor_id).first()

def get_doctors(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Doctor).offset(skip).limit(limit).all()

def create_doctor(db: Session, doctor: schemas.DoctorCreate):
    db_doctor = models.Doctor(**doctor.dict())
    db.add(db_doctor)
    db.commit()
    db.refresh(db_doctor)
    return db_doctor

def delete_doctor(db: Session, doctor_id: int):
    db_doctor = db.query(models.Doctor).filter(models.Doctor.id == doctor_id).first()
    if db_doctor:
        db.delete(db_doctor)
        db.commit()
    return db_doctor

def get_patients(db: Session, skip: int = 0, limit: int = 100):
    # Retrieve all users who have a patient profile
    return db.query(models.User).join(models.Patient).offset(skip).limit(limit).all()

# --- Nurse CRUD ---
def get_nurse(db: Session, nurse_id: int):
    return db.query(models.Nurse).filter(models.Nurse.id == nurse_id).first()

def get_nurses(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Nurse).offset(skip).limit(limit).all()

def create_nurse(db: Session, nurse: schemas.NurseCreate):
    db_nurse = models.Nurse(**nurse.dict())
    db.add(db_nurse)
    db.commit()
    db.refresh(db_nurse)
    return db_nurse


def delete_nurse(db: Session, nurse_id: int):
    db_nurse = db.query(models.Nurse).filter(models.Nurse.id == nurse_id).first()
    if not db_nurse:
        return None
        
    # Check if nurse is busy
    if db_nurse.is_busy:
        raise ValueError("Nurse is currently assigned to a patient and cannot be deleted.")
    
    # Explicitly nullify nurse_id in all admissions to avoid foreign key violations
    # especially if ondelete="SET NULL" wasn't properly applied to the DB schema
    db.query(models.Admission).filter(models.Admission.nurse_id == nurse_id).update({models.Admission.nurse_id: None})
        
    db.delete(db_nurse)
    db.commit()
    return db_nurse

# --- Inpatient / Bed CRUD ---
def get_available_beds(db: Session):
    return db.query(models.Bed).filter(models.Bed.is_occupied == False).all()

def get_free_nurses(db: Session):
    return db.query(models.Nurse).filter(models.Nurse.is_busy == False).all()

def create_admission(db: Session, admission: schemas.AdmissionCreate):
    # Create admission record
    db_admission = models.Admission(**admission.dict())
    db.add(db_admission)
    
    # Mark bed and nurse as busy
    bed = db.query(models.Bed).filter(models.Bed.id == admission.bed_id).first()
    if bed: bed.is_occupied = True
    
    nurse = db.query(models.Nurse).filter(models.Nurse.id == admission.nurse_id).first()
    if nurse: nurse.is_busy = True
    
    db.commit()
    db.refresh(db_admission)
    return db_admission

def get_active_admissions(db: Session):
    return db.query(models.Admission).filter(models.Admission.status == "Active").all()

def discharge_patient(db: Session, admission_id: int):
    db_admission = db.query(models.Admission).filter(models.Admission.id == admission_id).first()
    if db_admission and db_admission.status == "Active":
        db_admission.status = "Discharged"
        db_admission.discharged_at = datetime.datetime.utcnow()
        
        # Free up resources
        bed = db.query(models.Bed).filter(models.Bed.id == db_admission.bed_id).first()
        if bed: bed.is_occupied = False
        
        nurse = db.query(models.Nurse).filter(models.Nurse.id == db_admission.nurse_id).first()
        if nurse: nurse.is_busy = False
        
        db.commit()
        db.refresh(db_admission)
    return db_admission

# --- Appointment CRUD ---
def create_appointment(db: Session, appointment: schemas.AppointmentCreate):
    # Ensure patient profile exists for the user
    patient_id = None
    if appointment.user_id:
        patient = get_or_create_patient(db, appointment.user_id, phone=appointment.patient_phone)
        patient_id = patient.id

    db_appointment = models.Appointment(
        **appointment.dict(exclude={"user_id", "fee"}), 
        user_id=appointment.user_id,
        patient_id=patient_id,
        fee=500 # Strict enforcement of 500 rupees fee
    )
    db.add(db_appointment)
    db.commit()
    db.refresh(db_appointment)
    
    # Send confirmation notification
    try:
        doctor = db.query(models.Doctor).filter(models.Doctor.id == db_appointment.doctor_id).first()
        doctor_name = doctor.name if doctor else "Unknown Doctor"
        NotificationService.send_appointment_confirmation(db_appointment, doctor_name)
    except Exception as e:
        print(f"Error sending notification: {e}")
        
    return db_appointment

def get_appointments(db: Session, skip: int = 0, limit: int = 100, user_id: int = None):
    query = db.query(models.Appointment)
    if user_id:
        # Show appointments where the user is the patient
        query = query.filter(models.Appointment.user_id == user_id)
    return query.offset(skip).limit(limit).all()

def get_appointment_by_id(db: Session, appointment_id: int):
    return db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()

def delete_appointment(db: Session, appointment_id: int):
    db_appointment = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if db_appointment:
        db.delete(db_appointment)
        db.commit()
    return db_appointment

def update_appointment_status(db: Session, appointment_id: int, status: models.AppointmentStatus):
    db_appointment = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if db_appointment:
        db_appointment.status = status
        db.commit()
        db.refresh(db_appointment)
    return db_appointment

def create_prescription(db: Session, prescription: schemas.PrescriptionCreate):
    db_prescription = models.Prescription(**prescription.dict())
    db.add(db_prescription)
    db.commit()
    db.refresh(db_prescription)
    return db_prescription

def get_prescription_by_appointment(db: Session, appointment_id: int):
    return db.query(models.Prescription).filter(models.Prescription.appointment_id == appointment_id).first()


def get_dashboard_stats(db: Session):
    total_doctors = db.query(models.Doctor).count()
    total_patients = db.query(models.User).filter(models.User.role == models.UserRole.PATIENT).count()
    total_appointments = db.query(models.Appointment).count()
    
    # Simple income based on appointments
    confirmed_appts = db.query(models.Appointment).filter(models.Appointment.status == models.AppointmentStatus.CONFIRMED).all()
    total_income = sum([a.fee for a in confirmed_appts])
    
    # Monthly Income
    this_month = datetime.date.today().replace(day=1).strftime("%Y-%m")
    monthly_appts = db.query(models.Appointment).filter(
        models.Appointment.status == models.AppointmentStatus.CONFIRMED,
        models.Appointment.appointment_date.like(f"{this_month}%")
    ).all()
    this_month_income = sum([a.fee for a in monthly_appts])
    
    # Age distribution
    patient_users = db.query(models.User).filter(models.User.role == models.UserRole.PATIENT).all()
    age_groups = {"Child (0-17)": 0, "Adult (18-60)": 0, "Senior (60+)": 0, "Unknown": 0}
    for p in patient_users:
        if p.age:
            if p.age < 18: age_groups["Child (0-17)"] += 1
            elif p.age <= 60: age_groups["Adult (18-60)"] += 1
            else: age_groups["Senior (60+)"] += 1
        else: age_groups["Unknown"] += 1

    return {
        "total_doctors": total_doctors,
        "total_patients": total_patients,
        "total_appointments": total_appointments,
        "total_income": total_income,
        "monthly_income": this_month_income,
        "patient_stats": {
            "age_distribution": age_groups,
            "specialty_distribution": {}
        },
        "total_beds": 100,
        "available_beds": db.query(models.Bed).filter(models.Bed.is_occupied == False).count()
    }


