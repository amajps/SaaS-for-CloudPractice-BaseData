from datetime import UTC, datetime, timedelta
from sqlite3 import Row
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import JWT_SECRET, TOKEN_MINUTES
from .database import connection, find_user
from .passwords import hash_password, verify_password
from .schemas import Error, Login, Profile, Token

router = APIRouter(prefix="/api/auth", tags=["Authentication"], responses={401: {"model": Error}})
bearer = HTTPBearer(auto_error=False)
DUMMY_HASH = hash_password("unused-authentication-placeholder")


def unauthorized(message):
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})


def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None:
        raise unauthorized("A valid bearer token is required.")
    try:
        claims = jwt.decode(
            credentials.credentials, JWT_SECRET, algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(claims["sub"])
        if not 1 <= user_id <= 2**63 - 1:
            raise ValueError
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized("The bearer token is invalid or expired.") from None
    user = find_user("id", user_id)
    if user is None:
        raise unauthorized("The bearer token is invalid or expired.")
    return user


CurrentUser = Annotated[Row, Depends(current_user)]


@router.post("/login", response_model=Token, responses={422: {"model": Error}})
def login(payload: Login):
    password = payload.password.get_secret_value()
    if not 1 <= len(password) <= 256:
        raise unauthorized("Invalid username or password.")
    with connection("master.db") as db:
        user = db.execute(
            "SELECT id, password_hash FROM users WHERE username = ?", (payload.username,)
        ).fetchone()
    valid = verify_password(password, user["password_hash"] if user else DUMMY_HASH)
    if user is None or not valid:
        raise unauthorized("Invalid username or password.")
    now = datetime.now(UTC)
    token = jwt.encode(
        {"sub": str(user["id"]), "iat": now, "exp": now + timedelta(minutes=TOKEN_MINUTES)},
        JWT_SECRET, algorithm="HS256",
    )
    return Token(access_token=token)


@router.get("/me", response_model=Profile)
def me(user: CurrentUser):
    return dict(user)
