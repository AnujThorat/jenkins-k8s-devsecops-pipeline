import os

from fastapi import FastAPI

app = FastAPI(title="devsecops-api")

VERSION = os.getenv("APP_VERSION", "dev")


@app.get("/")
def root():
    return {
        "service": "devsecops-api",
        "env": os.getenv("APP_ENV", "local"),
        "message": os.getenv("APP_MESSAGE", "ok"),
        "version": VERSION,
    }


@app.get("/health")
def health():
    return {"status": "ok"}
