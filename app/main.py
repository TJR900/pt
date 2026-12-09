from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import monthly_scores, prizes, users

app = FastAPI(
    title="Prayer Time API",
    description="Backend API for Prayer Time application",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(users.router)
app.include_router(prizes.router)
app.include_router(monthly_scores.router)


@app.get("/")
def root():
    return {"message": "Prayer Time API is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
