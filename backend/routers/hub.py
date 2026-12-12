"""The hub: does it need a grown-ups PIN (and swap the PIN for a token), is the AI
helper ready, how the hub is doing, and the certificate phones trust when the hub
serves HTTPS."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from config import settings
from dependencies import get_db, require_hub_runner
from services import hub_health, hub_network, hub_pin, packs, pins
from services.db import Database
from services.ollama_client import AiStatus, ai_status
from version import VERSION

router = APIRouter(prefix="/api/hub", tags=["hub"])
DbDep = Annotated[Database, Depends(get_db)]


class HubOut(BaseModel):
    needs_setup: bool = Field(
        description="No PIN yet: this computer chooses one first (POST /api/hub/setup)"
    )


class SetupIn(BaseModel):
    pin: str = Field(pattern=r"^\d{4,8}$", description="Whoever runs this computer or hub")
    teacher_pin: str | None = Field(
        default=None, pattern=r"^\d{4,8}$", description="Optional: teachers' own PIN"
    )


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
    roles: list[hub_pin.Role] = Field(
        description="What the token opens: teacher (teaching screens), hub (running the hub)"
    )


@router.get("", response_model=HubOut)
def hub_status(db: DbDep) -> HubOut:
    return HubOut(needs_setup=pins.needs_setup(db))


@router.get("/ai", response_model=AiOut)
async def ai() -> AiOut:
    """Whether "Ask a question" and the other AI extras can work, for the grown-ups'
    section. Lessons never need the AI."""
    return AiOut(status=await ai_status(), model=settings.OLLAMA_MODEL)


class PackOut(BaseModel):
    kind: str
    id: str
    version: str


class StorageOut(BaseModel):
    free_bytes: int
    total_bytes: int
    database_bytes: int = Field(description="The learner database, with its write-ahead log")


class BatteryOut(BaseModel):
    percent: int
    charging: bool


class HealthOut(BaseModel):
    version: str
    started_at: str = Field(description="When this app started (UTC)")
    uptime_seconds: int
    packs: list[PackOut] = Field(description="Active packs; a kind not listed uses the app's")
    storage: StorageOut
    battery: BatteryOut | None = Field(description="None: no battery found (mains power)")
    last_export: str | None = Field(description="When summaries last went to the county")


@router.get("/health", response_model=HealthOut, dependencies=[Depends(require_hub_runner)])
def health(db: DbDep) -> HealthOut:
    """How the hub is doing, for the Hub health screen."""
    found = hub_health.battery()
    return HealthOut(
        version=VERSION,
        started_at=hub_health.STARTED_AT.isoformat(timespec="seconds"),
        uptime_seconds=int((datetime.now(UTC) - hub_health.STARTED_AT).total_seconds()),
        packs=[
            PackOut(kind=kind, id=slots["active"].id, version=slots["active"].version)
            for kind, slots in packs.state().items()
            if slots["active"]
        ],
        storage=StorageOut(**vars(hub_health.storage(db.path))),
        battery=BatteryOut(**vars(found)) if found else None,
        last_export=hub_health.last_export(db),
    )


# Only the computer itself may choose the first PIN: never a tablet on the Wi-Fi.
LOCAL_CLIENTS = {"127.0.0.1", "::1"}


class NetworkOut(BaseModel):
    on: bool = Field(description="Tablets and phones can connect now (hub mode)")
    saved: bool = Field(description="The switch: hub mode from the next start of ARCx")
    addresses: list[str] = Field(description="What tablets and phones open, while `on`")


class NetworkIn(BaseModel):
    on: bool


@router.get("/network", response_model=NetworkOut, dependencies=[Depends(require_hub_runner)])
def network(request: Request) -> NetworkOut:
    """Whether tablets and phones can connect, for the switch under This computer."""
    on = settings.ARCX_HOST != "127.0.0.1"
    port = request.url.port
    addresses = [
        f"{request.url.scheme}://{a}{f':{port}' if port else ''}/"
        for a in (hub_network.lan_addresses() if on else [])
    ]
    return NetworkOut(on=on, saved=hub_network.saved(settings.DATABASE_PATH), addresses=addresses)


@router.put(
    "/network",
    response_model=NetworkOut,
    dependencies=[Depends(require_hub_runner)],
    responses={403: {"description": "Not from this computer itself"}},
)
def set_network(body: NetworkIn, request: Request) -> NetworkOut:
    """Turn hub mode on or off from the next start of the desktop app. Only on the
    computer itself, so a tablet can't open the hub to the network."""
    if (request.client.host if request.client else "") not in LOCAL_CLIENTS:
        raise HTTPException(403, "Change this on the computer ARCx runs on.")
    hub_network.save(settings.DATABASE_PATH, body.on)
    return network(request)


@router.post(
    "/setup",
    response_model=UnlockOut,
    status_code=201,
    responses={
        403: {"description": "Not from this computer itself"},
        409: {"description": "A PIN is set already"},
    },
)
def setup(body: SetupIn, request: Request, db: DbDep) -> UnlockOut:
    """Choose the grown-ups PIN (and, optionally, teachers' own) on first start, and sign
    in. Only from this computer, and only while there is none (settings have none)."""
    if (request.client.host if request.client else "") not in LOCAL_CLIENTS:
        raise HTTPException(403, "Choose the PIN on the computer ARCx runs on.")
    try:
        pins.setup(db, body.pin, body.teacher_pin)
    except pins.PinError as e:
        raise HTTPException(409, str(e)) from None
    return _signed_in("hub", db)


def _signed_in(role: hub_pin.Role, db: Database) -> UnlockOut:
    return UnlockOut(
        token=hub_pin.issue_token(role),
        expires_in=hub_pin.TOKEN_SECONDS,
        roles=hub_pin.opens(role, pins.teacher_pin_set(db)),
    )


@router.post(
    "/unlock",
    response_model=UnlockOut,
    responses={
        401: {"description": "Wrong PIN"},
        409: {"description": "No PIN chosen yet: POST /api/hub/setup"},
        429: {"description": "Too many wrong PINs; wait Retry-After seconds"},
    },
)
def unlock(body: UnlockIn, request: Request, db: DbDep) -> UnlockOut:
    if pins.needs_setup(db):
        raise HTTPException(409, "Choose a grown-ups PIN first.")
    client = request.client.host if request.client else "unknown"
    wait = hub_pin.limiter.wait_seconds(client)
    if wait:
        raise HTTPException(
            429, f"Too many wrong PINs. Try again in {wait} seconds.", {"Retry-After": str(wait)}
        )
    role = pins.role_for(db, body.pin)
    hub_pin.limiter.record(client, role is not None)
    if role is None:
        raise HTTPException(401, "That PIN is not right.")
    return _signed_in(role, db)


@router.get(
    "/ca.crt",
    response_class=FileResponse,
    responses={404: {"description": "The hub isn't serving HTTPS"}},
)
def ca_certificate() -> FileResponse:
    """The hub's CA certificate, for a phone or tablet to install once (ARCX_HTTPS=1).
    Public by design: it holds no secret, only what lets a device check the hub."""
    ca = settings.DATABASE_PATH.parent / "https" / "ca.crt"
    if not settings.ARCX_HTTPS or not ca.exists():
        raise HTTPException(404, "This hub isn't serving HTTPS.")
    return FileResponse(ca, media_type="application/x-x509-ca-cert", filename="arcx-hub-ca.crt")
