import os
import resend
from core.celery_app import celery_app

resend.api_key = os.getenv("RESEND_API_KEY")
EMAIL_FROM = os.getenv("EMAIL_FROM", "dangercoder@gmail.com")


@celery_app.task(name="send_otp_email", bind=True, max_retries=3)
def send_otp_email(self, to_email: str, code: str):
    try:
        params: resend.Emails.SendParams = {
            "from": EMAIL_FROM,
            "to": [to_email],
            "subject": "Tasdiqlash kodingiz",
            "html": f"""
                <div style="font-family: Arial, sans-serif; padding: 20px;">
                    <h2>Tasdiqlash kodi</h2>
                    <p>Hisobingizni tasdiqlash uchun quyidagi koddan foydalaning:</p>
                    <h1 style="letter-spacing: 6px; color: #111;">{code}</h1>
                    <p>Kod 5 daqiqa amal qiladi. Agar buni siz so'ramagan bo'lsangiz, e'tibor bermang.</p>
                </div>
            """,
        }
        email = resend.Emails.send(params)
        return {"status": "sent", "id": email.get("id")}
    except Exception as exc:
        raise self.retry(exc=exc, countdown=5)