"""Exception hierarchy shared by all layers (doc/app/architektura.md, chapter 6).

Every exception carries a user message (Polish) and optional technical details for
the log.
"""


class UniprogError(Exception):
    def __init__(self, message: str, details: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class DeviceError(UniprogError):
    """Device lost, USB error."""


class DriverError(DeviceError):
    """Device present without the WinUSB driver."""


class InterlockError(UniprogError):
    """Safety interlock violated (doc/app/sprzet.md, chapter 5)."""


class ToolError(UniprogError):
    """External tool missing, non-zero exit code or timeout."""


class VerifyError(UniprogError):
    """Data mismatch; ``address`` is the first differing address."""

    def __init__(self, message: str, address: int, details: str = "") -> None:
        super().__init__(message, details)
        self.address = address


class ProfileError(UniprogError):
    """Invalid target profile or project preset file."""


class CancelledError(UniprogError):
    """Operation cancelled by the user."""

    def __init__(self) -> None:
        super().__init__("Operacja przerwana przez użytkownika.")


class NackError(UniprogError):
    """I2C device did not acknowledge (absent, busy or wrong address)."""
