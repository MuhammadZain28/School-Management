import uuid
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

VoiceInteractionState = Literal[
    "idle",
    "listening",
    "recognizing",
    "matching",
    "executing",
    "awaiting_input",
    "awaiting_confirmation",
    "completed",
    "error",
]


class VoiceFormState(BaseModel):
    full_name: str = ""
    father_name: str = ""
    contact_number: str = ""
    address: str = ""
    date_of_birth: str = ""
    gender: str = ""
    admission_date: str = ""
    class_id: int | None = None
    monthly_fee: str = ""
    admission_fee: str = ""
    generate_admission_invoice: bool = True


class VoiceModuleContext(BaseModel):
    draft_invoice_id: int | None = None
    invoice_summary: str | None = None
    attendance_class_id: int | None = None
    attendance_date: str | None = None
    attendance_count: int = 0


class VoiceTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: uuid.UUID | None = None
    recognized_text: str = Field(max_length=500)
    current_route: str = "/"
    active_field: str | None = None
    form_state: VoiceFormState = Field(default_factory=VoiceFormState)
    module_context: VoiceModuleContext = Field(default_factory=VoiceModuleContext)
    stt_provider: str = "web_speech"
    stt_confidence: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    audio_ms: int | None = Field(default=None, ge=0)
    last_prompt: str | None = None


class PendingConfirmationInfo(BaseModel):
    command_id: int
    command_name: str
    action_hash: str
    summary: str


class FieldUpdateInstruction(BaseModel):
    field: str
    value: Any


class VoiceTurnResponse(BaseModel):
    session_id: uuid.UUID
    command_id: int | None = None
    state: VoiceInteractionState
    recognized_text: str
    matched_command: str | None = None
    assistant_message: str
    error_code: str | None = None
    ui_action: str | None = None
    navigate_to: str | None = None
    target_field: str | None = None
    field_update: FieldUpdateInstruction | None = None
    extra_updates: list[FieldUpdateInstruction] = Field(default_factory=list)
    pending_confirmation: PendingConfirmationInfo | None = None
    admission_result: dict[str, Any] | None = None


class VoiceConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirmation_method: Literal["button", "voice"] = "button"
    form_state: VoiceFormState | None = None
    module_context: VoiceModuleContext | None = None


class VoiceConfirmResponse(BaseModel):
    command_id: int
    command_name: str
    state: VoiceInteractionState
    assistant_message: str
    ui_action: str | None = None
    admission_result: dict[str, Any] | None = None


class VoiceCancelResponse(BaseModel):
    command_id: int
    state: VoiceInteractionState
    assistant_message: str


class VoiceSessionCloseResponse(BaseModel):
    session_id: uuid.UUID
    status: str


class VoiceCommandCatalogItem(BaseModel):
    command_name: str
    canonical_phrase: str
    aliases: list[str]
    group: str
    description: str
    requires_confirmation: bool
