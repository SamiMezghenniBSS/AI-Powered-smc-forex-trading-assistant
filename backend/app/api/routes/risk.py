from fastapi import APIRouter, Depends

from app.risk.engine import RiskManagementEngine
from app.risk.dependencies import get_risk_management_engine
from app.risk.schemas import RiskAssessmentRequest, RiskAssessmentResult

router = APIRouter(prefix="/risk", tags=["risk"])


@router.post("/validate", response_model=RiskAssessmentResult)
async def validate_trade_setup(
    request: RiskAssessmentRequest,
    engine: RiskManagementEngine = Depends(get_risk_management_engine),
) -> RiskAssessmentResult:
    return engine.validate(request)
