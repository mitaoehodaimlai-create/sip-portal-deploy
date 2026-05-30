import os, shutil, io
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, Request, Form, UploadFile, File, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from database import (SessionLocal, get_db, init_db,
                      Student, Mentor, Admin,
                      AuthorizedEmployee, AuthorizedStudent,
                      PartA, PartB, PartC,
                      SIPType, PartStatus)
from auth import (create_token, get_current_student,
                  get_current_mentor, get_current_admin,
                  hash_password, verify_password,
                  ensure_admin_from_config)
from courses import PART_A_COURSE, PART_B_OPTIONS, PART_C_OPTIONS, SIP_SUMMARY
import config

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(title="SIP Portal – MITAOE CSE-AIML 2026-27")
app.mount("/static",  StaticFiles(directory="static"),  name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
templates = Jinja2Templates(directory="templates")


@app.on_event("startup")
def startup():
    init_db()
    ensure_admin_from_config()   # Admin credentials always synced from config.py


# ─── helpers ──────────────────────────────────────────────────────────────────

def save_upload(file: UploadFile, folder: str, label: str) -> Optional[str]:
    if not file or not file.filename:
        return None
    dest = UPLOAD_DIR / folder
    dest.mkdir(parents=True, exist_ok=True)
    fname = f"{label}_{file.filename}"
    with open(dest / fname, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return str((dest / fname).relative_to(UPLOAD_DIR.parent))


def redir(url: str, code: int = 302):
    return RedirectResponse(url=url, status_code=code)


def part_status_counts(db, student_ids, model):
    from sqlalchemy import func
    rows = (db.query(model.status, func.count())
            .filter(model.student_id.in_(student_ids))
            .group_by(model.status).all())
    return {r[0]: r[1] for r in rows}


# ══════════════════════════════════════════════════════════════════════════════
#  HOME
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("home.html", {
        "request": request,
        "sip_summary": SIP_SUMMARY,
        "part_a_course": PART_A_COURSE,
        "part_b_options": PART_B_OPTIONS,
        "part_c_options": PART_C_OPTIONS,
    })


@app.get("/courses", response_class=HTMLResponse)
def courses_page(request: Request):
    return templates.TemplateResponse("courses.html", {
        "request": request,
        "part_a_course": PART_A_COURSE,
        "part_b_options": PART_B_OPTIONS,
        "part_c_options": PART_C_OPTIONS,
        "sip_summary": SIP_SUMMARY,
    })


# ══════════════════════════════════════════════════════════════════════════════
#  STUDENT
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/student/login", response_class=HTMLResponse)
def student_login_page(request: Request):
    if get_current_student(request):
        return redir("/student/dashboard")
    return templates.TemplateResponse("student/login.html",
                                      {"request": request, "error": None})


@app.post("/student/login")
def student_login(request: Request, enrollment: str = Form(...),
                  password: str = Form(...), db: Session = Depends(get_db)):
    s = db.query(Student).filter_by(enrollment=enrollment.strip()).first()
    if not s or not verify_password(password, s.password_hash):
        return templates.TemplateResponse("student/login.html",
            {"request": request, "error": "Invalid Enrollment Number or Password."})
    resp = redir("/student/dashboard")
    resp.set_cookie("student_token",
                    create_token({"id": s.id, "role": "student"}),
                    httponly=True, max_age=28800)
    return resp


@app.get("/student/logout")
def student_logout():
    resp = redir("/student/login")
    resp.delete_cookie("student_token")
    return resp


@app.get("/student/dashboard", response_class=HTMLResponse)
def student_dashboard(request: Request, db: Session = Depends(get_db)):
    cur = get_current_student(request)
    if not cur:
        return redir("/student/login")
    student = db.query(Student).filter_by(id=cur.id).first()
    mentor  = db.query(Mentor).filter_by(id=student.mentor_id).first() if student.mentor_id else None
    # build part_b provider → course names map for JS
    pb_courses = {opt["id"]: opt["courses"] for opt in PART_B_OPTIONS}
    return templates.TemplateResponse("student/dashboard.html", {
        "request": request, "student": student, "mentor": mentor,
        "part_a": student.part_a, "part_b": student.part_b, "part_c": student.part_c,
        "sip_types": [t.value for t in SIPType],
        "PartStatus": PartStatus,
        "part_a_course": PART_A_COURSE,
        "part_b_options": PART_B_OPTIONS,
        "part_c_options": PART_C_OPTIONS,
        "pb_courses_json": pb_courses,
    })


# ── Part A ────────────────────────────────────────────────────────────────────

@app.post("/student/part-a/submit")
async def student_part_a_submit(
    request: Request,
    cii_hp_enrollment_id: str = Form(""),
    cii_hp_enrolled_date: str = Form(""),
    sip_type: str = Form(...),
    organization_name: str = Form(...),
    organization_address: str = Form(...),
    internship_domain: str = Form(...),
    start_date: str = Form(...),
    end_date: str = Form(...),
    duration_weeks: int = Form(...),
    stipend: str = Form("Nil"),
    guide_name: str = Form(...),
    guide_designation: str = Form(...),
    guide_contact: str = Form(...),
    enrollment_form: UploadFile = File(None),
    annexure: UploadFile = File(None),
    undertaking: UploadFile = File(None),
    fees_receipt: UploadFile = File(None),
    cii_hp_proof: UploadFile = File(None),
    db: Session = Depends(get_db),
):
    cur = get_current_student(request)
    if not cur:
        return redir("/student/login")
    student  = db.query(Student).filter_by(id=cur.id).first()
    folder   = student.enrollment
    existing = db.query(PartA).filter_by(student_id=student.id).first()

    ef  = save_upload(enrollment_form, folder, "partA_enroll_form")
    ax  = save_upload(annexure,        folder, "partA_annexure")
    un  = save_upload(undertaking,     folder, "partA_undertaking")
    fr  = save_upload(fees_receipt,    folder, "partA_fees_receipt")
    hp  = save_upload(cii_hp_proof,    folder, "partA_ciihp_proof")

    fields = dict(
        cii_hp_enrollment_id=cii_hp_enrollment_id,
        cii_hp_enrolled_date=cii_hp_enrolled_date,
        sip_type=sip_type,
        organization_name=organization_name,
        organization_address=organization_address,
        internship_domain=internship_domain,
        start_date=start_date, end_date=end_date,
        duration_weeks=duration_weeks, stipend=stipend,
        guide_name=guide_name, guide_designation=guide_designation,
        guide_contact=guide_contact,
    )
    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        if ef:  existing.enrollment_form = ef
        if ax:  existing.annexure        = ax
        if un:  existing.undertaking     = un
        if fr:  existing.fees_receipt    = fr
        if hp:  existing.cii_hp_proof    = hp
        existing.status = PartStatus.PENDING
        existing.mentor_remarks = None
        existing.submitted_at   = datetime.now()
    else:
        db.add(PartA(
            student_id=student.id,
            **fields,
            enrollment_form=ef, annexure=ax, undertaking=un,
            fees_receipt=fr, cii_hp_proof=hp,
        ))
    db.commit()
    return redir("/student/dashboard")


# ── Part B ────────────────────────────────────────────────────────────────────

@app.post("/student/part-b/submit")
async def student_part_b_submit(
    request: Request,
    course_provider: str = Form(...),
    course_name: str = Form(...),
    course_enrollment_id: str = Form(""),
    course_enrolled_date: str = Form(""),
    work_summary: str = Form(...),
    skills_gained: str = Form(...),
    challenges_faced: str = Form(""),
    weeks_completed: int = Form(...),
    attendance_percent: str = Form(...),
    course_enrollment_proof: UploadFile = File(None),
    progress_report: UploadFile = File(None),
    attendance_sheet: UploadFile = File(None),
    db: Session = Depends(get_db),
):
    cur = get_current_student(request)
    if not cur:
        return redir("/student/login")
    student = db.query(Student).filter_by(id=cur.id).first()
    if not student.part_a or student.part_a.status != PartStatus.APPROVED:
        return redir("/student/dashboard")

    folder   = student.enrollment
    existing = db.query(PartB).filter_by(student_id=student.id).first()
    ep = save_upload(course_enrollment_proof, folder, "partB_course_proof")
    pr = save_upload(progress_report,         folder, "partB_progress_report")
    at = save_upload(attendance_sheet,        folder, "partB_attendance")

    fields = dict(
        course_provider=course_provider, course_name=course_name,
        course_enrollment_id=course_enrollment_id,
        course_enrolled_date=course_enrolled_date,
        work_summary=work_summary, skills_gained=skills_gained,
        challenges_faced=challenges_faced,
        weeks_completed=weeks_completed, attendance_percent=attendance_percent,
    )
    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        if ep: existing.course_enrollment_proof = ep
        if pr: existing.progress_report         = pr
        if at: existing.attendance_sheet        = at
        existing.status = PartStatus.PENDING
        existing.mentor_remarks = None
        existing.submitted_at   = datetime.now()
    else:
        db.add(PartB(student_id=student.id, **fields,
                     course_enrollment_proof=ep,
                     progress_report=pr, attendance_sheet=at))
    db.commit()
    return redir("/student/dashboard")


# ── Part C ────────────────────────────────────────────────────────────────────

@app.post("/student/part-c/submit")
async def student_part_c_submit(
    request: Request,
    course_option_id: str = Form(...),
    course_provider: str = Form(""),
    course_title: str = Form(""),
    course_enrollment_id: str = Form(""),
    course_hours_completed: int = Form(0),
    project_title: str = Form(...),
    project_description: str = Form(...),
    learning_outcomes: str = Form(...),
    overall_experience: str = Form(""),
    course_completion_proof: UploadFile = File(None),
    completion_certificate: UploadFile = File(None),
    final_report: UploadFile = File(None),
    presentation: UploadFile = File(None),
    noc_letter: UploadFile = File(None),
    db: Session = Depends(get_db),
):
    cur = get_current_student(request)
    if not cur:
        return redir("/student/login")
    student = db.query(Student).filter_by(id=cur.id).first()
    if not student.part_b or student.part_b.status != PartStatus.APPROVED:
        return redir("/student/dashboard")

    # Resolve provider + title from catalog if not manually provided
    from courses import PART_C_OPTIONS
    option = next((o for o in PART_C_OPTIONS if o["id"] == course_option_id), None)
    if option and not course_provider:
        course_provider = option["provider"]
    if option and not course_title:
        course_title = option["title"]

    folder   = student.enrollment
    existing = db.query(PartC).filter_by(student_id=student.id).first()
    cp  = save_upload(course_completion_proof, folder, "partC_course_proof")
    cc  = save_upload(completion_certificate,  folder, "partC_completion_cert")
    fr  = save_upload(final_report,            folder, "partC_final_report")
    ppt = save_upload(presentation,            folder, "partC_presentation")
    noc = save_upload(noc_letter,              folder, "partC_noc")

    fields = dict(
        course_option_id=course_option_id,
        course_provider=course_provider, course_title=course_title,
        course_enrollment_id=course_enrollment_id,
        course_hours_completed=course_hours_completed,
        project_title=project_title, project_description=project_description,
        learning_outcomes=learning_outcomes, overall_experience=overall_experience,
    )
    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        if cp:  existing.course_completion_proof = cp
        if cc:  existing.completion_certificate  = cc
        if fr:  existing.final_report            = fr
        if ppt: existing.presentation            = ppt
        if noc: existing.noc_letter              = noc
        existing.status = PartStatus.PENDING
        existing.mentor_remarks = None
        existing.submitted_at   = datetime.now()
    else:
        db.add(PartC(student_id=student.id, **fields,
                     course_completion_proof=cp,
                     completion_certificate=cc, final_report=fr,
                     presentation=ppt, noc_letter=noc))
    db.commit()
    return redir("/student/dashboard")


@app.get("/student/change-password", response_class=HTMLResponse)
def student_change_password_page(request: Request):
    if not get_current_student(request):
        return redir("/student/login")
    return templates.TemplateResponse("student/change_password.html",
                                      {"request": request, "error": None, "success": None})


@app.post("/student/change-password")
def student_change_password(request: Request,
                             old_password: str = Form(...),
                             new_password: str = Form(...),
                             db: Session = Depends(get_db)):
    cur = get_current_student(request)
    if not cur:
        return redir("/student/login")
    s = db.query(Student).filter_by(id=cur.id).first()
    if not verify_password(old_password, s.password_hash):
        return templates.TemplateResponse("student/change_password.html",
            {"request": request, "error": "Current password is incorrect.", "success": None})
    s.password_hash = hash_password(new_password)
    db.commit()
    return templates.TemplateResponse("student/change_password.html",
        {"request": request, "error": None, "success": "Password updated successfully."})


# ══════════════════════════════════════════════════════════════════════════════
#  MENTOR
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/mentor/login", response_class=HTMLResponse)
def mentor_login_page(request: Request):
    if get_current_mentor(request):
        return redir("/mentor/dashboard")
    return templates.TemplateResponse("mentor/login.html",
                                      {"request": request, "error": None})


@app.post("/mentor/login")
def mentor_login(request: Request, email: str = Form(...),
                 password: str = Form(...), db: Session = Depends(get_db)):
    m = db.query(Mentor).filter_by(email=email.strip().lower()).first()
    if not m or not verify_password(password, m.password_hash):
        return templates.TemplateResponse("mentor/login.html",
            {"request": request, "error": "Invalid credentials."})
    resp = redir("/mentor/dashboard")
    resp.set_cookie("mentor_token",
                    create_token({"id": m.id, "role": "mentor"}),
                    httponly=True, max_age=28800)
    return resp


@app.get("/mentor/logout")
def mentor_logout():
    resp = redir("/mentor/login")
    resp.delete_cookie("mentor_token")
    return resp


@app.get("/mentor/dashboard", response_class=HTMLResponse)
def mentor_dashboard(request: Request,
                     part: str = "A", status: str = None,
                     db: Session = Depends(get_db)):
    cur = get_current_mentor(request)
    if not cur:
        return redir("/mentor/login")
    mentor   = db.query(Mentor).filter_by(id=cur.id).first()
    students = db.query(Student).filter_by(mentor_id=mentor.id, is_active=True).all()
    sids     = [s.id for s in students]

    model_map = {"A": PartA, "B": PartB, "C": PartC}
    Model     = model_map.get(part.upper(), PartA)

    q = db.query(Model).filter(Model.student_id.in_(sids))
    if status:
        q = q.filter_by(status=status)
    records = q.order_by(Model.submitted_at.desc()).all()

    def count(m, st=None):
        q2 = db.query(m).filter(m.student_id.in_(sids))
        return q2.filter_by(status=st).count() if st else q2.count()

    counts = {}
    for lbl, M in [("A", PartA), ("B", PartB), ("C", PartC)]:
        counts[lbl] = {
            "total":    len(students),
            "submitted": count(M),
            "pending":   count(M, PartStatus.PENDING),
            "approved":  count(M, PartStatus.APPROVED),
            "rejected":  count(M, PartStatus.REJECTED),
            "resubmit":  count(M, PartStatus.RESUBMIT),
        }

    submitted_ids = [r.student_id for r in records]
    return templates.TemplateResponse("mentor/dashboard.html", {
        "request": request, "mentor": mentor, "students": students,
        "records": records, "counts": counts,
        "active_part": part.upper(), "filter_status": status,
        "submitted_ids": submitted_ids,
        "PartStatus": PartStatus,
    })


def _mentor_review(part: str, rec_id: int, request: Request, db: Session):
    cur = get_current_mentor(request)
    if not cur:
        return redir("/mentor/login"), None, None, None
    Model  = {"A": PartA, "B": PartB, "C": PartC}[part]
    rec    = db.query(Model).filter_by(id=rec_id).first()
    if not rec:
        raise HTTPException(404)
    student = db.query(Student).filter_by(id=rec.student_id).first()
    mentor  = db.query(Mentor).filter_by(id=cur.id).first()
    if student.mentor_id != mentor.id:
        raise HTTPException(403)
    return None, rec, student, mentor


@app.get("/mentor/review/{part}/{rec_id}", response_class=HTMLResponse)
def mentor_review_page(part: str, rec_id: int, request: Request,
                       db: Session = Depends(get_db)):
    err, rec, student, mentor = _mentor_review(part.upper(), rec_id, request, db)
    if err:
        return err
    return templates.TemplateResponse("mentor/review.html", {
        "request": request, "mentor": mentor, "rec": rec,
        "student": student, "part": part.upper(),
        "part_a_course": PART_A_COURSE,
    })


@app.post("/mentor/review/{part}/{rec_id}")
def mentor_review_submit(part: str, rec_id: int, request: Request,
                         action: str = Form(...),
                         remarks: str = Form(""),
                         db: Session = Depends(get_db)):
    err, rec, student, mentor = _mentor_review(part.upper(), rec_id, request, db)
    if err:
        return err
    rec.status = {"approve": PartStatus.APPROVED,
                  "reject":  PartStatus.REJECTED,
                  "resubmit": PartStatus.RESUBMIT}.get(action, PartStatus.PENDING)
    rec.mentor_remarks = remarks
    rec.reviewed_at    = datetime.now()
    db.commit()
    return redir(f"/mentor/dashboard?part={part.upper()}")


@app.get("/mentor/change-password", response_class=HTMLResponse)
def mentor_cp_page(request: Request):
    if not get_current_mentor(request):
        return redir("/mentor/login")
    return templates.TemplateResponse("mentor/change_password.html",
                                      {"request": request, "error": None, "success": None})


@app.post("/mentor/change-password")
def mentor_cp(request: Request, old_password: str = Form(...),
              new_password: str = Form(...), db: Session = Depends(get_db)):
    cur = get_current_mentor(request)
    if not cur:
        return redir("/mentor/login")
    m = db.query(Mentor).filter_by(id=cur.id).first()
    if not verify_password(old_password, m.password_hash):
        return templates.TemplateResponse("mentor/change_password.html",
            {"request": request, "error": "Current password incorrect.", "success": None})
    m.password_hash = hash_password(new_password)
    db.commit()
    return templates.TemplateResponse("mentor/change_password.html",
        {"request": request, "error": None, "success": "Password updated."})


# ══════════════════════════════════════════════════════════════════════════════
#  ADMIN
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(request: Request):
    if get_current_admin(request):
        return redir("/admin/dashboard")
    return templates.TemplateResponse("admin/login.html",
                                      {"request": request, "error": None})


@app.post("/admin/login")
def admin_login(request: Request, username: str = Form(...),
                password: str = Form(...), db: Session = Depends(get_db)):
    a = db.query(Admin).filter_by(username=username.strip()).first()
    if not a or not verify_password(password, a.password_hash):
        return templates.TemplateResponse("admin/login.html",
            {"request": request, "error": "Invalid credentials."})
    resp = redir("/admin/dashboard")
    resp.set_cookie("admin_token",
                    create_token({"id": a.id, "role": "admin"}),
                    httponly=True, max_age=28800)
    return resp


@app.get("/admin/logout")
def admin_logout():
    resp = redir("/admin/login")
    resp.delete_cookie("admin_token")
    return resp


@app.get("/admin/dashboard", response_class=HTMLResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    cur = get_current_admin(request)
    if not cur:
        return redir("/admin/login")

    students = db.query(Student).filter_by(is_active=True).count()
    mentors  = db.query(Mentor).filter_by(is_active=True).count()

    def cnt(M, st=None):
        q = db.query(M)
        return q.filter_by(status=st).count() if st else q.count()

    stats = {
        "students": students, "mentors": mentors,
        "part_a": {"total": cnt(PartA), "approved": cnt(PartA, PartStatus.APPROVED),
                   "pending": cnt(PartA, PartStatus.PENDING),
                   "rejected": cnt(PartA, PartStatus.REJECTED)},
        "part_b": {"total": cnt(PartB), "approved": cnt(PartB, PartStatus.APPROVED),
                   "pending": cnt(PartB, PartStatus.PENDING),
                   "rejected": cnt(PartB, PartStatus.REJECTED)},
        "part_c": {"total": cnt(PartC), "approved": cnt(PartC, PartStatus.APPROVED),
                   "pending": cnt(PartC, PartStatus.PENDING),
                   "rejected": cnt(PartC, PartStatus.REJECTED)},
    }
    mentors_list = db.query(Mentor).filter_by(is_active=True).order_by(Mentor.name).all()
    return templates.TemplateResponse("admin/dashboard.html", {
        "request": request, "admin": cur, "stats": stats,
        "mentors": mentors_list,
    })


# ── Admin: Students ───────────────────────────────────────────────────────────

@app.get("/admin/students", response_class=HTMLResponse)
def admin_students(request: Request, search: str = "",
                   mentor_id: int = 0, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    q = db.query(Student).filter_by(is_active=True)
    if search:
        q = q.filter(
            Student.name.ilike(f"%{search}%") |
            Student.enrollment.ilike(f"%{search}%"))
    if mentor_id:
        q = q.filter_by(mentor_id=mentor_id)
    students = q.order_by(Student.name).all()
    mentors  = db.query(Mentor).filter_by(is_active=True).order_by(Mentor.name).all()
    return templates.TemplateResponse("admin/students.html", {
        "request": request, "students": students,
        "mentors": mentors, "search": search, "sel_mentor": mentor_id,
    })


@app.get("/admin/students/add", response_class=HTMLResponse)
def admin_add_student_page(request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    mentors = db.query(Mentor).filter_by(is_active=True).order_by(Mentor.name).all()
    return templates.TemplateResponse("admin/student_form.html",
        {"request": request, "mentors": mentors, "student": None, "error": None})


@app.post("/admin/students/add")
def admin_add_student(request: Request,
                      enrollment: str = Form(...),
                      name: str = Form(...),
                      section: str = Form(""),
                      batch: str = Form(""),
                      inst_email: str = Form(""),
                      personal_email: str = Form(""),
                      mobile: str = Form(""),
                      mentor_id: int = Form(0),
                      db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    mentors = db.query(Mentor).filter_by(is_active=True).order_by(Mentor.name).all()
    if db.query(Student).filter_by(enrollment=enrollment.strip()).first():
        return templates.TemplateResponse("admin/student_form.html", {
            "request": request, "mentors": mentors, "student": None,
            "error": f"Enrollment {enrollment} already exists."})
    db.add(Student(
        enrollment=enrollment.strip(), name=name.strip().title(),
        section=section, batch=batch,
        inst_email=inst_email, personal_email=personal_email,
        mobile=mobile,
        mentor_id=mentor_id if mentor_id else None,
        password_hash=hash_password(enrollment.strip()),
    ))
    db.commit()
    return redir("/admin/students")


@app.get("/admin/students/{sid}/edit", response_class=HTMLResponse)
def admin_edit_student_page(sid: int, request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    student = db.query(Student).filter_by(id=sid).first()
    if not student:
        raise HTTPException(404)
    mentors = db.query(Mentor).filter_by(is_active=True).order_by(Mentor.name).all()
    return templates.TemplateResponse("admin/student_form.html",
        {"request": request, "mentors": mentors, "student": student, "error": None})


@app.post("/admin/students/{sid}/edit")
def admin_edit_student(sid: int, request: Request,
                       enrollment: str = Form(...),
                       name: str = Form(...),
                       section: str = Form(""),
                       batch: str = Form(""),
                       inst_email: str = Form(""),
                       personal_email: str = Form(""),
                       mobile: str = Form(""),
                       mentor_id: int = Form(0),
                       db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    s = db.query(Student).filter_by(id=sid).first()
    if not s:
        raise HTTPException(404)
    s.enrollment = enrollment.strip()
    s.name = name.strip().title()
    s.section = section; s.batch = batch
    s.inst_email = inst_email; s.personal_email = personal_email
    s.mobile = mobile
    s.mentor_id = mentor_id if mentor_id else None
    db.commit()
    return redir("/admin/students")


@app.post("/admin/students/{sid}/reset-password")
def admin_reset_student_password(sid: int, request: Request,
                                  db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    s = db.query(Student).filter_by(id=sid).first()
    if s:
        s.password_hash = hash_password(s.enrollment)
        db.commit()
    return redir("/admin/students")


@app.post("/admin/students/{sid}/delete")
def admin_delete_student(sid: int, request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    s = db.query(Student).filter_by(id=sid).first()
    if s:
        s.is_active = False
        db.commit()
    return redir("/admin/students")


# ── Admin: Mentors ────────────────────────────────────────────────────────────

@app.get("/admin/mentors", response_class=HTMLResponse)
def admin_mentors(request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    mentors = db.query(Mentor).filter_by(is_active=True).order_by(Mentor.name).all()
    mentor_stats = {}
    for m in mentors:
        sids = [s.id for s in m.students if s.is_active]
        mentor_stats[m.id] = {
            "students": len(sids),
            "a_approved": db.query(PartA).filter(
                PartA.student_id.in_(sids), PartA.status == PartStatus.APPROVED).count(),
            "b_approved": db.query(PartB).filter(
                PartB.student_id.in_(sids), PartB.status == PartStatus.APPROVED).count(),
            "c_approved": db.query(PartC).filter(
                PartC.student_id.in_(sids), PartC.status == PartStatus.APPROVED).count(),
        }
    return templates.TemplateResponse("admin/mentors.html", {
        "request": request, "mentors": mentors, "stats": mentor_stats,
    })


@app.get("/admin/mentors/add", response_class=HTMLResponse)
def admin_add_mentor_page(request: Request):
    if not get_current_admin(request):
        return redir("/admin/login")
    return templates.TemplateResponse("admin/mentor_form.html",
        {"request": request, "mentor": None, "error": None})


@app.post("/admin/mentors/add")
def admin_add_mentor(request: Request,
                     name: str = Form(...),
                     email: str = Form(...),
                     password: str = Form("mentor@123"),
                     db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    if db.query(Mentor).filter_by(email=email.strip().lower()).first():
        return templates.TemplateResponse("admin/mentor_form.html",
            {"request": request, "mentor": None,
             "error": f"Email {email} already exists."})
    db.add(Mentor(name=name.strip(), email=email.strip().lower(),
                  password_hash=hash_password(password)))
    db.commit()
    return redir("/admin/mentors")


@app.get("/admin/mentors/{mid}/edit", response_class=HTMLResponse)
def admin_edit_mentor_page(mid: int, request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    mentor = db.query(Mentor).filter_by(id=mid).first()
    if not mentor:
        raise HTTPException(404)
    return templates.TemplateResponse("admin/mentor_form.html",
        {"request": request, "mentor": mentor, "error": None})


@app.post("/admin/mentors/{mid}/edit")
def admin_edit_mentor(mid: int, request: Request,
                      name: str = Form(...),
                      email: str = Form(...),
                      db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    m = db.query(Mentor).filter_by(id=mid).first()
    if not m:
        raise HTTPException(404)
    m.name = name.strip()
    m.email = email.strip().lower()
    db.commit()
    return redir("/admin/mentors")


@app.post("/admin/mentors/{mid}/reset-password")
def admin_reset_mentor_password(mid: int, request: Request,
                                 db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    m = db.query(Mentor).filter_by(id=mid).first()
    if m:
        m.password_hash = hash_password("mentor@123")
        db.commit()
    return redir("/admin/mentors")


@app.post("/admin/mentors/{mid}/delete")
def admin_delete_mentor(mid: int, request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    m = db.query(Mentor).filter_by(id=mid).first()
    if m:
        m.is_active = False
        db.commit()
    return redir("/admin/mentors")


# ── Admin: Upload Excel ───────────────────────────────────────────────────────

@app.get("/admin/upload-excel", response_class=HTMLResponse)
def admin_upload_excel_page(request: Request):
    if not get_current_admin(request):
        return redir("/admin/login")
    return templates.TemplateResponse("admin/upload_excel.html",
        {"request": request, "result": None, "error": None})


@app.post("/admin/upload-excel")
async def admin_upload_excel(request: Request,
                              excel_file: UploadFile = File(...),
                              db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    content = await excel_file.read()
    try:
        df = pd.read_excel(io.BytesIO(content), header=7)
        df.columns = ["SR_NO", "ENROLLMENT", "STUDENT_NAME", "SECTION", "BATCH",
                      "INST_EMAIL", "PERSONAL_EMAIL", "MOBILE", "MENTOR"]
        df = df.dropna(subset=["ENROLLMENT"])
        df["MENTOR"] = df["MENTOR"].ffill()
        df["ENROLLMENT"] = df["ENROLLMENT"].astype(str).str.strip()
    except Exception as e:
        return templates.TemplateResponse("admin/upload_excel.html",
            {"request": request, "result": None, "error": f"Error reading file: {e}"})

    added_s = added_m = 0
    mentor_map = {}
    for mname in df["MENTOR"].dropna().unique():
        mname = str(mname).strip()
        existing = db.query(Mentor).filter_by(name=mname).first()
        if not existing:
            slug = mname.lower().replace(" ", "").replace(".", "")
            m = Mentor(name=mname, email=f"{slug}@mitaoe.ac.in",
                       password_hash=hash_password("mentor@123"))
            db.add(m); db.flush(); added_m += 1
            mentor_map[mname] = m.id
        else:
            mentor_map[mname] = existing.id

    for _, row in df.iterrows():
        enr = str(row["ENROLLMENT"]).strip()
        if db.query(Student).filter_by(enrollment=enr).first():
            continue
        mname = str(row.get("MENTOR", "")).strip()
        db.add(Student(
            enrollment=enr,
            name=str(row["STUDENT_NAME"]).strip().title(),
            section=str(row.get("SECTION", "")).strip(),
            batch=str(row.get("BATCH", "")).strip(),
            inst_email=str(row.get("INST_EMAIL", "")).strip(),
            personal_email=str(row.get("PERSONAL_EMAIL", "")).strip(),
            mobile=str(row.get("MOBILE", "")).strip(),
            mentor_id=mentor_map.get(mname),
            password_hash=hash_password(enr),
        ))
        added_s += 1
    db.commit()
    result = f"Added {added_s} new students and {added_m} new mentors."
    return templates.TemplateResponse("admin/upload_excel.html",
        {"request": request, "result": result, "error": None})


# ── Admin: All Registrations ──────────────────────────────────────────────────

@app.get("/admin/registrations", response_class=HTMLResponse)
def admin_all_registrations(request: Request,
                             part: str = "A",
                             status: str = "",
                             db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    Model = {"A": PartA, "B": PartB, "C": PartC}.get(part.upper(), PartA)
    q = db.query(Model)
    if status:
        q = q.filter_by(status=status)
    records  = q.order_by(Model.submitted_at.desc()).all()
    students = {s.id: s for s in db.query(Student).all()}
    mentors  = {m.id: m for m in db.query(Mentor).all()}
    return templates.TemplateResponse("admin/registrations.html", {
        "request": request, "records": records,
        "students": students, "mentors": mentors,
        "active_part": part.upper(), "filter_status": status,
        "PartStatus": PartStatus,
    })

# ══════════════════════════════════════════════════════════════════════════════
#  ADMIN: AUTHENTICATED STUDENT LIST UPLOAD (PRN-based)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/admin/upload-students", response_class=HTMLResponse)
def admin_upload_students_page(request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    students = db.query(AuthorizedStudent).filter_by(is_active=True).order_by(
        AuthorizedStudent.class_name, AuthorizedStudent.division, AuthorizedStudent.name).all()
    return templates.TemplateResponse("admin/upload_students.html", {
        "request": request, "students": students, "result": None, "error": None,
    })


@app.post("/admin/upload-students")
async def admin_upload_students_post(
    request: Request,
    student_file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not get_current_admin(request):
        return redir("/admin/login")
    content = await student_file.read()
    try:
        df = pd.read_excel(io.BytesIO(content)) if student_file.filename.endswith(
            ('.xlsx', '.xls')) else pd.read_csv(io.BytesIO(content))
        df.columns = [c.strip().upper() for c in df.columns]
        # Flexible column mapping
        col_map = {
            "PRN":      next((c for c in df.columns if "PRN" in c or "ENROLLMENT" in c or "ROLL" in c), None),
            "NAME":     next((c for c in df.columns if "NAME" in c), None),
            "CLASS":    next((c for c in df.columns if "CLASS" in c or "YEAR" in c), None),
            "DIVISION": next((c for c in df.columns if "DIV" in c or "SECTION" in c or "BATCH" in c), None),
            "BRANCH":   next((c for c in df.columns if "BRANCH" in c or "DEPT" in c or "DEPARTMENT" in c or "STREAM" in c), None),
        }
        if not col_map["PRN"] or not col_map["NAME"]:
            raise ValueError("File must have columns: PRN (or Enrollment), Name. Others optional.")
    except Exception as e:
        students = db.query(AuthorizedStudent).filter_by(is_active=True).all()
        return templates.TemplateResponse("admin/upload_students.html",
            {"request": request, "students": students,
             "result": None, "error": f"Error reading file: {e}"})

    added = updated = 0
    for _, row in df.iterrows():
        prn = str(row.get(col_map["PRN"], "")).strip()
        if not prn or prn == "nan":
            continue
        name = str(row.get(col_map["NAME"], "")).strip().title() if col_map["NAME"] else ""
        cls  = str(row.get(col_map["CLASS"], "")).strip()    if col_map["CLASS"]    else ""
        div  = str(row.get(col_map["DIVISION"], "")).strip() if col_map["DIVISION"] else ""
        branch = str(row.get(col_map["BRANCH"], "")).strip() if col_map["BRANCH"]   else "CSE – AI & ML"

        existing = db.query(AuthorizedStudent).filter_by(prn=prn).first()
        if existing:
            existing.name = name; existing.class_name = cls
            existing.division = div; existing.branch = branch
            existing.is_active = True
            updated += 1
        else:
            db.add(AuthorizedStudent(prn=prn, name=name, class_name=cls,
                                     division=div, branch=branch))
            added += 1

        # Also create / update the Student login account
        student = db.query(Student).filter_by(enrollment=prn).first()
        if not student:
            db.add(Student(
                enrollment=prn, name=name,
                section=div, batch=div, branch=branch,
                password_hash=hash_password(prn),
            ))
    db.commit()
    result = f"✓ {added} new students added, {updated} existing records updated. Student login = PRN | Default password = PRN."
    students = db.query(AuthorizedStudent).filter_by(is_active=True).all()
    return templates.TemplateResponse("admin/upload_students.html",
        {"request": request, "students": students, "result": result, "error": None})


@app.post("/admin/authorized-students/{sid}/delete")
def admin_delete_authorized_student(sid: int, request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    s = db.query(AuthorizedStudent).filter_by(id=sid).first()
    if s:
        s.is_active = False
        db.commit()
    return redir("/admin/upload-students")


# ══════════════════════════════════════════════════════════════════════════════
#  ADMIN: EMPLOYEE WHITELIST MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/admin/employees", response_class=HTMLResponse)
def admin_employees(request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    employees = db.query(AuthorizedEmployee).order_by(AuthorizedEmployee.name).all()
    return templates.TemplateResponse("admin/employees.html", {
        "request": request, "employees": employees,
    })


@app.get("/admin/employees/add", response_class=HTMLResponse)
def admin_add_employee_page(request: Request):
    if not get_current_admin(request):
        return redir("/admin/login")
    return templates.TemplateResponse("admin/employee_form.html",
        {"request": request, "emp": None, "error": None})


@app.post("/admin/employees/add")
def admin_add_employee(request: Request,
                       employee_id: str = Form(...),
                       name: str = Form(...),
                       designation: str = Form(""),
                       department: str = Form("CSE – AI & ML"),
                       email: str = Form(""),
                       db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    if db.query(AuthorizedEmployee).filter_by(employee_id=employee_id.strip()).first():
        return templates.TemplateResponse("admin/employee_form.html", {
            "request": request, "emp": None,
            "error": f"Employee ID {employee_id} already exists."})
    db.add(AuthorizedEmployee(
        employee_id=employee_id.strip(),
        name=name.strip().title(),
        designation=designation.strip(),
        department=department.strip(),
        email=email.strip().lower(),
    ))
    db.commit()
    return redir("/admin/employees")


@app.post("/admin/upload-employees")
async def admin_upload_employees(
    request: Request,
    employee_file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not get_current_admin(request):
        return redir("/admin/login")
    content = await employee_file.read()
    try:
        df = pd.read_excel(io.BytesIO(content)) if employee_file.filename.endswith(
            ('.xlsx', '.xls')) else pd.read_csv(io.BytesIO(content))
        df.columns = [c.strip().upper() for c in df.columns]
        id_col   = next((c for c in df.columns if "EMP" in c or "ID" in c or "CODE" in c), df.columns[0])
        name_col = next((c for c in df.columns if "NAME" in c), None)
        desg_col = next((c for c in df.columns if "DESIG" in c or "DESIGN" in c), None)
        dept_col = next((c for c in df.columns if "DEPT" in c or "DEPT" in c or "BRANCH" in c), None)
        email_col= next((c for c in df.columns if "EMAIL" in c or "MAIL" in c), None)
    except Exception as e:
        return redir(f"/admin/employees?error={e}")

    added = 0
    for _, row in df.iterrows():
        eid = str(row.get(id_col, "")).strip()
        if not eid or eid == "nan":
            continue
        if db.query(AuthorizedEmployee).filter_by(employee_id=eid).first():
            continue
        db.add(AuthorizedEmployee(
            employee_id=eid,
            name=str(row[name_col]).strip().title() if name_col else "",
            designation=str(row[desg_col]).strip() if desg_col else "",
            department=str(row[dept_col]).strip() if dept_col else "CSE – AI & ML",
            email=str(row[email_col]).strip().lower() if email_col else "",
        ))
        added += 1
    db.commit()
    return redir("/admin/employees")


@app.get("/admin/employees/{eid}/edit", response_class=HTMLResponse)
def admin_edit_employee_page(eid: int, request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    emp = db.query(AuthorizedEmployee).filter_by(id=eid).first()
    if not emp:
        raise HTTPException(404)
    return templates.TemplateResponse("admin/employee_form.html",
        {"request": request, "emp": emp, "error": None})


@app.post("/admin/employees/{eid}/edit")
def admin_edit_employee(eid: int, request: Request,
                        employee_id: str = Form(...),
                        name: str = Form(...),
                        designation: str = Form(""),
                        department: str = Form(""),
                        email: str = Form(""),
                        db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    emp = db.query(AuthorizedEmployee).filter_by(id=eid).first()
    if emp:
        emp.employee_id = employee_id.strip()
        emp.name = name.strip().title()
        emp.designation = designation.strip()
        emp.department = department.strip()
        emp.email = email.strip().lower()
        db.commit()
    return redir("/admin/employees")


@app.post("/admin/employees/{eid}/delete")
def admin_delete_employee(eid: int, request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    emp = db.query(AuthorizedEmployee).filter_by(id=eid).first()
    if emp and not emp.is_registered:
        db.delete(emp)
        db.commit()
    return redir("/admin/employees")


@app.post("/admin/employees/{eid}/reset-mentor-password")
def admin_reset_mentor_password_by_emp(eid: int, request: Request, db: Session = Depends(get_db)):
    if not get_current_admin(request):
        return redir("/admin/login")
    emp = db.query(AuthorizedEmployee).filter_by(id=eid).first()
    if emp and emp.mentor_id:
        mentor = db.query(Mentor).filter_by(id=emp.mentor_id).first()
        if mentor:
            mentor.password_hash = hash_password("mentor@123")
            db.commit()
    return redir("/admin/employees")


# ══════════════════════════════════════════════════════════════════════════════
#  EMPLOYEE SELF-REGISTRATION PORTAL
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/employee/register", response_class=HTMLResponse)
def employee_register_page(request: Request):
    if get_current_mentor(request):
        return redir("/mentor/dashboard")
    return templates.TemplateResponse("employee/register.html",
        {"request": request, "step": 1, "emp": None,
         "error": None, "success": None})


@app.post("/employee/verify-id", response_class=HTMLResponse)
def employee_verify_id(request: Request,
                       employee_id: str = Form(...),
                       db: Session = Depends(get_db)):
    """Step 1 – verify that this Employee ID is in the whitelist."""
    emp = db.query(AuthorizedEmployee).filter_by(
        employee_id=employee_id.strip()).first()
    if not emp:
        return templates.TemplateResponse("employee/register.html", {
            "request": request, "step": 1, "emp": None,
            "error": "Employee ID not found. Please contact the SIP Coordinator / Admin to get your ID added.",
            "success": None})
    if emp.is_registered:
        return templates.TemplateResponse("employee/register.html", {
            "request": request, "step": 1, "emp": None,
            "error": "This Employee ID is already registered. Please login instead.",
            "success": None})
    return templates.TemplateResponse("employee/register.html", {
        "request": request, "step": 2, "emp": emp,
        "error": None, "success": None})


@app.post("/employee/complete-registration", response_class=HTMLResponse)
def employee_complete_registration(
    request: Request,
    employee_id: str = Form(...),
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    db: Session = Depends(get_db),
):
    """Step 2 – create Mentor account with self-chosen password."""
    emp = db.query(AuthorizedEmployee).filter_by(
        employee_id=employee_id.strip()).first()

    if not emp or emp.is_registered:
        return templates.TemplateResponse("employee/register.html", {
            "request": request, "step": 1, "emp": None,
            "error": "Invalid or already registered Employee ID.",
            "success": None})

    if password != confirm_password:
        return templates.TemplateResponse("employee/register.html", {
            "request": request, "step": 2, "emp": emp,
            "error": "Passwords do not match. Please try again.",
            "success": None})

    if len(password) < 8:
        return templates.TemplateResponse("employee/register.html", {
            "request": request, "step": 2, "emp": emp,
            "error": "Password must be at least 8 characters.",
            "success": None})

    # Check email not already in use
    if db.query(Mentor).filter_by(email=email.strip().lower()).first():
        return templates.TemplateResponse("employee/register.html", {
            "request": request, "step": 2, "emp": emp,
            "error": "This email is already registered. Use a different email.",
            "success": None})

    mentor = Mentor(
        employee_id=employee_id.strip(),
        name=full_name.strip().title(),
        email=email.strip().lower(),
        password_hash=hash_password(password),
        is_active=True,
    )
    db.add(mentor)
    db.flush()

    emp.is_registered  = True
    emp.mentor_id      = mentor.id
    emp.name           = full_name.strip().title()
    emp.email          = email.strip().lower()
    emp.registered_at  = __import__("datetime").datetime.now()
    db.commit()

    return templates.TemplateResponse("employee/register.html", {
        "request": request, "step": 3, "emp": emp,
        "error": None,
        "success": f"Registration complete! You can now login as a mentor with email: {email}",
    })
