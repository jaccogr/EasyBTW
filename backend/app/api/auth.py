import aiosqlite
from fastapi import APIRouter, Depends, Request

from app.database import get_db, get_setting, set_setting
from app.exceptions import (
    AppError,
    CredentialError,
    MasterPasswordRateLimited,
)
from app.schemas.auth import (
    AuthStatusResponse,
    MasterPasswordChange,
    MasterPasswordSetup,
    MasterPasswordUnlock,
    MessageResponse,
    TogglePasswordRequest,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/status", response_model=AuthStatusResponse)
async def auth_status(
    request: Request, db: aiosqlite.Connection = Depends(get_db)
) -> AuthStatusResponse:
    """Check if master password is set up and if the app is unlocked."""
    salt = await get_setting(db, "master_password_salt")
    credential_store = request.app.state.credential_store
    pw_required = await get_setting(db, "password_required")
    return AuthStatusResponse(
        is_setup=salt is not None,
        is_unlocked=credential_store.is_unlocked(),
        password_required=pw_required != "false",
    )


@router.post("/setup", response_model=MessageResponse)
async def setup_master_password(
    body: MasterPasswordSetup,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Set up master password for the first time."""
    existing_salt = await get_setting(db, "master_password_salt")
    if existing_salt is not None:
        raise AppError(
            400,
            "Master password already configured",
            "Het master password is al ingesteld.",
            "Gebruik de unlock-functie om in te loggen.",
        )

    credential_store = request.app.state.credential_store

    if body.skip_password:
        salt_b64, verify_encrypted = credential_store.setup_without_password()
        await set_setting(db, "password_required", "false")
        await set_setting(db, "master_password_salt", salt_b64)
        await set_setting(db, "master_password_verify", verify_encrypted)
        return MessageResponse(message="App ingesteld zonder wachtwoord.")

    if not body.password:
        raise AppError(
            400,
            "Password required",
            "Wachtwoord is verplicht.",
            "Voer een wachtwoord in of kies 'zonder wachtwoord'.",
        )

    salt_b64, verify_encrypted = credential_store.setup(body.password)
    await set_setting(db, "password_required", "true")
    await set_setting(db, "master_password_salt", salt_b64)
    await set_setting(db, "master_password_verify", verify_encrypted)
    return MessageResponse(message="Master password ingesteld.")


@router.post("/unlock", response_model=MessageResponse)
async def unlock(
    body: MasterPasswordUnlock,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Unlock the app with master password."""
    credential_store = request.app.state.credential_store

    # Rate limiting check
    wait = credential_store.check_rate_limit()
    if wait is not None:
        raise MasterPasswordRateLimited(wait)

    salt = await get_setting(db, "master_password_salt")
    verify = await get_setting(db, "master_password_verify")
    if salt is None or verify is None:
        raise AppError(
            400,
            "Master password not configured",
            "Er is nog geen master password ingesteld.",
            "Stel eerst een master password in via de setup.",
        )

    if not credential_store.unlock(body.password, salt, verify):
        # Check if we just got rate limited
        wait = credential_store.check_rate_limit()
        if wait is not None:
            raise MasterPasswordRateLimited(wait)
        raise CredentialError(
            detail="Invalid master password",
            user_message="Onjuist wachtwoord.",
            user_action="Controleer je wachtwoord en probeer opnieuw.",
        )

    return MessageResponse(message="Applicatie ontgrendeld.")


@router.post("/lock", response_model=MessageResponse)
async def lock(request: Request) -> MessageResponse:
    """Lock the app, clear encryption key from memory."""
    credential_store = request.app.state.credential_store
    credential_store.lock()
    return MessageResponse(message="Applicatie vergrendeld.")


@router.put("/change-password", response_model=MessageResponse)
async def change_password(
    body: MasterPasswordChange,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Change the master password. Re-encrypts all stored credentials."""
    credential_store = request.app.state.credential_store
    salt = await get_setting(db, "master_password_salt")
    verify = await get_setting(db, "master_password_verify")
    if salt is None or verify is None:
        raise AppError(
            400,
            "Master password not configured",
            "Er is nog geen master password ingesteld.",
            "Stel eerst een master password in via de setup.",
        )

    # Collect all encrypted values from the database
    encrypted_values = []
    value_refs: list[tuple[str, int, str]] = []  # (table, id, column)

    cursor = await db.execute("SELECT id, password_encrypted FROM email_configs")
    for row in await cursor.fetchall():
        encrypted_values.append(row[1])
        value_refs.append(("email_configs", row[0], "password_encrypted"))

    cursor = await db.execute(
        "SELECT id, username_encrypted, password_encrypted FROM portals"
    )
    for row in await cursor.fetchall():
        encrypted_values.append(row[1])
        value_refs.append(("portals", row[0], "username_encrypted"))
        encrypted_values.append(row[2])
        value_refs.append(("portals", row[0], "password_encrypted"))

    try:
        new_salt, new_verify, re_encrypted = credential_store.change_master_password(
            body.old_password, body.new_password, salt, verify, encrypted_values
        )
    except RuntimeError as e:
        raise CredentialError(
            detail=str(e),
            user_message="Het huidige wachtwoord is onjuist.",
            user_action="Voer het juiste huidige wachtwoord in.",
        )

    # Update database with re-encrypted values
    for i, (table, row_id, column) in enumerate(value_refs):
        await db.execute(
            f"UPDATE {table} SET {column} = ? WHERE id = ?",
            (re_encrypted[i], row_id),
        )

    await set_setting(db, "master_password_salt", new_salt)
    await set_setting(db, "master_password_verify", new_verify)
    await db.commit()

    return MessageResponse(message="Wachtwoord gewijzigd. Alle credentials zijn opnieuw versleuteld.")


async def _collect_encrypted_values(db: aiosqlite.Connection) -> tuple[list[str], list[tuple[str, int, str]]]:
    """Collect all encrypted values and their references from the database."""
    encrypted_values = []
    value_refs: list[tuple[str, int, str]] = []

    cursor = await db.execute("SELECT id, password_encrypted FROM email_configs")
    for row in await cursor.fetchall():
        encrypted_values.append(row[1])
        value_refs.append(("email_configs", row[0], "password_encrypted"))

    cursor = await db.execute(
        "SELECT id, username_encrypted, password_encrypted FROM portals"
    )
    for row in await cursor.fetchall():
        encrypted_values.append(row[1])
        value_refs.append(("portals", row[0], "username_encrypted"))
        encrypted_values.append(row[2])
        value_refs.append(("portals", row[0], "password_encrypted"))

    return encrypted_values, value_refs


@router.put("/toggle-password", response_model=MessageResponse)
async def toggle_password(
    body: TogglePasswordRequest,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Enable or disable password protection. Re-encrypts all credentials."""
    credential_store = request.app.state.credential_store
    salt = await get_setting(db, "master_password_salt")
    verify = await get_setting(db, "master_password_verify")
    if salt is None or verify is None:
        raise AppError(
            400,
            "Not configured",
            "App is nog niet geconfigureerd.",
            "Doorloop eerst de setup.",
        )

    encrypted_values, value_refs = await _collect_encrypted_values(db)

    if body.enable:
        # Enable password: re-encrypt from fallback to real password
        if not body.password or len(body.password) < 8:
            raise AppError(
                400,
                "Password required",
                "Wachtwoord is verplicht (minimaal 8 tekens).",
                "Voer een wachtwoord in van minimaal 8 tekens.",
            )
        try:
            new_salt, new_verify, re_encrypted = credential_store.enable_password(
                body.password, salt, verify, encrypted_values
            )
        except RuntimeError:
            raise AppError(
                400,
                "Re-encryption failed",
                "Kon credentials niet opnieuw versleutelen.",
                "Probeer het opnieuw.",
            )
        await set_setting(db, "password_required", "true")
    else:
        # Disable password: re-encrypt from real password to fallback
        if not body.current_password:
            raise AppError(
                400,
                "Current password required",
                "Huidig wachtwoord is verplicht om beveiliging uit te schakelen.",
                "Voer je huidige wachtwoord in.",
            )
        try:
            new_salt, new_verify, re_encrypted = credential_store.disable_password(
                body.current_password, salt, verify, encrypted_values
            )
        except RuntimeError:
            raise CredentialError(
                detail="Current password incorrect",
                user_message="Het huidige wachtwoord is onjuist.",
                user_action="Voer het juiste wachtwoord in.",
            )
        await set_setting(db, "password_required", "false")

    # Update database with re-encrypted values
    for i, (table, row_id, column) in enumerate(value_refs):
        await db.execute(
            f"UPDATE {table} SET {column} = ? WHERE id = ?",
            (re_encrypted[i], row_id),
        )

    await set_setting(db, "master_password_salt", new_salt)
    await set_setting(db, "master_password_verify", new_verify)
    await db.commit()

    if body.enable:
        return MessageResponse(message="Wachtwoordbeveiliging ingeschakeld.")
    return MessageResponse(message="Wachtwoordbeveiliging uitgeschakeld.")
