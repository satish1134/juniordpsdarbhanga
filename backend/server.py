from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, Request, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import asyncio
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Any, Union
import uuid
from datetime import datetime, timedelta, timezone
from collections import deque
import jwt
import resend
import pyotp
import qrcode
import base64
import io
import bcrypt


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret")
JWT_ALGORITHM = "HS256"
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
COOKIE_NAME = "jdps_admin"
COOKIE_MAX_AGE = 7 * 24 * 60 * 60  # 7 days

RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "onboarding@resend.dev")
if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY

# Allowed CORS origins — comma-separated in ALLOWED_ORIGINS env, plus the current preview URL.
_env_origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
_default_origins = [
    "http://localhost:3000",
    "https://dps-redesign-hub.preview.emergentagent.com",
    "https://www.juniordpsdarbhanga.com",
    "https://juniordpsdarbhanga.com",
]
ALLOWED_ORIGINS = list({*_env_origins, *_default_origins})

# Brute-force protection: track failed login timestamps per username (in-memory).
LOGIN_FAILS: dict = {}
LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW_SEC = 15 * 60  # 15 minutes


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
api_router = APIRouter(prefix="/api")

security = HTTPBearer(auto_error=False)


# =========== MODELS ===========

class EnquiryCreate(BaseModel):
    name: str
    email: str
    phone: str
    grade: Optional[str] = ""
    message: Optional[str] = ""


class Enquiry(EnquiryCreate):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: str = "new"  # new | contacted | closed
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class NewsCreate(BaseModel):
    title: str
    excerpt: str
    body: Optional[str] = ""
    tag: str = "General"
    date: str  # display date like "12 Jul 2025"
    cover_image: Optional[str] = ""  # URL or base64 data URL
    published: bool = True


class News(NewsCreate):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LoginRequest(BaseModel):
    username: str
    password: str
    otp: Optional[str] = None


class LoginResponse(BaseModel):
    token: str
    username: str
    two_factor_enabled: bool = False


class OtpCode(BaseModel):
    code: str = Field(min_length=6, max_length=6)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


class StatusPatch(BaseModel):
    status: str


class ContentUpdate(BaseModel):
    data: Union[list, dict]


# =========== AUTH ===========

def create_token(username: str) -> str:
    payload = {
        "sub": username,
        "role": "admin",
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def require_admin(request: Request, credentials: HTTPAuthorizationCredentials = Depends(security)):
    # Prefer httpOnly cookie; fall back to Authorization header for backward compat
    token = request.cookies.get(COOKIE_NAME)
    if not token and credentials:
        token = credentials.credentials
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Forbidden")
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


# =========== ROUTES ===========

@api_router.get("/")
async def root():
    return {"message": "Junior DPS Darbhanga API"}


# Admin login (with brute-force protection)
def _client_key(req: LoginRequest, request: Request) -> str:
    ip = request.client.host if request and request.client else "unknown"
    return f"{req.username}:{ip}"


def _check_lockout(key: str):
    now = datetime.now(timezone.utc).timestamp()
    q = LOGIN_FAILS.get(key)
    if not q:
        return
    # Drop old entries outside window
    while q and now - q[0] > LOGIN_WINDOW_SEC:
        q.popleft()
    if len(q) >= LOGIN_MAX_ATTEMPTS:
        retry_after = int(LOGIN_WINDOW_SEC - (now - q[0]))
        raise HTTPException(
            status_code=429,
            detail=f"Too many failed login attempts. Try again in {max(retry_after, 30)} seconds.",
            headers={"Retry-After": str(max(retry_after, 30))},
        )


def _record_fail(key: str):
    q = LOGIN_FAILS.setdefault(key, deque(maxlen=LOGIN_MAX_ATTEMPTS + 2))
    q.append(datetime.now(timezone.utc).timestamp())


def _clear_fails(key: str):
    LOGIN_FAILS.pop(key, None)


def _hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


async def _check_admin_password(username: str, password: str) -> bool:
    """Verify admin password. Prefers DB-stored bcrypt hash if present; falls
    back to the .env ADMIN_PASSWORD (initial bootstrap)."""
    if username != ADMIN_USERNAME:
        return False
    doc = await db.admin_security.find_one({"username": ADMIN_USERNAME})
    stored_hash = doc.get("password_hash") if doc else None
    if stored_hash:
        return _verify_password(password, stored_hash)
    return password == ADMIN_PASSWORD


@api_router.post("/admin/login", response_model=LoginResponse)
async def admin_login(req: LoginRequest, response: Response, request: Request):
    key = _client_key(req, request)
    _check_lockout(key)
    if req.username != ADMIN_USERNAME or not await _check_admin_password(req.username, req.password):
        _record_fail(key)
        await audit_log("admin.login_failed", actor=req.username or "?", request=request, details={"reason": "bad_password"})
        raise HTTPException(status_code=401, detail="Invalid username or password")
    # If 2FA is enabled, require a valid OTP before issuing a session.
    sec_doc = await db.admin_security.find_one({"username": ADMIN_USERNAME})
    two_factor_enabled = bool(sec_doc and sec_doc.get("enabled") and sec_doc.get("secret"))
    if two_factor_enabled:
        code = (req.otp or "").strip()
        if not code or not code.isdigit() or len(code) != 6:
            _record_fail(key)
            await audit_log("admin.login_failed", actor=req.username, request=request, details={"reason": "otp_missing"})
            raise HTTPException(status_code=401, detail="OTP required")
        if not pyotp.TOTP(sec_doc["secret"], digits=6, interval=30).verify(code, valid_window=1):
            _record_fail(key)
            await audit_log("admin.login_failed", actor=req.username, request=request, details={"reason": "otp_invalid"})
            raise HTTPException(status_code=401, detail="Invalid OTP")
    _clear_fails(key)
    token = create_token(req.username)
    response.set_cookie(
        key=COOKIE_NAME, value=token, max_age=COOKIE_MAX_AGE,
        httponly=True, secure=True, samesite="lax", path="/",
    )
    await audit_log("admin.login_success", actor=req.username, request=request, details={"two_factor": two_factor_enabled})
    return LoginResponse(token=token, username=req.username, two_factor_enabled=two_factor_enabled)


@api_router.post("/admin/logout")
async def admin_logout(response: Response, request: Request, payload: dict = Depends(require_admin)):
    response.delete_cookie(COOKIE_NAME, path="/")
    await audit_log("admin.logout", actor=payload.get("sub", "?"), request=request)
    return {"ok": True}


@api_router.get("/admin/me")
async def admin_me(payload: dict = Depends(require_admin)):
    sec_doc = await db.admin_security.find_one({"username": ADMIN_USERNAME})
    return {
        "username": payload.get("sub"),
        "role": payload.get("role"),
        "two_factor_enabled": bool(sec_doc and sec_doc.get("enabled") and sec_doc.get("secret")),
    }


# ---- Audit log ----

async def audit_log(action: str, actor: Optional[str] = None, request: Optional[Request] = None, details: Optional[dict] = None) -> None:
    try:
        ip = None
        user_agent = None
        if request is not None:
            fwd = request.headers.get("x-forwarded-for")
            ip = (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else None))
            user_agent = request.headers.get("user-agent")
        entry = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "actor": actor or "anonymous",
            "ip": ip,
            "user_agent": user_agent,
            "details": details or {},
        }
        await db.audit_log.insert_one(entry)
    except Exception:
        logger.exception("audit_log write failed")


@api_router.get("/audit-log")
async def get_audit_log(limit: int = 200, skip: int = 0, action: Optional[str] = None, _: dict = Depends(require_admin)):
    limit = max(1, min(limit, 500))
    skip = max(0, skip)
    query = {"action": action} if action else {}
    total = await db.audit_log.count_documents(query)
    cursor = db.audit_log.find(query, {"_id": 0}).sort("timestamp", -1).skip(skip).limit(limit)
    items = await cursor.to_list(length=limit)
    return {"total": total, "items": items, "limit": limit, "skip": skip}


# ---- Admin two-factor authentication (TOTP) ----

TOTP_ISSUER = "Junior DPS Darbhanga"


def _totp_qr_data_url(uri: str) -> str:
    img = qrcode.make(uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


@api_router.get("/admin/2fa/status")
async def totp_status(_: dict = Depends(require_admin)):
    doc = await db.admin_security.find_one({"username": ADMIN_USERNAME})
    return {"enabled": bool(doc and doc.get("enabled") and doc.get("secret"))}


@api_router.post("/admin/2fa/setup")
async def totp_setup(request: Request, payload: dict = Depends(require_admin)):
    doc = await db.admin_security.find_one({"username": ADMIN_USERNAME})
    if doc and doc.get("enabled"):
        raise HTTPException(status_code=400, detail="2FA is already enabled. Disable it first to re-provision.")
    secret = pyotp.random_base32()
    uri = pyotp.TOTP(secret, digits=6, interval=30).provisioning_uri(name=ADMIN_USERNAME, issuer_name=TOTP_ISSUER)
    await db.admin_security.update_one(
        {"username": ADMIN_USERNAME},
        {"$set": {"username": ADMIN_USERNAME, "secret": secret, "enabled": False}},
        upsert=True,
    )
    await audit_log("admin.2fa_setup_started", actor=payload.get("sub", "?"), request=request)
    return {"secret": secret, "otpauth_uri": uri, "qr_data_url": _totp_qr_data_url(uri), "issuer": TOTP_ISSUER}


@api_router.post("/admin/2fa/enable")
async def totp_enable(body: OtpCode, request: Request, payload: dict = Depends(require_admin)):
    doc = await db.admin_security.find_one({"username": ADMIN_USERNAME})
    if not doc or not doc.get("secret"):
        raise HTTPException(status_code=400, detail="Run setup first.")
    if not pyotp.TOTP(doc["secret"], digits=6, interval=30).verify(body.code, valid_window=1):
        raise HTTPException(status_code=400, detail="Invalid or expired code.")
    await db.admin_security.update_one({"username": ADMIN_USERNAME}, {"$set": {"enabled": True}})
    await audit_log("admin.2fa_enabled", actor=payload.get("sub", "?"), request=request)
    return {"ok": True, "enabled": True}


@api_router.post("/admin/2fa/disable")
async def totp_disable(body: OtpCode, request: Request, payload: dict = Depends(require_admin)):
    doc = await db.admin_security.find_one({"username": ADMIN_USERNAME})
    if not doc or not doc.get("enabled") or not doc.get("secret"):
        raise HTTPException(status_code=400, detail="2FA is not enabled.")
    if not pyotp.TOTP(doc["secret"], digits=6, interval=30).verify(body.code, valid_window=1):
        raise HTTPException(status_code=400, detail="Invalid code. Provide the current authenticator code to disable.")
    await db.admin_security.update_one({"username": ADMIN_USERNAME}, {"$unset": {"secret": "", "enabled": ""}})
    await audit_log("admin.2fa_disabled", actor=payload.get("sub", "?"), request=request)
    return {"ok": True, "enabled": False}


@api_router.post("/admin/password/change")
async def change_password(body: PasswordChange, request: Request, payload: dict = Depends(require_admin)):
    username = payload.get("sub") or ADMIN_USERNAME
    if not await _check_admin_password(username, body.current_password):
        await audit_log("admin.password_change_failed", actor=username, request=request, details={"reason": "bad_current"})
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if body.current_password == body.new_password:
        raise HTTPException(status_code=400, detail="New password must be different from the current password.")
    if len(body.new_password) < 10:
        raise HTTPException(status_code=400, detail="New password must be at least 10 characters.")
    new_hash = _hash_password(body.new_password)
    await db.admin_security.update_one(
        {"username": ADMIN_USERNAME},
        {"$set": {"username": ADMIN_USERNAME, "password_hash": new_hash}},
        upsert=True,
    )
    await audit_log("admin.password_changed", actor=username, request=request)
    return {"ok": True}


# ---- Enquiries ----

def _build_enquiry_html(enquiry: "Enquiry", intro: str = "") -> str:
    safe = lambda v: (v or "").replace("<", "&lt;").replace(">", "&gt;")
    fields = [
        ("Parent name", safe(enquiry.name)),
        ("Email", safe(enquiry.email)),
        ("Phone", safe(enquiry.phone)),
        ("Grade of interest", safe(enquiry.grade)),
        ("Received", enquiry.created_at.strftime("%d %b %Y, %I:%M %p UTC")),
    ]
    rows = "".join([
        f"<tr><td style='padding:8px 14px;font:600 13px system-ui,sans-serif;color:#0a3d29;background:#f5f2ea;border-bottom:1px solid #e6e0cf;width:180px'>{k}</td>"
        f"<td style='padding:8px 14px;font:400 14px system-ui,sans-serif;color:#1c2a24;border-bottom:1px solid #e6e0cf'>{v or '-'}</td></tr>"
        for k, v in fields
    ])
    message_html = ""
    if enquiry.message:
        message_html = (
            f"<div style='margin-top:22px'><div style='font:600 12px system-ui,sans-serif;color:#0a3d29;text-transform:uppercase;letter-spacing:0.18em;margin-bottom:8px'>Message</div>"
            f"<div style='font:400 14px system-ui,sans-serif;color:#1c2a24;line-height:1.7;background:#fff9e6;padding:14px 16px;border-radius:12px;border:1px solid #ecd88b'>{safe(enquiry.message)}</div></div>"
        )
    intro_html = f"<p style='font:400 15px system-ui,sans-serif;color:#1c2a24;line-height:1.6;margin:0 0 20px 0'>{safe(intro)}</p>" if intro else ""
    return f"""
<!doctype html><html><body style='margin:0;background:#fbfaf6;padding:24px 0'>
  <table role='presentation' width='100%' cellpadding='0' cellspacing='0'><tr><td align='center'>
    <table role='presentation' width='620' cellpadding='0' cellspacing='0' style='background:#ffffff;border-radius:20px;overflow:hidden;box-shadow:0 12px 32px rgba(10,61,41,0.10)'>
      <tr><td style='background:#0a3d29;padding:22px 28px;color:#fff9e6'>
        <div style='font:700 11px system-ui,sans-serif;letter-spacing:0.28em;text-transform:uppercase;color:#c99f3b'>Junior DPS Darbhanga</div>
        <div style='font:700 22px system-ui,sans-serif;margin-top:4px'>New Admission Enquiry</div>
      </td></tr>
      <tr><td style='padding:26px 28px'>
        {intro_html}
        <table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='border:1px solid #e6e0cf;border-radius:12px;overflow:hidden'>{rows}</table>
        {message_html}
        <div style='margin-top:26px;text-align:center'>
          <a href='mailto:{safe(enquiry.email)}' style='display:inline-block;background:#0a5f3d;color:#fff9e6;padding:12px 22px;border-radius:999px;text-decoration:none;font:600 13px system-ui,sans-serif'>Reply to parent</a>
        </div>
      </td></tr>
      <tr><td style='background:#f5f2ea;padding:16px 28px;font:400 12px system-ui,sans-serif;color:#7a6b3f;text-align:center'>Sent automatically by the school website when a parent submits the admission enquiry form.</td></tr>
    </table>
  </td></tr></table>
</body></html>
"""


def _build_parent_ack_html(enquiry: "Enquiry", school_name: str) -> str:
    safe = lambda v: (v or "").replace("<", "&lt;").replace(">", "&gt;")
    return f"""
<!doctype html><html><body style='margin:0;background:#fbfaf6;padding:24px 0'>
  <table role='presentation' width='100%' cellpadding='0' cellspacing='0'><tr><td align='center'>
    <table role='presentation' width='620' cellpadding='0' cellspacing='0' style='background:#ffffff;border-radius:20px;overflow:hidden;box-shadow:0 12px 32px rgba(10,61,41,0.10)'>
      <tr><td style='background:#0a3d29;padding:22px 28px;color:#fff9e6'>
        <div style='font:700 11px system-ui,sans-serif;letter-spacing:0.28em;text-transform:uppercase;color:#c99f3b'>{safe(school_name)}</div>
        <div style='font:700 22px system-ui,sans-serif;margin-top:4px'>Thank you for reaching out!</div>
      </td></tr>
      <tr><td style='padding:26px 28px;font:400 15px system-ui,sans-serif;color:#1c2a24;line-height:1.7'>
        <p style='margin:0 0 14px 0'>Dear {safe(enquiry.name) or 'Parent'},</p>
        <p style='margin:0 0 14px 0'>We've received your admission enquiry for {safe(enquiry.grade) or 'your child'} and our admissions team will get in touch with you shortly. If it's urgent, please call us on the school number listed on our website.</p>
        <p style='margin:0 0 14px 0'>Meanwhile, feel free to schedule a campus visit — we'd love to walk you and your child through our classrooms, playfields and labs.</p>
        <p style='margin:22px 0 0 0'>Warm regards,<br/><b>Admissions Office</b><br/>{safe(school_name)}</p>
      </td></tr>
    </table>
  </td></tr></table>
</body></html>
"""


async def _send_enquiry_notifications(enquiry: "Enquiry") -> dict:
    if not RESEND_API_KEY:
        return {"skipped": "no_api_key"}
    settings_doc = await db.content.find_one({"section": "email_settings"})
    settings = (settings_doc or {}).get("data") or DEFAULT_CONTENT.get("email_settings", {})
    school_doc = await db.content.find_one({"section": "school_info"})
    school_info = (school_doc or {}).get("data") or DEFAULT_CONTENT.get("school_info", {})
    if settings.get("enabled") is False:
        return {"skipped": "disabled"}
    recipients_raw = settings.get("recipients") or ""
    recipients = [r.strip() for r in str(recipients_raw).replace(";", ",").split(",") if r.strip()]
    if not recipients:
        return {"skipped": "no_recipients"}
    school_name = school_info.get("name") or "Junior DPS Darbhanga"
    subject_tpl = settings.get("subject") or "New Admission Enquiry — {name}"
    subject = subject_tpl.replace("{name}", enquiry.name or "Parent").replace("{grade}", enquiry.grade or "")
    from_addr = settings.get("from_email") or SENDER_EMAIL or "onboarding@resend.dev"
    reply_to = settings.get("reply_to") or enquiry.email
    intro = settings.get("intro") or ""

    result = {"sent_to_admin": False, "sent_to_parent": False, "errors": []}

    # Admin notification
    try:
        params = {
            "from": from_addr,
            "to": recipients,
            "subject": subject,
            "html": _build_enquiry_html(enquiry, intro=intro),
            "reply_to": [reply_to] if reply_to else None,
        }
        params = {k: v for k, v in params.items() if v is not None}
        await asyncio.to_thread(resend.Emails.send, params)
        result["sent_to_admin"] = True
    except Exception as e:
        logger.exception("Enquiry admin email failed")
        result["errors"].append(f"admin: {e}")

    # Parent acknowledgement (optional)
    if settings.get("send_parent_ack") and enquiry.email:
        try:
            ack_params = {
                "from": from_addr,
                "to": [enquiry.email],
                "subject": settings.get("parent_ack_subject") or f"Thank you for your enquiry — {school_name}",
                "html": _build_parent_ack_html(enquiry, school_name),
            }
            await asyncio.to_thread(resend.Emails.send, ack_params)
            result["sent_to_parent"] = True
        except Exception as e:
            logger.exception("Enquiry parent ack failed")
            result["errors"].append(f"parent: {e}")
    return result


@api_router.post("/enquiries", response_model=Enquiry)
async def create_enquiry(payload: EnquiryCreate, request: Request):
    enquiry = Enquiry(**payload.dict())
    doc = enquiry.dict()
    await db.enquiries.insert_one(doc)
    # Fire notifications in background — do not block user response.
    asyncio.create_task(_send_enquiry_notifications(enquiry))
    await audit_log("enquiry.created", actor=enquiry.email or "public", request=request, details={"id": enquiry.id, "name": enquiry.name, "grade": enquiry.grade})
    return enquiry


@api_router.post("/enquiries/test-email")
async def test_enquiry_email(_: dict = Depends(require_admin)):
    if not RESEND_API_KEY:
        raise HTTPException(status_code=400, detail="RESEND_API_KEY is not configured on the server.")
    sample = Enquiry(name="Test Parent", email="parent@example.com", phone="+91 90000 00000", grade="Grade 3", message="This is a sample message to verify email delivery.")
    outcome = await _send_enquiry_notifications(sample)
    return {"ok": True, "outcome": outcome}


@api_router.get("/enquiries", response_model=List[Enquiry])
async def list_enquiries(_: dict = Depends(require_admin)):
    docs = await db.enquiries.find().sort("created_at", -1).to_list(1000)
    return [Enquiry(**d) for d in docs]


@api_router.patch("/enquiries/{enquiry_id}")
async def update_enquiry_status(enquiry_id: str, patch: StatusPatch, request: Request, payload: dict = Depends(require_admin)):
    res = await db.enquiries.update_one({"id": enquiry_id}, {"$set": {"status": patch.status}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    await audit_log("enquiry.status_updated", actor=payload.get("sub", "?"), request=request, details={"id": enquiry_id, "status": patch.status})
    return {"ok": True}


@api_router.delete("/enquiries/{enquiry_id}")
async def delete_enquiry(enquiry_id: str, request: Request, payload: dict = Depends(require_admin)):
    res = await db.enquiries.delete_one({"id": enquiry_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    await audit_log("enquiry.deleted", actor=payload.get("sub", "?"), request=request, details={"id": enquiry_id})
    return {"ok": True}


# ---- News (public read; admin write) ----
@api_router.get("/news", response_model=List[News])
async def list_news(only_published: bool = True):
    q = {"published": True} if only_published else {}
    docs = await db.news.find(q).sort("created_at", -1).to_list(500)
    return [News(**d) for d in docs]


@api_router.get("/news/all", response_model=List[News])
async def list_all_news(_: dict = Depends(require_admin)):
    docs = await db.news.find().sort("created_at", -1).to_list(500)
    return [News(**d) for d in docs]


@api_router.post("/news", response_model=News)
async def create_news(payload: NewsCreate, _: dict = Depends(require_admin)):
    item = News(**payload.dict())
    await db.news.insert_one(item.dict())
    return item


@api_router.put("/news/{news_id}", response_model=News)
async def update_news(news_id: str, payload: NewsCreate, _: dict = Depends(require_admin)):
    existing = await db.news.find_one({"id": news_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Not found")
    update = payload.dict()
    await db.news.update_one({"id": news_id}, {"$set": update})
    merged = {**existing, **update}
    return News(**merged)


@api_router.delete("/news/{news_id}")
async def delete_news(news_id: str, _: dict = Depends(require_admin)):
    res = await db.news.delete_one({"id": news_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


# ---- Site Content (public read, admin write) ----

# Default content used to seed and act as fallback
DEFAULT_CONTENT = {
    "hero_intro": {
        "title_main": "Where curiosity",
        "title_accent": "meets excellence.",
        "description": "A modern, CBSE-affiliated school in the heart of Darbhanga, committed to shaping confident thinkers, kind humans and lifelong learners.",
        "cta_primary": "Book a Campus Visit",
        "cta_secondary": "Discover our story",
    },
    "school_info": {
        "name": "Junior DPS Darbhanga",
        "tagline": "Nurturing Minds, Shaping Futures",
        "fullName": "Junior Delhi Public School, Darbhanga",
        "established": 2015,
        "affiliation": "CBSE Affiliated",
        "cbse_number": "",
        "udise_number": "",
        "hero_eyebrow": "CBSE Affiliation \u2022 Est. 2015",
        "address": "Mufti Mohallah Rd, Mirzapur, Darbhanga, Bihar 846004",
        "phone": "+91 9470410815",
        "altPhone": "+91 9430008181",
        "email": "info@juniordpsdarbhanga.com",
        "timings": "08:00 AM \u2013 03:00 PM (Mon \u2013 Sat)",
        "logo": "",
    },
    "hero_slides": [
        {"image": "https://images.unsplash.com/photo-1729284440498-19b2295ac7bb?crop=entropy&cs=srgb&fm=jpg&w=1920&q=85", "title": "Where Curiosity Meets Excellence", "subtitle": "A CBSE affiliated institution dedicated to holistic child development in the heart of Darbhanga."},
        {"image": "https://images.unsplash.com/photo-1524069290683-0457abfe42c3?crop=entropy&cs=srgb&fm=jpg&w=1920&q=85", "title": "Learning Beyond Textbooks", "subtitle": "Modern pedagogy blended with values that stay with our children for a lifetime."},
        {"image": "https://images.unsplash.com/photo-1709290749293-c6152a187b14?crop=entropy&cs=srgb&fm=jpg&w=1920&q=85", "title": "Every Child, A Bright Star", "subtitle": "Individual attention, small class sizes and mentors who truly care."},
    ],
    "principal": {
        "name": "Mrs. Neelam Verma",
        "title": "Principal, Junior DPS Darbhanga",
        "photo": "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?crop=entropy&cs=srgb&fm=jpg&w=800&q=80",
        "message": "At Junior DPS Darbhanga, we believe every child carries a spark of brilliance waiting to be nurtured. Our promise to parents is simple \u2014 a safe, joyful and rigorous environment where children learn to think, care and contribute. As we step into a new academic year, we invite you to walk this beautiful journey of growth with us.",
    },
    "gallery_intro": {
        "eyebrow": "Life at School",
        "title_main": "Moments that make",
        "title_accent": "our story.",
    },
    "academics_intro": {
        "eyebrow": "Academic Programs",
        "title_main": "A learning path designed",
        "title_accent": "for every age.",
        "description": "From playful Nursery mornings to focused Board year preparation, our curriculum grows with your child — thoughtfully, joyfully and rigorously.",
    },
    "facilities_intro": {
        "eyebrow": "Campus Facilities",
        "title_main": "Thoughtfully designed spaces",
        "title_accent": "that inspire.",
        "description": "Every corner of our campus is built with the child in mind — bright, safe, engaging and fully equipped for exploration.",
    },

    "gallery": [
        {"src": "https://images.unsplash.com/photo-1729284440498-19b2295ac7bb?crop=entropy&cs=srgb&fm=jpg&w=1000&q=85", "caption": "Morning Assembly", "tag": "Events"},
        {"src": "https://images.pexels.com/photos/18471527/pexels-photo-18471527.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "caption": "Young Scientists in Action", "tag": "Academics"},
        {"src": "https://images.unsplash.com/photo-1680178776508-41a276595b0f?crop=entropy&cs=srgb&fm=jpg&w=1000&q=85", "caption": "Reading Corner", "tag": "Library"},
        {"src": "https://images.unsplash.com/photo-1607211851821-8be3cd6146f0?crop=entropy&cs=srgb&fm=jpg&w=1000&q=85", "caption": "Little Artists at Work", "tag": "Arts"},
        {"src": "https://images.unsplash.com/photo-1595210382266-2d0077c1f541?crop=entropy&cs=srgb&fm=jpg&w=1000&q=85", "caption": "Inter-house Cricket Cup", "tag": "Sports"},
        {"src": "https://images.unsplash.com/photo-1463592177119-bab2a00f3ccb?crop=entropy&cs=srgb&fm=jpg&w=1000&q=85", "caption": "Annual Cultural Fest", "tag": "Events"},
        {"src": "https://images.pexels.com/photos/19760978/pexels-photo-19760978.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "caption": "Safe School Transport", "tag": "Campus"},
        {"src": "https://images.pexels.com/photos/10638069/pexels-photo-10638069.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "caption": "Digital Learning Session", "tag": "Tech"},
    ],
    "testimonials": [
        {"name": "Priya Sharma", "role": "Parent, Class IV", "quote": "The teachers at Junior DPS Darbhanga genuinely care. My daughter looks forward to school every single day \u2014 that says everything."},
        {"name": "Rakesh Kumar", "role": "Parent, Class VIII", "quote": "The balance between academics, sports and moral values is remarkable. My son has grown into a confident, curious learner."},
        {"name": "Anjali Jha", "role": "Alumnus, Class of 2022", "quote": "The foundation I received here helped me crack my board exams comfortably. The mentors are still just a call away."},
    ],
    "fee_structure": [
        {"class": "Nursery \u2013 KG", "admission": 8000, "annual": 6000, "tuition": 2800, "transport": 1500},
        {"class": "Class I \u2013 II", "admission": 9000, "annual": 7000, "tuition": 3200, "transport": 1500},
        {"class": "Class III \u2013 V", "admission": 10000, "annual": 8000, "tuition": 3600, "transport": 1800},
        {"class": "Class VI \u2013 VIII", "admission": 11000, "annual": 9000, "tuition": 4200, "transport": 1800},
        {"class": "Class IX \u2013 X", "admission": 12000, "annual": 10000, "tuition": 4800, "transport": 2000},
    ],
    "fees_extras": {
        "eyebrow": "Fee Structure",
        "title_main": "A transparent",
        "title_accent": "fee structure.",
        "intro": "Session fee particulars for Junior DPS Darbhanga. All amounts are in Indian Rupees (\u20b9). Please contact the school office for zone-wise transport charges and any queries.",
        "notes_title": "Fee policy notes",
        "notes": [
            "Admission fee is a one-time payment charged at the time of enrolment.",
            "Tuition fee is billed on a monthly basis; annual charges are collected once a year in April.",
            "Transport fee varies based on distance zone; the amount shown is the base rate.",
            "Sibling discount of 10% on tuition applies from the second child onwards.",
            "All fees are payable via bank transfer, UPI, or at the school office.",
        ],
        "payment_title": "Payment methods",
        "payment_body": "Fees can be paid via bank transfer, UPI, cheque or in cash at the school office during working hours. A digital fee portal is coming soon for parents.",
        "payment_cta": "Download Fee Brochure",
    },
    "calendar_events": [
        {"date": "2025-04-01", "title": "New Academic Session Begins", "type": "Academic", "desc": "Session 2025-26 commences for all classes."},
        {"date": "2025-04-14", "title": "Ambedkar Jayanti", "type": "Holiday", "desc": "School remains closed."},
        {"date": "2025-05-25", "title": "Summer Vacation Begins", "type": "Break", "desc": "Vacation from 25 May \u2013 15 June."},
        {"date": "2025-08-15", "title": "Independence Day Celebration", "type": "Event", "desc": "Flag hoisting, cultural programs and student speeches."},
        {"date": "2025-09-05", "title": "Teachers' Day", "type": "Event", "desc": "Students celebrate their mentors with performances and cards."},
        {"date": "2025-09-20", "title": "Half-Yearly Examinations", "type": "Exam", "desc": "For Classes III to X; datesheet issued a week prior."},
        {"date": "2025-10-15", "title": "Annual Sports Meet", "type": "Event", "desc": "Two-day sports meet on campus grounds \u2014 parents invited."},
        {"date": "2025-11-01", "title": "Diwali Break", "type": "Break", "desc": "School closed from 1 \u2013 5 November."},
        {"date": "2025-12-15", "title": "Winter Carnival & Fete", "type": "Event", "desc": "Food stalls, games and cultural performances open to families."},
        {"date": "2026-01-26", "title": "Republic Day Celebration", "type": "Event", "desc": "Cultural programs and prize distribution."},
        {"date": "2026-02-15", "title": "Annual Function", "type": "Event", "desc": "Showcasing student talent across dance, drama and music."},
        {"date": "2026-03-01", "title": "Final Examinations Begin", "type": "Exam", "desc": "Board exams (X) and annual exams for other classes."},
    ],
    "display": {
        "logo_size": "md",       # sm | md | lg | xl
        "logo_shape": "circle",  # square | rounded | circle
        "name_size": "md",       # sm | md | lg | xl
        "name_color": "#0a3d29", # hex color for the school name text
        "name_font": "fraunces", # font style key (see displaySizes.js)
        "tagline_size": "md",    # sm | md | lg | xl (independent tagline size)
        "tagline_case": "upper", # upper | normal (letter case for tagline)
        "hero_height": "md",     # sm | md | lg
        "gallery_size": "md",    # sm | md | lg
    },
    "mobile_app": {
        "enabled": False,
        "headline": "Get the Junior DPS Parent App",
        "subhead": "Instant updates on attendance, homework, fee reminders and school news — right on your phone.",
        "play_store_url": "",
        "app_store_url": "",
        "website_url": "",
        "screenshot": "",
        "features": [
            "Attendance & homework alerts",
            "Fee statements and receipts",
            "Direct chat with class teachers",
            "Event photos & calendar sync",
        ],
    },
    "about_intro": {
        "eyebrow": "About the school",
        "title_main": "A decade of joyful learning,",
        "title_accent": "deep-rooted values.",
        "description": "Since 2015, Junior DPS Darbhanga has been a warm, purposeful home for young learners from Nursery to Class X. We combine a rigorous CBSE curriculum with the arts, sports and civic values that shape truly well-rounded children.",
    },

    "about_highlights": [
        {"title": "Value-Driven Education", "desc": "We blend academic rigour with Indian values, integrity and empathy to raise thoughtful citizens."},
        {"title": "Experienced Faculty", "desc": "Passionate teachers with decades of collective experience across CBSE curriculum."},
        {"title": "Safe & Modern Campus", "desc": "Air conditioned classrooms, CCTV surveillance and a warm nurturing environment."},
        {"title": "Beyond Academics", "desc": "Music, sports, arts, robotics and career counselling from Class V onwards."},
    ],
    "programs": [
        {
            "level": "Pre-Primary",
            "grades": "Nursery \u2013 KG",
            "ageRange": "3 \u2013 5 years",
            "desc": "Play-based learning that awakens curiosity, motor skills and confidence in our youngest learners.",
            "highlights": ["Activity based learning", "Story & rhyme sessions", "Creative art corners"],
            "image": "https://images.unsplash.com/photo-1607211851821-8be3cd6146f0?crop=entropy&cs=srgb&fm=jpg&w=1200&q=85",
        },
        {
            "level": "Primary",
            "grades": "Class I \u2013 V",
            "ageRange": "6 \u2013 10 years",
            "desc": "Foundational literacy, numeracy and critical thinking supported by a caring mentor system.",
            "highlights": ["CBSE aligned curriculum", "Reading & writing labs", "Life skill workshops"],
            "image": "https://images.unsplash.com/photo-1642140027867-e5983a32119c?crop=entropy&cs=srgb&fm=jpg&w=1200&q=85",
        },
        {
            "level": "Middle & Senior",
            "grades": "Class VI \u2013 X",
            "ageRange": "11 \u2013 16 years",
            "desc": "Concept-driven learning, science & maths olympiad prep and structured career counselling.",
            "highlights": ["Well equipped labs", "Olympiad & competition prep", "Career mentorship"],
            "image": "https://images.pexels.com/photos/17530401/pexels-photo-17530401.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
        },
    ],
    "facilities_list": [
        {"name": "Smart Classrooms", "icon": "MonitorPlay", "desc": "Interactive digital boards & AC comfort in every classroom."},
        {"name": "Science Laboratory", "icon": "FlaskConical", "desc": "Physics, chemistry & biology labs for hands-on exploration."},
        {"name": "Computer Lab", "icon": "Laptop", "desc": "Latest computers with coding & AI foundations from Class III."},
        {"name": "Library", "icon": "BookOpen", "desc": "Over 8,000 titles, quiet reading zones and digital catalogue."},
        {"name": "Sports Ground", "icon": "Trophy", "desc": "Cricket, football, athletics and indoor sports academies."},
        {"name": "Music & Arts", "icon": "Music", "desc": "Dedicated music, dance and visual arts studios."},
        {"name": "Transport", "icon": "Bus", "desc": "GPS-tracked buses across Darbhanga with trained attendants."},
        {"name": "Medical Room", "icon": "HeartPulse", "desc": "On-campus nurse, first-aid and tie-ups with local hospitals."},
        {"name": "Cafeteria", "icon": "Utensils", "desc": "Hygienic, nutritious meals prepared under expert supervision."},
    ],
    "admission_steps": [
        {"step": 1, "title": "Enquiry & Registration", "desc": "Fill the online enquiry form or visit the campus to collect a registration form."},
        {"step": 2, "title": "Interaction", "desc": "A friendly interaction with the child and parents to understand needs and expectations."},
        {"step": 3, "title": "Documentation", "desc": "Submit birth certificate, previous report card, address proof and passport photos."},
        {"step": 4, "title": "Fee Payment & Welcome", "desc": "Complete admission fee payment and receive your welcome kit — you're home!"},
    ],
    "careers": {
        "eyebrow": "Careers",
        "title_main": "Grow with a school that",
        "title_accent": "grows children.",
        "description": "We are always looking for warm, curious educators and support staff who share our belief that every child deserves an inspiring school day. Explore current openings below, or send us your CV even if nothing matches — we keep every profile on file.",
        "contact_email": "careers@juniordpsdarbhanga.com",
        "jobs": [
            {"title": "Primary Class Teacher", "department": "Academics", "type": "Full-time", "location": "Darbhanga", "description": "Teach a primary class (I – V) across core subjects following the CBSE curriculum. Bachelor of Education preferred, minimum 2 years of classroom experience.", "apply_url": ""},
            {"title": "Mathematics Teacher (Middle & Senior)", "department": "Academics", "type": "Full-time", "location": "Darbhanga", "description": "Teach Mathematics for Classes VI – X. Strong subject knowledge, ability to make problem-solving fun, prior CBSE experience welcomed.", "apply_url": ""},
            {"title": "Sports Coach", "department": "Co-curricular", "type": "Full-time", "location": "Darbhanga", "description": "Coach cricket, football and athletics across primary and senior sections. Certification in sports coaching preferred.", "apply_url": ""},
        ],
    },

    "mission_vision_purpose": {
        "enabled": True,
        "eyebrow": "Who we are",
        "title_main": "Mission, vision and",
        "title_accent": "our purpose.",
        "description": "The compass that guides every decision we make \u2014 from classroom design to the way we welcome each child at the gate.",
        "cards": [
            {"kind": "mission", "title": "Our Mission", "body": "To nurture confident, compassionate learners who think for themselves, care for others and act with integrity \u2014 through a curriculum that balances rigour with joy."},
            {"kind": "vision", "title": "Our Vision", "body": "To be the most trusted CBSE school in Mithila, known for shaping children who are academically excellent, culturally rooted and globally aware."},
            {"kind": "purpose", "title": "Our Purpose", "body": "Every child deserves a school day that feels like a warm, curious adventure. Our purpose is to protect that promise \u2014 every classroom, every teacher, every day."},
        ],
    },
    "awards": {
        "enabled": True,
        "eyebrow": "Awards & Achievements",
        "title_main": "Honours we wear",
        "title_accent": "with pride.",
        "description": "A few recognitions our students, teachers and school have earned along the way. We celebrate every one \u2014 big or small.",
        "items": [
            {"title": "Best CBSE School \u2014 Darbhanga", "year": "2024", "awarded_by": "Bihar Education Excellence Awards", "description": "Recognised for consistent academic results and holistic student development.", "image": "https://images.unsplash.com/photo-1518063319789-7217e6706b04?crop=entropy&cs=srgb&fm=jpg&w=1000&q=80"},
            {"title": "Regional Science Fair \u2014 Gold", "year": "2024", "awarded_by": "CBSE Patna Region", "description": "Class IX students bagged gold for a working model on solar-powered rural irrigation.", "image": "https://images.pexels.com/photos/18471527/pexels-photo-18471527.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940"},
            {"title": "Green School Certification", "year": "2023", "awarded_by": "Centre for Science and Environment", "description": "Awarded for water-conservation, waste-segregation and campus greening practices.", "image": "https://images.unsplash.com/photo-1509062522246-3755977927d7?crop=entropy&cs=srgb&fm=jpg&w=1000&q=80"},
            {"title": "Inter-school Cricket Champions", "year": "2023", "awarded_by": "Darbhanga Zonal Cricket Meet", "description": "Under-14 boys team lifted the winners' trophy for the second year running.", "image": "https://images.unsplash.com/photo-1595210382266-2d0077c1f541?crop=entropy&cs=srgb&fm=jpg&w=1000&q=80"},
        ],
    },
    "transport_policies": {
        "eyebrow": "Transport",
        "title_main": "Safe, punctual and",
        "title_accent": "parent-friendly transport.",
        "description": "GPS-tracked buses, trained attendants and a clear rulebook so every parent has real peace of mind. Please read the policies below carefully before opting for school transport.",
        "policies": [
            {"icon": "MapPin", "title": "GPS-Tracked Routes", "body": "Every bus is fitted with real-time GPS. Parents can request live tracking access via the school office once transport is opted in."},
            {"icon": "ShieldCheck", "title": "Trained Attendants", "body": "A female attendant travels on every bus. Attendants are background-verified and trained in first-aid and child-safety protocols."},
            {"icon": "Clock", "title": "Punctuality", "body": "Buses depart from stops within a \u00b12 minute window. Parents are requested to have children ready 5 minutes before pickup; buses cannot wait beyond a minute for safety and fairness."},
            {"icon": "Phone", "title": "Communication", "body": "Route WhatsApp groups are set up for parents. Delays due to weather, traffic or emergencies are informed immediately by the transport in-charge."},
            {"icon": "AlertTriangle", "title": "Discipline & Behaviour", "body": "Students must remain seated at all times, use seat belts where provided, and behave respectfully with attendants. Repeated violations may lead to withdrawal of transport privileges."},
            {"icon": "Wallet", "title": "Fee & Zone Policy", "body": "Transport fee is billed monthly based on your pickup zone. Route allocation is done once a term; mid-term route changes are considered only in exceptional cases."},
            {"icon": "Ban", "title": "What's Not Allowed", "body": "Sharp objects, valuables and any form of consumable outside the school lunchbox policy are strictly not allowed on the buses."},
            {"icon": "CalendarX", "title": "Absence Notification", "body": "If your child will not use the bus on any day, please inform the class teacher and the bus attendant by 7:00 AM to keep the route on time."},
        ],
        "contact_note": "For zone-wise transport charges, the current route map or any transport query, please write to transport@juniordpsdarbhanga.com or call the school office during working hours.",
    },
    "brochure": {
        "enabled": True,
        "eyebrow": "Prospectus",
        "title_main": "Download the school",
        "title_accent": "brochure.",
        "description": "A quick 12-page PDF with our programs, fees, campus tour and admission calendar for the coming session \u2014 everything a parent needs to know at a glance.",
        "brochure_url": "",
        "brochure_size": "PDF \u2022 3.4 MB",
        "button_label": "Download Brochure",
        "secondary_note": "Prefer to speak to us? Call +91 9470410815 or drop by the school office \u2014 we love in-person visits.",
    },

    "theme": {
        "preset": "emerald_gold",
        "primary": "#0a5f3d",
        "primary_dark": "#0a3d29",
        "primary_darker": "#084a30",
        "accent": "#c99f3b",
        "accent_dark": "#8a6b1e",
        "cream_light": "#fff9e6",
        "cream_bg": "#fbfaf6",
        "cream_neutral": "#f5f2ea",
        "seasonal_enabled": True,
        "seasonal_themes": [
            {
                "name": "Independence Day",
                "enabled": True,
                "start_month": 8, "start_day": 13,
                "end_month": 8, "end_day": 16,
                "priority": 10,
                "primary": "#0f5132", "primary_dark": "#0a3a24", "primary_darker": "#082e1c",
                "accent": "#ff671f", "accent_dark": "#b8460e",
                "cream_light": "#ffffff", "cream_bg": "#fefaf5", "cream_neutral": "#fff2e6",
            },
            {
                "name": "Diwali",
                "enabled": True,
                "start_month": 10, "start_day": 25,
                "end_month": 11, "end_day": 5,
                "priority": 20,
                "primary": "#7c2d12", "primary_dark": "#431407", "primary_darker": "#2a0a03",
                "accent": "#f59e0b", "accent_dark": "#78350f",
                "cream_light": "#fef3c7", "cream_bg": "#fff8e1", "cream_neutral": "#ffedd5",
            },
            {
                "name": "Founder's Day",
                "enabled": True,
                "start_month": 11, "start_day": 14,
                "end_month": 11, "end_day": 14,
                "priority": 30,
                "primary": "#4c1d95", "primary_dark": "#2e1065", "primary_darker": "#1e0854",
                "accent": "#d4a373", "accent_dark": "#78350f",
                "cream_light": "#fef9c3", "cream_bg": "#faf5ff", "cream_neutral": "#ede9fe",
            },
        ],
    },

    "email_settings": {
        "enabled": True,
        "recipients": "juniordpsdarbhanga@gmail.com",
        "from_email": "onboarding@resend.dev",
        "reply_to": "",
        "subject": "New Admission Enquiry \u2014 {name}",
        "intro": "A parent has submitted a new admission enquiry from the school website. Details are below \u2014 please reach out within 24 hours.",
        "send_parent_ack": False,
        "parent_ack_subject": "Thank you for your enquiry \u2014 Junior DPS Darbhanga",
    },

    "current_notices": {
        "enabled": True,
        "eyebrow": "Notices",
        "title_main": "Current",
        "title_accent": "notices.",
        "description": "Important announcements for parents \u2014 exam dates, holiday alerts, PTM schedules and circulars. Please check this section regularly.",
        "notices": [
            {"title": "Half-Yearly Examinations \u2014 Class VI to X", "date": "12 Sep 2026", "category": "Examinations", "body": "Half-yearly examinations for Class VI to X begin from 12 September. The detailed date-sheet has been shared on the parent app. Please ensure children carry only allowed stationery.", "link_url": "", "urgent": True},
            {"title": "Winter Uniform Effective 15 October", "date": "05 Oct 2026", "category": "Uniform", "body": "The winter uniform becomes compulsory from 15 October. Uniforms are available at the school office between 08:00 AM and 02:00 PM on working days.", "link_url": "", "urgent": False},
            {"title": "Parent-Teacher Meeting \u2014 Saturday, 21 September", "date": "10 Sep 2026", "category": "PTM", "body": "PTM for all classes will be held on Saturday, 21 September 2026 between 09:00 AM and 01:00 PM. Class teachers will share individual time slots via the parent app.", "link_url": "", "urgent": False},
            {"title": "Diwali Break \u2014 School closed 30 Oct to 3 Nov", "date": "20 Oct 2026", "category": "Holidays", "body": "The school will remain closed from 30 October to 3 November on account of Diwali. Classes resume on Monday, 4 November.", "link_url": "", "urgent": False},
        ],
    },

    "curriculum": {
        "enabled": True,
        "eyebrow": "Curriculum",
        "title_main": "What each class",
        "title_accent": "studies.",
        "description": "A quick look at the CBSE curriculum followed at Junior DPS Darbhanga \u2014 subject blocks per class, plus co-curricular activities that shape well-rounded learners.",
        "classes": [
            {"grade": "Nursery \u2013 UKG", "level": "Pre-Primary", "subjects": ["English", "Hindi", "Numbers", "Environmental Awareness", "Storytelling & Rhymes", "Art & Craft"], "cocurricular": "Music, dance, free play, phonics circles", "note": "Play-based learning with structured phonics and number-sense routines."},
            {"grade": "Class I \u2013 II", "level": "Foundation", "subjects": ["English", "Hindi", "Mathematics", "Environmental Studies (EVS)", "Computer Basics", "General Knowledge"], "cocurricular": "Yoga, music, art, storytelling club", "note": "Focus on reading fluency, writing habits and number sense."},
            {"grade": "Class III \u2013 V", "level": "Primary", "subjects": ["English", "Hindi", "Sanskrit / Third Language", "Mathematics", "Science", "Social Studies", "Computer Science"], "cocurricular": "Sports, drama, art, robotics club", "note": "Introduction to inquiry-based learning; regular field trips."},
            {"grade": "Class VI \u2013 VIII", "level": "Middle School", "subjects": ["English", "Hindi", "Sanskrit / Third Language", "Mathematics", "Science", "Social Science", "Computer Science", "General Knowledge"], "cocurricular": "Debate, music, athletics, coding club, Model UN", "note": "Concept-first Maths and Science with lab sessions every week."},
            {"grade": "Class IX \u2013 X", "level": "Secondary (CBSE)", "subjects": ["English", "Hindi", "Mathematics", "Science (Physics, Chemistry, Biology)", "Social Science", "Computer Applications", "Physical Education"], "cocurricular": "Career counselling, Olympiad prep, sports meets, tech fair", "note": "CBSE board syllabus with regular mock exams and mentoring."},
        ],
    },

    "marquee": {
        "enabled": True,
        "items": [
            "CBSE Affiliated",
            "Nursery \u2013 Class X",
            "Air-Conditioned Campus",
            "24\u00d77 CCTV Surveillance",
            "GPS-Tracked Transport",
            "Career Counselling from Class V",
            "STEM & Robotics Program",
            "Music \u2022 Art \u2022 Sports",
        ],
    },

    "footer": {
        "description": "Nurturing curious minds and kind hearts since 2015. A modern, CBSE-affiliated day school for children from Nursery through Class X.",
        "socials": {
            "facebook": "",
            "instagram": "",
            "youtube": "",
            "linkedin": "",
            "twitter": "",
            "whatsapp": "",
        },
        "quick_links": [
            {"label": "Fee Structure", "href": "/fees"},
            {"label": "School Calendar", "href": "/calendar"},
            {"label": "Transport Policies", "href": "/transport"},
            {"label": "Uniform Guidelines", "href": "#"},
            {"label": "Parent Login", "href": "#"},
            {"label": "Career with us", "href": "/careers"},
        ],
    },

    "admissions_intro": {
        "eyebrow": "Admissions Open",
        "title_main": "Join the class of",
        "title_accent": "2025-26.",
        "description": "Seats are filling quickly for Nursery to Class IX. Our simple four-step process makes enrolling your child a warm and welcoming experience.",
        "cta_primary": "Start Application",
        "cta_secondary": "Visit Campus",
    },
    "privacy_policy": {
        "title": "Privacy Policy",
        "updated": "01 July 2025",
        "intro": "Junior DPS Darbhanga is committed to protecting the privacy of every child, parent and staff member who interacts with this website. This Privacy Policy explains what information we collect, how we use it, and the choices you have. By using the website you agree to the practices described here.",
        "sections": [
            {
                "heading": "Information We Collect",
                "body": "When you fill in an enquiry form, apply for admission or subscribe to school updates, we collect the details you voluntarily provide — parent name, child's name, contact number, email, class of interest and any message you send us. Server logs may automatically record IP address, browser type and pages viewed so we can keep the site secure and improve it.",
            },
            {
                "heading": "How We Use Information",
                "body": "Information is used strictly for school-related purposes: responding to admission enquiries, scheduling campus visits, sharing academic updates and complying with our regulatory obligations as a CBSE-affiliated institution. We do not sell, rent or trade personal data with any third party for marketing.",
            },
            {
                "heading": "Children's Privacy",
                "body": "The website is not designed for direct use by children under 13. Where a child's details are shared (for example, in an admission enquiry), we assume the parent or lawful guardian has provided them. Any account or portal features intended for students are governed by additional consent obtained at the time of admission.",
            },
            {
                "heading": "Cookies & Analytics",
                "body": "We use minimal cookies to keep you signed in to any staff dashboard and to remember your preferences. We may use privacy-respecting analytics to measure how the site is used in aggregate. You can disable cookies in your browser without losing access to the public pages of the site.",
            },
            {
                "heading": "Data Sharing",
                "body": "Enquiry information is accessible only to authorised admissions staff of Junior DPS Darbhanga. We may share information with government bodies (such as CBSE) or law enforcement when legally required, and with trusted service providers (email, hosting) who are contractually bound to protect your data.",
            },
            {
                "heading": "Data Retention",
                "body": "Enquiry records are retained for up to 24 months after the last contact. Admission and academic records are retained for the duration required by CBSE and applicable Indian law. Website server logs are kept for up to 90 days.",
            },
            {
                "heading": "Your Rights",
                "body": "You may write to us at any time to review, correct or delete the personal information we hold about you or your child. We will action reasonable requests within 30 days, subject to any legal obligation to preserve records.",
            },
            {
                "heading": "Security",
                "body": "We use industry-standard measures including HTTPS encryption, restricted admin access and secure password storage. No online service can be completely secure, but we work hard to safeguard your information and notify you promptly if any breach affects your data.",
            },
            {
                "heading": "Changes to This Policy",
                "body": "This policy may be updated from time to time. The 'Last updated' date at the top will always show the most recent revision. Continued use of the website after changes means you accept the updated policy.",
            },
            {
                "heading": "Contact Us",
                "body": "Questions about this Privacy Policy or your data can be sent to info@juniordpsdarbhanga.com or via post to Junior DPS Darbhanga, Mufti Mohallah Rd, Mirzapur, Darbhanga, Bihar 846004.",
            },
        ],
    },
    "terms_of_use": {
        "title": "Terms of Use",
        "updated": "01 July 2025",
        "intro": "These Terms of Use govern access to and use of the Junior DPS Darbhanga website and any related services. By using the site you agree to these terms. If you do not agree, please do not use the site.",
        "sections": [
            {
                "heading": "Acceptance of Terms",
                "body": "By accessing this website, submitting an enquiry, or using the admin console you confirm that you are at least 18 years old (or are acting under the supervision of a parent or lawful guardian) and that you accept these Terms of Use along with our Privacy Policy.",
            },
            {
                "heading": "Use of the Website",
                "body": "You agree to use the website only for lawful, personal or informational purposes related to Junior DPS Darbhanga. You will not attempt to interfere with the operation of the site, upload harmful code, scrape data in bulk, or use it in any way that violates applicable law or the rights of others.",
            },
            {
                "heading": "Intellectual Property",
                "body": "All content on this website — including logos, photographs, curriculum descriptions, illustrations and copy — is the property of Junior DPS Darbhanga or its licensors and is protected by Indian and international copyright laws. You may not copy, reproduce, distribute or create derivative works without our prior written permission, except for personal, non-commercial viewing.",
            },
            {
                "heading": "User Submissions",
                "body": "Any information you submit through enquiry forms, feedback forms or comments should be truthful and not violate anyone else's rights. By submitting content you grant Junior DPS Darbhanga a non-exclusive, royalty-free licence to use it for school-related purposes.",
            },
            {
                "heading": "Admissions & School Policies",
                "body": "Details published on this website (fees, calendar, curriculum, admissions criteria) are provided in good faith and may change. Actual admission, fee and academic policies are governed by the official policies of Junior DPS Darbhanga and the guidelines of the Central Board of Secondary Education (CBSE), which take precedence over anything shown here.",
            },
            {
                "heading": "Third-Party Links",
                "body": "The website may link to third-party sites (for example, CBSE, external learning resources or our mobile app on the Play Store / App Store). We are not responsible for the content or privacy practices of those third-party sites; visit them at your own discretion.",
            },
            {
                "heading": "Disclaimers",
                "body": "The website is provided on an 'as is' and 'as available' basis. While we strive for accuracy, we do not warrant that the content is error-free, always available or fit for a particular purpose. To the fullest extent permitted by law, Junior DPS Darbhanga disclaims all warranties, express or implied.",
            },
            {
                "heading": "Limitation of Liability",
                "body": "To the extent permitted by Indian law, Junior DPS Darbhanga will not be liable for any indirect, incidental or consequential loss arising from your use of, or inability to use, this website.",
            },
            {
                "heading": "Governing Law",
                "body": "These Terms of Use are governed by the laws of India. Any dispute arising in connection with this website will be subject to the exclusive jurisdiction of the courts at Darbhanga, Bihar.",
            },
            {
                "heading": "Changes to These Terms",
                "body": "We may update these Terms of Use from time to time. The 'Last updated' date at the top will reflect the latest revision. Continued use of the website after updates means you accept the revised terms.",
            },
            {
                "heading": "Contact Us",
                "body": "For questions about these Terms of Use, please write to info@juniordpsdarbhanga.com.",
            },
        ],
    },


    "stats": [
        {"label": "Years of Excellence", "value": 10, "suffix": "+"},
        {"label": "Happy Students", "value": 1800, "suffix": "+"},
        {"label": "Qualified Teachers", "value": 85, "suffix": "+"},
        {"label": "Award Winning Programs", "value": 25, "suffix": "+"},
    ],
    "hero_badge": {
        "enabled": True,
        "value": "98% Pass",
        "label": "CBSE Board 2025",
    },


}


@api_router.get("/content")
async def get_content():
    docs = await db.content.find().to_list(100)
    result = {d["section"]: d["data"] for d in docs}
    # fill in any missing defaults
    for k, v in DEFAULT_CONTENT.items():
        if k not in result:
            result[k] = v
    return result


@api_router.put("/content/{section}")
async def update_content(section: str, payload: ContentUpdate, request: Request, admin: dict = Depends(require_admin)):
    if section not in DEFAULT_CONTENT:
        raise HTTPException(status_code=400, detail=f"Unknown section: {section}")
    await db.content.update_one(
        {"section": section},
        {"$set": {"section": section, "data": payload.data}},
        upsert=True,
    )
    await audit_log(f"content.save.{section}", actor=admin.get("sub", "?"), request=request, details={"section": section})
    return {"ok": True, "section": section}


@api_router.post("/content/{section}/reset")
async def reset_content(section: str, request: Request, admin: dict = Depends(require_admin)):
    if section not in DEFAULT_CONTENT:
        raise HTTPException(status_code=400, detail="Unknown section")
    await db.content.update_one(
        {"section": section},
        {"$set": {"section": section, "data": DEFAULT_CONTENT[section]}},
        upsert=True,
    )
    await audit_log(f"content.reset.{section}", actor=admin.get("sub", "?"), request=request, details={"section": section})
    return {"ok": True}


@app.on_event("startup")
async def seed_content():
    for section, data in DEFAULT_CONTENT.items():
        existing = await db.content.find_one({"section": section})
        if not existing:
            await db.content.insert_one({"section": section, "data": data})


# ---- Seed default news if empty ----
@app.on_event("startup")
async def seed_news():
    count = await db.news.count_documents({})
    if count == 0:
        seed = [
            {
                "title": "Admissions open for Session 2025-26",
                "excerpt": "Registrations now open for Nursery to Class IX. Limited seats available — apply early to secure your child's future.",
                "body": "Junior DPS Darbhanga is now accepting applications for the academic session 2025-26. Interested parents can visit our campus between 9 AM and 2 PM on all working days, or fill out the online enquiry form for a callback.",
                "tag": "Admissions",
                "date": "12 Jul 2025",
                "cover_image": "https://images.unsplash.com/photo-1524069290683-0457abfe42c3?crop=entropy&cs=srgb&fm=jpg&w=1200&q=80",
                "published": True,
            },
            {
                "title": "Our students shine at CBSE Region-level Science Fair",
                "excerpt": "Three of our senior students bagged medals at the CBSE regional science exhibition held in Patna.",
                "body": "We are proud to announce that Aarav, Sneha and Rohan of Class IX have won gold, silver and bronze medals respectively at the CBSE regional science exhibition. Their working model on solar-powered rural irrigation was appreciated by the chief guest.",
                "tag": "Achievement",
                "date": "28 Jun 2025",
                "cover_image": "https://images.pexels.com/photos/18471527/pexels-photo-18471527.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
                "published": True,
            },
            {
                "title": "Summer Reading Challenge launched",
                "excerpt": "An 8-week reading marathon with rewards, book clubs and author interactions for students of all ages.",
                "body": "Books open doors. Our new Summer Reading Challenge runs from 15 June to 10 August 2025, with grade-wise reading lists, weekly book clubs and a live session with a bestselling children's author.",
                "tag": "Event",
                "date": "14 Jun 2025",
                "cover_image": "https://images.unsplash.com/photo-1481627834876-b7833e8f5570?crop=entropy&cs=srgb&fm=jpg&w=1200&q=80",
                "published": True,
            },
        ]
        for s in seed:
            item = News(**s)
            await db.news.insert_one(item.dict())


app.include_router(api_router)

# ---------- Security headers middleware ----------
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        # Force HTTPS for one year (with preload) — safe because Kubernetes ingress terminates TLS.
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
        # Prevent MIME sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Clickjacking protection
        response.headers["X-Frame-Options"] = "DENY"
        # Reasonable referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Cross-origin resource protections
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        # Restrict powerful browser APIs by default
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=(), usb=(), "
            "magnetometer=(), gyroscope=(), accelerometer=(), interest-cohort=()"
        )
        # Content Security Policy — the frontend is a React SPA. Backend only serves JSON so
        # inline scripts are moot; we still keep a strict frame-ancestors + object-src none.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "img-src 'self' data: blob: https:; "
            "media-src 'self' data: blob: https:; "
            "connect-src 'self' https:; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "object-src 'none'"
        )
        # Hide server implementation details
        response.headers["Server"] = "jdps-web"
        if "X-Powered-By" in response.headers:
            del response.headers["X-Powered-By"]
        return response


app.add_middleware(SecurityHeadersMiddleware)

# ---------- CORS (restricted) ----------
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With", "Accept"],
    max_age=600,
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
