// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useEffect } from "react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { VoiceProvider, useVoiceAssistant } from "./VoiceContext";

const focusField = vi.fn();
const submitTurn = vi.fn();
const closeSession = vi.fn().mockResolvedValue(undefined);

vi.mock("../../components/ToastProvider", () => ({
  useToast: () => ({ pushToast: vi.fn() }),
}));

vi.mock("../settings/api", () => ({
  useVoiceSettingsQuery: () => ({ data: { enabled: true } }),
}));

vi.mock("./api", () => ({
  useVoiceTurnMutation: () => ({ isPending: false, mutateAsync: submitTurn }),
  useConfirmVoiceCommandMutation: () => ({ isPending: false, mutateAsync: vi.fn() }),
  useCancelVoiceCommandMutation: () => ({ isPending: false, mutateAsync: vi.fn() }),
  useCloseVoiceSessionMutation: () => ({ isPending: false, mutateAsync: closeSession }),
}));

function VoiceHarness() {
  const voice = useVoiceAssistant();

  useEffect(() => {
    voice.registerAdmissionBinding({
      getFormState: () => ({
        full_name: "Ali Ahmed",
        father_name: "",
        contact_number: "",
        address: "",
        date_of_birth: "",
        gender: "",
        admission_date: "2026-12-15",
        class_id: null,
        monthly_fee: "0.00",
        admission_fee: "0.00",
        generate_admission_invoice: true,
      }),
      setFieldValue: vi.fn(),
      focusField,
      clearForm: vi.fn(),
      onSubmitted: vi.fn(),
    });
    return () => voice.registerAdmissionBinding(null);
  }, [voice]);

  return (
    <button type="button" onClick={() => void voice.submitCommandText("Ali Ahmed", 1)}>
      Submit voice value
    </button>
  );
}

describe("VoiceProvider field progression", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    submitTurn.mockResolvedValue({
      session_id: "24e8aef7-1bc7-49a7-94c3-9328f532ce06",
      command_id: 12,
      state: "awaiting_input",
      recognized_text: "Ali Ahmed",
      matched_command: "admission.enter_student_name",
      assistant_message: "Student name entered. Next: Please say father's name.",
      target_field: "father_name",
      field_update: { field: "full_name", value: "Ali Ahmed" },
      extra_updates: [],
      ui_action: "set_field",
    });
  });

  it("focuses the next field after a valid voice value is accepted", async () => {
    render(
      <MemoryRouter initialEntries={["/students/new"]}>
        <VoiceProvider>
          <VoiceHarness />
        </VoiceProvider>
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Submit voice value" }));

    await waitFor(() => expect(focusField).toHaveBeenCalledWith("father_name"));
  });
});
