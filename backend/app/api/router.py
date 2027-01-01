from fastapi import APIRouter

from app.api.routes import (
    agent,
    analysis,
    backtesting,
    health,
    mt5,
    multi_timeframe,
    risk,
    scanner,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(analysis.router)
api_router.include_router(scanner.router)
api_router.include_router(mt5.router)
api_router.include_router(multi_timeframe.router)
api_router.include_router(risk.router)
api_router.include_router(agent.router)
api_router.include_router(backtesting.router)
