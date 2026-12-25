
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.verification.app.config import settings
from backend.verification.app.gateway.database import check_database_connection
from backend.verification.app.api.routes import router as member2_router


app = FastAPI(
    title=settings.APP_NAME,
    description="CausalPin - SRE Incident Investigation System",
    version="1.0.0",
)

# Allow Member 3's local Next.js frontend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(member2_router)


@app.get("/")
def home():
    return {
        "project": "CausalPin",
        "message": "CausalPin API is running.",
        "status": "online",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "CausalPin API",
    }


@app.get("/health/database")
def database_health():
    return check_database_connection()
