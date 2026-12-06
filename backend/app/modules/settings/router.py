from fastapi import APIRouter, Depends

from app.core.deps import ActionContext, get_action_context
from app.modules.settings import service
from app.modules.settings.schemas import (
    AppSettingsRead,
    AppSettingsUpdate,
    BackupResult,
    NumberSequenceRead,
    NumberSequenceUpdate,
    VoiceSettings,
    VoiceSettingsUpdate,
)

router = APIRouter(tags=["settings"])


@router.get("/settings", response_model=AppSettingsRead)
def get_settings() -> AppSettingsRead:
    return service.get_settings()


@router.put("/settings", response_model=AppSettingsRead)
def update_settings(
    payload: AppSettingsUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> AppSettingsRead:
    return service.update_settings(payload, ctx)


@router.get("/settings/voice", response_model=VoiceSettings)
def get_voice_settings() -> VoiceSettings:
    return service.get_voice_settings()


@router.put("/settings/voice", response_model=VoiceSettings)
def update_voice_settings(
    payload: VoiceSettingsUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> VoiceSettings:
    return service.update_voice_settings(payload, ctx)


@router.get("/settings/number-sequences", response_model=list[NumberSequenceRead])
def list_number_sequences() -> list[NumberSequenceRead]:
    return [NumberSequenceRead.model_validate(row) for row in service.list_number_sequences()]


@router.put("/settings/number-sequences/{key}", response_model=NumberSequenceRead)
def update_number_sequence(
    key: str,
    payload: NumberSequenceUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> NumberSequenceRead:
    return NumberSequenceRead.model_validate(service.update_number_sequence(key, payload, ctx))


@router.post("/system/backup", response_model=BackupResult)
def trigger_backup(ctx: ActionContext = Depends(get_action_context)) -> BackupResult:
    return service.run_backup(ctx)
