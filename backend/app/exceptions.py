from fastapi import HTTPException


class AppError(HTTPException):
    """Base exception with user-friendly messaging."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        user_message: str,
        user_action: str,
    ):
        super().__init__(
            status_code=status_code,
            detail={
                "error": detail,
                "user_message": user_message,
                "user_action": user_action,
            },
        )


class CredentialError(AppError):
    def __init__(
        self,
        detail: str = "Credential operation failed",
        user_message: str = "Er is een probleem met de beveiligde opslag.",
        user_action: str = "Controleer of je master password correct is en probeer opnieuw.",
    ):
        super().__init__(401, detail, user_message, user_action)


class MasterPasswordRequired(AppError):
    def __init__(self):
        super().__init__(
            401,
            "Master password not unlocked",
            "De applicatie is vergrendeld.",
            "Voer je master password in om de applicatie te ontgrendelen.",
        )


class MasterPasswordRateLimited(AppError):
    def __init__(self, wait_seconds: int):
        super().__init__(
            429,
            "Too many unlock attempts",
            f"Te veel pogingen. Wacht {wait_seconds} seconden.",
            "Wacht even en probeer het opnieuw met het juiste wachtwoord.",
        )


class EmailConnectionError(AppError):
    def __init__(
        self,
        detail: str = "Email connection failed",
        user_message: str = "Kan geen verbinding maken met de mailserver.",
        user_action: str = "Controleer de IMAP-instellingen en je internetverbinding.",
    ):
        super().__init__(502, detail, user_message, user_action)


class ScraperError(AppError):
    def __init__(
        self,
        detail: str = "Scraper failed",
        user_message: str = "Het ophalen van facturen van het portal is mislukt.",
        user_action: str = "Controleer de portal-instellingen en probeer opnieuw.",
    ):
        super().__init__(502, detail, user_message, user_action)


class InvoiceProcessingError(AppError):
    def __init__(
        self,
        detail: str = "Invoice processing failed",
        user_message: str = "De factuur kon niet worden verwerkt.",
        user_action: str = "Controleer of het bestand een geldig PDF-bestand is.",
    ):
        super().__init__(422, detail, user_message, user_action)


class StoragePathError(AppError):
    def __init__(
        self,
        detail: str = "Storage path invalid",
        user_message: str = "De opslagmap is ongeldig of niet schrijfbaar.",
        user_action: str = "Kies een andere map of controleer de machtigingen.",
    ):
        super().__init__(400, detail, user_message, user_action)
