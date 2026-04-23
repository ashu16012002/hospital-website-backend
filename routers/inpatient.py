from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import crud
import schemas
import models
import datetime
from database import get_db
from dependencies import get_current_active_user, RoleChecker

router = APIRouter(
    prefix="/inpatient",
    tags=["inpatient"]
)

# --- Nurse Management (Admin Only) ---

@router.get("/nurses", response_model=List[schemas.NurseResponse])
def read_nurses(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN, models.UserRole.DOCTOR]))
):
    return crud.get_nurses(db, skip=skip, limit=limit)

@router.post("/nurses", response_model=schemas.NurseResponse)
def create_nurse(
    nurse: schemas.NurseCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN]))
):
    return crud.create_nurse(db, nurse=nurse)

@router.delete("/nurses/{nurse_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_nurse(
    nurse_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN]))
):
    try:
        deleted = crud.delete_nurse(db, nurse_id=nurse_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Nurse not found")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
    return None

# --- Bed & Admission Management ---

@router.get("/beds/available", response_model=List[schemas.BedResponse])
def get_available_beds(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    return crud.get_available_beds(db)

@router.get("/nurses/free", response_model=List[schemas.NurseResponse])
def get_free_nurses(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    return crud.get_free_nurses(db)

@router.post("/admit", response_model=schemas.AdmissionResponse)
def admit_patient(
    admission: schemas.AdmissionCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.DOCTOR, models.UserRole.ADMIN]))
):
    # Verify resources are still available
    bed = db.query(models.Bed).filter(models.Bed.id == admission.bed_id).first()
    if not bed or bed.is_occupied:
        raise HTTPException(status_code=400, detail="Selected bed is no longer available")
        
    nurse = db.query(models.Nurse).filter(models.Nurse.id == admission.nurse_id).first()
    if not nurse or nurse.is_busy:
        raise HTTPException(status_code=400, detail="Selected nurse is no longer available")
        
    return crud.create_admission(db, admission=admission)

@router.get("/admissions", response_model=List[schemas.AdmissionResponse])
def read_admissions(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN, models.UserRole.DOCTOR]))
):
    admissions = crud.get_active_admissions(db)
    # Map foreign names for UI convenience
    results = []
    for adm in admissions:
        resp = schemas.AdmissionResponse.from_orm(adm)
        resp.patient_name = adm.patient.user.full_name
        resp.doctor_name = adm.doctor.name
        resp.bed_number = adm.bed.bed_number
        resp.nurse_name = adm.nurse.name
        results.append(resp)
    return results

@router.put("/discharge/{admission_id}", response_model=schemas.AdmissionResponse)
def discharge_patient(
    admission_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(RoleChecker([models.UserRole.ADMIN]))
):
    db_admission = crud.discharge_patient(db, admission_id=admission_id)
    if not db_admission:
        raise HTTPException(status_code=404, detail="Admission not found or already discharged")
    return db_admission
