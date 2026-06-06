from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, Boolean, ForeignKey
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker
from datetime import datetime
import enum
import os

_db_url = os.getenv("DATABASE_URL", "sqlite:///./sip_portal.db")
# Supabase / Heroku return "postgres://" but SQLAlchemy requires "postgresql://"
if _db_url.startswith("postgres://"):
    _db_url = _db_url.replace("postgres://", "postgresql://", 1)

if "sqlite" in _db_url:
    engine = create_engine(_db_url, connect_args={"check_same_thread": False})
else:
    engine = create_engine(_db_url, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


class SIPType(str, enum.Enum):
    TRAINING_OFFLINE  = "Training Based - Offline"
    TRAINING_ONLINE   = "Training Based - Online"
    WORK_BASED        = "Work Based Internship"
    RESEARCH_BASED    = "Research Based Internship"
    COMMUNITY_SURVEY  = "Community / Survey Based Internship"


class PartStatus(str, enum.Enum):
    NOT_SUBMITTED = "Not Submitted"
    PENDING       = "Pending"
    APPROVED      = "Approved"
    REJECTED      = "Rejected"
    RESUBMIT      = "Resubmit"


class Admin(Base):
    __tablename__ = "admins"
    id            = Column(Integer, primary_key=True)
    username      = Column(String(50), unique=True, nullable=False)
    name          = Column(String(100))
    password_hash = Column(String(200))


# ─── Authorized Employee Whitelist ───────────────────────────────────────────
# Admin uploads this list. Employees can then self-register using their
# Employee ID to create a Mentor account with a password of their choice.
class AuthorizedEmployee(Base):
    __tablename__    = "authorized_employees"
    id               = Column(Integer, primary_key=True)
    employee_id      = Column(String(50), unique=True, nullable=False)
    name             = Column(String(100))
    designation      = Column(String(100))
    department       = Column(String(100))
    email            = Column(String(150))
    is_registered    = Column(Boolean, default=False)   # True after self-registration
    mentor_id        = Column(Integer, ForeignKey("mentors.id"), nullable=True)
    added_at         = Column(DateTime, default=datetime.now)
    registered_at    = Column(DateTime)
    mentor           = relationship("Mentor", foreign_keys=[mentor_id])


# ─── Authenticated Student List ──────────────────────────────────────────────
# Admin uploads PRN-based student list. Used to gate student self-registration.
class AuthorizedStudent(Base):
    __tablename__  = "authorized_students"
    id             = Column(Integer, primary_key=True)
    prn            = Column(String(30), unique=True, nullable=False)
    name           = Column(String(100))
    class_name     = Column(String(50))    # e.g. "SY BTech"
    division       = Column(String(20))    # e.g. "A1", "B2"
    branch         = Column(String(100))   # e.g. "CSE – AI & ML"
    is_active      = Column(Boolean, default=True)
    added_at       = Column(DateTime, default=datetime.now)


class Mentor(Base):
    __tablename__  = "mentors"
    id             = Column(Integer, primary_key=True)
    employee_id    = Column(String(50), unique=True, nullable=True)  # from AuthorizedEmployee
    name           = Column(String(100), nullable=False)
    email          = Column(String(100), unique=True)
    password_hash  = Column(String(200))
    is_active      = Column(Boolean, default=True)
    students       = relationship("Student", back_populates="mentor")


class Student(Base):
    __tablename__   = "students"
    id              = Column(Integer, primary_key=True)
    enrollment      = Column(String(20), unique=True, nullable=False)
    name            = Column(String(100), nullable=False)
    section         = Column(String(10))
    batch           = Column(String(10))
    inst_email      = Column(String(100))
    personal_email  = Column(String(100))
    mobile          = Column(String(15))
    mentor_id       = Column(Integer, ForeignKey("mentors.id"))
    password_hash   = Column(String(200))
    is_active       = Column(Boolean, default=True)
    mentor          = relationship("Mentor", back_populates="students")
    part_a          = relationship("PartA", back_populates="student", uselist=False)
    part_b          = relationship("PartB", back_populates="student", uselist=False)
    part_c          = relationship("PartC", back_populates="student", uselist=False)


# ─── Part A : Mandatory CII-HP Course + Registration ─────────────────────────
class PartA(Base):
    __tablename__           = "part_a"
    id                      = Column(Integer, primary_key=True)
    student_id              = Column(Integer, ForeignKey("students.id"), unique=True)
    # Course enrollment (CII-HP Mandatory)
    cii_hp_enrollment_id    = Column(String(100))   # enrollment ID from Google Sheet
    cii_hp_enrolled_date    = Column(String(20))
    # SIP details
    sip_type                = Column(String(60))
    organization_name       = Column(String(200))
    organization_address    = Column(String(500))
    internship_domain       = Column(String(200))
    start_date              = Column(String(20))
    end_date                = Column(String(20))
    duration_weeks          = Column(Integer)
    stipend                 = Column(String(50))
    guide_name              = Column(String(100))
    guide_designation       = Column(String(100))
    guide_contact           = Column(String(100))
    # Documents
    enrollment_form         = Column(String(300))
    annexure                = Column(String(300))
    undertaking             = Column(String(300))
    fees_receipt            = Column(String(300))
    cii_hp_proof            = Column(String(300))   # screenshot/PDF of CII-HP enrollment
    # Review
    status                  = Column(String(20), default=PartStatus.PENDING)
    mentor_remarks          = Column(Text)
    submitted_at            = Column(DateTime, default=datetime.now)
    reviewed_at             = Column(DateTime)
    student                 = relationship("Student", back_populates="part_a")


# ─── Part B : Course Selection + Mid-term Report ─────────────────────────────
class PartB(Base):
    __tablename__           = "part_b"
    id                      = Column(Integer, primary_key=True)
    student_id              = Column(Integer, ForeignKey("students.id"), unique=True)
    # Course selection
    course_provider         = Column(String(50))    # "cisco" | "ibm_edunet"
    course_name             = Column(String(200))   # specific course chosen
    course_enrollment_id    = Column(String(100))
    course_enrolled_date    = Column(String(20))
    # Progress details
    work_summary            = Column(Text)
    skills_gained           = Column(Text)
    challenges_faced        = Column(Text)
    weeks_completed         = Column(Integer)
    attendance_percent      = Column(String(10))
    # Documents
    course_enrollment_proof = Column(String(300))   # screenshot of course enrollment
    progress_report         = Column(String(300))   # mid-term report PDF
    attendance_sheet        = Column(String(300))   # attendance / daily log
    # Review
    status                  = Column(String(20), default=PartStatus.PENDING)
    mentor_remarks          = Column(Text)
    submitted_at            = Column(DateTime, default=datetime.now)
    reviewed_at             = Column(DateTime)
    student                 = relationship("Student", back_populates="part_b")


# ─── Part C : Course/Internship + Final Completion ───────────────────────────
class PartC(Base):
    __tablename__           = "part_c"
    id                      = Column(Integer, primary_key=True)
    student_id              = Column(Integer, ForeignKey("students.id"), unique=True)
    # Course / internship selection
    course_option_id        = Column(String(50))    # id from PART_C_OPTIONS
    course_provider         = Column(String(100))
    course_title            = Column(String(300))
    course_enrollment_id    = Column(String(100))
    course_hours_completed  = Column(Integer)
    # Final report details
    project_title           = Column(String(300))
    project_description     = Column(Text)
    learning_outcomes       = Column(Text)
    overall_experience      = Column(Text)
    # Documents
    course_completion_proof = Column(String(300))   # certificate from course platform
    completion_certificate  = Column(String(300))   # company/org certificate (if internship)
    final_report            = Column(String(300))   # detailed report PDF
    presentation            = Column(String(300))   # PPT / PDF
    noc_letter              = Column(String(300))   # NOC / relieving (if applicable)
    # Review
    status                  = Column(String(20), default=PartStatus.PENDING)
    mentor_remarks          = Column(Text)
    submitted_at            = Column(DateTime, default=datetime.now)
    reviewed_at             = Column(DateTime)
    student                 = relationship("Student", back_populates="part_c")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
