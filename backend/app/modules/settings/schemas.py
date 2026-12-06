from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SchoolProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=150)
    address: str = ""
    phone: str = ""
    email: str = ""
    logo_data_url: str | None = None


class InvoicePrintSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper: Literal["A4", "A5", "80mm"] = "A5"
    header_note: str = ""
    footer_note: str = "Thank you."
    copies: list[Literal["office", "student"]] = Field(
        default_factory=lambda: ["office", "student"], min_length=1, max_length=2
    )


class ReceiptPrintSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper: Literal["A4", "A5", "80mm"] = "A5"
    footer_note: str = "Payment received with thanks."


class VoiceSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    language: Literal["en"] = "en"
    command_catalog: Literal["requirements-v1"] = "requirements-v1"
    store_audio: Literal[False] = False
    store_transcripts: Literal[False] = False


class AppSettingsRead(BaseModel):
    school_profile: SchoolProfile
    school_timezone: str
    fees_default_due_days: int = Field(ge=0, le=365)
    print_invoice: InvoicePrintSettings
    print_receipt: ReceiptPrintSettings
    attendance_count_late_as_present: bool
    attendance_leave_counts_as_absence: bool
    attendance_allow_future_dates: bool
    backup_folder: str
    backup_keep_days: int = Field(ge=1, le=3650)
    voice: VoiceSettings


class AppSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    school_profile: SchoolProfile | None = None
    school_timezone: str | None = Field(default=None, min_length=1, max_length=64)
    fees_default_due_days: int | None = Field(default=None, ge=0, le=365)
    print_invoice: InvoicePrintSettings | None = None
    print_receipt: ReceiptPrintSettings | None = None
    attendance_count_late_as_present: bool | None = None
    attendance_leave_counts_as_absence: bool | None = None
    attendance_allow_future_dates: bool | None = None
    backup_folder: str | None = Field(default=None, min_length=1, max_length=500)
    backup_keep_days: int | None = Field(default=None, ge=1, le=3650)


class VoiceSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


class NumberSequenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    prefix: str
    padding: int
    next_value: int
    include_year: bool
    reset_yearly: bool
    last_year: int | None
    updated_at: datetime


class NumberSequenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prefix: str | None = Field(default=None, max_length=20)
    padding: int | None = Field(default=None, ge=1, le=12)
    include_year: bool | None = None
    reset_yearly: bool | None = None


class BackupResult(BaseModel):
    filename: str
    path: str
    size_bytes: int
    created_at: datetime
