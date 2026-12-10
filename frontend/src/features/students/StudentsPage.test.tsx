// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../components/ToastProvider";
import { StudentsPage } from "./StudentsPage";

const mockAdmitMutate = vi.fn();

vi.mock("../academic/api", () => ({
  useClassesQuery: () => ({
    isLoading: false,
    isError: false,
    data: [
      {
        id: 1,
        class_name: "PlayGroup",
        sort_order: 1,
        monthly_fee: "2000.00",
        admission_fee: "5000.00",
        is_active: true,
      },
      {
        id: 6,
        class_name: "Class 5",
        sort_order: 8,
        monthly_fee: "3000.00",
        admission_fee: "6000.00",
        is_active: true,
      },
    ],
  }),
  useAcademicYearsQuery: () => ({
    isLoading: false,
    isError: false,
    data: [
      {
        id: 1,
        year_name: "2026-2027",
        start_date: "2026-04-01",
        end_date: "2027-03-31",
        is_current: true,
      },
    ],
  }),
}));

vi.mock("../books/api", () => ({
  useClassBookOptionsQuery: (classId: number | null) =>
    classId === 6
      ? {
          isLoading: false,
          isError: false,
          data: {
            class_id: 6,
            academic_year_id: 1,
            packages: [
              {
                id: 10,
                class_id: 6,
                academic_year_id: 1,
                package_name: "Class 5 Bundle",
                package_price: "1800.00",
                is_active: true,
                class_name: "Class 5",
                year_name: "2026-2027",
                items: [
                  { book_id: 101, book_name: "Math", individual_price: "400.00" },
                  { book_id: 102, book_name: "English", individual_price: "350.00" },
                  { book_id: 103, book_name: "Science", individual_price: "450.00" },
                ],
              },
            ],
            books: [
              { id: 101, class_id: 6, book_name: "Math", individual_price: "400.00", is_active: true },
              { id: 102, class_id: 6, book_name: "English", individual_price: "350.00", is_active: true },
            ],
          },
        }
      : { isLoading: false, isError: false, data: undefined },
}));

vi.mock("../voice/VoiceContext", () => ({
  useVoiceAssistant: () => ({
    activeField: null,
    setActiveField: vi.fn(),
    registerAdmissionBinding: vi.fn(),
  }),
}));

vi.mock("./api", () => ({
  useStudentsQuery: () => ({
    isLoading: false,
    isError: false,
    data: { items: [], total: 0, page: 1, page_size: 25 },
  }),
  useAdmitStudentMutation: () => ({
    isPending: false,
    mutateAsync: mockAdmitMutate,
  }),
  useStudentDetailQuery: () => ({ isLoading: false, isError: false, data: undefined }),
  useStudentEnrollmentsQuery: () => ({ isLoading: false, data: [] }),
  useStudentInvoicesQuery: () => ({ isLoading: false, data: { items: [] } }),
  useStudentAttendanceHistoryQuery: () => ({ isLoading: false, data: [] }),
  useUpdateStudentMutation: () => ({ isPending: false, mutateAsync: vi.fn() }),
  useUpdateEnrollmentMutation: () => ({ isPending: false, mutateAsync: vi.fn() }),
  useChangeStudentStatusMutation: () => ({ isPending: false, mutateAsync: vi.fn() }),
  useChangeStudentStatusAction: () => ({ isPending: false, mutateAsync: vi.fn() }),
}));

function renderAdmission() {
  return render(
    <MemoryRouter>
      <ToastProvider>
        <StudentsPage defaultShowAdmission />
      </ToastProvider>
    </MemoryRouter>,
  );
}

describe("StudentsPage Admission Form", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAdmitMutate.mockResolvedValue({
      student: { id: 1, admission_no: "ADM-001", full_name: "Sara Khan" },
      enrollment: { id: 1 },
      invoice: { id: 99, invoice_no: "INV-001", total_amount: "10050.00" },
    });
  });

  it("shows validation errors when required fields are empty", async () => {
    renderAdmission();
    fireEvent.click(screen.getByRole("button", { name: "Save Admission" }));

    await waitFor(() => {
      expect(screen.getByText("Student full name is required")).toBeInTheDocument();
      expect(screen.getByText("Father's name is required")).toBeInTheDocument();
      expect(screen.getByText("Please select a class")).toBeInTheDocument();
    });
    expect(mockAdmitMutate).not.toHaveBeenCalled();
  });

  it("checks all package books by default and sends only unchecked books in excluded_book_ids", async () => {
    renderAdmission();

    fireEvent.change(screen.getByLabelText(/Student full name/i), {
      target: { value: "Sara Khan" },
    });
    fireEvent.change(screen.getByLabelText(/Father's name/i), {
      target: { value: "Imran Khan" },
    });
    const form = screen.getByRole("button", { name: "Save Admission" }).closest("form")!;
    const classSelect = within(form).getByRole("combobox", { name: /^Class/i });
    fireEvent.change(classSelect, { target: { value: "6" } });

    // Switch book mode to Course package
    fireEvent.click(within(form).getByLabelText("Course package"));

    const pkgSelect = await within(form).findByRole("combobox", { name: /Course package/i });
    fireEvent.change(pkgSelect, { target: { value: "10" } });

    // All 3 package books should start checked by default
    const mathCheckbox = await screen.findByRole("checkbox", { name: /Math/i });
    const engCheckbox = screen.getByRole("checkbox", { name: /English/i });
    const sciCheckbox = screen.getByRole("checkbox", { name: /Science/i });
    expect(mathCheckbox).toBeChecked();
    expect(engCheckbox).toBeChecked();
    expect(sciCheckbox).toBeChecked();

    // Uncheck Math to exclude it
    fireEvent.click(mathCheckbox);
    expect(mathCheckbox).not.toBeChecked();
    expect(screen.getByText(/2 of 3 selected/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Save Admission" }));

    await waitFor(() => expect(mockAdmitMutate).toHaveBeenCalledTimes(1));
    expect(mockAdmitMutate).toHaveBeenCalledWith(
      expect.objectContaining({
        full_name: "Sara Khan",
        father_name: "Imran Khan",
        class_id: 6,
        monthly_fee: "3000.00",
        admission_fee: "6000.00",
        books: {
          mode: "package",
          package_id: 10,
          excluded_book_ids: [101],
        },
      }),
    );
  });
});
