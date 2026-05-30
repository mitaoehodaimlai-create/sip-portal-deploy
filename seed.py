"""Seed the database from the Excel student-mentor list and create default admin."""
import pandas as pd
from auth import hash_password
from database import SessionLocal, Student, Mentor, Admin, init_db

EXCEL_PATH = "data/students_mentors.xlsx"
DEFAULT_MENTOR_PASSWORD = "mentor@123"
DEFAULT_ADMIN_USER = "admin"
DEFAULT_ADMIN_PASS = "admin@mitaoe2026"


def seed():
    init_db()
    df = pd.read_excel(EXCEL_PATH, header=7)
    df.columns = ["SR_NO", "ENROLLMENT", "STUDENT_NAME", "SECTION", "BATCH",
                  "INST_EMAIL", "PERSONAL_EMAIL", "MOBILE", "MENTOR"]
    df = df.dropna(subset=["ENROLLMENT"])
    df["MENTOR"] = df["MENTOR"].ffill()
    df["ENROLLMENT"] = df["ENROLLMENT"].astype(str).str.strip()

    db = SessionLocal()
    try:
        # Admin
        if not db.query(Admin).filter_by(username=DEFAULT_ADMIN_USER).first():
            db.add(Admin(username=DEFAULT_ADMIN_USER, name="SIP Coordinator",
                         password_hash=hash_password(DEFAULT_ADMIN_PASS)))
            db.flush()

        # Mentors
        mentor_map = {}
        for mname in df["MENTOR"].dropna().unique():
            mname = str(mname).strip()
            existing = db.query(Mentor).filter_by(name=mname).first()
            if not existing:
                slug = (mname.lower()
                        .replace(" ", "").replace(".", "")
                        .replace("(", "").replace(")", ""))
                m = Mentor(name=mname, email=f"{slug}@mitaoe.ac.in",
                           password_hash=hash_password(DEFAULT_MENTOR_PASSWORD))
                db.add(m)
                db.flush()
                mentor_map[mname] = m.id
            else:
                mentor_map[mname] = existing.id

        # Students
        for _, row in df.iterrows():
            enr = str(row["ENROLLMENT"]).strip()
            if db.query(Student).filter_by(enrollment=enr).first():
                continue
            mname = str(row.get("MENTOR", "")).strip()
            s = Student(
                enrollment=enr,
                name=str(row["STUDENT_NAME"]).strip().title(),
                section=str(row.get("SECTION", "")).strip(),
                batch=str(row.get("BATCH", "")).strip(),
                inst_email=str(row.get("INST_EMAIL", "")).strip(),
                personal_email=str(row.get("PERSONAL_EMAIL", "")).strip(),
                mobile=str(row.get("MOBILE", "")).strip(),
                mentor_id=mentor_map.get(mname),
                password_hash=hash_password(enr),
            )
            db.add(s)

        db.commit()
        print(f"Seeded {db.query(Student).count()} students, "
              f"{db.query(Mentor).count()} mentors, "
              f"{db.query(Admin).count()} admin(s).")
        print(f"\nAdmin login     : username={DEFAULT_ADMIN_USER}  password={DEFAULT_ADMIN_PASS}")
        print(f"Student default : password = Enrollment Number")
        print(f"Mentor default  : password = {DEFAULT_MENTOR_PASSWORD}")
        print("\nMentor login emails:")
        for m in db.query(Mentor).all():
            print(f"  {m.name:35s} → {m.email}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
