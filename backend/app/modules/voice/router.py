import uuid

from fastapi import APIRouter, Depends

from app.core.deps import Actor, get_actor
from app.modules.voice import service
from app.modules.voice.schemas import (
    VoiceCancelResponse,
    VoiceCommandCatalogItem,
    VoiceConfirmRequest,
    VoiceConfirmResponse,
    VoiceSessionCloseResponse,
    VoiceTurnRequest,
    VoiceTurnResponse,
)

router = APIRouter(tags=["voice"])


@router.get("/voice/catalogue", response_model=list[VoiceCommandCatalogItem])
def get_voice_catalogue() -> list[VoiceCommandCatalogItem]:
    return service.list_command_catalogue()


@router.post("/voice/turn", response_model=VoiceTurnResponse)
def process_voice_turn(
    payload: VoiceTurnRequest,
    actor: Actor = Depends(get_actor),
) -> VoiceTurnResponse:
    return service.process_voice_turn(payload, actor)


@router.post("/voice/commands/{command_id}/confirm", response_model=VoiceConfirmResponse)
def confirm_voice_command(
    command_id: int,
    payload: VoiceConfirmRequest,
    actor: Actor = Depends(get_actor),
) -> VoiceConfirmResponse:
    return service.confirm_voice_command(command_id, payload, actor)


@router.post("/voice/commands/{command_id}/cancel", response_model=VoiceCancelResponse)
def cancel_voice_command(command_id: int) -> VoiceCancelResponse:
    return service.cancel_voice_command(command_id)


@router.post("/voice/sessions/{session_id}/close", response_model=VoiceSessionCloseResponse)
def close_voice_session(session_id: uuid.UUID) -> VoiceSessionCloseResponse:
    return service.close_voice_session(session_id)
