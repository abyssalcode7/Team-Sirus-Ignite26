from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router

app = FastAPI(title="TRANSITMIND API", description="Synthetic demand forecasting and fleet planning API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix="/api")


@app.get("/")
def root():
    return {"project": "TRANSITMIND", "status": "running"}


@app.get("/api/health")
def health():
    return {"status": "healthy", "forecasting": "available", "optimization": "available"}
