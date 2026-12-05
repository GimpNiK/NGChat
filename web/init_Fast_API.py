from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="TulSU NGChat Web")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/favicon.ico")
def favicon():
    return FileResponse(STATIC_DIR / "images" / "logotype.ico")

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "templates" / "login.html")

@app.get("/app/student", include_in_schema=False)
def student():
    return FileResponse(STATIC_DIR / "templates" / "student.html")

@app.get("/app/teacher", include_in_schema=False)
def teacher():
    return FileResponse(STATIC_DIR / "templates" / "teacher.html")

@app.get("/app/moderator", include_in_schema=False)
def moderator():
    return FileResponse(STATIC_DIR / "templates" / "moderator.html")