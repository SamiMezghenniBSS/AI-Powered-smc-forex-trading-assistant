from fastapi import HTTPException, Request

from app.scanner.controller import ScannerController


def get_scanner_controller(request: Request) -> ScannerController:
    controller = getattr(request.app.state, "scanner_controller", None)
    if controller is None:
        raise HTTPException(
            status_code=503,
            detail="The scanner is unavailable because market data is not configured.",
        )
    return controller
