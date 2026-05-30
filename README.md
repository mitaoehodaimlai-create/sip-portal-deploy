# SIP Portal – MITAOE CSE AI&ML (2026-27)

Summer Internship Program registration and mentor-approval web application.

## Quick Start

```bash
# 1. Install dependencies
pip3 install -r requirements.txt

# 2. Seed the database (run once)
python3 seed.py

# 3. Start the server
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Open **http://localhost:8000**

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
2. Fill SIP Registration Form:
   - SIP Type (Training Offline/Online, Work Based, Research, Community/Survey)
   - Organization details, domain, dates, duration, stipend
   - Industry/Research guide details
3. Upload 4 documents: Enrollment Form, Annexure, Undertaking, Fees Receipt
4. Submit → status shows **Pending**
5. After mentor action: **Approved** / **Rejected** / **Resubmit**
6. On Resubmit: edit form and re-upload documents

## Mentor Workflow

1. Login → Institute email + Password (default = `mentor@123`)
2. Dashboard shows stats: total students, submitted, pending, approved, rejected
3. Filter by status; see list of students yet to submit
4. Click **Review** → view all details + uploaded documents
5. Choose: **Approve** / **Request Resubmit** / **Reject** + add remarks

---

## Project Structure

```
sip-portal/
├── main.py           # FastAPI app – all routes
├── database.py       # SQLAlchemy models (Student, Mentor, SIPRegistration)
├── auth.py           # JWT auth + bcrypt password helpers
├── seed.py           # One-time DB seed from Excel
├── templates/
│   ├── base.html
│   ├── home.html
│   ├── student/      # login, dashboard, change_password
│   └── mentor/       # login, dashboard, review, change_password
├── uploads/          # Student document uploads (per-enrollment folder)
├── data/
│   └── students_mentors.xlsx
└── sip_portal.db     # SQLite database (auto-created)
```

## Re-seeding / Updating Student List

1. Replace `data/students_mentors.xlsx` with the new file
2. Delete `sip_portal.db`
3. Run `python3 seed.py` again
