from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
import bcrypt
from fastapi import Request
from database import SessionLocal, Student, Mentor, Admin
import config

ALGORITHM = "HS256"


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def create_token(data: dict) -> str:
    payload = data.copy()
    payload["exp"] = datetime.utcnow() + timedelta(hours=config.TOKEN_EXPIRE_HOURS)
    return jwt.encode(payload, config.SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, config.SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None


def get_current_student(request: Request):
    token = request.cookies.get("student_token")
    if not token:
        return None
    payload = decode_token(token)
    if not payload or payload.get("role") != "student":
        return None
    db = SessionLocal()
    try:
        return db.query(Student).filter_by(id=payload["id"]).first()
    finally:
        db.close()


def get_current_mentor(request: Request):
    token = request.cookies.get("mentor_token")
    if not token:
        return None
    payload = decode_token(token)
    if not payload or payload.get("role") != "mentor":
        return None
    db = SessionLocal()
    try:
        return db.query(Mentor).filter_by(id=payload["id"]).first()
    finally:
        db.close()


def get_current_admin(request: Request):
    token = request.cookies.get("admin_token")
    if not token:
        return None
    payload = decode_token(token)
    if not payload or payload.get("role") != "admin":
        return None
    db = SessionLocal()
    try:
        return db.query(Admin).filter_by(id=payload["id"]).first()
    finally:
        db.close()


def ensure_admin_from_config():
    """
    Called at startup. Creates or updates the admin account so that
    it always matches config.ADMIN_USERNAME / ADMIN_PASSWORD.
    """
    from database import init_db
    init_db()
    db = SessionLocal()
    try:
        admin = db.query(Admin).filter_by(username=config.ADMIN_USERNAME).first()
        if not admin:
            # Remove any old admin with a different username
            db.query(Admin).delete()
            db.add(Admin(
                username=config.ADMIN_USERNAME,
                name=config.ADMIN_NAME,
                password_hash=hash_password(config.ADMIN_PASSWORD),
            ))
            db.commit()
        else:
            # Always re-hash from config in case password was changed
            admin.name = config.ADMIN_NAME
            admin.password_hash = hash_password(config.ADMIN_PASSWORD)
            db.commit()
    finally:
        db.close()
