from fastapi import Depends, Request

from app.exceptions import MasterPasswordRequired


def require_unlocked(request: Request) -> None:
    """FastAPI dependency that ensures the credential store is unlocked.

    Also checks for inactivity timeout before verifying unlock status.
    """
    credential_store = request.app.state.credential_store
    credential_store.check_timeout()
    if not credential_store.is_unlocked():
        raise MasterPasswordRequired()
