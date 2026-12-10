School Management System — Requirements Specification
Document type: Functional and non-functional requirements
Initial release: English voice commands
Authentication: One local administrator account
Scope: Desktop school administration application with a fixed-command voice assistant

1. Purpose
   The School Management System will provide a single application for managing student admissions, student records, teachers, fees, invoices, payments, books, attendance, academic years, and reports.

The application will include a voice assistant that recognizes a predefined set of English commands and performs specific, approved actions. The assistant will use fixed commands mapped to fixed tasks. It will not act as an unrestricted conversational assistant or independently invent actions.

The initial voice-assistant goal is to let an administrator navigate to a page and complete supported form fields using spoken commands, with confirmation before saving records or carrying out consequential actions. 2. Goals

1. Maintain organized student, teacher, fee, book, and attendance records.
2. Make student admission and fee invoicing straightforward.
3. Generate accurate invoices and payment receipts.
4. Maintain historical academic-year and enrollment records.
5. Reduce repetitive administration through predefined voice commands.
6. Allow the administrator to use voice commands alongside normal mouse and keyboard interaction.
7. Keep access simple with one administrator login and no roles or permission-management screens.
8. Users and access
   3.1 Initial user

- The initial release is intended for an administrator or authorized school-office operator.
- The initial release shall require the single administrator to sign in.
- On first run, the administrator shall create the fixed `admin` account password before accessing school data.
- The initial release will not include multiple accounts, roles, or permission-management screens.
- The application is intended to run in a controlled environment. It must not expose an unauthenticated administration API to an untrusted network.
  3.2 Interaction methods
- All supported operations must be available through the graphical interface.
- Selected operations must also be available through the fixed-command voice assistant.
- Users may switch between voice, mouse, and keyboard while completing a task.

4. Functional requirements
   4.1 Dashboard
   The dashboard shall provide a summary of the school's current operational information.

It shall display, where data is available:

- Total active students.
- Student count by class.
- Total active teachers.
- Today's student attendance summary.
- Today's teacher attendance summary.
- Fees collected today.
- Fees collected during the current month.
- Outstanding issued invoices.
- Recent admissions.
- Recent payments.
  Dashboard figures shall be calculated from stored records and shall reflect the selected/current academic year where relevant.
  4.2 Student management and admission
  4.2.1 Admission form
  The system shall provide an admission form containing:
- Student full name.
- Father's name.
- Contact number.
- Address.
- Date of birth.
- Gender.
- Admission date.
- Class.
- Monthly fee.
- Admission fee.
  The system shall:
- Generate a unique admission number for each student.
- Validate required fields before accepting an admission.
- Allow the administrator to review the entered information.
- Save the student and their initial class enrollment together.
- Associate the enrollment with the current academic year.
- Preserve the monthly fee and admission fee configured for that enrollment.
- Prefill the editable monthly and admission fees from the selected class defaults.
- Allow the administrator to correct a draft form before submission.
  4.2.2 Admission fee invoice
- The admission form shall include an option to include the admission fee in an invoice during admission.
- The administrator shall be able to enable or disable this option before submitting the form.
- The administrator may also select an active course package or individual books to purchase during admission.
- When a fee or book purchase is selected, the system shall create the student, initial enrollment, and one combined admission invoice as one atomic operation.
- If any part of the operation fails, the system shall not leave a partially created admission.
- The invoice shall contain the selected admission fee and book/package charges; disabling the admission-fee option omits only that fee line.
- The invoice shall be linked to the newly created student and enrollment.
- Selecting an all-excluded package with no admission fee shall not create a zero-total invoice.
- The admission fee shall not be charged again automatically during later academic-year promotions.
  4.2.3 Student records
  The system shall allow the administrator to:
- View student profiles.
- Search by admission number, student name, father's name, or contact number.
- Filter students by class and status.
- Edit permitted student details.
- View enrollment history.
- View invoice and payment history.
- View attendance history.
- Mark a student as active, left, or graduated.
- View the student's current class and academic year.
  4.3 Academic years and classes
- The system shall seed PlayGroup, Nursery, Prep, and Classes 1 through 10.
- Sections are not required.
- The administrator shall be able to create and manage named classes, set a unique positive sort order, and configure nonnegative default monthly and admission fees.
- Class sort order shall be displayed and shall determine promotion to the next configured class; students in the highest configured sort order shall be graduated.
- Class fee defaults shall apply to new admissions only; changing a default shall not alter existing enrollments or invoices.
- Inactive classes shall not be offered for new admissions.
- The administrator shall be able to create and manage academic years.
- Only one academic year shall be marked as current at a time.
- Class promotion shall take place annually at the start of a new academic year.
- The system shall preserve each student's previous enrollment rather than overwriting it.
- The administrator shall be able to promote eligible students to the next configured class in sort order.
- Students in the highest configured class may be marked as graduated.
- Students who leave shall retain their historical records.
- New-year enrollments shall be linked to the new academic year.
- The system shall prevent duplicate enrollment of the same student in the same academic year.
  4.4 Fee management and invoicing
  4.4.1 Supported fee categories
  The system shall support:

1. Admission fee.
2. Monthly fee.
3. Paper money.
4. Other or miscellaneous charges.
5. Book charges.
   Fee categories and their descriptions shall be manageable by the administrator.
   4.4.2 Fee collection frequencies
   The system shall support the following collection patterns where applicable:

- One-time.
- Monthly.
- Yearly.
- As required or ad hoc.
  Paper money shall support monthly, yearly, and as-required collection.
  4.4.3 Invoice creation
  The administrator shall be able to:
- Create an invoice for a student.
- Add multiple fee categories to one invoice.
- Add more than one charge line where appropriate.
- Enter or select the applicable billing period.
- Use a due date defaulting to the invoice date plus the configured number of days (10 days by default); allow the administrator to override it.
- Review quantities, unit prices, and line totals.
- Review the complete invoice total before issuing it.
- Save a draft invoice.
- Issue an invoice after validation.
- Print or export an invoice/fee slip.
- View the student's previous invoices.
  The system shall generate a unique invoice number.
  4.4.4 Monthly fee invoicing
- The system shall support monthly fee invoices for enrolled students.
- The monthly fee shall use the amount configured for the student's enrollment.
- The administrator shall be able to generate invoices for an individual student or a class.
- The system shall prevent duplicate monthly invoices for the same student and billing month, except where an invoice has been cancelled according to the permitted cancellation process.
- The administrator shall be able to review invoices before issuing them.
  4.4.5 Full payment only
- An invoice shall be paid in full; partial payments and installment balances are outside the initial scope.
- The system shall record the payment date, amount, receipt number, payment method, and notes where applicable.
- Supported payment methods shall include cash, bank transfer, card, and other.
- A payment shall be accepted only when its amount equals the outstanding invoice total.
- After successful payment, the invoice shall be marked as paid.
- The system shall generate a payment receipt.
- The administrator shall be able to view payment history and print receipts.
- The system shall prevent duplicate payment records for the same invoice.
  4.4.6 Invoice integrity
- Issued invoices shall preserve the prices and descriptions used when they were issued.
- Later changes to fee settings or catalogue prices shall not change historical invoices.
- Paid invoices and their payment records shall be protected from ordinary editing or deletion.
- Corrections shall use a controlled cancellation or adjustment process rather than silently changing financial history.
- Invoice totals shall be calculated and validated by the backend, not trusted from frontend-submitted totals.
  4.5 Books and course packages
  4.5.1 Book catalogue
  The system shall allow the administrator to manage books by class.

Each book shall include:

- Book name.
- Class.
- Individual price.
- Active/inactive status.
  The system shall prevent duplicate active book entries with the same name for the same class, unless an explicit catalogue policy allows them.
  4.5.2 Course packages
- The administrator shall be able to define a course-book package for a class and academic year.
- A package shall contain the books assigned to that course.
- Each package shall have a separately configured package price.
- The administrator shall be able to update package contents and prices for future invoices.
- Historical invoices shall retain the original package and book-price snapshots.
  4.5.3 Course Books option during invoicing
  The invoice form shall provide a Course Books checkbox or equivalent control.

When the administrator enables it:

1. The system shall identify the student's class and applicable course package.
2. The system shall display the books included in that package.
3. Each book shall be selected by default.
4. The administrator shall be able to uncheck any book the student is not purchasing.
5. The system shall deduct the individual price of every unchecked book from the full package price.
6. The resulting package charge shall be displayed before the invoice is issued.
7. The administrator shall be able to confirm or remove the course-book charge before issuing the invoice.
   Calculation:

Final package charge = Full package price − Sum of unchecked book prices

Example:

- Full course package: Rs. 1,800.
- Mathematics excluded: Rs. 400.
- English excluded: Rs. 350.
- Final course-book charge: Rs. 1,050.
  Validation:
- The resulting charge must not be negative.
- The system shall prevent an invalid selection where deductions exceed the package price.
- The system shall clearly show the package price, excluded books, deductions, and final charge.
- The final amount shall be stored on the invoice and shall not change if catalogue prices change later.
- The invoice shall retain a snapshot of each package book's name, individual price, and selected/excluded status.
  4.5.4 Individual book purchases
- The administrator shall be able to add individual books to an invoice without selecting the full course package.
- The administrator shall be able to select multiple individual books.
- Each book shall be charged at the price confirmed for that invoice.
- Individual book purchases shall be retained in the student's invoice history.
  4.6 Teacher management
  The system shall allow the administrator to:
- Add teacher records.
- View and edit teacher profiles.
- Search teachers by name or contact number.
- Store full name, contact number, email, address, salary, joining date, and employment status.
- Mark teachers as active, inactive, or resigned.
- View teacher attendance history.
  Salary information is for teacher record-keeping in the initial release. Full payroll processing, salary slips, deductions, and bank disbursements are not included unless added in a later scope.
  4.7 Student attendance
  The system shall allow the administrator to:
- Select a class and attendance date.
- View the students enrolled in that class for the relevant academic year.
- Mark each student as Present, Absent, Late, or Leave.
- Add optional remarks.
- Save attendance for the selected date.
- Correct attendance subject to the system's record-integrity rules.
- View daily and monthly attendance.
- Generate attendance summaries by class and student.
  The system shall allow only one attendance record per student enrollment per date.
  4.8 Teacher attendance
  The system shall allow the administrator to:
- View the active teacher list.
- Mark teachers Present, Absent, Late, or Leave.
- Add optional remarks.
- View daily and monthly attendance reports.
- Correct attendance subject to record-integrity rules.
  The system shall allow only one attendance record per teacher per date.
  4.9 Reports
  The system shall provide reports for:
  Students
- Active students.
- Students by class.
- New admissions over a selected period.
- Left and graduated students.
- Student enrollment history.
  Fees
- Invoices by date or billing month.
- Paid and unpaid invoices.
- Fee collection by day, month, and year.
- Collection by fee category.
- Outstanding invoice totals.
- Student-wise fee history.
  Books
- Book catalogue by class.
- Course packages and prices.
- Individual book sales.
- Course package charges.
- Book charges included in invoices.
  Attendance
- Daily and monthly student attendance.
- Class-wise attendance summaries.
- Student attendance history.
- Daily and monthly teacher attendance.
  Reports shall support suitable date, class, academic-year, and status filters. Printable or exportable reports shall be provided where practical.
  4.10 System settings
  The system shall allow the administrator to configure:
- School name and contact details.
- Academic years.
- Classes.
- Fee categories and descriptions.
- Book catalogue and prices.
- Course packages and prices.
- Invoice numbering and receipt numbering.
- Invoice and receipt print details.

5. Voice Assistant Requirements
   5.1 Purpose and operating model
   The voice assistant shall help the administrator navigate the application and perform supported data-entry tasks through a predefined list of English voice commands.

The initial release shall use fixed commands for fixed tasks.

The assistant shall not:

- Interpret arbitrary conversation as permission to perform an operation.
- Invent new commands or actions.
- Execute database queries directly from recognized speech.
- Submit admissions, issue invoices, or record payments without the required confirmation.
- Guess a value when speech recognition is uncertain.
  The assistant shall map recognized phrases to known application actions and validated form fields.
  5.2 Voice assistant capabilities
  The initial release shall support:

1. Opening supported application pages.
2. Starting a new form.
3. Moving focus to a specified field.
4. Entering text into supported fields.
5. Selecting a class or other supported option.
6. Entering dates, contact numbers, and numeric amounts.
7. Reading back entered information for review.
8. Correcting or clearing a specified field.
9. Moving to the next or previous field.
10. Saving a draft where supported.
11. Requesting confirmation before final submission.
12. Cancelling the current voice-entry task.
    5.3 Voice interaction states
    The assistant shall have the following states:

- Idle: Waiting for a supported voice command after the user activates listening.
- Listening: Capturing the user's speech.
- Recognizing: Converting captured speech into text.
- Matching: Comparing recognized text against supported command patterns.
- Executing: Performing the mapped navigation or form action.
- Awaiting input: Waiting for the value of the currently requested field.
- Awaiting confirmation: Waiting for an explicit confirmation or cancellation.
- Completed: Confirming that the requested action succeeded.
- Error: Explaining that a command or value was not understood or could not be completed.
  The interface shall visibly indicate the current state. The user shall be able to stop listening or cancel the current task.
  5.4 Fixed command catalogue — initial English release
  The following is the initial command set. Equivalent phrases may be added as explicit aliases, but each alias must map to the same predefined task.
  A. Navigation commands
  Voice command Expected action
  "Open Dashboard" Navigate to Dashboard
  "Open Student Admission Page" Navigate to Student Admission
  "Open Students Page" Navigate to Student List
  "Open Fee Management Page" Navigate to Fee Management
  "Open Create Invoice Page" Navigate to Invoice Creation
  "Open Books Page" Navigate to Books Management
  "Open Teachers Page" Navigate to Teacher Management
  "Open Student Attendance Page" Navigate to Student Attendance
  "Open Teacher Attendance Page" Navigate to Teacher Attendance
  "Open Reports Page" Navigate to Reports
  "Open Settings Page" Navigate to Settings

B. Admission form commands
After opening the admission page, the administrator may use:
Voice command Expected action
"Start New Admission" Clear the form and start a new admission
"Enter Student Name" Ask for the student's full name
"Enter Father's Name" Ask for the father's name
"Enter Contact Number" Ask for the contact number
"Enter Address" Ask for the address
"Enter Date of Birth" Ask for date of birth
"Enter Gender" Ask for gender
"Enter Admission Date" Ask for admission date
"Select Class" Ask for the class
"Enter Monthly Fee" Ask for monthly fee
"Enter Admission Fee" Ask for admission fee
"Enable Admission Fee Invoice" Include the admission fee in the admission invoice
"Disable Admission Fee Invoice" Omit the admission fee line from the admission invoice
"Next Field" Move to the next supported field
"Previous Field" Move to the previous supported field
"Review Admission Form" Read back or display the entered information
"Clear Current Field" Clear the currently active field
"Clear Admission Form" Request confirmation, then clear the form
"Save Admission Draft" Save the current form as a draft, if supported
"Submit Admission" Validate the form and request final confirmation
"Confirm Admission" Submit the admission after a pending confirmation
"Cancel Admission" Cancel the current admission-entry task

C. Field value entry
After a field command, the assistant shall prompt for the value.

Example interaction:

1. Administrator: "Open Student Admission Page."
2. Assistant: "Student Admission page opened."
3. Administrator: "Start New Admission."
4. Assistant: "New admission form started. Say the field you want to fill."
5. Administrator: "Enter Student Name."
6. Assistant: "Please say the student's full name."
7. Administrator: "Ali Ahmed."
8. Assistant: "Student name entered as Ali Ahmed. What would you like to fill next?"
9. Administrator: "Enter Father's Name."
10. Assistant: "Please say father's name."
11. Administrator: "Ahmed Raza."
12. Assistant: "Father's name entered as Ahmed Raza."
    The assistant shall only write a value into the field that is currently requested or explicitly selected.
    D. Class selection commands
    Voice command Expected action
    "Select PlayGroup" Select PlayGroup
    "Select Nursery" Select Nursery
    "Select Prep" Select Prep
    "Select Class One" Select Class 1
    "Select Class Two" Select Class 2
    "Select Class Three" Select Class 3
    "Select Class Four" Select Class 4
    "Select Class Five" Select Class 5
    "Select Class Six" Select Class 6
    "Select Class Seven" Select Class 7
    "Select Class Eight" Select Class 8
    "Select Class Nine" Select Class 9
    "Select Class Ten" Select Class 10

Voice class selection shall remain limited to the explicitly registered pre-primary and Classes 1–10 commands; arbitrary custom class names are not inferred.
E. General voice-entry controls
Voice command Expected action
"Repeat That" Repeat the last assistant prompt or confirmation
"Read Current Form" Read back the current form's supported values
"Go to Next Field" Focus the next field
"Go to Previous Field" Focus the previous field
"Correct Current Field" Ask for a replacement value
"Clear Current Field" Clear the current field
"Stop Listening" Stop capturing speech
"Cancel Current Task" Cancel the active voice task
"Help" Read or display supported commands for the current context

5.5 Voice command matching rules

- Commands shall be matched against a predefined command registry.
- Matching shall support explicitly configured aliases and reasonable speech-recognition variations.
- A command shall only execute if it maps unambiguously to one supported action.
- If multiple commands are plausible, the assistant shall ask the user to repeat or clarify.
- Unknown commands shall not trigger an approximate or unrelated action.
- Navigation commands shall not erase form data.
- A new form shall only be started after the user explicitly requests it.
- The assistant shall distinguish command phrases from field values based on the current voice-assistant state.
- The recognized text shall be visible to the administrator before consequential actions.
- The assistant shall not treat a field value such as a person's name as a command merely because it resembles ordinary command wording.
  5.6 Voice-assisted form filling
- The assistant shall support field-by-field entry on the admission form.
- The assistant shall prompt for the expected field value.
- The assistant shall validate values according to the field's requirements.
- Numeric values such as fees shall be parsed and validated as amounts.
- Contact numbers shall be stored as text so leading zeros and formatting are preserved.
- Dates shall be interpreted using a clearly displayed date format.
- Gender and class shall use known allowed options.
- If a value is invalid or unclear, the assistant shall ask the user to repeat it.
- The assistant shall display the recognized value in the form.
- The administrator shall be able to correct a value using voice, mouse, or keyboard.
- The assistant shall not silently replace an uncertain value with a guess.
  5.7 Confirmation and safety
  The assistant shall require explicit confirmation before:
- Submitting a new student admission.
- Clearing an entire form.
- Issuing an invoice.
- Recording a payment.
- Cancelling an invoice or other financial record.
- Performing a bulk operation.
- Promoting students to a new academic year.
  Example:
- Assistant: "The admission form is complete. Do you want to submit this admission?"
- Administrator: "Confirm Admission."
- Assistant: "Admission submitted successfully. Admission number is [generated number]."
  If the administrator says "Cancel Current Task" or "No" while confirmation is pending, the action shall not be executed.

Confirmation shall be tied to the specific pending action. A confirmation for one operation shall not authorize another operation.
5.8 Initial voice commands beyond admission
The following commands may be introduced when the corresponding modules are implemented:
Voice command Expected action
"Start Student Attendance" Start attendance for the selected class/date
"Mark All Present" Mark the visible class list Present, then request confirmation before saving
"Open Fee Management Page" Open fee management
"Open Create Invoice Page" Open invoice creation
"Review Current Invoice" Read back invoice lines and total
"Issue Current Invoice" Validate and request confirmation before issuing
"Open Books Page" Open books management
"Open Teacher Attendance Page" Open teacher attendance
"Show Today's Attendance Summary" Display today's attendance summary
"Show Outstanding Fees" Display outstanding invoices

These commands shall only become active when their target module and required context are available.
5.9 Voice feedback
The assistant shall provide feedback through:

- A visible listening indicator.
- A visible representation of recognized speech.
- A short spoken or on-screen response after command execution.
- Clear prompts for missing field values.
- Clear error messages for unsupported commands or invalid values.
- A confirmation prompt before consequential actions.
  The administrator shall be able to use the interface without voice feedback if audio output is unavailable.
  5.10 Voice privacy and reliability
- Microphone access shall be requested only when voice input is activated and permitted by the operating environment.
- The interface shall clearly show when the microphone is listening.
- The administrator shall be able to stop listening immediately.
- The system shall not continuously record in the background in the initial release.
- Voice recordings shall not be retained unless a separately approved requirement is introduced.
- If speech recognition is unavailable, the administrator shall still be able to complete the task using the graphical interface.
- The system shall not submit data based only on a low-confidence or ambiguous recognition result.
  5.11 Voice assistant acceptance criteria
  The initial voice assistant release shall be considered acceptable when:

1. "Open Student Admission Page" opens the correct page.
2. "Start New Admission" starts a clean admission form without affecting existing records.
3. The administrator can request each supported admission field by its fixed command.
4. The assistant prompts for and enters the corresponding value into the correct field.
5. Invalid values are rejected with a clear prompt.
6. The administrator can review and correct entered values.
7. The administrator can select any class from 1 to 10 using the supported commands.
8. The admission-fee invoice option can be enabled or disabled by voice.
9. "Submit Admission" does not submit until the required confirmation is received.
10. A successful admission creates the student and enrollment and, when selected, the admission-fee invoice consistently.
11. Unknown or ambiguous commands do not cause unintended actions.
12. The graphical interface remains fully usable without voice.
13. Non-functional requirements
    6.1 Usability

- The interface shall be clear and suitable for routine school-office work.
- Forms shall use clear labels and validation messages.
- Important actions shall provide visible feedback.
- Common tasks shall require as few steps as practical.
- Voice and graphical interaction shall work together without losing form data.
  6.2 Performance
- Common pages should load promptly under normal local operating conditions.
- Search and filtering should remain usable with the expected school data volume.
- Reports should avoid blocking ordinary data-entry operations for unnecessarily long periods.
- Long-running tasks shall provide progress or completion feedback.
  6.3 Data integrity
- Each student shall have a unique admission number.
- Each invoice shall have a unique invoice number.
- Each payment receipt shall have a unique receipt number.
- Foreign-key relationships shall preserve valid references between records.
- Attendance shall not have duplicate entries for the same person and date/enrollment.
- Invoice and payment operations shall be transactional.
- Historical invoices and enrollment records shall be preserved.
  6.4 Reliability and recovery
- Failed operations shall return clear errors.
- The system shall avoid partially completed admissions, invoices, and payments.
- Database backup and restore procedures shall be documented.
- The system shall warn the administrator when a required database connection is unavailable.
  6.5 Security
- The application shall require administrator authentication before exposing school-management operations.
- The first-run setup shall allow creation of exactly one administrator account.
- The application shall store a password hash rather than a plaintext password.
- The application and backend shall be restricted to the intended local environment.
- The backend shall validate every request, even when requests originate from the desktop interface.
- Financial and admission operations shall be validated server-side.
- Database credentials shall not be embedded in the frontend.
- The unauthenticated backend shall not be exposed to an untrusted network.
  6.6 Maintainability
- Student, fee, book, attendance, and voice-command logic shall be separated into clear functional areas.
- Voice commands shall be maintained in an explicit command catalogue.
- Adding a new command shall require an explicit action mapping and validation rules.
- Changes to database structure shall preserve existing records through controlled migrations.

7. Out of scope for the initial release
   Unless separately approved, the following are excluded:

- Login, user registration, and role-based access control.
- Multi-branch or multi-campus management.
- Class sections.
- Partial payments and installment plans.
- Full teacher payroll processing.
- Parent/student portals.
- SMS, email, or WhatsApp notifications.
- Online payment gateway integration.
- Automatic promotion without administrator review.
- Open-ended conversational AI actions.
- Urdu voice commands and multilingual command recognition.
- Voice-command creation of arbitrary reports or database queries.
- Background always-on microphone listening.
  These may be considered for later releases.

8. Initial release acceptance checklist
   The initial system shall be ready for operational testing when:

- [ ] Student admission and student record management work.
- [ ] Admission and selected book charges can be combined in one invoice during admission.
- [ ] Class management, default fees, ordered promotion, and annual academic-year rollover work.
- [ ] Teacher records can be managed.
- [ ] Fee invoices support multiple charge categories.
- [ ] Full invoice payments and receipts work.
- [ ] Course-book package selection and unchecked-book deductions calculate correctly.
- [ ] Individual book purchases work.
- [ ] Student and teacher attendance work.
- [ ] Dashboard and essential reports work.
- [ ] Settings for academic years, fees, books, and school details work.
- [ ] Fixed English voice commands can navigate to the admission page.
- [ ] Fixed English voice commands can fill supported admission fields.
- [ ] Voice-assisted form review and correction work.
- [ ] Consequential actions require explicit confirmation.
- [ ] Unknown commands do not cause unintended actions.
- [ ] The system remains fully usable without the voice assistant.
- [ ] Database backup and restore have been tested.
      End of requirements specification.
