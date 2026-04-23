import models
import datetime

class NotificationService:
    @staticmethod
    def send_appointment_confirmation(appointment: models.Appointment, doctor_name: str):
        """
        Simulates sending an email by logging to the console with professional formatting.
        """
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        email_content = f"""
{'='*60}
📧 NOTIFICATION: APPOINTMENT CONFIRMATION
{'='*60}
Sent At: {now}
To: {appointment.patient_email}
Subject: Your Appointment at Shanti Hospital is Confirmed!

Dear {appointment.patient_name},

Your appointment has been successfully booked and confirmed.

DETAILS:
---------
Appointment ID: #{appointment.id}
Doctor: {doctor_name}
Date: {appointment.appointment_date}
Time: {appointment.appointment_time}

MESSAGE FROM PATIENT:
"{appointment.message or 'N/A'}"

STATUS: {appointment.status}

Thank you for choosing Shanti Multispeciality Hospital.
Please arrive 15 minutes before your scheduled time.

Best regards,
Shanti Hospital Management
Ahmedabad, Gujarat
{'='*60}
        """
        print(email_content)
        return True
