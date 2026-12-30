from functools import lru_cache

from app.core.project_config import load_trading_config
from app.risk.engine import RiskManagementEngine


@lru_cache
def get_risk_management_engine() -> RiskManagementEngine:
    return RiskManagementEngine(load_trading_config().risk_limits)
