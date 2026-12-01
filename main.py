from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import Base, engine, SessionLocal
from app.models import *  # noqa: F401,F403 - register ORM metadata
from app.api.routes import router
from app.seed.generate_demo_data import seed_demo_data
from app.ml.root_cause_analysis import refresh_root_cause_clusters
from app.services.recommendation_service import generate_recommendations


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.demo_mode:
        db = SessionLocal()
        try:
            result = seed_demo_data(db, count=500, force=False)
            if result.get("created"):
                refresh_root_cause_clusters(db)
                generate_recommendations(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title="JanDrishti AI – Grievance Intelligence API",
    description=("Decision-support API for recurring grievance pattern analysis. "
                 "Demo data is synthetic; root-cause outputs are hypotheses requiring officer verification."),
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list,
                   allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type", "X-Admin-API-Key"])
app.include_router(router)
