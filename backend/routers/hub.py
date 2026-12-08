"""The hub: does it need a grown-ups PIN (and swap the PIN for a token), and is the
AI helper ready."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from config import settings
from services import hub_pin
from services.ollama_client import AiStatus, ai_status

router = APIRouter(prefix="/api/hub", tags=["hub"])


class HubOut(BaseModel):
    pin_required: bool


class AiOut(BaseModel):
    status: AiStatus = Field(
        description="on, no-model (Ollama runs but the model isn't downloaded) or off"
    )
    model: str = Field(description="The AI model this hub uses (OLLAMA_MODEL)")


class UnlockIn(BaseModel):
    pin: str = Field(max_length=8)


class UnlockOut(BaseModel):
    token: str = Field(description="Send as `Authorization: Bearer <token>`")
    expires_in: int = Field(description="Seconds until the token stops working")


@router.get("", response_model=HubOut)
def hub_status() -> HubOut:
    return HubOut(pin_required=settings.ARCX_ADMIN_PIN is not None)


@router.get("/ai", response_model=AiOut)
async def ai() -> AiOut:
    """Whether "Ask a question" and the other AI extras can work, for the grown-ups'
    section. Lessons never need the AI."""
    return AiOut(status=await ai_status(), model=settings.OLLAMA_MODEL)


@router.post(
    "/unlock",
    response_model=UnlockOut,
    responses={
        401: {"description": "Wrong PIN"},
        404: {"description": "This hub has no PIN"},
        429: {"description": "Too many wrong PINs; wait Retry-After seconds"},
    },
)
def unlock(body: UnlockIn, request: Request) -> UnlockOut:
    pin = settings.ARCX_ADMIN_PIN
    if pin is None:
        raise HTTPException(404, "This hub has no grown-ups PIN.")
    client = request.client.host if request.client else "unknown"
    wait = hub_pin.limiter.wait_seconds(client)
    if wait:
        raise HTTPException(
            429, f"Too many wrong PINs. Try again in {wait} seconds.", {"Retry-After": str(wait)}
        )
    ok = hub_pin.pin_matches(body.pin, pin)
    hub_pin.limiter.record(client, ok)
    if not ok:
        raise HTTPException(401, "That PIN is not right.")
    return UnlockOut(token=hub_pin.issue_token(), expires_in=hub_pin.TOKEN_SECONDS)
