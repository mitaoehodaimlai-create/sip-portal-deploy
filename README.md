---
title: SIP Portal MITAOE
emoji: 🎓
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# SIP Portal – MITAOE CSE AI&ML (2026-27)

Summer Internship Program registration and mentor-approval web application.

## Quick Start (Local)

```bash
pip3 install -r requirements.txt
python3 seed.py
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Open **http://localhost:8000**

## Environment Variables (Production / HF Spaces)

| Variable         | Required | Description                                      |
|------------------|----------|--------------------------------------------------|
| `DATABASE_URL`   | Yes      | Supabase PostgreSQL URL (falls back to SQLite)   |
| `SECRET_KEY`     | Yes      | JWT signing secret                               |
| `ADMIN_USERNAME` | No       | Admin login username (default: `sipadmin`)       |
| `ADMIN_PASSWORD` | No       | Admin login password (default: `MITAOE@SIP2026`) |

---

## Default Credentials

| Role    | Username / Email                        | Password              |
|---------|-----------------------------------------|-----------------------|
| Student | Enrollment Number (e.g. 202501110001)   | Enrollment Number     |
| Mentor  | See table below                         | `mentor@123`          |

### Mentor Login Emails

| Mentor Name              | Login Email                          |
|--------------------------|--------------------------------------|
| Mrs. Anjali Patil        | mrsanjalipatil@mitaoe.ac.in          |
| Mrs. Deepti Bhirud       | mrsdeeptibhirud@mitaoe.ac.in         |
| Dr. Khushal D. Khairnar  | drkhushaldkhairnar@mitaoe.ac.in      |
| Mr. Anil Pawar           | mranilpawar@mitaoe.ac.in             |
| Mrs. Sonam Singh         | mrssonamsingh@mitaoe.ac.in           |
| Mrs. Priyanka Kasare     | mrspriyankakasare@mitaoe.ac.in       |
| Mrs. Anita Shingade      | mrsanitashingade@mitaoe.ac.in        |
| Mrs. Nutan Wagh          | mrsnutanwagh@mitaoe.ac.in            |
| Mrs. Komal Borate        | mrskomalborate@mitaoe.ac.in          |

---

## Student Workflow

1. Login → Enrollment Number + Password (default = Enrollment Number)
2. Fill SIP Registration Form (SIP Type, Org details, dates, guide info)
3. Upload documents: Enrollment Form, Annexure, Undertaking, Fees Receipt
4. Submit → status shows **Pending**
5. After mentor action: **Approved** / **Rejected** / **Resubmit**

## Mentor Workflow

1. Login → Institute email + Password
2. Dashboard: total students, submitted, pending, approved, rejected
3. Filter by status → click **Review** → Approve / Request Resubmit / Reject

---

## Project Structure

```
sip-portal/
├── main.py           # FastAPI app – all routes
├── database.py       # SQLAlchemy models
├── auth.py           # JWT auth + bcrypt
├── config.py         # App config (reads from env vars)
├── seed.py           # One-time DB seed from Excel
├── Dockerfile        # HF Spaces Docker deployment
├── templates/
├── data/
│   └── students_mentors.xlsx
└── uploads/          # Student document uploads
```
