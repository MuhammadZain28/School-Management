import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import type { Schemas } from "../../lib/api";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { useToast } from "../../components/ToastProvider";
import { useVoiceSettingsQuery } from "../settings/api";
import {
  useCancelVoiceCommandMutation,
  useCloseVoiceSessionMutation,
  useConfirmVoiceCommandMutation,
  useVoiceTurnMutation,
} from "./api";

export interface AdmissionVoiceBinding {
  getFormState: () => Schemas["VoiceFormState"];
  setFieldValue: (field: string, value: unknown, extraUpdates?: Schemas["FieldUpdateInstruction"][]) => void;
  focusField: (field: string) => void;
  clearForm: () => void;
  onSubmitted: (result: Record<string, unknown>) => void;
}

export interface ModuleVoiceBinding {
  getModuleContext: () => Schemas["VoiceModuleContext"];
  onMarkAllPresent?: () => void;
  onSaveAttendanceConfirmed?: () => void;
  onInvoiceIssued?: () => void;
}

interface SpeechRecognitionInstance {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

interface SpeechRecognitionResultAlternativeLike {
  transcript: string;
  confidence: number;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  length: number;
  [altIndex: number]: SpeechRecognitionResultAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: {
    length: number;
    [index: number]: SpeechRecognitionResultLike;
  };
}

function getSpeechRecognitionCtor(): (new () => SpeechRecognitionInstance) | null {
  const win = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionInstance;
    webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

interface VoiceContextValue {
  drawerOpen: boolean;
  setDrawerOpen: React.Dispatch<React.SetStateAction<boolean>>;
  voiceEnabled: boolean;
  speechAvailable: boolean;
  voiceState: Schemas["VoiceTurnResponse"]["state"];
  isListening: boolean;
  interimText: string;
  recognizedText: string;
  assistantMessage: string;
  targetField: string | null;
  pendingConfirmation: Schemas["PendingConfirmationInfo"] | null;
  isBusy: boolean;
  startListening: () => void;
  stopListening: () => void;
  submitCommandText: (text: string, confidence?: number) => Promise<void>;
  confirmPending: () => Promise<void>;
  cancelPending: () => Promise<void>;
  setActiveField: (field: string | null) => void;
  activeField: string | null;
  registerAdmissionBinding: (binding: AdmissionVoiceBinding | null) => void;
  registerModuleBinding: (binding: ModuleVoiceBinding | null) => void;
}

const VoiceContext = createContext<VoiceContextValue | null>(null);

export function useVoiceAssistant(): VoiceContextValue {
  const ctx = useContext(VoiceContext);
  if (!ctx) {
    throw new Error("useVoiceAssistant must be used inside VoiceProvider");
  }
  return ctx;
}

const EMPTY_FORM_STATE: Schemas["VoiceFormState"] = {
  full_name: "",
  father_name: "",
  contact_number: "",
  address: "",
  date_of_birth: "",
  gender: "",
  admission_date: "",
  class_id: null,
  monthly_fee: "",
  admission_fee: "",
  generate_admission_invoice: true,
};

const EMPTY_MODULE_CONTEXT: Schemas["VoiceModuleContext"] = {
  attendance_count: 0,
};

export function VoiceProvider({ children }: { children: React.ReactNode }) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [voiceState, setVoiceState] = useState<Schemas["VoiceTurnResponse"]["state"]>("idle");
  const [isListening, setIsListening] = useState(false);
  const [interimText, setInterimText] = useState("");
  const [recognizedText, setRecognizedText] = useState("");
  const [assistantMessage, setAssistantMessage] = useState(
    "Click Mic to speak or use keyboard.",
  );
  const [activeField, setActiveField] = useState<string | null>(null);
  const [targetField, setTargetField] = useState<string | null>(null);
  const [pendingConfirmation, setPendingConfirmation] =
    useState<Schemas["PendingConfirmationInfo"] | null>(null);

  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const keepListeningRef = useRef(false);
  const restartTimerRef = useRef<number | null>(null);
  const submitCommandTextRef = useRef<(text: string, confidence?: number) => Promise<void>>(
    async () => {},
  );
  const admissionBindingRef = useRef<AdmissionVoiceBinding | null>(null);
  const moduleBindingRef = useRef<ModuleVoiceBinding | null>(null);
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();

  const voiceSettings = useVoiceSettingsQuery();
  const voiceEnabled = voiceSettings.data?.enabled ?? false;
  const speechAvailable = getSpeechRecognitionCtor() !== null;

  const turnMutation = useVoiceTurnMutation();
  const confirmMutation = useConfirmVoiceCommandMutation();
  const cancelMutation = useCancelVoiceCommandMutation();
  const closeSessionMutation = useCloseVoiceSessionMutation();

  const registerAdmissionBinding = useCallback((binding: AdmissionVoiceBinding | null) => {
    admissionBindingRef.current = binding;
  }, []);

  const registerModuleBinding = useCallback((binding: ModuleVoiceBinding | null) => {
    moduleBindingRef.current = binding;
  }, []);

  const stopListening = useCallback(() => {
    keepListeningRef.current = false;
    if (restartTimerRef.current !== null) {
      window.clearTimeout(restartTimerRef.current);
      restartTimerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // Ignore already stopped
      }
      recognitionRef.current = null;
    }
    setIsListening(false);
    setInterimText("");
    setVoiceState((prev: Schemas["VoiceTurnResponse"]["state"]) =>
      prev === "listening" || prev === "recognizing" ? "idle" : prev,
    );
  }, []);

  useEffect(() => {
    return () => {
      stopListening();
      if (sessionId) {
        void closeSessionMutation.mutateAsync(sessionId).catch(() => {});
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleTurnResult = useCallback(
    (res: Schemas["VoiceTurnResponse"]) => {
      setSessionId(res.session_id);
      setRecognizedText(res.recognized_text);
      setAssistantMessage(res.assistant_message);
      setVoiceState(res.state);
      setTargetField(res.target_field ?? null);
      setPendingConfirmation(res.pending_confirmation ?? null);

      if (res.target_field) {
        setActiveField(res.target_field);
        admissionBindingRef.current?.focusField(res.target_field);
      }

      if (res.ui_action === "stop_listening") {
        stopListening();
        return;
      }

      if (res.navigate_to) {
        navigate(res.navigate_to);
      }

      if (res.ui_action === "start_new_admission") {
        if (location.pathname !== "/students/new") {
          navigate("/students/new");
        }
        window.setTimeout(() => {
          admissionBindingRef.current?.clearForm();
        }, 50);
      } else if (res.ui_action === "clear_form") {
        admissionBindingRef.current?.clearForm();
      } else if (res.ui_action === "clear_field" && res.field_update) {
        admissionBindingRef.current?.setFieldValue(res.field_update.field, "");
      } else if (res.ui_action === "set_field" && res.field_update) {
        admissionBindingRef.current?.setFieldValue(
          res.field_update.field,
          res.field_update.value,
          res.extra_updates,
        );
      } else if (res.ui_action === "admission_submitted" && res.admission_result) {
        admissionBindingRef.current?.onSubmitted(res.admission_result);
        toast.pushToast("success", res.assistant_message);
      } else if (res.ui_action === "mark_all_present") {
        moduleBindingRef.current?.onMarkAllPresent?.();
      } else if (res.ui_action === "save_attendance") {
        moduleBindingRef.current?.onSaveAttendanceConfirmed?.();
      } else if (res.ui_action === "invoice_issued") {
        moduleBindingRef.current?.onInvoiceIssued?.();
        toast.pushToast("success", res.assistant_message);
      }
    },
    [location.pathname, navigate, stopListening, toast],
  );

  const submitCommandText = useCallback(
    async (text: string, confidence?: number) => {
      const cleaned = text.trim();
      if (!cleaned) return;
      setRecognizedText(cleaned);
      setVoiceState("matching");
      try {
        const formState = admissionBindingRef.current?.getFormState() ?? EMPTY_FORM_STATE;
        const moduleContext = moduleBindingRef.current?.getModuleContext() ?? EMPTY_MODULE_CONTEXT;
        const res = await turnMutation.mutateAsync({
          session_id: sessionId,
          recognized_text: cleaned,
          current_route: location.pathname,
          active_field: activeField,
          form_state: formState,
          module_context: moduleContext,
          stt_provider: speechAvailable ? "web_speech" : "manual_command_input",
          stt_confidence: confidence !== undefined ? confidence.toFixed(3) : null,
          last_prompt: assistantMessage,
        });
        handleTurnResult(res);
      } catch (err) {
        const msg = getFriendlyErrorMessage(err);
        setVoiceState("error");
        setAssistantMessage(msg);
        toast.pushToast("error", msg);
      }
    },
    [
      activeField,
      assistantMessage,
      handleTurnResult,
      location.pathname,
      sessionId,
      speechAvailable,
      toast,
      turnMutation,
    ],
  );

  useEffect(() => {
    submitCommandTextRef.current = submitCommandText;
  }, [submitCommandText]);

  const startRecognitionSession = useCallback(() => {
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor || !keepListeningRef.current) return;

    if (recognitionRef.current) {
      try {
        recognitionRef.current.abort();
      } catch {
        // Ignore
      }
      recognitionRef.current = null;
    }

    const recognition = new Ctor();
    recognition.lang = "en-US";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
      let liveInterim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        const alt = result?.[0];
        if (!alt?.transcript) continue;
        if (result.isFinal) {
          setInterimText("");
          setRecognizedText(alt.transcript.trim());
          setVoiceState("recognizing");
          void submitCommandTextRef.current(alt.transcript, alt.confidence);
        } else {
          liveInterim += alt.transcript;
        }
      }
      if (liveInterim) {
        setInterimText(liveInterim.trim());
      }
    };

    recognition.onerror = (event) => {
      if (event.error === "no-speech" || event.error === "aborted") {
        // Ignore benign silence/restart events while continuous listening is enabled
        return;
      }
      recognitionRef.current = null;
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        keepListeningRef.current = false;
        setIsListening(false);
        setInterimText("");
        setVoiceState("error");
        setAssistantMessage(
          "Microphone access was denied. Grant permission or use mouse and keyboard.",
        );
      } else {
        setVoiceState("error");
        setAssistantMessage(
          `Speech recognition error (${event.error}). Repeat or use mouse and keyboard.`,
        );
      }
    };

    recognition.onend = () => {
      recognitionRef.current = null;
      setInterimText("");
      if (keepListeningRef.current) {
        restartTimerRef.current = window.setTimeout(() => {
          restartTimerRef.current = null;
          if (keepListeningRef.current) {
            startRecognitionSession();
          }
        }, 200);
        return;
      }
      setIsListening(false);
      setVoiceState((prev: Schemas["VoiceTurnResponse"]["state"]) =>
        prev === "listening" || prev === "recognizing" ? "idle" : prev,
      );
    };

    recognitionRef.current = recognition;
    setIsListening(true);
    try {
      recognition.start();
    } catch {
      // Handle rapid restart race
    }
  }, []);

  const startListening = useCallback(() => {
    if (!voiceEnabled) {
      setDrawerOpen(true);
      setVoiceState("error");
      setAssistantMessage(
        "Voice assistant is disabled. Enable it in Settings & Backup to use voice commands.",
      );
      return;
    }
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) {
      setDrawerOpen(true);
      setVoiceState("error");
      setAssistantMessage(
        "Speech recognition is unavailable in this environment. Use mouse/keyboard or type a command.",
      );
      return;
    }

    keepListeningRef.current = true;
    setDrawerOpen(true);
    setInterimText("");
    setVoiceState("listening");
    setAssistantMessage("Listening... Speak a command or value for the active field.");
    startRecognitionSession();
  }, [startRecognitionSession, voiceEnabled]);

  const confirmPending = useCallback(async () => {
    if (!pendingConfirmation) return;
    try {
      const formState = admissionBindingRef.current?.getFormState() ?? EMPTY_FORM_STATE;
      const moduleContext = moduleBindingRef.current?.getModuleContext() ?? EMPTY_MODULE_CONTEXT;
      const res = await confirmMutation.mutateAsync({
        commandId: pendingConfirmation.command_id,
        payload: {
          action_hash: pendingConfirmation.action_hash,
          confirmation_method: "button",
          form_state: formState,
          module_context: moduleContext,
        },
      });
      setPendingConfirmation(null);
      setVoiceState(res.state);
      setAssistantMessage(res.assistant_message);
      if (res.ui_action === "clear_form") {
        admissionBindingRef.current?.clearForm();
      } else if (res.ui_action === "admission_submitted" && res.admission_result) {
        admissionBindingRef.current?.onSubmitted(res.admission_result);
        toast.pushToast("success", res.assistant_message);
      } else if (res.ui_action === "save_attendance") {
        moduleBindingRef.current?.onSaveAttendanceConfirmed?.();
      } else if (res.ui_action === "invoice_issued") {
        moduleBindingRef.current?.onInvoiceIssued?.();
        toast.pushToast("success", res.assistant_message);
      }
    } catch (err) {
      const msg = getFriendlyErrorMessage(err);
      setVoiceState("error");
      setAssistantMessage(msg);
      toast.pushToast("error", msg);
    }
  }, [confirmMutation, pendingConfirmation, toast]);

  const cancelPending = useCallback(async () => {
    if (!pendingConfirmation) return;
    try {
      const res = await cancelMutation.mutateAsync(pendingConfirmation.command_id);
      setPendingConfirmation(null);
      setVoiceState(res.state);
      setAssistantMessage(res.assistant_message);
    } catch (err) {
      toast.pushToast("error", getFriendlyErrorMessage(err));
    }
  }, [cancelMutation, pendingConfirmation, toast]);

  return (
    <VoiceContext.Provider
      value={{
        drawerOpen,
        setDrawerOpen,
        voiceEnabled,
        speechAvailable,
        voiceState,
        isListening,
        interimText,
        recognizedText,
        assistantMessage,
        targetField,
        pendingConfirmation,
        isBusy:
          turnMutation.isPending || confirmMutation.isPending || cancelMutation.isPending,
        startListening,
        stopListening,
        submitCommandText,
        confirmPending,
        cancelPending,
        setActiveField,
        activeField,
        registerAdmissionBinding,
        registerModuleBinding,
      }}
    >
      {children}
    </VoiceContext.Provider>
  );
}
