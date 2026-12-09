from fastapi import APIRouter, HTTPException, Request

from api.schemas import DemoSummaryResponse, ErrorResponse
from demo.service import DemoStorageError, DemoSummaryService

router = APIRouter(prefix="/demo", tags=["demo"])


@router.get(
    "/summary",
    response_model=DemoSummaryResponse,
    summary="Read actual records available for the guided demo",
    responses={
        500: {
            "model": ErrorResponse,
            "description": "Demo records could not be read.",
        },
    },
)
def get_demo_summary(request: Request) -> DemoSummaryResponse:
    service = DemoSummaryService(
        request.app.state.alert_repository.database
    )
    try:
        return service.get_summary()
    except DemoStorageError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error
