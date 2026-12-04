from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router
from app.core.config import get_settings
from app.core.database import Base, engine

settings = get_settings()

# Create tables cleanly on startup (works seamlessly with SQLite & PostgreSQL)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="CAREBRIDGE AI API",
    description="AI-Powered Patient-Friendly Discharge & Recovery Assistant with Source-Grounded Medical Fidelity Verification.",
    version="1.0.0",
)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Caregiver-Code"],
)

app.include_router(router)

