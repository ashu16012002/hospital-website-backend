from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
import enum
from models import AppointmentStatus, UserRole

# --- User Schemas ---

class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    role: UserRole = UserRole.PATIENT
    age: Optional[int] = None
    phone: Optional[str] = None

class UserCreate(UserBase):
    password: str = Field(..., min_length=6)

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    has_patient_profile: bool = False
    has_doctor_profile: bool = False
    patient_profile_id: Optional[int] = None
    doctor_profile_id: Optional[int] = None

    class Config:
        from_attributes = True

# --- Patient Schemas ---

class PatientBase(BaseModel):
    user_id: int
    age: Optional[int] = None
    phone: Optional[str] = None

class PatientResponse(PatientBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

# --- Token Schemas ---

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[UserRole] = None

# --- Doctor Schemas ---

class DoctorBase(BaseModel):
    name: str
    speciality: str
    experience: int
    phone: Optional[str] = None
    email: Optional[str] = None
    image_url: Optional[str] = None

class DoctorCreate(DoctorBase):
    pass

class DoctorResponse(DoctorBase):
    id: int

    class Config:
        from_attributes = True

# --- Appointment Schemas ---

class AppointmentBase(BaseModel):
    patient_name: str = Field(..., example="John Doe")
    patient_email: EmailStr = Field(..., example="john.doe@example.com")
    patient_phone: Optional[str] = Field(None, example="+1-234-567-8900")
    doctor_id: int = Field(..., example=1)
    appointment_date: str = Field(..., example="2026-04-10")
    appointment_time: str = Field(..., example="10:00 AM")
    fee: int = Field(500, example=500)
    message: Optional[str] = Field(None, example="I have a persistent headache.")

class AppointmentCreate(AppointmentBase):
    user_id: Optional[int] = None # Filled on backend if authenticated

class AppointmentResponse(AppointmentBase):
    id: int
    user_id: Optional[int]
    patient_id: Optional[int]
    status: AppointmentStatus
    created_at: datetime

    class Config:
        from_attributes = True

# --- Prescription Schemas ---

class PrescriptionBase(BaseModel):
    appointment_id: int
    prescription_text: str

class PrescriptionCreate(PrescriptionBase):
    pass

class PrescriptionResponse(PrescriptionBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

# --- Dashboard Stats Schemas ---

class DashboardStats(BaseModel):
    total_doctors: int
    total_patients: int
    total_appointments: int
    total_income: int = 0
    monthly_income: int = 0
    patient_stats: Optional[dict] = None
    total_beds: int = 100
    available_beds: int = 0

# --- Nurse Schemas ---
class NurseBase(BaseModel):
    name: str
    specialty: Optional[str] = None
    phone: Optional[str] = None

class NurseCreate(NurseBase):
    pass

class NurseResponse(NurseBase):
    id: int
    is_busy: bool

    class Config:
        from_attributes = True

# --- Bed Schemas ---
class BedResponse(BaseModel):
    id: int
    bed_number: str
    is_occupied: bool

    class Config:
        from_attributes = True

# --- Admission Schemas ---
class AdmissionCreate(BaseModel):
    patient_id: int
    doctor_id: int
    bed_id: int
    nurse_id: int

class AdmissionResponse(BaseModel):
    id: int
    patient_id: int
    doctor_id: int
    bed_id: int
    nurse_id: int
    admitted_at: datetime
    discharged_at: Optional[datetime]
    status: str
    patient_name: Optional[str] = None
    doctor_name: Optional[str] = None
    bed_number: Optional[str] = None
    nurse_name: Optional[str] = None

    class Config:
        from_attributes = True



