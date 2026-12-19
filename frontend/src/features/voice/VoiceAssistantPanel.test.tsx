// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { VoiceAssistantPanel } from "./VoiceAssistantPanel";

const mockVoice = {
  drawerOpen: true,
  setDrawerOpen: vi.fn(),
  voiceEnabled: true,
  speechAvailable: true,
  voiceState: "idle",
  isListening: false,
  interimText: "",
  recognizedText: "",
  assistantMessage: "Click Mic to speak or use keyboard.",
  targetField: null as string | null,
  activeField: null as string | null,
  pendingConfirmation: null as null | {
    command_id: number;
    command_name: string;
    action_hash: string;
    summary: string;
  },
  isBusy: false,
  startListening: vi.fn(),
  stopListening: vi.fn(),
  submitCommandText: vi.fn().mockResolvedValue(undefined),
  confirmPending: vi.fn().mockResolvedValue(undefined),
  cancelPending: vi.fn().mockResolvedValue(undefined),
  setActiveField: vi.fn(),
  registerAdmissionBinding: vi.fn(),
  registerModuleBinding: vi.fn(),
};

vi.mock("./VoiceContext", () => ({
  useVoiceAssistant: () => mockVoice,
}));

vi.mock("./api", () => ({
  useVoiceCatalogueQuery: () => ({
    data: [
      {
        command_name: "navigation.student_admission",
        canonical_phrase: "Open Student Admission Page",
        aliases: ["New Admission"],
        group: "navigation",
        description: "Navigate to the Student Admission page",
        requires_confirmation: false,
      },
      {
        command_name: "admission.confirm",
        canonical_phrase: "Confirm Admission",
        aliases: ["Submit Admission", "Confirm"],
        group: "confirmation",
        description: "Confirm and save the student admission",
        requires_confirmation: true,
      },
    ],
  }),
}));

function renderPanel() {
  return render(
    <MemoryRouter>
      <VoiceAssistantPanel />
    </MemoryRouter>,
  );
}

describe("VoiceAssistantPanel", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockVoice.drawerOpen = true;
    mockVoice.voiceEnabled = true;
    mockVoice.speechAvailable = true;
    mockVoice.voiceState = "idle";
    mockVoice.isListening = false;
    mockVoice.interimText = "";
    mockVoice.pendingConfirmation = null;
    mockVoice.recognizedText = "";
    mockVoice.targetField = null;
    mockVoice.activeField = null;
  });

  it("stays idle until user activates mic and allows compact manual command entry", () => {
    renderPanel();
    expect(mockVoice.startListening).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Start Listening" }));
    expect(mockVoice.startListening).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Toggle command text input" }));
    const input = screen.getByLabelText("Voice command text input");
    fireEvent.change(input, { target: { value: "Open Student Admission Page" } });
    fireEvent.click(screen.getByRole("button", { name: "Run fixed command" }));
    expect(mockVoice.submitCommandText).toHaveBeenCalledWith("Open Student Admission Page", 1.0);
  });

  it("shows live interim speech text while listening continuously", () => {
    mockVoice.voiceState = "listening";
    mockVoice.isListening = true;
    mockVoice.interimText = "03234416992";
    mockVoice.targetField = "contact_number";

    renderPanel();
    expect(screen.getByText("03234416992")).toBeInTheDocument();
    expect(screen.getByText("contact number")).toBeInTheDocument();
    expect(screen.getByText(/Listening continuously/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Stop Listening" }));
    expect(mockVoice.stopListening).toHaveBeenCalledTimes(1);
  });

  it("shows explicit confirmation alertdialog and invokes confirm or cancel only on click", () => {
    mockVoice.voiceState = "awaiting_confirmation";
    mockVoice.pendingConfirmation = {
      command_id: 7,
      command_name: "admission.confirm",
      action_hash: "a".repeat(64),
      summary: "Admit Ali Raza into PlayGroup?",
    };

    renderPanel();
    expect(screen.getByRole("alertdialog", { name: "Confirm voice action" })).toBeInTheDocument();
    expect(screen.getByText("Admit Ali Raza into PlayGroup?")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Confirm Action" }));
    expect(mockVoice.confirmPending).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(mockVoice.cancelPending).toHaveBeenCalledTimes(1);
  });

  it("expands supported fixed English commands popover and runs clicked command", () => {
    renderPanel();
    fireEvent.click(screen.getByRole("button", { name: "Toggle supported voice commands" }));
    const cmdBtn = screen.getByText('"Open Student Admission Page"').closest("button");
    expect(cmdBtn).not.toBeNull();
    fireEvent.click(cmdBtn!);
    expect(mockVoice.submitCommandText).toHaveBeenCalledWith("Open Student Admission Page", 1.0);
  });

  it("displays compact disabled banner when voice assistant setting is off", () => {
    mockVoice.voiceEnabled = false;
    renderPanel();
    expect(screen.getByText(/Voice Assistant is disabled/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open Settings" })).toBeInTheDocument();
  });
});
