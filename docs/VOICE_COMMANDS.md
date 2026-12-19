# Voice Assistant Command Reference

The School Management System includes a **fixed-command English Voice Assistant** for hands-free navigation, structured Student Admission entry, and approved module workflows. It is strictly rule-based and never uses open-ended conversational AI or implicit form submission.

---

## 1. Core Guarantees & Privacy Rules

- **Fixed English command catalogue only:** Only documented canonical phrases and their explicit aliases in [`backend/app/modules/voice/catalogue.py`](../backend/app/modules/voice/catalogue.py) are accepted.
- **No open-ended guessing:** Unknown or ambiguous phrases perform no action and ask the operator to repeat or use mouse and keyboard.
- **Scoped field entry:** Spoken field values are written only to the active or explicitly requested field and run through the exact same validation rules as manual typing. Invalid or low-confidence values ask for clarification instead of guessing.
- **Automatic field progression:** After a valid spoken value is accepted, the assistant advances to the next admission field and focuses it. `Next Field` and `Previous Field` (or `Next` / `Back`) move explicitly without wrapping past the first or final field.
- **Explicit confirmation required for consequential actions:** Voice never submits records or performs destructive/financial actions automatically. Consequential commands compute a server-side 64-character SHA-256 `action_hash` bound to the exact pending action and state (`awaiting_confirmation`). Confirming (`Confirm Action` button or `"Confirm"`) executes only that unchanged action; cancelling (`Cancel` / `"No"`) discards it with zero side effects.
- **Microphone privacy:** Capture starts **only** when the user clicks **Voice Assistant** -> **Start Listening** (or taps mic toggle). The panel shows a visible `Listening` badge, supports immediate **Stop Listening**, never listens continuously in the background, and stores **no audio** or raw transcript history (`store_audio: false`, `store_transcripts: false`).
- **Full GUI fallback:** Every page, form, and button remains completely usable with mouse and keyboard if speech recognition is unavailable, denied, or turned off in **Settings**.

---

## 2. Interaction States

| State | Meaning |
| :--- | :--- |
| `idle` | Waiting for operator activation or a manual command. |
| `listening` | Microphone active after explicit **Start Listening** click. |
| `recognizing` | Processing browser speech result. |
| `matching` | Validating recognized English text against the fixed catalogue. |
| `awaiting_input` | A field prompt is active (e.g., *Student Full Name*, *Monthly Fee*); next spoken text populates only that target field. |
| `awaiting_confirmation` | A consequential action is staged with an `action_hash` summary awaiting **Confirm Action** or **Cancel**. |
| `completed` | Command or confirmed action finished. |
| `error` | Recognition failure, invalid field value, ambiguity, or domain validation error shown clearly. |

---

## 3. Fixed English Command Catalogue

### A. Navigation Commands

| Command ID | Canonical Phrase | Supported Aliases | Target Route |
| :--- | :--- | :--- | :--- |
| `navigation.dashboard` | `Open Dashboard` | `open dashboard`, `go to dashboard`, `show dashboard` | `/` |
| `navigation.student_admission` | `Open Student Admission Page` | `open student admission page`, `open admission page`, `go to student admission` | `/students/new` |
| `navigation.students` | `Open Students Page` | `open students page`, `open student list`, `go to students page` | `/students` |
| `navigation.fee_management` | `Open Fee Management Page` | `open fee management page`, `open fees page`, `go to fee management` | `/fees` |
| `navigation.create_invoice` | `Open Create Invoice Page` | `open create invoice page`, `open invoice creation page`, `open new invoice page` | `/fees/invoices/new` |
| `navigation.books` | `Open Books Page` | `open books page`, `open book management page`, `go to books page` | `/books` |
| `navigation.teachers` | `Open Teachers Page` | `open teachers page`, `open teacher management page`, `go to teachers page` | `/teachers` |
| `navigation.student_attendance` | `Open Student Attendance Page` | `open student attendance page`, `go to student attendance` | `/attendance/students` |
| `navigation.teacher_attendance` | `Open Teacher Attendance Page` | `open teacher attendance page`, `go to teacher attendance` | `/attendance/teachers` |
| `navigation.classes` | `Open Classes Page` | `open classes page`, `go to classes page`, `open class management page` | `/classes` |
| `navigation.academic_years` | `Open Academic Years Page` | `open academic years page`, `go to academic years page` | `/academic-years` |
| `navigation.reports` | `Open Reports Page` | `open reports page`, `go to reports page` | `/reports` |
| `navigation.settings` | `Open Settings Page` | `open settings page`, `go to settings page` | `/settings` |

---

### B. Student Admission Form Commands

Short field names (`Name`, `Father`, `Contact`, `Address`, `DOB`, `Gender`, `Admission Date`, `Class`, `Monthly Fee`, `Admission Fee`) are supported alongside the full phrases. You can also speak **combined single- or multi-field utterances** such as:

- `"name ahmed"` → sets `full_name` and advances to `father_name`
- `"name Ali father Ahmed contact 03230000000 address mirpur"` → fills all four fields at once and advances to `date_of_birth`
- `"name Sara class five monthly fee 2500"` → sets name, class (keeping your spoken monthly fee), and fills default admission fee

| Command ID | Canonical Phrase | Supported Aliases | Target Field / Behavior | Confirmation |
| :--- | :--- | :--- | :--- | :--- |
| `admission.start_new` | `Start New Admission` | `start new admission`, `new admission form` | Clears draft state cleanly & opens new admission workflow | No |
| `admission.enter_student_name` | `Name` | `name`, `full name`, `student name`, `enter name`, `enter student name`, `fill student name` | Sets active field to `full_name` (`awaiting_input`) | No |
| `admission.enter_father_name` | `Father` | `father`, `fathers name`, `father name`, `enter father`, `enter fathers name`, `enter father name` | Sets active field to `father_name` (`awaiting_input`) | No |
| `admission.enter_contact_number` | `Contact` | `contact`, `phone`, `mobile`, `number`, `contact number`, `phone number`, `enter contact`, `enter contact number`, `enter phone number` | Sets active field to `contact_number` (`awaiting_input`, strips trailing speech punctuation) | No |
| `admission.enter_address` | `Address` | `address`, `enter address`, `fill address` | Sets active field to `address` (`awaiting_input`) | No |
| `admission.enter_date_of_birth` | `Date of Birth` | `dob`, `date of birth`, `enter dob`, `enter date of birth` | Sets active field to `date_of_birth` (supports ISO `YYYY-MM-DD` and common English dates) | No |
| `admission.enter_gender` | `Gender` | `gender`, `enter gender`, `select gender` | Sets active field to `gender` (`male`, `female`, `other`) | No |
| `admission.enter_admission_date` | `Admission Date` | `admission date`, `enter admission date` | Sets active field to `admission_date` | No |
| `admission.select_class` | `Class` | `class`, `select class`, `enter class`, `choose class` | Prompts for a supported class (`PlayGroup`, `Nursery`, `Prep`, `Class 1`–`10`) | No |
| `admission.enter_monthly_fee` | `Monthly Fee` | `monthly fee`, `enter monthly fee` | Sets active field to `monthly_fee` (validated non-negative decimal) | No |
| `admission.enter_admission_fee` | `Admission Fee` | `admission fee`, `enter admission fee` | Sets active field to `admission_fee` (validated non-negative decimal) | No |
| `admission.enable_fee_invoice` | `Enable Admission Fee Invoice` | `enable admission fee invoice`, `enable admission invoice` | Sets `generate_admission_invoice = true` | No |
| `admission.disable_fee_invoice` | `Disable Admission Fee Invoice` | `disable admission fee invoice`, `disable admission invoice` | Sets `generate_admission_invoice = false` | No |
| `admission.review_form` | `Review Admission Form` | `review admission form`, `review admission` | Summarizes entered admission fields | No |
| `admission.clear_form` | `Clear Admission Form` | `clear admission form`, `reset admission form` | Requests confirmation before resetting the form | **Yes** |
| `admission.save_draft` | `Save Admission Draft` | `save admission draft`, `save draft` | Saves draft state in the active session | No |
| `admission.submit` | `Submit Admission` | `submit admission`, `save admission` | Validates required fields & stages atomic admission confirmation | **Yes** |
| `admission.cancel_entry` | `Cancel Admission` | `cancel admission` | Cancels the active admission voice task | No |

---

### C. Direct Class Selection Commands

Saying any of these commands sets `class_id` on the Admission form and auto-populates that class's configured default `monthly_fee` and `admission_fee` from the database (`extra_updates`).

| Command ID | Canonical Phrase | Aliases | Mapped Sort Order |
| :--- | :--- | :--- | :--- |
| `class.select_playgroup` | `Select PlayGroup` | `select playgroup`, `select play group`, `playgroup`, `play group` | 1 (`PlayGroup`) |
| `class.select_nursery` | `Select Nursery` | `select nursery`, `nursery` | 2 (`Nursery`) |
| `class.select_prep` | `Select Prep` | `select prep`, `prep` | 3 (`Prep`) |
| `class.select_1` | `Select Class One` | `select class one`, `select class 1`, `class one` | 4 (`Class 1`) |
| `class.select_2` | `Select Class Two` | `select class two`, `select class 2`, `class two` | 5 (`Class 2`) |
| `class.select_3` | `Select Class Three` | `select class three`, `select class 3`, `class three` | 6 (`Class 3`) |
| `class.select_4` | `Select Class Four` | `select class four`, `select class 4`, `class four` | 7 (`Class 4`) |
| `class.select_5` | `Select Class Five` | `select class five`, `select class 5`, `class five` | 8 (`Class 5`) |
| `class.select_6` | `Select Class Six` | `select class six`, `select class 6`, `class six` | 9 (`Class 6`) |
| `class.select_7` | `Select Class Seven` | `select class seven`, `select class 7`, `class seven` | 10 (`Class 7`) |
| `class.select_8` | `Select Class Eight` | `select class eight`, `select class 8`, `class eight` | 11 (`Class 8`) |
| `class.select_9` | `Select Class Nine` | `select class nine`, `select class 9`, `class nine` | 12 (`Class 9`) |
| `class.select_10` | `Select Class Ten` | `select class ten`, `select class 10`, `class ten` | 13 (`Class 10`) |

---

### D. General Form & Session Control Commands

| Command ID | Canonical Phrase | Supported Aliases | Behavior |
| :--- | :--- | :--- | :--- |
| `form.next_field` | `Next Field` | `next field`, `go to next field`, `next`, `go next`, `move next` | Moves focus to the next supported admission field; stops at the final field |
| `form.previous_field` | `Previous Field` | `previous field`, `go to previous field`, `previous`, `back`, `go back`, `move back` | Moves focus to the previous supported admission field; stops at the first field |
| `form.repeat` | `Repeat That` | `repeat that`, `repeat` | Repeats the active assistant prompt or confirmation summary |
| `form.read_current` | `Read Current Form` | `read current form`, `read form` | Reads back filled field values from the current form |
| `form.correct_current_field` | `Correct Current Field` | `correct current field` | Prompts for a replacement value for the currently active field |
| `form.clear_current_field` | `Clear Current Field` | `clear current field` | Clears only the currently active field |
| `voice.stop_listening` | `Stop Listening` | `stop listening`, `stop microphone` | Immediately stops microphone capture |
| `voice.cancel_task` | `Cancel Current Task` | `cancel current task`, `cancel task` | Cancels any active input prompt or pending confirmation |
| `voice.help` | `Help` | `help`, `show help`, `what can i say` | Lists documented commands for the active context |

---

### E. Module Commands (Attendance, Fees, Reports)

| Command ID | Canonical Phrase | Supported Aliases | Module | Behavior | Confirmation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `attendance.start_student` | `Start Student Attendance` | `start student attendance` | Attendance | Opens `/attendance/students` for marking student attendance | No |
| `attendance.mark_all_present` | `Mark All Present` | `mark all present` | Attendance | Marks the visible roster Present in the UI, then stages confirmation before saving | Stages `attendance.save` (**Yes** to save) |
| `attendance.save` | `Save Attendance` | `save attendance`, `submit attendance` | Attendance | Stages explicit confirmation to save attendance for the selected class/date | **Yes** |
| `invoice.review_current` | `Review Current Invoice` | `review current invoice`, `read current invoice` | Fees | Reads back the active draft invoice summary and total | No |
| `invoice.issue` | `Issue Current Invoice` | `issue current invoice`, `issue invoice` | Fees | Stages explicit confirmation to issue the active draft invoice (`POST /api/v1/invoices/{id}/issue`) | **Yes** |
| `reports.today_attendance_summary` | `Show Today's Attendance Summary` | `show todays attendance summary`, `show today attendance summary`, `todays attendance summary` | Reports | Queries today's student and teacher attendance counts and displays the summary | No |
| `reports.outstanding_fees` | `Show Outstanding Fees` | `show outstanding fees`, `outstanding fees` | Reports | Opens `/reports?tab=outstanding` showing outstanding invoices | No |

---

## 4. Confirmation Words (`Confirm` / `Cancel`)

When `state` is `awaiting_confirmation`, the operator may either:
- Click **Confirm Action** or **Cancel** in the Voice Assistant panel, or
- Speak `"Confirm"`, `"Confirm Admission"`, `"Yes"`, `"Proceed"` to confirm, or `"Cancel"`, `"No"`, `"Stop"` to reject.

Safety rules enforced by backend & DB:
1. Speaking `"Confirm"` or `"Confirm Admission"` while `idle` (no pending confirmation) returns `NO_PENDING_CONFIRMATION` and writes **no records**.
2. Modifying any field on the form invalidates a stale pending `action_hash` (`STALE_CONFIRMATION`) so the operator must review and stage a fresh confirmation.
3. All confirmed admissions and issued invoices run through the exact same domain services as GUI actions and record `voice_command_id` for auditability.

---

## 5. Configuration & Testing

- **Enable / Disable Setting:** Toggle under **Settings & backup -> Voice assistant** (`PUT /api/v1/settings/voice`). When disabled, both backend voice turns and frontend capture UI stay disabled without affecting normal mouse/keyboard workflows.
- **Backend Automated Tests:**
  ```bash
  cd backend
  uv run pytest -q -m voice
  ```
- **Frontend Component Tests:**
  ```bash
  cd frontend
  npm test
  ```
