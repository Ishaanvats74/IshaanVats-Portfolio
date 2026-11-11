from fastapi import APIRouter, Depends, Request

from app.auth import current_user, issue_token, require_role
from app.config import get_settings
from app.db import get_db, public
from app.errors import fail
from app.rate_limiter import limiter
from app.models.api import Login, TokenOut, UserOut

router = APIRouter(tags=["Auth"])


@router.post("/auth/demo-login", response_model=TokenOut)
@limiter.limit(lambda: get_settings().ai_rate_limit)
async def demo_login(body: Login, request: Request, db=Depends(get_db)):
    if not get_settings().demo_auth_enabled:
        fail("demo_disabled", "Demo login is disabled", 403)
    user = await db.users.find_one({"_id": body.userId, "isSample": True})
    if not user:
        fail("not_found", "Sample user not found", 404)
    return {"access_token": issue_token(user), "user": public(user)}


@router.get("/auth/me", response_model=UserOut)
async def me(user=Depends(current_user)):
    return public(user)


@router.get("/users", response_model=list[UserOut])
async def users(role: str = "inspector", user=Depends(require_role("admin")), db=Depends(get_db)):
    if role not in ("admin", "buyer", "inspector"):
        fail("invalid_role", "Unknown role", 422)
    return [public(u) async for u in db.users.find({"role": role}).sort("_id", 1).limit(100)]
