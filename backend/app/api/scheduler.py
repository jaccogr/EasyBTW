from fastapi import APIRouter, Depends, Request

from app.dependencies import require_unlocked
from app.schemas.auth import MessageResponse

router = APIRouter(
    prefix="/api/scheduler",
    tags=["scheduler"],
    dependencies=[Depends(require_unlocked)],
)


@router.get("/status")
async def scheduler_status(request: Request) -> dict:
    """Get scheduler status."""
    scan_scheduler = request.app.state.scan_scheduler
    return scan_scheduler.get_status()


@router.post("/run-all", response_model=MessageResponse)
async def run_all(request: Request) -> MessageResponse:
    """Trigger all scans and scrapes immediately."""
    scan_scheduler = request.app.state.scan_scheduler
    await scan_scheduler._scan_all_emails()
    await scan_scheduler._check_portal_scrapes()
    return MessageResponse(message="Alle scans en scrapes zijn uitgevoerd.")


@router.put("/pause", response_model=MessageResponse)
async def pause_scheduler(request: Request) -> MessageResponse:
    """Pause the scheduler."""
    scan_scheduler = request.app.state.scan_scheduler
    scan_scheduler.pause()
    return MessageResponse(message="Scheduler gepauzeerd.")


@router.put("/resume", response_model=MessageResponse)
async def resume_scheduler(request: Request) -> MessageResponse:
    """Resume the scheduler."""
    scan_scheduler = request.app.state.scan_scheduler
    scan_scheduler.resume()
    return MessageResponse(message="Scheduler hervat.")
