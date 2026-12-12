import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from config import Settings
from detection.engine import DetectionEngine
from watchtower.errors import (
    CoinGeckoRateLimitError,
    SolanaRpcRateLimitError,
    WatchtowerError,
)
from watchtower.holder_analysis import HolderAnalysisService
from watchtower.mint_inspector import SolanaMintInspector
from watchtower.scanner import TokenScanner

from .schemas import (
    ErrorResponse,
    DetectionRequest,
    DetectionResponse,
    HolderAnalysisRequest,
    HolderAnalysisResponse,
    MintInspectionRequest,
    MintInspectionResponse,
    TokenScanRequest,
    TokenScanResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/watchtower", tags=["watchtower"])


def get_token_scanner(request: Request) -> TokenScanner:
    settings: Settings = request.app.state.settings
    return TokenScanner(settings)


def get_mint_inspector(request: Request) -> SolanaMintInspector:
    settings: Settings = request.app.state.settings
    return SolanaMintInspector(settings)


def get_holder_analysis_service(request: Request) -> HolderAnalysisService:
    settings: Settings = request.app.state.settings
    return HolderAnalysisService(settings)


def get_detection_engine(request: Request) -> DetectionEngine:
    settings: Settings = request.app.state.settings
    return DetectionEngine(settings)


@router.post(
    "/scan",
    response_model=TokenScanResponse,
    summary="Scan a Solana token mint",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "CoinGecko does not support this token.",
        },
        429: {
            "model": ErrorResponse,
            "description": "CoinGecko rate limit exceeded.",
        },
        502: {
            "model": ErrorResponse,
            "description": "CoinGecko returned an upstream failure.",
        },
        503: {
            "model": ErrorResponse,
            "description": "CoinGecko authentication is unavailable.",
        },
        504: {
            "model": ErrorResponse,
            "description": "CoinGecko timed out.",
        },
    },
)
async def scan_token(
    payload: TokenScanRequest,
    scanner: Annotated[TokenScanner, Depends(get_token_scanner)],
) -> TokenScanResponse:
    """Fetch observed market and pool data for one Solana token mint."""

    try:
        return await scanner.scan(payload.mint_address)
    except WatchtowerError as error:
        headers: dict[str, str] | None = None

        if isinstance(error, CoinGeckoRateLimitError) and error.retry_after:
            headers = {"Retry-After": str(error.retry_after)}

        logger.warning(
            "Watchtower token scan failed with %s",
            error.code,
        )
        raise HTTPException(
            status_code=error.status_code,
            detail=error.message,
            headers=headers,
        ) from error


@router.post(
    "/inspect-mint",
    response_model=MintInspectionResponse,
    summary="Inspect a Solana token mint account",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Solana account was not found.",
        },
        422: {
            "model": ErrorResponse,
            "description": "Account is not a supported token mint.",
        },
        502: {
            "model": ErrorResponse,
            "description": "Solana RPC returned an upstream failure.",
        },
        504: {
            "model": ErrorResponse,
            "description": "Solana RPC timed out.",
        },
    },
)
async def inspect_mint(
    payload: MintInspectionRequest,
    inspector: Annotated[SolanaMintInspector, Depends(get_mint_inspector)],
) -> MintInspectionResponse:
    """Read mint account state without modifying on-chain data."""

    try:
        return await inspector.inspect(payload.mint_address)
    except WatchtowerError as error:
        headers: dict[str, str] | None = None
        if isinstance(error, SolanaRpcRateLimitError):
            retry_after = getattr(error, "retry_after", None)
            if retry_after is not None:
                headers = {"Retry-After": str(retry_after)}
        logger.warning(
            "Watchtower mint inspection failed with %s",
            error.code,
        )
        raise HTTPException(
            status_code=error.status_code,
            detail=error.message,
            headers=headers,
        ) from error


@router.post(
    "/holders",
    response_model=HolderAnalysisResponse,
    summary="Analyze largest token accounts and owner concentration",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Mint account was not found.",
        },
        422: {
            "model": ErrorResponse,
            "description": "Account is not a supported token mint.",
        },
        429: {
            "model": ErrorResponse,
            "description": "Solana RPC rate limit exceeded.",
        },
        502: {
            "model": ErrorResponse,
            "description": "Solana RPC returned an upstream failure.",
        },
        504: {
            "model": ErrorResponse,
            "description": "Solana RPC timed out.",
        },
    },
)
async def analyze_holders(
    payload: HolderAnalysisRequest,
    analyzer: Annotated[
        HolderAnalysisService,
        Depends(get_holder_analysis_service),
    ],
) -> HolderAnalysisResponse:
    """Analyze up to the RPC-provided largest token accounts."""

    try:
        return await analyzer.analyze(payload.mint_address)
    except WatchtowerError as error:
        headers: dict[str, str] | None = None

        if isinstance(error, SolanaRpcRateLimitError):
            retry_after = getattr(error, "retry_after", None)
            if retry_after is not None:
                headers = {"Retry-After": str(retry_after)}

        logger.warning(
            "Holder analysis failed with %s",
            error.code,
        )
        raise HTTPException(
            status_code=error.status_code,
            detail=error.message,
            headers=headers,
        ) from error


@router.post(
    "/detect",
    response_model=DetectionResponse,
    summary="Evaluate deterministic Watchtower detection rules",
)
async def detect_risks(
    payload: DetectionRequest,
    request: Request,
    engine: Annotated[DetectionEngine, Depends(get_detection_engine)],
) -> DetectionResponse:
    """Evaluate and persist existing Watchtower evidence."""

    result = await engine.evaluate(payload.mint_address)
    await run_in_threadpool(
        request.app.state.alert_repository.record_evaluation,
        result,
    )
    return result
