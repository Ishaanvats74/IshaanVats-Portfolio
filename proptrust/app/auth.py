from datetime import timedelta

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.db import get_db, now
from app.errors import fail

bearer = HTTPBearer(auto_error=False)


async def optional_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db=Depends(get_db)):
    if credentials is None:
        return None
    try:
        payload = jwt.decode(credentials.credentials, get_settings().jwt_secret.get_secret_value(),
                             algorithms=["HS256"], issuer="proptrust", audience="proptrust-api")
        user = await db.users.find_one({"_id": payload["sub"]})
        if not user or user["role"] != payload["role"]:
            fail("invalid_token", "User or role no longer exists", 401)
        return user
    except (jwt.PyJWTError, KeyError):
        fail("invalid_token", "Invalid or expired bearer token", 401)


async def current_user(user=Depends(optional_user)):
    if user is None:
        fail("unauthorized", "Bearer token required", 401)
    return user


def require_role(*roles):
    async def dependency(user=Depends(current_user)):
        if user["role"] != "admin" and user["role"] not in roles:
            fail("forbidden", "This role cannot perform the action", 403)
        return user
    return dependency


def issue_token(user):
    return jwt.encode({"sub": user["_id"], "role": user["role"], "iat": now(),
                       "exp": now() + timedelta(minutes=get_settings().jwt_minutes),
                       "iss": "proptrust", "aud": "proptrust-api"},
                      get_settings().jwt_secret.get_secret_value(), algorithm="HS256")
