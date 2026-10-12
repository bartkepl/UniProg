"""All user-facing texts (Polish)."""

APP_NAME = "Uniprog"
SKELETON_PLACEHOLDER = "Szkielet programu (etap M0)."


def window_title(version: str, simulated: bool) -> str:
    suffix = " — symulacja" if simulated else ""
    return f"{APP_NAME} {version}{suffix}"
