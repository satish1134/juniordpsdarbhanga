from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timedelta, timezone
import jwt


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

app = FastAPI()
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


class LoginResponse(BaseModel):
    token: str
    username: str


class StatusPatch(BaseModel):
    status: str


# =========== AUTH ===========

def create_token(username: str) -> str:
    payload = {
        "sub": username,
        "role": "admin",
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def require_admin(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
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


# Admin login
@api_router.post("/admin/login", response_model=LoginResponse)
async def admin_login(req: LoginRequest):
    if req.username != ADMIN_USERNAME or req.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_token(req.username)
    return LoginResponse(token=token, username=req.username)


@api_router.get("/admin/me")
async def admin_me(payload: dict = Depends(require_admin)):
    return {"username": payload.get("sub"), "role": payload.get("role")}


# ---- Enquiries ----
@api_router.post("/enquiries", response_model=Enquiry)
async def create_enquiry(payload: EnquiryCreate):
    enquiry = Enquiry(**payload.dict())
    doc = enquiry.dict()
    await db.enquiries.insert_one(doc)
    return enquiry


@api_router.get("/enquiries", response_model=List[Enquiry])
async def list_enquiries(_: dict = Depends(require_admin)):
    docs = await db.enquiries.find().sort("created_at", -1).to_list(1000)
    return [Enquiry(**d) for d in docs]


@api_router.patch("/enquiries/{enquiry_id}")
async def update_enquiry_status(enquiry_id: str, patch: StatusPatch, _: dict = Depends(require_admin)):
    res = await db.enquiries.update_one({"id": enquiry_id}, {"$set": {"status": patch.status}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


@api_router.delete("/enquiries/{enquiry_id}")
async def delete_enquiry(enquiry_id: str, _: dict = Depends(require_admin)):
    res = await db.enquiries.delete_one({"id": enquiry_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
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

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
