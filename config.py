"""
SIP Portal – Central Configuration
====================================
Secrets are read from environment variables first, then fall back to the
hardcoded defaults below (safe for local dev, override in production).
"""
import os

# ─── Admin Credentials ───────────────────────────────────────────────────────
ADMIN_USERNAME  = os.getenv("ADMIN_USERNAME",  "sipadmin")
ADMIN_PASSWORD  = os.getenv("ADMIN_PASSWORD",  "MITAOE@SIP2026")
ADMIN_NAME      = os.getenv("ADMIN_NAME",       "SIP Coordinator")

# ─── Default Passwords ───────────────────────────────────────────────────────
DEFAULT_STUDENT_PASSWORD_IS_PRN = True

# ─── JWT / Session ───────────────────────────────────────────────────────────
SECRET_KEY          = os.getenv("SECRET_KEY", "sip-mitaoe-aiml-2026-!!change-in-production!!")
TOKEN_EXPIRE_HOURS  = 8

# ─── Application ─────────────────────────────────────────────────────────────
APP_TITLE           = "SIP Portal – MITAOE CSE AI&ML 2026-27"
INSTITUTION         = "MIT Academy of Engineering, Alandi (D), Pune"
DEPARTMENT          = "CSE – Artificial Intelligence & Machine Learning"
ACADEMIC_YEAR       = "2026-27"
