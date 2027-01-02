"""Browser sign-in for the optional access key."""

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from services.api.app.core import auth

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class SignInRequest(BaseModel):
    access_key: str = Field(min_length=1, max_length=512)


class SessionState(BaseModel):
    required: bool
    authenticated: bool


@router.get("/session", response_model=SessionState)
async def session_state(request: Request) -> SessionState:
    required = bool(auth.access_key())
    signed_in = auth.session_valid(request.cookies.get(auth.SESSION_COOKIE, ""))
    return SessionState(required=required, authenticated=not required or signed_in)


@router.post("/session", response_model=SessionState)
async def sign_in(payload: SignInRequest, request: Request, response: Response) -> SessionState:
    if not auth.access_key():
        return SessionState(required=False, authenticated=True)
    client = request.client.host if request.client else "unknown"
    if auth.login_limiter.check(client, auth.LOGIN_ATTEMPTS_PER_MINUTE) is not None:
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Wait a minute.")
    if not auth.key_matches(payload.access_key):
        raise HTTPException(status_code=401, detail="That access key is not correct.")
    response.set_cookie(auth.SESSION_COOKIE, auth.issue_session(), max_age=auth.SESSION_SECONDS,
                        httponly=True, samesite="strict", path="/")
    return SessionState(required=True, authenticated=True)


@router.delete("/session", response_model=SessionState)
async def sign_out(response: Response) -> SessionState:
    response.delete_cookie(auth.SESSION_COOKIE, path="/")
    required = bool(auth.access_key())
    return SessionState(required=required, authenticated=not required)
