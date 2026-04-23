from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import crud
import schemas
import models
from database import get_db
from dependencies import get_current_active_user, RoleChecker
import csv
from io import StringIO, BytesIO
from fastapi.responses import StreamingResponse
from fpdf import FPDF
import datetime

router = APIRouter(
    prefix="/appointments",
    tags=["appointments"]
)

@router.post("/", response_model=schemas.AppointmentResponse)
def create_appointment(
    appointment: schemas.AppointmentCreate, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    # Verify doctor exists
    db_doctor = crud.get_doctor(db, doctor_id=appointment.doctor_id)
    if db_doctor is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    # Link to current user
    appointment.user_id = current_user.id
    return crud.create_appointment(db=db, appointment=appointment)

@router.get("/", response_model=List[schemas.AppointmentResponse])
def read_appointments(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    # Admins see all, Patients see only their own
    if current_user.role == models.UserRole.ADMIN:
        return crud.get_appointments(db, skip=skip, limit=limit)
    else:
        return crud.get_appointments(db, skip=skip, limit=limit, user_id=current_user.id)

@router.get("/{appointment_id}", response_model=schemas.AppointmentResponse)
def read_appointment(
    appointment_id: int, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    db_appointment = crud.get_appointment_by_id(db, appointment_id=appointment_id)
    if db_appointment is None:
        raise HTTPException(status_code=404, detail="Appointment not found")
    
    # Check permissions: Admin can see all, Patient only their own
    if current_user.role != models.UserRole.ADMIN and db_appointment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to view this appointment"
        )
        
    return db_appointment

@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    if current_user.role != models.UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admins only")
    
    deleted = crud.delete_appointment(db, appointment_id=appointment_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return None

class StatusUpdate(schemas.BaseModel):
    status: models.AppointmentStatus

@router.put("/{appointment_id}/status", response_model=schemas.AppointmentResponse)
def update_appointment_status(
    appointment_id: int,
    status_data: StatusUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN, models.UserRole.DOCTOR]))
):
    db_appointment = crud.get_appointment_by_id(db, appointment_id=appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
        
    return crud.update_appointment_status(db, appointment_id, status_data.status)

@router.get("/doctor/me", response_model=List[schemas.AppointmentResponse])
def get_doctor_appointments(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.DOCTOR]))
):
    # Find the doctor profile linked to this user
    db_doctor = db.query(models.Doctor).filter(models.Doctor.user_id == current_user.id).first()
    if not db_doctor:
         # Fallback search by email if user_id is not set
         db_doctor = db.query(models.Doctor).filter(models.Doctor.email == current_user.email).first()
         
    if not db_doctor:
        raise HTTPException(status_code=404, detail="Doctor profile not found for this account")
    
    # Filter appointments for this doctor
    return db.query(models.Appointment).filter(models.Appointment.doctor_id == db_doctor.id).all()

# --- Prescription Endpoints ---

@router.post("/prescriptions", response_model=schemas.PrescriptionResponse)
def create_prescription(
    prescription: schemas.PrescriptionCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.DOCTOR, models.UserRole.ADMIN]))
):
    # Verify appointment exists
    db_appointment = crud.get_appointment_by_id(db, appointment_id=prescription.appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
        
    return crud.create_prescription(db, prescription=prescription)

@router.get("/{appointment_id}/prescription", response_model=schemas.PrescriptionResponse)
def get_prescription(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    # Check if appointment exists and if user has access
    db_appointment = crud.get_appointment_by_id(db, appointment_id=appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    
    if current_user.role != models.UserRole.ADMIN and current_user.role != models.UserRole.DOCTOR:
        if db_appointment.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
            
    db_prescription = crud.get_prescription_by_appointment(db, appointment_id=appointment_id)
    if not db_prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")
    return db_prescription

# --- Report Generation ---

async def get_records(db: Session, current_user: models.User):
    if current_user.role == models.UserRole.ADMIN:
        return db.query(models.Appointment).all()
    else:
        return db.query(models.Appointment).filter(models.Appointment.user_id == current_user.id).all()

@router.get("/reports/csv")
async def export_appointments_csv(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    records = await get_records(db, current_user)
    
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Patient Name", "Email", "Phone", "Doctor ID", "Date", "Time", "Status", "Created At"])
    
    for row in records:
        writer.writerow([
            row.id, row.patient_name, row.patient_email, row.patient_phone,
            row.doctor_id, row.appointment_date, row.appointment_time,
            row.status, row.created_at
        ])
    
    output.seek(0)
    filename = f"appointments_report_{datetime.date.today()}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/reports/pdf")
async def export_appointments_pdf(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    records = await get_records(db, current_user)
    
    pdf = FPDF()
    pdf.add_page()
    
    # Header
    pdf.set_font("helvetica", "B", 20)
    pdf.set_text_color(0, 51, 153) # Dark Blue
    pdf.cell(0, 15, "SHANTI MULTISPECIALITY HOSPITAL", ln=True, align="C")
    
    pdf.set_font("helvetica", "I", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 5, "Ahmedabad, Gujarat | Contact: +91 8141199742", ln=True, align="C")
    pdf.ln(10)
    
    pdf.set_draw_color(0, 153, 76) # Green line
    pdf.line(10, 40, 200, 40)
    pdf.ln(5)
    
    pdf.set_font("helvetica", "B", 14)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(0, 10, f"MEDICAL APPOINTMENT REPORT - {datetime.date.today()}", ln=True)
    pdf.set_font("helvetica", "", 10)
    pdf.cell(0, 10, f"Generated for: {current_user.full_name} ({current_user.role})", ln=True)
    pdf.ln(5)
    
    # Table Header
    pdf.set_fill_color(240, 240, 240)
    pdf.set_font("helvetica", "B", 10)
    pdf.cell(20, 10, "ID", 1, 0, "C", True)
    pdf.cell(50, 10, "Patient", 1, 0, "C", True)
    pdf.cell(40, 10, "Date", 1, 0, "C", True)
    pdf.cell(30, 10, "Time", 1, 0, "C", True)
    pdf.cell(50, 10, "Status", 1, 1, "C", True)
    
    pdf.set_font("helvetica", "", 10)
    for row in records:
        pdf.cell(20, 10, str(row.id), 1, 0, "C")
        pdf.cell(50, 10, row.patient_name[:25], 1, 0, "L")
        pdf.cell(40, 10, row.appointment_date, 1, 0, "C")
        pdf.cell(30, 10, row.appointment_time, 1, 0, "C")
        pdf.cell(50, 10, row.status, 1, 1, "C")
        
        # Include Prescription if available
        rx = db.query(models.Prescription).filter(models.Prescription.appointment_id == row.id).first()
        if rx:
            pdf.set_font("helvetica", "I", 8)
            pdf.set_text_color(100, 100, 100)
            pdf.multi_cell(0, 5, f"Prescription: {rx.prescription_text}", border="LRB", align="L")
            pdf.set_font("helvetica", "", 10)
            pdf.set_text_color(0, 0, 0)

    pdf.ln(20)
    pdf.set_font("helvetica", "B", 10)
    pdf.cell(0, 10, "Authorised Signature", ln=True, align="R")
    pdf.set_font("helvetica", "I", 8)
    pdf.cell(0, 5, "Computer generated report. No physical signature required.", ln=True, align="R")

    pdf_output = pdf.output()
    filename = f"medical_report_{datetime.date.today()}.pdf"
    
    return StreamingResponse(
        BytesIO(pdf_output),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/reports/analytics/pdf")
async def export_analytics_pdf(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN]))
):
    stats = crud.get_dashboard_stats(db)
    
    pdf = FPDF()
    pdf.add_page()
    
    # Professional Header
    pdf.set_font("helvetica", "B", 22)
    pdf.set_text_color(0, 51, 153)
    pdf.cell(0, 15, "SHANTI HOSPITAL ANALYTICS", ln=True, align="C")
    
    pdf.set_font("helvetica", "I", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 5, "Confidential Administrator Report | Ahmedabad, Gujarat", ln=True, align="C")
    pdf.ln(10)
    
    pdf.set_draw_color(0, 51, 153)
    pdf.set_line_width(0.5)
    pdf.line(10, 45, 200, 45)
    pdf.ln(10)
    
    # Financial Overview
    pdf.set_font("helvetica", "B", 16)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(0, 10, "1. Financial & Income Overview", ln=True)
    pdf.set_font("helvetica", "", 12)
    pdf.ln(5)
    
    pdf.cell(80, 10, "Total Generated Revenue:", 0)
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 10, f"Rs. {stats['total_income']}", ln=True)
    
    pdf.set_font("helvetica", "", 12)
    pdf.cell(80, 10, "Monthly Revenue (Current):", 0)
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 10, f"Rs. {stats['monthly_income']}", ln=True)
    pdf.ln(10)
    
    # Patient Statistics
    pdf.set_font("helvetica", "B", 16)
    pdf.cell(0, 10, "2. Patient Demographics", ln=True)
    pdf.set_font("helvetica", "", 12)
    pdf.ln(5)
    
    pdf.cell(80, 10, "Total Registered Patients:", 0)
    pdf.cell(0, 10, str(stats['total_patients']), ln=True)
    
    age_dist = stats['patient_stats']['age_distribution']
    pdf.ln(5)
    pdf.set_font("helvetica", "B", 10)
    pdf.set_fill_color(240, 240, 240)
    pdf.cell(60, 10, "Age Category", 1, 0, "C", True)
    pdf.cell(60, 10, "Count", 1, 1, "C", True)
    
    pdf.set_font("helvetica", "", 10)
    for category, count in age_dist.items():
        pdf.cell(60, 10, category, 1, 0, "C")
        pdf.cell(60, 10, str(count), 1, 1, "C")
    
    pdf.ln(20)
    
    # Hospital Stats
    pdf.set_font("helvetica", "B", 16)
    pdf.cell(0, 10, "3. Operational Summary", ln=True)
    pdf.set_font("helvetica", "", 12)
    pdf.ln(5)
    pdf.cell(80, 10, "Total Registered Doctors:", 0)
    pdf.cell(0, 10, str(stats['total_doctors']), ln=True)
    pdf.cell(80, 10, "Total Appointments Logged:", 0)
    pdf.cell(0, 10, str(stats['total_appointments']), ln=True)
    
    # Footer
    pdf.set_y(-40)
    pdf.set_font("helvetica", "I", 8)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 10, f"This report was generated on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", 0, 0, "L")
    pdf.cell(0, 10, "Shanti Hospital Management System", 0, 0, "R")

    pdf_output = pdf.output()
    filename = f"hospital_analytics_{datetime.date.today()}.pdf"
    
    return StreamingResponse(
        BytesIO(pdf_output),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
