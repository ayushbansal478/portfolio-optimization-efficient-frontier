"""User accounts stored in SQLite (data/users.db) with salted PBKDF2 password hashes.

No third-party auth dependency is used on purpose: the app stays on the stdlib
(streamlit + sqlite3 + hashlib). Responsibilities:

- `init_db()` / migrations-lite `CREATE TABLE IF NOT EXISTS`.
- `signup_user()` — validated registration (name, email, phone, password).
- `authenticate()` — login by email, phone, or name plus password.
- `ensure_admin_user()` — seeds/refreshes the admin account from
  ADMIN_USERNAME / ADMIN_PASSWORD (default "admin" / "admin123").
- `list_users()` — read-only listing for the admin dashboard.

Passwords are never stored or compared in plain text: each account row keeps
"pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>" and verification recomputes
the digest with a constant-time compare.
"""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import sqlite3
from datetime import datetime

_DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DB_PATH = os.path.join(_DB_DIR, "users.db")

_ITERATIONS = 200_000
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Fallback admin credentials when ADMIN_PASSWORD is not configured anywhere.
# The admin dashboard warns about this so the operator changes it.
_DEFAULT_ADMIN_USERNAME = "admin"
_DEFAULT_ADMIN_PASSWORD = "admin123"


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------
def _connect() -> sqlite3.Connection:
    os.makedirs(_DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                phone         TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role          TEXT NOT NULL DEFAULT 'customer',
                created_at    TEXT NOT NULL
            )
            """
        )


def _row_to_user(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), _ITERATIONS
    )
    return f"pbkdf2_sha256${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt, expected = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations)
        )
        return secrets.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def _normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def _normalize_phone(phone: str) -> str:
    # Store/compare digits only so "+91 98765 43210" and "09987654321" both match.
    return re.sub(r"\D", "", (phone or "").strip())


def _phone_lookup(conn: sqlite3.Connection, phone: str) -> sqlite3.Row | None:
    """Match a phone number as full digits or by its last-10-digit tail.

    Lets a user register with "+91 98765 43210" and later sign in typing just
    "9876543210" (or vice versa).
    """
    tail = phone[-10:] if len(phone) >= 10 else ""
    return conn.execute(
        """
        SELECT * FROM users
        WHERE phone = ? OR (? <> '' AND substr(phone, -10) = ?)
        LIMIT 1
        """,
        (phone, tail, tail),
    ).fetchone()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def signup_user(name: str, email: str, phone: str, password: str) -> tuple[dict | None, str | None]:
    """Register a customer account. Returns (user, None) or (None, error_message)."""
    name = (name or "").strip()
    email = _normalize_email(email)
    phone = _normalize_phone(phone)

    if not name:
        return None, "Please enter your full name."
    if not _EMAIL_RE.match(email):
        return None, "Please enter a valid email address (e.g. you@example.com)."
    if not re.fullmatch(r"\d{10,15}", phone):
        return None, "Please enter a valid phone number (10-15 digits, with or without country code)."
    if len(password or "") < 8:
        return None, "Password must be at least 8 characters long."

    init_db()
    with _connect() as conn:
        if _phone_lookup(conn, phone) is not None:
            return None, "An account with this email or phone number already exists. Try signing in instead."
    try:
        with _connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO users (name, email, phone, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, 'customer', ?)
                """,
                (name, email, phone, hash_password(password), datetime.now().isoformat(timespec="seconds")),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        return None, "An account with this email or phone number already exists. Try signing in instead."

    return {"id": user_id, "name": name, "email": email, "phone": phone, "role": "customer"}, None


def authenticate(identifier: str, password: str) -> tuple[dict | None, str | None]:
    """Log in with email, phone, or name plus password. Returns (user, error)."""
    ident = (identifier or "").strip()
    phone = _normalize_phone(ident)
    if not ident or not password:
        return None, "Enter your email/phone/username and password."

    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE lower(email) = ? OR lower(name) = ? LIMIT 1",
            (ident.lower(), ident.lower()),
        ).fetchone()
        if row is None:
            row = _phone_lookup(conn, phone)

    if row is None or not verify_password(password, row["password_hash"]):
        return None, "Invalid credentials. Check your email/phone/username and password."
    return _row_to_user(row), None


def ensure_admin_user(admin_username: str | None, admin_password: str | None) -> str:
    """Seed or refresh the admin account. Returns the username in use."""
    username = (admin_username or _DEFAULT_ADMIN_USERNAME).strip() or _DEFAULT_ADMIN_USERNAME
    password = admin_password or _DEFAULT_ADMIN_PASSWORD

    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE role = 'admin' ORDER BY id LIMIT 1"
        ).fetchone()

        if row is None:
            conn.execute(
                """
                INSERT INTO users (name, email, phone, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, 'admin', ?)
                """,
                (
                    username,
                    f"{username}@admin.local",
                    "0000000000",
                    hash_password(password),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
        else:
            # Keep username/password in sync with the configuration so rotating
            # ADMIN_PASSWORD in .env rotates the admin login too.
            conn.execute(
                "UPDATE users SET name = ?, password_hash = ? WHERE id = ?",
                (username, hash_password(password), row["id"]),
            )
    return username


def admin_password_is_default() -> bool:
    """True when the admin account is running on the built-in fallback password."""
    return not (os.environ.get("ADMIN_PASSWORD") or "").strip()


def list_users() -> list[dict]:
    """All registered accounts, newest first, for the admin dashboard."""
    init_db()
    try:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT id, name, email, phone, role, created_at FROM users ORDER BY id DESC"
            ).fetchall()
        return [_row_to_user(r) for r in rows]
    except sqlite3.Error:
        return []
