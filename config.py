"""
SIP Portal – Central Configuration
====================================
Edit this file to change admin credentials, app settings, and JWT secret.
Changes take effect immediately on the next server restart.
"""

# ─── Admin Credentials (hardcoded in code) ───────────────────────────────────
# These are the ONLY valid admin credentials. Stored as bcrypt hash in DB at
# startup; changing them here + restarting the server updates the DB hash.

ADMIN_USERNAME  = "sipadmin"          # Change this to your preferred username
ADMIN_PASSWORD  = "MITAOE@SIP2026"    # Change this to a strong password
ADMIN_NAME      = "SIP Coordinator"   # Display name shown in admin dashboard

# ─── Default Passwords ───────────────────────────────────────────────────────
# Students: default password = their PRN / Enrollment Number (set at upload)
# Employees / Mentors: set their own password during self-registration
DEFAULT_STUDENT_PASSWORD_IS_PRN = True   # If True, password = PRN on creation

# ─── JWT / Session ───────────────────────────────────────────────────────────
SECRET_KEY          = "sip-mitaoe-aiml-2026-!!change-in-production!!"
TOKEN_EXPIRE_HOURS  = 8

# ─── Application ─────────────────────────────────────────────────────────────
APP_TITLE           = "SIP Portal – MITAOE CSE AI&ML 2026-27"
INSTITUTION         = "MIT Academy of Engineering, Alandi (D), Pune"
DEPARTMENT          = "CSE – Artificial Intelligence & Machine Learning"
ACADEMIC_YEAR       = "2026-27"
