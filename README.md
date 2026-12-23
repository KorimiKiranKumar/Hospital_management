# Medicare Plus Hospital Management System (Django + MySQL 8)

Full-stack Hospital Management System built on **Django 4.2 + Django REST Framework + MySQL 8 (`utf8mb4`) + JWT Authentication**, integrating all 30 uploaded Google Stitch UI screens from `stitch_medicare_plus_hospital_ui/`.

## Key Rules Implemented

- **MySQL 8 Only**: Configured exclusively for `hospital_management_db` with `utf8mb4` encoding and strict SQL mode. **No SQLite fallback.**
- **Strictly Two Specialities**: `Cardiology` (Mon–Sat, 9:00 AM – 1:00 PM) and `Physiotherapy` (Mon–Sat, 9:00 AM – 6:00 PM), enforced by DB `CheckConstraint` and API validation.
- **Appointment Fee Calculation (Server-Side Only)**:
  - **Emergency Appointment**: `₹1,000`
  - **Advance Appointment**: `₹500` (must be booked at least **2 calendar days** before appointment date using `Asia/Kolkata` timezone)
  - Bookings `< 2` calendar days ahead automatically follow the `₹1,000` rule.
- **Double-Booking Prevention**: `transaction.atomic()` + `Doctor.objects.select_for_update()` + unique nullable `active_slot_key` constraint.
- **Offline Payments Only**: No online payment gateway. Only authenticated `ADMIN` users can verify offline payments received at hospital reception and issue receipts (`RCP-YYYY-NNNN` + downloadable PDF).
- **Verified Revenue Only**: Dashboard and revenue reports sum `PAID_OFFLINE` payments exclusively.

## Local Setup Instructions

1. **Create MySQL 8 Database** (`hospital_management_db`):
   ```sql
   CREATE DATABASE hospital_management_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
2. **Configure Environment Variables**:
   Copy `backend/.env.example` to `backend/.env` and set your MySQL credentials and a strong `SECRET_KEY`:
   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```
3. **Install Dependencies**:
   ```powershell
   cd backend
   pip install -r requirements.txt
   ```
4. **Run Migrations**:
   ```powershell
   python manage.py migrate
   ```
5. **Seed Hospital Info, Cardiology & Physiotherapy Specialities, and Default Doctors**:
   ```powershell
   python manage.py seed_hospital
   ```
6. **Create an Administrator Account**:
   ```powershell
   python manage.py createsuperuser
   ```
   Or pass flags to `seed_hospital`:
   ```powershell
   python manage.py seed_hospital --admin-email admin@medicareplus.org --admin-password "StrongAdminPassword123!"
   ```
7. **Run the Server**:
   ```powershell
   python manage.py runserver
   ```

## Application URLs

- **Public Homepage**: `http://127.0.0.1:8000/`
- **Patient Login / Register**: `/login/` · `/register/` · `/forgot-password/`
- **Patient Portal**: `/patient/dashboard/`, `/patient/book-appointment/`, `/patient/appointments/`, `/patient/history/`, `/patient/payments/`, `/patient/profile/`, `/patient/notifications/`
- **Admin Login**: `/admin-panel/login/`
- **Admin Portal**: `/admin-panel/dashboard/`, `/admin-panel/patients/`, `/admin-panel/doctors/`, `/admin-panel/specialities/`, `/admin-panel/appointments/`, `/admin-panel/emergency/`, `/admin-panel/schedules/`, `/admin-panel/payments/`, `/admin-panel/revenue/`, `/admin-panel/reports/`, `/admin-panel/notifications/`, `/admin-panel/profile/`, `/admin-panel/settings/`
- **Interactive Swagger API Docs**: `http://127.0.0.1:8000/api/docs/`
- **OpenAPI 3.0 Schema**: `http://127.0.0.1:8000/api/schema/`
- **Django Admin**: `http://127.0.0.1:8000/django-admin/`

## Running Tests (against MySQL 8)

```powershell
cd backend
python manage.py test
```

## Production Deployment & Backup Guidance

- Set `DEBUG=False`, a random 50+ char `SECRET_KEY`, strict `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, and enable `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True` behind HTTPS.
- Run `python manage.py collectstatic --noinput` (served via WhiteNoise).
- Run with Gunicorn / Daphne behind Nginx (serving `/media/`).
- **Daily MySQL Backup**:
  ```bash
  mysqldump -u <DB_USER> -p --single-transaction --routines --triggers hospital_management_db | gzip > backup_$(date +%F).sql.gz
  ```
