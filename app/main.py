from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models
from app.config import settings
from app.database import engine
from app.routers import auth, problems, submissions, test_case, users

app = FastAPI(title="CodeArena API")

# CORS configuration
allowed_origins = [
    origin.strip().rstrip("/")
    for origin in settings.frontend_origins.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

models.Base.metadata.create_all(bind=engine)


@app.get("/")
def root():
    return {"message": "CodeArena API is running"}


# Register routers
app.include_router(problems.router)
app.include_router(submissions.router)
app.include_router(test_case.router)
app.include_router(users.router)
app.include_router(auth.router)