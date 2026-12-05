import os
from pathlib import Path

from dotenv import load_dotenv

# Load the project-local environment for API, Alembic, and worker entry points.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

APP_NAME = os.getenv("APP_NAME", "PayShield Payment Incident Forensics")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./payshield.db")
