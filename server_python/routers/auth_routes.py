"""Sign-in, Google OAuth, and session endpoints."""
from datetime import datetime, timezone
import logging
import json
import os
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request as UrlRequest, urlopen

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from auth import (
    create_oauth_state,
    create_token,
    hash_password,
    require_user,
    verify_oauth_state,
    verify_password,
)
from database import get_db
from errors import ApiError
from integrations.email import send_password_reset_email
from integrations.resend_email import send_welcome_email
from models import UserModel, WelcomeEmailModel

logger = logging.getLogger("venture_orbital.auth")

router = APIRouter(prefix="/api/auth", tags=["auth"])

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


def _google_config():
    return {
        "client_id": os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.getenv(
            "GOOGLE_REDIRECT_URI", "http://localhost:8000/api/auth/google/callback"
        ).strip(),
        "frontend_url": os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/"),
    }


def _frontend_error_redirect(frontend_url: str, message: str) -> RedirectResponse:
    return RedirectResponse(f"{frontend_url}/#oauth_error={quote(message)}")


def _send_first_welcome_email(db: Session, user: UserModel) -> None:
    """Send one welcome email for a newly-created user; never for ordinary logins."""
    try:
        record = db.query(WelcomeEmailModel).filter(
            WelcomeEmailModel.user_id == user.id
        ).one_or_none()

        if record is None:
            record = WelcomeEmailModel(user_id=user.id, email=user.email, status="pending")
            db.add(record)
            try:
                db.commit()
            except IntegrityError:
                # A concurrent callback may have inserted the unique outbox row first.
                db.rollback()
            record = db.query(WelcomeEmailModel).filter(
                WelcomeEmailModel.user_id == user.id
            ).one_or_none()

        if record is None or record.status == "sent":
            return

        # Claim pending work atomically to avoid concurrent sends for one user.
        claimed = (
            db.query(WelcomeEmailModel)
            .filter(
                WelcomeEmailModel.user_id == user.id,
                WelcomeEmailModel.status.in_(["pending", "failed"]),
            )
            .update(
                {"status": "processing", "last_error": None},
                synchronize_session=False,
            )
        )
        db.commit()
        if claimed != 1:
            return

        if not os.getenv("RESEND_API_KEY", "").strip() or not os.getenv("RESEND_FROM", "").strip():
            result = {
                "sent": False,
                "error": "RESEND_API_KEY or RESEND_FROM is not configured on the server.",
            }
        else:
            result = send_welcome_email(
                recipient_email=user.email,
                full_name=user.full_name or user.email.split("@")[0],
                user_id=user.id,
            )

        record = db.query(WelcomeEmailModel).filter(
            WelcomeEmailModel.user_id == user.id
        ).one_or_none()
        if record is None:
            logger.error("[welcome-email] outbox row disappeared for user %s", user.id)
            return

        if result.get("sent"):
            record.status = "sent"
            record.sent_at = datetime.now(timezone.utc)
            record.resend_email_id = result.get("id")
            record.last_error = None
            logger.info("[welcome-email] sent for user %s", user.id)
        else:
            record.status = "failed"
            record.last_error = str(result.get("error") or "Unknown Resend error")[:1000]
            logger.error("[welcome-email] failed for user %s: %s", user.id, record.last_error)

        db.commit()
    except Exception:
        db.rollback()
        # Email must never make account registration / Google sign-in fail.
        logger.exception("[welcome-email] processing failed for user %s", user.id)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=1)
    # The portal the user is trying to enter; an admin account may still use
    # the client portal, but a client may never enter the admin console.
    portal: str = "client"


class RegisterRequest(BaseModel):
    fullName: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=180)
    password: str = Field(min_length=6, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=180)


@router.post("/register", status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    """Create a real client account and return an active session token."""
    email = body.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ApiError(400, "Please enter a valid email address.")

    existing = db.query(UserModel).filter(UserModel.email == email).first()
    if existing:
        raise ApiError(409, "An account with this email already exists. Please sign in.")

    user = UserModel(
        id=f"u_{secrets.token_hex(6)}",
        email=email,
        password_hash=hash_password(body.password),
        role="client",
        full_name=body.fullName.strip(),
        is_active="yes",
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Only this new-account path sends the welcome email.
    _send_first_welcome_email(db, user)

    return {"token": create_token(user), "user": user.to_json()}


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Send a temporary recovery password to a client's email when SMTP is enabled."""
    email = body.email.strip().lower()
    user = db.query(UserModel).filter(UserModel.email == email).first()

    if user and user.role == "client" and user.is_active == "yes" and os.getenv("SMTP_HOST", "").strip():
        temp_password = secrets.token_urlsafe(9)
        old_hash = user.password_hash
        user.password_hash = hash_password(temp_password)
        db.commit()
        email_res = send_password_reset_email(email, user.full_name or email.split("@")[0], temp_password)
        if not email_res.get("sent"):
            # Roll back password change if email delivery failed so the user isn't locked out.
            user.password_hash = old_hash
            db.commit()

    return {
        "ok": True,
        "message": (
            "If a client account exists for that email and mail delivery is active, "
            "a temporary password has been sent. You can also sign in via Google or contact dywebixtechnologies@gmail.com."
        ),
    }


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.query(UserModel).filter(UserModel.email == email).first()

    # One message for both cases, so the response cannot be used to discover
    # which email addresses exist.
    if not user or not verify_password(body.password, user.password_hash):
        raise ApiError(401, "Incorrect email or password.")

    if user.is_active != "yes":
        raise ApiError(403, "This account has been disabled.")

    if body.portal == "admin" and user.role != "admin":
        raise ApiError(403, "This account does not have administrator access.")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    return {"token": create_token(user), "user": user.to_json()}


@router.get("/google/config")
def google_oauth_config():
    """Let the login UI check whether Google OAuth is configured and read its redirect URI."""
    cfg = _google_config()
    return {
        "enabled": bool(cfg["client_id"] and cfg["client_secret"]),
        "redirectUri": cfg["redirect_uri"],
        "loginUrl": "/api/auth/google/login",
    }


@router.get("/google/login")
def google_oauth_login():
    """Initiate Google OAuth 2.0 Authorization Code flow for client portal sign-in."""
    cfg = _google_config()
    if not cfg["client_id"] or not cfg["client_secret"]:
        return _frontend_error_redirect(
            cfg["frontend_url"],
            "Google OAuth is not configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in server_python/.env.",
        )

    params = {
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
        "prompt": "select_account",
        "state": create_oauth_state("client"),
    }
    return RedirectResponse(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")


@router.get("/google/callback")
def google_oauth_callback(
    code: str = "",
    state: str = "",
    error: str = "",
    db: Session = Depends(get_db),
):
    """Handle Google's OAuth callback, provision/load the real client, and issue a session token."""
    cfg = _google_config()
    frontend_url = cfg["frontend_url"]

    if error:
        return _frontend_error_redirect(frontend_url, f"Google sign-in cancelled: {error}")

    if not code or not state or not verify_oauth_state(state):
        return _frontend_error_redirect(frontend_url, "Invalid or expired Google OAuth session state.")

    if not cfg["client_id"] or not cfg["client_secret"]:
        return _frontend_error_redirect(frontend_url, "Google OAuth credentials are missing on the server.")

    # 1. Exchange authorization code for access token
    token_payload = urlencode({
        "code": code,
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "redirect_uri": cfg["redirect_uri"],
        "grant_type": "authorization_code",
    }).encode("utf-8")

    try:
        token_req = UrlRequest(
            GOOGLE_TOKEN_URL,
            data=token_payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urlopen(token_req, timeout=15) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))
    except (HTTPError, URLError, json.JSONDecodeError) as exc:
        return _frontend_error_redirect(frontend_url, f"Failed to verify Google login ({exc}).")

    access_token = token_data.get("access_token")
    if not access_token:
        return _frontend_error_redirect(frontend_url, "Google did not return an access token.")

    # 2. Fetch verified user profile from Google
    try:
        info_req = UrlRequest(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            method="GET",
        )
        with urlopen(info_req, timeout=15) as resp:
            profile = json.loads(resp.read().decode("utf-8"))
    except (HTTPError, URLError, json.JSONDecodeError) as exc:
        return _frontend_error_redirect(frontend_url, f"Could not load Google profile ({exc}).")

    email = (profile.get("email") or "").strip().lower()
    if not email or not profile.get("email_verified", False):
        return _frontend_error_redirect(frontend_url, "A verified Google email address is required.")

    full_name = (profile.get("name") or email.split("@")[0]).strip()

    # 3. Find or provision the client user in local/Postgres DB
    user = db.query(UserModel).filter(UserModel.email == email).first()
    is_new_user = user is None
    if not user:
        user = UserModel(
            id=f"u_{secrets.token_hex(6)}",
            email=email,
            password_hash=hash_password(secrets.token_hex(24)),
            role="client",
            full_name=full_name,
            is_active="yes",
        )
        db.add(user)
    elif user.is_active != "yes":
        return _frontend_error_redirect(frontend_url, "This account has been disabled.")
    elif full_name and user.full_name != full_name:
        user.full_name = full_name

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    # Existing Google users never receive another welcome email.
    if is_new_user:
        _send_first_welcome_email(db, user)

    session_token = create_token(user)
    fragment = urlencode({
        "oauth_token": session_token,
        "oauth_email": user.email,
        "oauth_role": user.role,
        "oauth_name": user.full_name or "",
    })
    return RedirectResponse(f"{frontend_url}/#{fragment}")


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    """Confirm a stored token is still valid — used on page refresh."""
    claims = require_user(request)
    email = (claims.get("email") or "").strip().lower()

    user = db.query(UserModel).filter(UserModel.id == claims["sub"]).first()
    if not user and email:
        user = db.query(UserModel).filter(UserModel.email == email).first()

    if user:
        if user.is_active != "yes":
            raise ApiError(401, "Session is no longer valid.")
        return {"user": user.to_json()}

    # If the HMAC-signed token is valid & unexpired but the ephemeral SQLite DB
    # was reset after a deploy/restart, restore the client session cleanly.
    if email and claims.get("role") == "client":
        user = UserModel(
            id=claims["sub"],
            email=email,
            password_hash=hash_password(secrets.token_hex(24)),
            role="client",
            full_name=(claims.get("name") or email.split("@")[0]).strip(),
            is_active="yes",
            last_login_at=datetime.now(timezone.utc),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return {"user": user.to_json()}

    raise ApiError(401, "Session is no longer valid.")
