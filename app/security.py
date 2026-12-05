
import hashlib
import hmac
import os
import time

from datetime import datetime, timedelta, timezone

from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import User


# --------------------------------------------------
# JWT configuration
# --------------------------------------------------

SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY is missing. Configure it in the environment."
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = int(
    os.getenv("ACCESS_TOKEN_MINUTES", "60")
)

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login"
)


# --------------------------------------------------
# Password security
# --------------------------------------------------

def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


# --------------------------------------------------
# JWT authentication
# --------------------------------------------------

def create_access_token(subject: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_MINUTES
    )

    payload = {
        "sub": subject,
        "role": role,
        "exp": expire
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:

    error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise error

    except JWTError:
        raise error

    user = db.scalar(
        select(User).where(
            User.user_id == user_id,
            User.is_active == True
        )
    )

    if not user:
        raise error

    return user


def require_roles(*roles):
    def dependency(
        user: User = Depends(get_current_user)
    ):
        if user.role not in roles:
            raise HTTPException(
                status_code=403,
                detail="Insufficient role permissions"
            )

        return user

    return dependency


# --------------------------------------------------
# Timestamp-based webhook signature verification
# --------------------------------------------------

WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS = 300


def verify_webhook_signature(
    raw_body: bytes,
    signature: str | None,
    secret: str,
    timestamp: str | None,
    request_id: str | None
) -> bool:

    if not signature or not secret or not timestamp or not request_id:
        return False

    try:
        timestamp_value = int(timestamp)
    except (TypeError, ValueError):
        return False

    current_time = int(time.time())

    if abs(current_time - timestamp_value) > WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS:
        return False

    signed_payload = (
        timestamp.encode("utf-8")
        + b"."
        + request_id.encode("utf-8")
        + b"."
        + raw_body
    )

    expected = hmac.new(
        secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256
    ).hexdigest()

    supplied = signature.removeprefix("sha256=")

    return hmac.compare_digest(expected, supplied)
