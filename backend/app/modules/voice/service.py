import hashlib
import json
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import unit_of_work
from app.core.deps import ActionContext, Actor, write_audit_log
from app.core.errors import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.core.money import quantize_2dp
from app.modules.academic.models import SchoolClass
from app.modules.fees.service import get_invoice_detail, issue_invoice
from app.modules.reports.queries import get_dashboard, get_outstanding_report
from app.modules.settings.service import get_voice_settings
from app.modules.students.schemas import AdmissionCreateRequest
from app.modules.students.service import admit_student
from app.modules.voice.catalogue import (
    COMMAND_CATALOGUE,
    COMMANDS_BY_NAME,
    CONSEQUENTIAL_COMMANDS,
    CommandDefinition,
)
from app.modules.voice.models import VoiceCommand, VoiceSession, VoiceTurn
from app.modules.voice.schemas import (
    FieldUpdateInstruction,
    PendingConfirmationInfo,
    VoiceCancelResponse,
    VoiceCommandCatalogItem,
    VoiceConfirmRequest,
    VoiceConfirmResponse,
    VoiceFormState,
    VoiceModuleContext,
    VoiceSessionCloseResponse,
    VoiceTurnRequest,
    VoiceTurnResponse,
)

LOW_CONFIDENCE_THRESHOLD = Decimal("0.65")
COMMAND_TTL_SECONDS = 120

ADMISSION_FIELD_ORDER = (
    "full_name",
    "father_name",
    "contact_number",
    "address",
    "date_of_birth",
    "gender",
    "admission_date",
    "class_id",
    "monthly_fee",
    "admission_fee",
)

FIELD_PROMPTS: dict[str, str] = {
    "full_name": "Please say the student's full name.",
    "father_name": "Please say father's name.",
    "contact_number": "Please say the contact number.",
    "address": "Please say the address.",
    "date_of_birth": "Please say date of birth (YYYY-MM-DD or DD Month YYYY).",
    "gender": "Please say gender: male, female, or other.",
    "admission_date": "Please say admission date (YYYY-MM-DD or today).",
    "class_id": "Please say class (PlayGroup, Nursery, Prep, or Class 1 to Class 10).",
    "monthly_fee": "Please say monthly fee amount.",
    "admission_fee": "Please say admission fee amount.",
}

FIELD_TO_COMMAND_NAME: dict[str, str] = {
    "full_name": "admission.enter_student_name",
    "father_name": "admission.enter_father_name",
    "contact_number": "admission.enter_contact_number",
    "address": "admission.enter_address",
    "date_of_birth": "admission.enter_date_of_birth",
    "gender": "admission.enter_gender",
    "admission_date": "admission.enter_admission_date",
    "class_id": "admission.select_class",
    "monthly_fee": "admission.enter_monthly_fee",
    "admission_fee": "admission.enter_admission_fee",
}

WORD_TO_CLASS_SORT_ORDER: dict[str, int] = {
    "playgroup": 1,
    "play group": 1,
    "nursery": 2,
    "prep": 3,
    "1": 4,
    "one": 4,
    "first": 4,
    "2": 5,
    "two": 5,
    "second": 5,
    "3": 6,
    "three": 6,
    "third": 6,
    "4": 7,
    "four": 7,
    "fourth": 7,
    "5": 8,
    "five": 8,
    "fifth": 8,
    "6": 9,
    "six": 9,
    "sixth": 9,
    "7": 10,
    "seven": 10,
    "seventh": 10,
    "8": 11,
    "eight": 11,
    "eighth": 11,
    "9": 12,
    "nine": 12,
    "ninth": 12,
    "10": 13,
    "ten": 13,
    "tenth": 13,
}


ORDINAL_SUFFIX_RE = re.compile(r"\b(\d+)(?:st|nd|rd|th)\b", re.IGNORECASE)


def normalize_ordinal_numbers(text: str) -> str:
    """Convert spoken numeric ordinals such as 28th and 10th to digits."""
    return ORDINAL_SUFFIX_RE.sub(r"\1", text)


def normalize_phrase(text: str) -> str:
    cleaned = normalize_ordinal_numbers(text.lower()).strip()
    cleaned = cleaned.replace("'", "").replace("\u2019", "")
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def match_fixed_command(raw_text: str) -> tuple[CommandDefinition | None, str | None]:
    """Match recognized speech strictly against the fixed English command catalogue.

    Returns (command, error_code) where error_code is None on unambiguous match,
    'AMBIGUOUS_COMMAND' if multiple commands match, or 'UNKNOWN_COMMAND' otherwise.
    """
    norm = normalize_phrase(raw_text)
    if not norm:
        return None, "UNKNOWN_COMMAND"

    exact_matches = [cmd for cmd in COMMAND_CATALOGUE if norm in cmd.aliases]
    if len(exact_matches) == 1:
        return exact_matches[0], None
    if len(exact_matches) > 1:
        return None, "AMBIGUOUS_COMMAND"

    # Explicit confirmation phrase in awaiting_confirmation state is handled by caller,
    # and we never fuzzy-match arbitrary unknown speech to a registered command.
    return None, "UNKNOWN_COMMAND"


def compute_action_hash(command_name: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"command": command_name, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _strip_trailing_punctuation(raw_text: str) -> str:
    return raw_text.strip().rstrip(".,!?;:")


def _parse_date_input(raw_text: str) -> date | None:
    cleaned = _strip_trailing_punctuation(normalize_ordinal_numbers(raw_text))
    if cleaned.lower() in ("today", "todays date"):
        return clock.today()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def _parse_amount_input(raw_text: str) -> Decimal | None:
    cleaned = (
        _strip_trailing_punctuation(raw_text)
        .lower()
        .replace("rupees", "")
        .replace("rs.", "")
        .replace("rs", "")
        .replace(",", "")
        .strip()
    )
    if not re.fullmatch(r"\d+(\.\d{1,2})?", cleaned):
        return None
    try:
        val = quantize_2dp(cleaned)
        return val if val >= Decimal("0.00") else None
    except (InvalidOperation, ValueError):
        return None


def _parse_class_input(raw_text: str, db: Session) -> tuple[int | None, str | None]:
    norm = normalize_phrase(raw_text)
    norm = re.sub(r"^(select|choose)\s+", "", norm).strip()
    norm = re.sub(r"^class\s+", "", norm).strip()
    sort_order = WORD_TO_CLASS_SORT_ORDER.get(norm)
    if sort_order is None or not (1 <= sort_order <= 13):
        return (
            None,
            "Only PlayGroup, Nursery, Prep, and Classes 1 through 10 are supported. Please repeat a valid class.",
        )
    cls = db.scalar(
        select(SchoolClass).where(
            SchoolClass.sort_order == sort_order, SchoolClass.is_active.is_(True)
        )
    )
    if cls is None:
        return None, f"{raw_text.strip()} is currently inactive or missing."
    return cls.id, None


def _stage_collecting_field(
    db: Session,
    *,
    session_id: uuid.UUID,
    field_name: str,
    expires_at: datetime,
) -> VoiceCommand:
    cmd = VoiceCommand(
        session_id=session_id,
        command_name=FIELD_TO_COMMAND_NAME[field_name],
        status="collecting",
        expires_at=expires_at,
    )
    db.add(cmd)
    db.flush()
    return cmd


FIELD_LABEL_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"student\s+full\s+name", "full_name"),
    (r"student\s+name", "full_name"),
    (r"full\s+name", "full_name"),
    (r"father'?s?\s+name", "father_name"),
    (r"contact\s+number", "contact_number"),
    (r"phone\s+number", "contact_number"),
    (r"mobile\s+number", "contact_number"),
    (r"date\s+of\s+birth", "date_of_birth"),
    (r"admission\s+date", "admission_date"),
    (r"monthly\s+fee", "monthly_fee"),
    (r"admission\s+fee", "admission_fee"),
    (r"father", "father_name"),
    (r"contact", "contact_number"),
    (r"phone", "contact_number"),
    (r"mobile", "contact_number"),
    (r"address", "address"),
    (r"dob", "date_of_birth"),
    (r"gender", "gender"),
    (r"class", "class_id"),
    (r"name", "full_name"),
)

_MULTI_FIELD_RE = re.compile(
    r"(?:^|(?<=[\s,]))(?P<label>"
    + "|".join(p for p, _ in FIELD_LABEL_PATTERNS)
    + r")(?:\s*[:=\-]\s*|\s+is\s+|\s+)",
    re.IGNORECASE,
)


def _label_to_field_name(label: str) -> str | None:
    cleaned = re.sub(r"\s+", " ", label.strip().lower())
    for pattern, field_name in FIELD_LABEL_PATTERNS:
        if re.fullmatch(pattern, cleaned, re.IGNORECASE):
            return field_name
    return None


def parse_labeled_admission_fields(raw_text: str) -> list[tuple[str, str]]:
    """Deterministically parse utterances like 'name Ali father Ahmed contact 03230000000 address mirpur'.

    Only triggers when the text begins with a documented field label followed by a value.
    Returns an empty list for unlabeled speech or unrelated commands.
    """
    text = raw_text.strip()
    if not text:
        return []
    matches = list(_MULTI_FIELD_RE.finditer(text))
    if not matches or matches[0].start() != 0:
        return []

    parsed: list[tuple[str, str]] = []
    for i, match in enumerate(matches):
        field_name = _label_to_field_name(match.group("label"))
        if field_name is None:
            continue
        val_start = match.end()
        val_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        raw_val = text[val_start:val_end].strip().strip(",").strip()
        if raw_val:
            parsed.append((field_name, raw_val))
    return parsed


def _apply_labeled_fields(
    db: Session,
    *,
    vs: VoiceSession,
    payload: VoiceTurnRequest,
    labeled_pairs: list[tuple[str, str]],
    now_ts: datetime,
    expires_at: datetime,
) -> VoiceTurnResponse:
    """Validate and apply one or more labeled admission fields, then auto-advance."""
    valid_updates: list[tuple[str, Any, str]] = []
    errors: list[str] = []
    provided_fields: set[str] = set()

    for field_name, raw_val in labeled_pairs:
        parsed_val, err_msg = validate_field_value(field_name, raw_val, db)
        if err_msg is not None:
            errors.append(f"{field_name.replace('_', ' ').title()}: {err_msg}")
            continue
        display_val = str(parsed_val)
        if field_name == "class_id" and isinstance(parsed_val, int):
            cls_obj = db.get(SchoolClass, parsed_val)
            if cls_obj is not None:
                display_val = cls_obj.class_name
        valid_updates.append((field_name, parsed_val, display_val))
        provided_fields.add(field_name)

    if not valid_updates:
        _record_turns(
            db,
            session_id=vs.id,
            command_id=None,
            stt_provider=payload.stt_provider,
            stt_confidence=payload.stt_confidence,
            audio_ms=payload.audio_ms,
        )
        return VoiceTurnResponse(
            session_id=vs.id,
            state="error",
            recognized_text=payload.recognized_text,
            assistant_message=" ".join(errors) or "Could not parse any valid field values.",
            error_code="INVALID_FIELD_VALUE",
        )

    first_field, first_val, _ = valid_updates[0]
    cmd = VoiceCommand(
        session_id=vs.id,
        command_name=FIELD_TO_COMMAND_NAME[first_field],
        status="executed",
        executed_at=now_ts,
        expires_at=expires_at,
    )
    db.add(cmd)
    db.flush()

    extra_updates: list[FieldUpdateInstruction] = [
        FieldUpdateInstruction(field=fname, value=pval) for fname, pval, _ in valid_updates[1:]
    ]

    # Auto-populate class default fees if class was parsed and fees weren't explicitly spoken
    for fname, pval, _ in valid_updates:
        if fname == "class_id" and isinstance(pval, int):
            cls_obj = db.get(SchoolClass, pval)
            if cls_obj is not None:
                if "monthly_fee" not in provided_fields:
                    extra_updates.append(
                        FieldUpdateInstruction(
                            field="monthly_fee",
                            value=f"{quantize_2dp(cls_obj.monthly_fee):.2f}",
                        )
                    )
                if "admission_fee" not in provided_fields:
                    extra_updates.append(
                        FieldUpdateInstruction(
                            field="admission_fee",
                            value=f"{quantize_2dp(cls_obj.admission_fee):.2f}",
                        )
                    )

    last_field = valid_updates[-1][0]
    next_field: str | None = None
    next_cmd_id = cmd.id
    if last_field in ADMISSION_FIELD_ORDER:
        cur_idx = ADMISSION_FIELD_ORDER.index(last_field)
        if cur_idx + 1 < len(ADMISSION_FIELD_ORDER):
            next_field = ADMISSION_FIELD_ORDER[cur_idx + 1]
            next_cmd = _stage_collecting_field(
                db,
                session_id=vs.id,
                field_name=next_field,
                expires_at=expires_at,
            )
            next_cmd_id = next_cmd.id

    _record_turns(
        db,
        session_id=vs.id,
        command_id=cmd.id,
        stt_provider=payload.stt_provider,
        stt_confidence=payload.stt_confidence,
        audio_ms=payload.audio_ms,
    )

    summary_parts = [
        f"{fname.replace('_', ' ').title()}: {dval}" for fname, _, dval in valid_updates
    ]
    msg = "Filled " + ", ".join(summary_parts) + "."
    if errors:
        msg += " Needs retry — " + " ".join(errors)
    if next_field is not None:
        msg += f" Next: {FIELD_PROMPTS[next_field]}"
        return VoiceTurnResponse(
            session_id=vs.id,
            command_id=next_cmd_id,
            state="awaiting_input",
            recognized_text=payload.recognized_text,
            matched_command=cmd.command_name,
            target_field=next_field,
            field_update=FieldUpdateInstruction(field=first_field, value=first_val),
            extra_updates=extra_updates,
            assistant_message=msg,
            ui_action="set_field",
        )

    msg += " Say 'Review Admission Form' or 'Submit Admission'."
    return VoiceTurnResponse(
        session_id=vs.id,
        command_id=cmd.id,
        state="completed",
        recognized_text=payload.recognized_text,
        matched_command=cmd.command_name,
        target_field=None,
        field_update=FieldUpdateInstruction(field=first_field, value=first_val),
        extra_updates=extra_updates,
        assistant_message=msg,
        ui_action="set_field",
    )


def _get_adjacent_admission_field(current_field: str | None, step: int = 1) -> str:
    cur = current_field or ADMISSION_FIELD_ORDER[0]
    idx = ADMISSION_FIELD_ORDER.index(cur) if cur in ADMISSION_FIELD_ORDER else 0
    next_idx = min(max(idx + step, 0), len(ADMISSION_FIELD_ORDER) - 1)
    return ADMISSION_FIELD_ORDER[next_idx]


def validate_field_value(field_name: str, raw_text: str, db: Session) -> tuple[Any, str | None]:
    """Validate a spoken field value using the same constraints as the GUI form."""
    val = _strip_trailing_punctuation(raw_text)
    if field_name in ("full_name", "father_name"):
        if not val or len(val) > 150:
            return None, f"Please say a valid {field_name.replace('_', ' ')} (1 to 150 characters)."
        return val, None

    if field_name == "contact_number":
        compact = re.sub(r"[\s\-()]", "", val)
        if not re.fullmatch(r"\+?\d{7,20}", compact) or len(compact) > 30:
            return None, "Contact number appears unclear. Please repeat the digits clearly."
        # Preserve leading zeroes and optional '+' while stripping speech punctuation/spaces
        return compact, None

    if field_name == "address":
        if not val:
            return None, "Address cannot be empty. Please repeat the address."
        return val, None

    if field_name in ("date_of_birth", "admission_date"):
        parsed_date = _parse_date_input(val)
        if parsed_date is None:
            return (
                None,
                "Date was not recognized. Please repeat in YYYY-MM-DD or DD Month YYYY format.",
            )
        return parsed_date.isoformat(), None

    if field_name == "gender":
        g = val.lower()
        if g not in ("male", "female", "other"):
            return None, "Please say male, female, or other."
        return g, None

    if field_name == "class_id":
        return _parse_class_input(val, db)

    if field_name in ("monthly_fee", "admission_fee"):
        amt = _parse_amount_input(val)
        if amt is None:
            return None, "Fee amount was not recognized. Please repeat a numeric amount."
        return f"{amt:.2f}", None

    return None, "Unsupported field for voice entry."


def _build_admission_request(form: VoiceFormState) -> AdmissionCreateRequest:
    if not form.full_name.strip():
        raise DomainError(
            "VALIDATION_ERROR", "Student name is required before submitting admission."
        )
    if not form.father_name.strip():
        raise DomainError(
            "VALIDATION_ERROR", "Father's name is required before submitting admission."
        )
    if form.class_id is None:
        raise DomainError(
            "VALIDATION_ERROR", "Class (1-10) is required before submitting admission."
        )
    if not form.admission_date.strip():
        raise DomainError(
            "VALIDATION_ERROR", "Admission date is required before submitting admission."
        )

    try:
        adm_date = date.fromisoformat(form.admission_date)
    except ValueError as exc:
        raise DomainError(
            "VALIDATION_ERROR", "Invalid admission date format (expected YYYY-MM-DD)."
        ) from exc

    dob = None
    if form.date_of_birth.strip():
        try:
            dob = date.fromisoformat(form.date_of_birth)
        except ValueError as exc:
            raise DomainError(
                "VALIDATION_ERROR", "Invalid date of birth format (expected YYYY-MM-DD)."
            ) from exc

    monthly = _parse_amount_input(form.monthly_fee or "0")
    if monthly is None:
        raise DomainError("VALIDATION_ERROR", "Valid monthly fee is required.")
    admission_fee = _parse_amount_input(form.admission_fee or "0")
    if admission_fee is None:
        raise DomainError("VALIDATION_ERROR", "Valid admission fee is required.")

    gender_val: Any = form.gender.strip().lower() if form.gender.strip() else None
    if gender_val is not None and gender_val not in ("male", "female", "other"):
        raise DomainError("VALIDATION_ERROR", "Gender must be male, female, or other.")

    return AdmissionCreateRequest(
        full_name=form.full_name.strip(),
        father_name=form.father_name.strip(),
        contact_number=form.contact_number.strip() or None,
        address=form.address.strip() or None,
        date_of_birth=dob,
        gender=gender_val,
        admission_date=adm_date,
        class_id=form.class_id,
        monthly_fee=monthly,
        admission_fee=admission_fee,
        generate_admission_invoice=form.generate_admission_invoice,
    )


def _next_turn_no(db: Session, session_id: uuid.UUID) -> int:
    max_turn = db.scalar(
        select(func.max(VoiceTurn.turn_no)).where(VoiceTurn.session_id == session_id)
    )
    return int(max_turn or 0) + 1


def _record_turns(
    db: Session,
    *,
    session_id: uuid.UUID,
    command_id: int | None,
    stt_provider: str,
    stt_confidence: Decimal | None,
    audio_ms: int | None,
) -> None:
    turn_no = _next_turn_no(db, session_id)
    db.add(
        VoiceTurn(
            session_id=session_id,
            command_id=command_id,
            turn_no=turn_no,
            role="user",
            input_mode="voice",
            stt_provider=stt_provider,
            stt_confidence=stt_confidence,
            audio_ms=audio_ms,
        )
    )
    db.add(
        VoiceTurn(
            session_id=session_id,
            command_id=command_id,
            turn_no=turn_no + 1,
            role="assistant",
            input_mode=None,
        )
    )
    db.flush()


def list_command_catalogue() -> list[VoiceCommandCatalogItem]:
    return [
        VoiceCommandCatalogItem(
            command_name=c.command_name,
            canonical_phrase=c.canonical_phrase,
            aliases=list(c.aliases),
            group=c.group,
            description=c.description,
            requires_confirmation=c.requires_confirmation,
        )
        for c in COMMAND_CATALOGUE
    ]


def _get_or_create_session(db: Session, session_id: uuid.UUID | None) -> VoiceSession:
    if session_id is not None:
        vs = db.get(VoiceSession, session_id)
        if vs is not None and vs.status == "active":
            vs.last_activity_at = clock.now()
            return vs
    vs = VoiceSession(
        started_at=clock.now(),
        last_activity_at=clock.now(),
        language="en",
        status="active",
    )
    db.add(vs)
    db.flush()
    return vs


def _expire_stale_open_commands(db: Session, session_id: uuid.UUID, now_ts: datetime) -> None:
    stale = list(
        db.scalars(
            select(VoiceCommand).where(
                VoiceCommand.session_id == session_id,
                VoiceCommand.status.in_(("collecting", "awaiting_confirmation")),
                VoiceCommand.expires_at <= now_ts,
            )
        ).all()
    )
    for cmd in stale:
        cmd.status = "expired"
    if stale:
        db.flush()


def _execute_confirmed_command(
    db: Session,
    cmd: VoiceCommand,
    method: str,
    action_hash: str,
    form_state: VoiceFormState | None,
    module_context: VoiceModuleContext | None,
    actor: Actor,
) -> VoiceConfirmResponse:
    now_ts = clock.now()
    cmd.confirmed_action_hash = action_hash
    cmd.confirmation_method = method
    cmd.confirmed_at = now_ts
    cmd.status = "executing"
    db.flush()

    ctx = ActionContext(actor=actor, source="voice", voice_command_id=cmd.id)

    if cmd.command_name == "admission.submit":
        if form_state is None:
            cmd.status = "failed"
            cmd.error_code = "VALIDATION_ERROR"
            raise DomainError("VALIDATION_ERROR", "Form state is required to submit admission.")
        req = _build_admission_request(form_state)
        result = admit_student(req, ctx, session=db)
        cmd.status = "executed"
        cmd.executed_at = clock.now()
        write_audit_log(
            db,
            ctx,
            action="voice.command.execute",
            entity_type="voice_commands",
            entity_id=cmd.id,
            details={"command_name": cmd.command_name},
        )
        db.flush()
        return VoiceConfirmResponse(
            command_id=cmd.id,
            command_name=cmd.command_name,
            state="completed",
            assistant_message=f"Admission submitted successfully. Admission number is {result.student.admission_no}.",
            ui_action="admission_submitted",
            admission_result=result.model_dump(mode="json"),
        )

    if cmd.command_name == "admission.clear_form":
        cmd.status = "executed"
        cmd.executed_at = clock.now()
        write_audit_log(
            db,
            ctx,
            action="voice.command.execute",
            entity_type="voice_commands",
            entity_id=cmd.id,
            details={"command_name": cmd.command_name},
        )
        db.flush()
        return VoiceConfirmResponse(
            command_id=cmd.id,
            command_name=cmd.command_name,
            state="completed",
            assistant_message="Admission form cleared.",
            ui_action="clear_form",
        )

    if cmd.command_name == "invoice.issue":
        if module_context is None or module_context.draft_invoice_id is None:
            cmd.status = "failed"
            cmd.error_code = "VALIDATION_ERROR"
            raise DomainError("VALIDATION_ERROR", "No draft invoice is selected to issue.")
        issued = issue_invoice(module_context.draft_invoice_id, ctx, session=db)
        cmd.status = "executed"
        cmd.executed_at = clock.now()
        write_audit_log(
            db,
            ctx,
            action="voice.command.execute",
            entity_type="voice_commands",
            entity_id=cmd.id,
            details={"command_name": cmd.command_name, "invoice_id": issued.id},
        )
        db.flush()
        return VoiceConfirmResponse(
            command_id=cmd.id,
            command_name=cmd.command_name,
            state="completed",
            assistant_message=f"Invoice {issued.invoice_no} issued for Rs. {issued.total_amount}.",
            ui_action="invoice_issued",
        )

    if cmd.command_name == "attendance.save":
        cmd.status = "executed"
        cmd.executed_at = clock.now()
        write_audit_log(
            db,
            ctx,
            action="voice.command.execute",
            entity_type="voice_commands",
            entity_id=cmd.id,
            details={"command_name": cmd.command_name},
        )
        db.flush()
        return VoiceConfirmResponse(
            command_id=cmd.id,
            command_name=cmd.command_name,
            state="completed",
            assistant_message="Attendance save confirmed.",
            ui_action="save_attendance",
        )

    raise DomainError("UNSUPPORTED_COMMAND", f"Command '{cmd.command_name}' cannot be confirmed.")


def process_voice_turn(
    payload: VoiceTurnRequest,
    actor: Actor,
    session: Session | None = None,
) -> VoiceTurnResponse:
    with unit_of_work(session) as db:
        vcfg = get_voice_settings(session=db)
        if not vcfg.enabled:
            raise ForbiddenError(
                code="VOICE_DISABLED",
                message="Voice assistant is disabled in Settings. You can complete all tasks with mouse and keyboard or enable voice in Settings.",
            )

        now_ts = clock.now()
        vs = _get_or_create_session(db, payload.session_id)
        _expire_stale_open_commands(db, vs.id, now_ts)

        open_cmd = db.scalar(
            select(VoiceCommand)
            .where(
                VoiceCommand.session_id == vs.id,
                VoiceCommand.status.in_(("collecting", "awaiting_confirmation")),
            )
            .with_for_update()
        )

        # Confidence check (AT-30): never accept low-confidence speech for consequential actions or values
        if payload.stt_confidence is not None and payload.stt_confidence < LOW_CONFIDENCE_THRESHOLD:
            _record_turns(
                db,
                session_id=vs.id,
                command_id=open_cmd.id if open_cmd else None,
                stt_provider=payload.stt_provider,
                stt_confidence=payload.stt_confidence,
                audio_ms=payload.audio_ms,
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=open_cmd.id if open_cmd else None,
                state="error",
                recognized_text=payload.recognized_text,
                assistant_message="Speech recognition confidence was too low. Please repeat or edit using keyboard/mouse.",
                error_code="LOW_CONFIDENCE",
                pending_confirmation=(
                    PendingConfirmationInfo(
                        command_id=open_cmd.id,
                        command_name=open_cmd.command_name or "",
                        action_hash=open_cmd.action_hash or "",
                        summary="Please confirm or cancel the pending action.",
                    )
                    if open_cmd and open_cmd.status == "awaiting_confirmation"
                    else None
                ),
            )

        norm = normalize_phrase(payload.recognized_text)
        was_collecting_field: str | None = None

        # 1. Pending confirmation state
        if open_cmd is not None and open_cmd.status == "awaiting_confirmation":
            if norm in ("no", "cancel", "cancel current task", "cancel task", "cancel admission"):
                open_cmd.status = "cancelled"
                _record_turns(
                    db,
                    session_id=vs.id,
                    command_id=open_cmd.id,
                    stt_provider=payload.stt_provider,
                    stt_confidence=payload.stt_confidence,
                    audio_ms=payload.audio_ms,
                )
                return VoiceTurnResponse(
                    session_id=vs.id,
                    command_id=open_cmd.id,
                    state="idle",
                    recognized_text=payload.recognized_text,
                    matched_command="voice.cancel_task",
                    assistant_message="Pending action cancelled. No changes were saved.",
                    ui_action="cancelled",
                )

            if norm in ("stop listening", "stop microphone"):
                open_cmd.status = "cancelled"
                _record_turns(
                    db,
                    session_id=vs.id,
                    command_id=open_cmd.id,
                    stt_provider=payload.stt_provider,
                    stt_confidence=payload.stt_confidence,
                    audio_ms=payload.audio_ms,
                )
                return VoiceTurnResponse(
                    session_id=vs.id,
                    command_id=open_cmd.id,
                    state="idle",
                    recognized_text=payload.recognized_text,
                    matched_command="voice.stop_listening",
                    assistant_message="Listening stopped and pending confirmation cancelled.",
                    ui_action="stop_listening",
                )

            is_confirm_phrase = (
                (
                    open_cmd.command_name == "admission.submit"
                    and norm in ("confirm admission", "confirm", "yes")
                )
                or (
                    open_cmd.command_name == "admission.clear_form"
                    and norm in ("confirm clear", "confirm", "yes")
                )
                or (
                    open_cmd.command_name == "invoice.issue"
                    and norm in ("confirm issue", "confirm invoice", "confirm", "yes")
                )
                or (
                    open_cmd.command_name == "attendance.save"
                    and norm in ("confirm attendance", "confirm save", "confirm", "yes")
                )
            )
            if is_confirm_phrase:
                # Recompute hash for admission.submit to guarantee action-binding (AT-30 / invariant 14)
                if open_cmd.command_name == "admission.submit":
                    current_hash = compute_action_hash(
                        "admission.submit", payload.form_state.model_dump()
                    )
                elif open_cmd.command_name == "invoice.issue":
                    current_hash = compute_action_hash(
                        "invoice.issue",
                        {"draft_invoice_id": payload.module_context.draft_invoice_id},
                    )
                elif open_cmd.command_name == "attendance.save":
                    current_hash = compute_action_hash(
                        "attendance.save",
                        {
                            "class_id": payload.module_context.attendance_class_id,
                            "date": payload.module_context.attendance_date,
                            "count": payload.module_context.attendance_count,
                        },
                    )
                else:
                    current_hash = compute_action_hash(
                        "admission.clear_form", {"action": "clear_form"}
                    )

                if current_hash != open_cmd.action_hash:
                    open_cmd.status = "expired"
                    _record_turns(
                        db,
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        stt_provider=payload.stt_provider,
                        stt_confidence=payload.stt_confidence,
                        audio_ms=payload.audio_ms,
                    )
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        state="error",
                        recognized_text=payload.recognized_text,
                        assistant_message="Form values changed after confirmation was requested. Please submit again for a new confirmation.",
                        error_code="STALE_CONFIRMATION",
                    )

                res = _execute_confirmed_command(
                    db,
                    open_cmd,
                    method="voice",
                    action_hash=current_hash,
                    form_state=payload.form_state,
                    module_context=payload.module_context,
                    actor=actor,
                )
                _record_turns(
                    db,
                    session_id=vs.id,
                    command_id=open_cmd.id,
                    stt_provider=payload.stt_provider,
                    stt_confidence=payload.stt_confidence,
                    audio_ms=payload.audio_ms,
                )
                return VoiceTurnResponse(
                    session_id=vs.id,
                    command_id=open_cmd.id,
                    state=res.state,
                    recognized_text=payload.recognized_text,
                    matched_command=open_cmd.command_name,
                    assistant_message=res.assistant_message,
                    ui_action=res.ui_action,
                    admission_result=res.admission_result,
                )

            # Unrelated speech while confirmation is pending MUST NOT confirm or cancel silently
            _record_turns(
                db,
                session_id=vs.id,
                command_id=open_cmd.id,
                stt_provider=payload.stt_provider,
                stt_confidence=payload.stt_confidence,
                audio_ms=payload.audio_ms,
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=open_cmd.id,
                state="awaiting_confirmation",
                recognized_text=payload.recognized_text,
                assistant_message="Confirmation is still pending. Please say Confirm or Cancel.",
                error_code="CONFIRMATION_REQUIRED",
                pending_confirmation=PendingConfirmationInfo(
                    command_id=open_cmd.id,
                    command_name=open_cmd.command_name or "",
                    action_hash=open_cmd.action_hash or "",
                    summary="Please confirm or cancel the pending action.",
                ),
            )

        # 2. Collecting field value state (awaiting_input)
        if open_cmd is not None and open_cmd.status == "collecting":
            cmd_def = COMMANDS_BY_NAME.get(open_cmd.command_name or "")
            cur_field = cmd_def.target_field if cmd_def else None
            expires_at = now_ts + timedelta(seconds=COMMAND_TTL_SECONDS)

            matched_interrupt, _ = match_fixed_command(payload.recognized_text)
            if matched_interrupt is not None:
                if matched_interrupt.command_name == "form.repeat":
                    _record_turns(
                        db,
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        stt_provider=payload.stt_provider,
                        stt_confidence=payload.stt_confidence,
                        audio_ms=payload.audio_ms,
                    )
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        state="awaiting_input",
                        recognized_text=payload.recognized_text,
                        matched_command="form.repeat",
                        target_field=cur_field,
                        assistant_message=FIELD_PROMPTS.get(
                            cur_field or "", "Please repeat your value."
                        ),
                    )
                if matched_interrupt.command_name == "voice.help":
                    _record_turns(
                        db,
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        stt_provider=payload.stt_provider,
                        stt_confidence=payload.stt_confidence,
                        audio_ms=payload.audio_ms,
                    )
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        state="awaiting_input",
                        recognized_text=payload.recognized_text,
                        matched_command="voice.help",
                        target_field=cur_field,
                        assistant_message=(
                            f"Currently filling {cur_field.replace('_', ' ') if cur_field else 'field'}. "
                            "Speak or type the value, or say 'Next Field', 'Previous Field', 'Submit Admission', or 'Cancel Current Task'."
                        ),
                    )
                if matched_interrupt.command_name in (
                    "voice.stop_listening",
                    "voice.cancel_task",
                    "admission.cancel_entry",
                ):
                    open_cmd.status = "cancelled"
                    _record_turns(
                        db,
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        stt_provider=payload.stt_provider,
                        stt_confidence=payload.stt_confidence,
                        audio_ms=payload.audio_ms,
                    )
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        state="idle",
                        recognized_text=payload.recognized_text,
                        matched_command=matched_interrupt.command_name,
                        assistant_message="Current voice entry cancelled.",
                        ui_action="stop_listening"
                        if matched_interrupt.command_name == "voice.stop_listening"
                        else "cancelled",
                    )
                # Explicit command spoken while waiting for input (e.g., Next Field, Contact, Select Class Five, Submit Admission):
                # cancel the unfinished single-field command cleanly and handle the new fixed command below.
                was_collecting_field = cur_field
                open_cmd.status = "cancelled"
                db.flush()
            else:
                labeled_pairs = parse_labeled_admission_fields(payload.recognized_text)
                if labeled_pairs:
                    open_cmd.status = "cancelled"
                    db.flush()
                    return _apply_labeled_fields(
                        db,
                        vs=vs,
                        payload=payload,
                        labeled_pairs=labeled_pairs,
                        now_ts=now_ts,
                        expires_at=expires_at,
                    )
                target_field = cur_field
                if not target_field:
                    open_cmd.status = "failed"
                    open_cmd.error_code = "INVALID_STATE"
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        state="error",
                        recognized_text=payload.recognized_text,
                        assistant_message="No target field is active.",
                        error_code="INVALID_STATE",
                    )

                parsed_val, err_msg = validate_field_value(
                    target_field, payload.recognized_text, db
                )
                if err_msg is not None:
                    _record_turns(
                        db,
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        stt_provider=payload.stt_provider,
                        stt_confidence=payload.stt_confidence,
                        audio_ms=payload.audio_ms,
                    )
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        command_id=open_cmd.id,
                        state="awaiting_input",
                        recognized_text=payload.recognized_text,
                        target_field=target_field,
                        assistant_message=err_msg,
                        error_code="INVALID_FIELD_VALUE",
                    )

                open_cmd.status = "executed"
                open_cmd.executed_at = now_ts
                extra_updates: list[FieldUpdateInstruction] = []
                display_val = str(parsed_val)
                if target_field == "class_id" and isinstance(parsed_val, int):
                    cls_obj = db.get(SchoolClass, parsed_val)
                    if cls_obj is not None:
                        display_val = cls_obj.class_name
                        extra_updates = [
                            FieldUpdateInstruction(
                                field="monthly_fee",
                                value=f"{quantize_2dp(cls_obj.monthly_fee):.2f}",
                            ),
                            FieldUpdateInstruction(
                                field="admission_fee",
                                value=f"{quantize_2dp(cls_obj.admission_fee):.2f}",
                            ),
                        ]

                next_field: str | None = None
                next_cmd_id = open_cmd.id
                if target_field in ADMISSION_FIELD_ORDER:
                    cur_idx = ADMISSION_FIELD_ORDER.index(target_field)
                    if cur_idx + 1 < len(ADMISSION_FIELD_ORDER):
                        next_field = ADMISSION_FIELD_ORDER[cur_idx + 1]
                        next_cmd = _stage_collecting_field(
                            db,
                            session_id=vs.id,
                            field_name=next_field,
                            expires_at=expires_at,
                        )
                        next_cmd_id = next_cmd.id

                _record_turns(
                    db,
                    session_id=vs.id,
                    command_id=open_cmd.id,
                    stt_provider=payload.stt_provider,
                    stt_confidence=payload.stt_confidence,
                    audio_ms=payload.audio_ms,
                )

                label = target_field.replace("_", " ").title()
                if next_field is not None:
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        command_id=next_cmd_id,
                        state="awaiting_input",
                        recognized_text=payload.recognized_text,
                        matched_command=open_cmd.command_name,
                        target_field=next_field,
                        field_update=FieldUpdateInstruction(field=target_field, value=parsed_val),
                        extra_updates=extra_updates,
                        assistant_message=f"{label} entered as {display_val}. Next: {FIELD_PROMPTS[next_field]}",
                        ui_action="set_field",
                    )

                return VoiceTurnResponse(
                    session_id=vs.id,
                    command_id=open_cmd.id,
                    state="completed",
                    recognized_text=payload.recognized_text,
                    matched_command=open_cmd.command_name,
                    target_field=None,
                    field_update=FieldUpdateInstruction(field=target_field, value=parsed_val),
                    extra_updates=extra_updates,
                    assistant_message=(
                        f"{label} entered as {display_val}. All admission fields complete. "
                        "Say 'Review Admission Form' or 'Submit Admission'."
                    ),
                    ui_action="set_field",
                )

        # 3. Idle state -> check stale confirmation phrases, then match fixed command catalogue
        if norm in (
            "confirm admission",
            "confirm",
            "confirm clear",
            "confirm issue",
            "confirm attendance",
        ):
            _record_turns(
                db,
                session_id=vs.id,
                command_id=None,
                stt_provider=payload.stt_provider,
                stt_confidence=payload.stt_confidence,
                audio_ms=payload.audio_ms,
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                state="error",
                recognized_text=payload.recognized_text,
                assistant_message="There is no pending action waiting for confirmation.",
                error_code="NO_PENDING_CONFIRMATION",
            )

        matched, err_code = match_fixed_command(payload.recognized_text)
        if matched is None:
            # 1. Deterministic labeled single/multi-field entry (e.g., "name Ali father Ahmed contact 03230000000 address mirpur" or "name ahmed")
            if err_code == "UNKNOWN_COMMAND":
                labeled_pairs = parse_labeled_admission_fields(payload.recognized_text)
                if labeled_pairs:
                    expires_at = now_ts + timedelta(seconds=COMMAND_TTL_SECONDS)
                    return _apply_labeled_fields(
                        db,
                        vs=vs,
                        payload=payload,
                        labeled_pairs=labeled_pairs,
                        now_ts=now_ts,
                        expires_at=expires_at,
                    )

            # 2. If the operator has an admission field explicitly focused/selected (e.g., clicked into
            # Contact Number or returned after a collecting command expired), accept valid field values
            # scoped strictly to that active field and auto-advance to the next input.
            if (
                err_code == "UNKNOWN_COMMAND"
                and payload.active_field in ADMISSION_FIELD_ORDER
                and payload.current_route == "/students/new"
            ):
                active_field = payload.active_field
                parsed_val, val_err = validate_field_value(
                    active_field, payload.recognized_text, db
                )
                if val_err is None:
                    expires_at = now_ts + timedelta(seconds=COMMAND_TTL_SECONDS)
                    cmd = VoiceCommand(
                        session_id=vs.id,
                        command_name=FIELD_TO_COMMAND_NAME[active_field],
                        status="executed",
                        executed_at=now_ts,
                        expires_at=expires_at,
                    )
                    db.add(cmd)
                    db.flush()
                    extra_updates: list[FieldUpdateInstruction] = []
                    display_val = str(parsed_val)
                    if active_field == "class_id" and isinstance(parsed_val, int):
                        cls_obj = db.get(SchoolClass, parsed_val)
                        if cls_obj is not None:
                            display_val = cls_obj.class_name
                            extra_updates = [
                                FieldUpdateInstruction(
                                    field="monthly_fee",
                                    value=f"{quantize_2dp(cls_obj.monthly_fee):.2f}",
                                ),
                                FieldUpdateInstruction(
                                    field="admission_fee",
                                    value=f"{quantize_2dp(cls_obj.admission_fee):.2f}",
                                ),
                            ]
                    cur_idx = ADMISSION_FIELD_ORDER.index(active_field)
                    next_field = (
                        ADMISSION_FIELD_ORDER[cur_idx + 1]
                        if cur_idx + 1 < len(ADMISSION_FIELD_ORDER)
                        else None
                    )
                    next_cmd_id = cmd.id
                    if next_field is not None:
                        next_cmd = _stage_collecting_field(
                            db,
                            session_id=vs.id,
                            field_name=next_field,
                            expires_at=expires_at,
                        )
                        next_cmd_id = next_cmd.id
                    _record_turns(
                        db,
                        session_id=vs.id,
                        command_id=cmd.id,
                        stt_provider=payload.stt_provider,
                        stt_confidence=payload.stt_confidence,
                        audio_ms=payload.audio_ms,
                    )
                    label = active_field.replace("_", " ").title()
                    if next_field is not None:
                        return VoiceTurnResponse(
                            session_id=vs.id,
                            command_id=next_cmd_id,
                            state="awaiting_input",
                            recognized_text=payload.recognized_text,
                            matched_command=cmd.command_name,
                            target_field=next_field,
                            field_update=FieldUpdateInstruction(
                                field=active_field, value=parsed_val
                            ),
                            extra_updates=extra_updates,
                            assistant_message=f"{label} entered as {display_val}. Next: {FIELD_PROMPTS[next_field]}",
                            ui_action="set_field",
                        )
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        command_id=cmd.id,
                        state="completed",
                        recognized_text=payload.recognized_text,
                        matched_command=cmd.command_name,
                        target_field=None,
                        field_update=FieldUpdateInstruction(field=active_field, value=parsed_val),
                        extra_updates=extra_updates,
                        assistant_message=(
                            f"{label} entered as {display_val}. All admission fields complete. "
                            "Say 'Review Admission Form' or 'Submit Admission'."
                        ),
                        ui_action="set_field",
                    )

            _record_turns(
                db,
                session_id=vs.id,
                command_id=None,
                stt_provider=payload.stt_provider,
                stt_confidence=payload.stt_confidence,
                audio_ms=payload.audio_ms,
            )
            msg = (
                "Multiple commands matched. Please repeat more clearly."
                if err_code == "AMBIGUOUS_COMMAND"
                else "Command not recognized. Say 'Help' to see supported English commands."
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                state="error",
                recognized_text=payload.recognized_text,
                assistant_message=msg,
                error_code=err_code,
            )

        # Guard: if an unconfirmed command is somehow marked consequential, require confirmation
        expires_at = now_ts + timedelta(seconds=COMMAND_TTL_SECONDS)

        # A. Navigation
        if matched.group == "navigation":
            cmd = VoiceCommand(
                session_id=vs.id,
                command_name=matched.command_name,
                status="executed",
                executed_at=now_ts,
                expires_at=expires_at,
            )
            db.add(cmd)
            db.flush()
            _record_turns(
                db,
                session_id=vs.id,
                command_id=cmd.id,
                stt_provider=payload.stt_provider,
                stt_confidence=payload.stt_confidence,
                audio_ms=payload.audio_ms,
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message=f"{matched.description} opened.",
                ui_action="navigate",
                navigate_to=matched.route,
            )

        # B. Class selection (PlayGroup, Nursery, Prep, 1-10)
        if matched.group == "class" and matched.class_sort_order is not None:
            cls = db.scalar(
                select(SchoolClass).where(
                    SchoolClass.sort_order == matched.class_sort_order,
                    SchoolClass.is_active.is_(True),
                )
            )
            if cls is None:
                return VoiceTurnResponse(
                    session_id=vs.id,
                    state="error",
                    recognized_text=payload.recognized_text,
                    assistant_message="Selected class was not found or is inactive.",
                    error_code="NOT_FOUND",
                )
            cmd = VoiceCommand(
                session_id=vs.id,
                command_name=matched.command_name,
                status="executed",
                executed_at=now_ts,
                expires_at=expires_at,
            )
            db.add(cmd)
            db.flush()
            _record_turns(
                db,
                session_id=vs.id,
                command_id=cmd.id,
                stt_provider=payload.stt_provider,
                stt_confidence=payload.stt_confidence,
                audio_ms=payload.audio_ms,
            )
            extras = [
                FieldUpdateInstruction(
                    field="monthly_fee", value=f"{quantize_2dp(cls.monthly_fee):.2f}"
                ),
                FieldUpdateInstruction(
                    field="admission_fee", value=f"{quantize_2dp(cls.admission_fee):.2f}"
                ),
            ]
            if was_collecting_field == "class_id":
                next_cmd = _stage_collecting_field(
                    db,
                    session_id=vs.id,
                    field_name="monthly_fee",
                    expires_at=expires_at,
                )
                return VoiceTurnResponse(
                    session_id=vs.id,
                    command_id=next_cmd.id,
                    state="awaiting_input",
                    recognized_text=payload.recognized_text,
                    matched_command=matched.command_name,
                    target_field="monthly_fee",
                    field_update=FieldUpdateInstruction(field="class_id", value=cls.id),
                    extra_updates=extras,
                    assistant_message=f"Selected {cls.class_name}. Next: {FIELD_PROMPTS['monthly_fee']}",
                    ui_action="set_field",
                )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                field_update=FieldUpdateInstruction(field="class_id", value=cls.id),
                extra_updates=extras,
                assistant_message=f"Selected {cls.class_name}.",
                ui_action="set_field",
            )

        # C. Field-entry commands -> move to awaiting_input
        if matched.target_field is not None:
            cmd = VoiceCommand(
                session_id=vs.id,
                command_name=matched.command_name,
                status="collecting",
                expires_at=expires_at,
            )
            db.add(cmd)
            db.flush()
            _record_turns(
                db,
                session_id=vs.id,
                command_id=cmd.id,
                stt_provider=payload.stt_provider,
                stt_confidence=payload.stt_confidence,
                audio_ms=payload.audio_ms,
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="awaiting_input",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                target_field=matched.target_field,
                assistant_message=FIELD_PROMPTS[matched.target_field],
                ui_action="focus_field",
            )

        # D. Consequential commands requiring explicit confirmation
        if matched.command_name in CONSEQUENTIAL_COMMANDS or matched.requires_confirmation:
            if matched.command_name == "admission.submit":
                try:
                    _build_admission_request(payload.form_state)
                except DomainError as exc:
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        state="error",
                        recognized_text=payload.recognized_text,
                        matched_command=matched.command_name,
                        assistant_message=exc.message,
                        error_code=exc.code,
                    )
                action_hash = compute_action_hash(
                    "admission.submit", payload.form_state.model_dump()
                )
                summary = (
                    f"Submit admission for {payload.form_state.full_name.strip()} "
                    f"(Father: {payload.form_state.father_name.strip()})"
                )
            elif matched.command_name == "invoice.issue":
                draft_id = payload.module_context.draft_invoice_id
                if draft_id is None:
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        state="error",
                        recognized_text=payload.recognized_text,
                        matched_command=matched.command_name,
                        assistant_message="Save or select a draft invoice first before issuing.",
                        error_code="VALIDATION_ERROR",
                    )
                inv = get_invoice_detail(draft_id, session=db)
                if inv.status != "draft":
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        state="error",
                        recognized_text=payload.recognized_text,
                        matched_command=matched.command_name,
                        assistant_message=f"Invoice {inv.invoice_no} is already {inv.status}.",
                        error_code="INVOICE_IMMUTABLE",
                    )
                action_hash = compute_action_hash("invoice.issue", {"draft_invoice_id": draft_id})
                summary = f"Issue invoice {inv.invoice_no} for {inv.student_name} (Rs. {inv.total_amount})"
            elif matched.command_name == "attendance.save":
                if payload.module_context.attendance_count <= 0:
                    return VoiceTurnResponse(
                        session_id=vs.id,
                        state="error",
                        recognized_text=payload.recognized_text,
                        matched_command=matched.command_name,
                        assistant_message="Open a class or teacher attendance roster first before saving.",
                        error_code="VALIDATION_ERROR",
                    )
                action_hash = compute_action_hash(
                    "attendance.save",
                    {
                        "class_id": payload.module_context.attendance_class_id,
                        "date": payload.module_context.attendance_date,
                        "count": payload.module_context.attendance_count,
                    },
                )
                summary = f"Save {payload.module_context.attendance_count} attendance record(s) for {payload.module_context.attendance_date or 'today'}"
            else:
                action_hash = compute_action_hash(matched.command_name, {"action": "clear_form"})
                summary = "Clear all fields on the admission form?"

            cmd = VoiceCommand(
                session_id=vs.id,
                command_name=matched.command_name,
                status="awaiting_confirmation",
                action_hash=action_hash,
                expires_at=expires_at,
            )
            db.add(cmd)
            db.flush()
            _record_turns(
                db,
                session_id=vs.id,
                command_id=cmd.id,
                stt_provider=payload.stt_provider,
                stt_confidence=payload.stt_confidence,
                audio_ms=payload.audio_ms,
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="awaiting_confirmation",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message=f"{summary} Say Confirm or Cancel.",
                pending_confirmation=PendingConfirmationInfo(
                    command_id=cmd.id,
                    command_name=matched.command_name,
                    action_hash=action_hash,
                    summary=summary,
                ),
            )

        # E. Non-consequential admission / form / general controls
        if matched.command_name == "admission.confirm":
            return VoiceTurnResponse(
                session_id=vs.id,
                state="error",
                recognized_text=payload.recognized_text,
                assistant_message="There is no pending admission waiting for confirmation.",
                error_code="NO_PENDING_CONFIRMATION",
            )

        cmd = VoiceCommand(
            session_id=vs.id,
            command_name=matched.command_name,
            status="executed",
            executed_at=now_ts,
            expires_at=expires_at,
        )
        db.add(cmd)
        db.flush()
        _record_turns(
            db,
            session_id=vs.id,
            command_id=cmd.id,
            stt_provider=payload.stt_provider,
            stt_confidence=payload.stt_confidence,
            audio_ms=payload.audio_ms,
        )

        if matched.command_name == "admission.start_new":
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message="New admission form started. Say the field you want to fill.",
                ui_action="start_new_admission",
                navigate_to="/students/new",
            )
        if matched.command_name == "admission.enable_fee_invoice":
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                field_update=FieldUpdateInstruction(field="generate_admission_invoice", value=True),
                assistant_message="Admission fee invoice generation enabled.",
                ui_action="set_field",
            )
        if matched.command_name == "admission.disable_fee_invoice":
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                field_update=FieldUpdateInstruction(
                    field="generate_admission_invoice", value=False
                ),
                assistant_message="Admission fee invoice generation disabled.",
                ui_action="set_field",
            )
        if matched.command_name in ("admission.review_form", "form.read_current"):
            f = payload.form_state
            summary_txt = (
                f"Student: {f.full_name or 'empty'}, Father: {f.father_name or 'empty'}, "
                f"Contact: {f.contact_number or 'empty'}, Monthly Fee: {f.monthly_fee or '0'}, "
                f"Admission Fee: {f.admission_fee or '0'}, Invoice: {'enabled' if f.generate_admission_invoice else 'disabled'}."
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message=summary_txt,
                ui_action="review_form",
            )
        if matched.command_name in ("form.next_field", "form.previous_field"):
            if payload.current_route != "/students/new":
                return VoiceTurnResponse(
                    session_id=vs.id,
                    command_id=cmd.id,
                    state="error",
                    recognized_text=payload.recognized_text,
                    matched_command=matched.command_name,
                    assistant_message="Open the Student Admission page before moving between fields.",
                    error_code="FIELD_NAVIGATION_UNAVAILABLE",
                )
            cur = was_collecting_field or payload.active_field or ADMISSION_FIELD_ORDER[0]
            step = 1 if matched.command_name == "form.next_field" else -1
            next_field = _get_adjacent_admission_field(cur, step)
            next_cmd = _stage_collecting_field(
                db,
                session_id=vs.id,
                field_name=next_field,
                expires_at=expires_at,
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=next_cmd.id,
                state="awaiting_input",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                target_field=next_field,
                assistant_message=f"Moved to {next_field.replace('_', ' ')}. {FIELD_PROMPTS[next_field]}",
                ui_action="focus_field",
            )
        if matched.command_name == "form.correct_current_field":
            cur = payload.active_field or "full_name"
            if cur not in FIELD_PROMPTS:
                cur = "full_name"
            # Switch command to collecting for the active field
            cmd.status = "collecting"
            cmd.executed_at = None
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="awaiting_input",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                target_field=cur,
                assistant_message=FIELD_PROMPTS[cur],
                ui_action="focus_field",
            )
        if matched.command_name == "form.clear_current_field":
            cur = payload.active_field or "full_name"
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                field_update=FieldUpdateInstruction(field=cur, value=""),
                assistant_message=f"Cleared {cur.replace('_', ' ')}.",
                ui_action="clear_field",
            )
        if matched.command_name == "form.repeat":
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message=payload.last_prompt or "Ready for a voice command.",
                ui_action="repeat",
            )
        if matched.command_name == "voice.help":
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message=(
                    "Say navigation commands like 'Open Student Admission Page', "
                    "field commands like 'Enter Student Name', 'Select Class Five', "
                    "'Review Admission Form', 'Submit Admission', 'Start Student Attendance', or 'Show Outstanding Fees'."
                ),
                ui_action="help",
            )
        if matched.command_name == "attendance.start_student":
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message="Student attendance opened. Choose a class and date or say 'Mark All Present'.",
                ui_action="navigate",
                navigate_to="/attendance/students",
            )
        if matched.command_name == "attendance.mark_all_present":
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message="Marked visible roster Present. Say 'Save Attendance' to confirm saving.",
                ui_action="mark_all_present",
            )
        if matched.command_name == "invoice.review_current":
            summary_txt = payload.module_context.invoice_summary or (
                "Open an invoice draft on the Fees page to review its lines and total."
            )
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message=summary_txt,
                ui_action="review_invoice",
            )
        if matched.command_name == "reports.today_attendance_summary":
            dash = get_dashboard(session=db)
            sa = dash.today_student_attendance
            ta = dash.today_teacher_attendance
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message=(
                    f"Today's attendance: Students {sa.present} present, {sa.absent} absent, {sa.late} late of {sa.total_marked} marked. "
                    f"Teachers {ta.present} present of {ta.total_marked} marked."
                ),
                ui_action="navigate",
                navigate_to="/reports",
            )
        if matched.command_name == "reports.outstanding_fees":
            rep = get_outstanding_report(session=db)
            return VoiceTurnResponse(
                session_id=vs.id,
                command_id=cmd.id,
                state="completed",
                recognized_text=payload.recognized_text,
                matched_command=matched.command_name,
                assistant_message=f"Outstanding issued invoices: {rep.total_count} totaling Rs. {rep.total_outstanding}.",
                ui_action="navigate",
                navigate_to="/reports?tab=outstanding",
            )

        return VoiceTurnResponse(
            session_id=vs.id,
            command_id=cmd.id,
            state="idle",
            recognized_text=payload.recognized_text,
            matched_command=matched.command_name,
            assistant_message=matched.description,
            ui_action=matched.command_name,
        )


def confirm_voice_command(
    command_id: int,
    payload: VoiceConfirmRequest,
    actor: Actor,
    session: Session | None = None,
) -> VoiceConfirmResponse:
    with unit_of_work(session) as db:
        cmd = db.scalar(select(VoiceCommand).where(VoiceCommand.id == command_id).with_for_update())
        if cmd is None:
            raise NotFoundError(f"Voice command {command_id} not found.")
        if cmd.status != "awaiting_confirmation":
            raise ConflictError(
                code="INVALID_STATUS_TRANSITION",
                message=f"Voice command is not awaiting confirmation (status: '{cmd.status}').",
            )
        if cmd.expires_at <= clock.now():
            cmd.status = "expired"
            raise DomainError(
                code="CONFIRMATION_EXPIRED",
                message="Pending confirmation has expired. Please request the action again.",
            )
        if cmd.action_hash != payload.action_hash:
            raise ConflictError(
                code="STALE_CONFIRMATION",
                message="Confirmation hash does not match the pending action.",
            )
        if cmd.command_name == "admission.submit" and payload.form_state is not None:
            recomputed = compute_action_hash("admission.submit", payload.form_state.model_dump())
            if recomputed != cmd.action_hash:
                cmd.status = "expired"
                raise ConflictError(
                    code="STALE_CONFIRMATION",
                    message="Form values changed after confirmation was requested.",
                )
        return _execute_confirmed_command(
            db,
            cmd,
            method=payload.confirmation_method,
            action_hash=payload.action_hash,
            form_state=payload.form_state,
            module_context=payload.module_context,
            actor=actor,
        )


def cancel_voice_command(command_id: int, session: Session | None = None) -> VoiceCancelResponse:
    with unit_of_work(session) as db:
        cmd = db.scalar(select(VoiceCommand).where(VoiceCommand.id == command_id).with_for_update())
        if cmd is None:
            raise NotFoundError(f"Voice command {command_id} not found.")
        if cmd.status in ("collecting", "awaiting_confirmation"):
            cmd.status = "cancelled"
        return VoiceCancelResponse(
            command_id=cmd.id,
            state="idle",
            assistant_message="Voice command cancelled. No changes were made.",
        )


def close_voice_session(
    session_id: uuid.UUID, session: Session | None = None
) -> VoiceSessionCloseResponse:
    with unit_of_work(session) as db:
        vs = db.get(VoiceSession, session_id)
        if vs is None:
            raise NotFoundError(f"Voice session {session_id} not found.")
        vs.status = "closed"
        vs.ended_at = clock.now()
        open_cmds = list(
            db.scalars(
                select(VoiceCommand).where(
                    VoiceCommand.session_id == vs.id,
                    VoiceCommand.status.in_(("collecting", "awaiting_confirmation")),
                )
            ).all()
        )
        for cmd in open_cmds:
            cmd.status = "cancelled"
        return VoiceSessionCloseResponse(session_id=vs.id, status=vs.status)
