from pathlib import Path
from fastapi.staticfiles import StaticFiles
from app.main import app

# Register the static mount last so API routes keep priority.
app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent / "dist", html=True), name="ui")
