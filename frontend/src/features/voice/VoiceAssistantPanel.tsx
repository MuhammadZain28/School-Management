import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { HelpCircle, Keyboard, Mic, MicOff, Send, ShieldAlert, X } from "lucide-react";
import { useVoiceCatalogueQuery } from "./api";
import { useVoiceAssistant } from "./VoiceContext";
import type { Schemas } from "../../lib/api";

export function VoiceAssistantPanel() {
  const {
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
    activeField,
    pendingConfirmation,
    isBusy,
    startListening,
    stopListening,
    submitCommandText,
    confirmPending,
    cancelPending,
  } = useVoiceAssistant();

  const [manualInput, setManualInput] = useState("");
  const [showHelp, setShowHelp] = useState(false);
  const [showTextInput, setShowTextInput] = useState(false);
  const catalogue = useVoiceCatalogueQuery();

  if (!drawerOpen) return null;

  const displayedField = targetField ?? activeField;
  const fieldLabel = displayedField ? displayedField.replace(/_/g, " ") : null;

  // YouTube-style live caption: show streaming interim speech first, then last recognized text, then guidance
  const liveCaption = interimText
    ? interimText
    : voiceState === "listening" && !recognizedText
      ? fieldLabel
        ? `Listening for ${fieldLabel}...`
        : "Listening..."
      : recognizedText
        ? `"${recognizedText}"`
        : assistantMessage;

  function handleManualSubmit(event: FormEvent) {
    event.preventDefault();
    if (!manualInput.trim()) return;
    const text = manualInput.trim();
    setManualInput("");
    void submitCommandText(text, 1.0);
  }

  return (
    <aside
      aria-label="Voice Assistant"
      className="no-print fixed bottom-4 left-1/2 z-50 flex w-fit max-w-[680px] -translate-x-1/2 flex-col items-center gap-2"
    >
      {/* Expandable popovers above the compact bar so page tables & forms stay visible */}
      {!voiceEnabled && (
        <div className="flex items-center gap-3 rounded-xl border border-warning-border bg-warning-bg px-4 py-2 text-xs text-text-main shadow-lg">
          <span className="font-semibold">Voice Assistant is disabled.</span>
          <Link
            to="/settings"
            className="btn btn-primary px-2.5 py-1 text-xs"
            onClick={() => setDrawerOpen(false)}
          >
            Open Settings
          </Link>
        </div>
      )}

      {voiceEnabled && pendingConfirmation && (
        <div
          role="alertdialog"
          aria-label="Confirm voice action"
          className="w-[460px] space-y-2 rounded-xl border-2 border-warning bg-warning-bg p-3 text-xs shadow-lg"
        >
          <div className="flex items-start gap-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
            <div>
              <p className="font-bold text-text-main">Confirmation Required</p>
              <p className="mt-0.5 text-text-secondary">{pendingConfirmation.summary}</p>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              className="btn btn-secondary px-3 py-1 text-xs"
              disabled={isBusy}
              onClick={() => void cancelPending()}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-primary px-3 py-1 text-xs"
              disabled={isBusy}
              onClick={() => void confirmPending()}
            >
              {isBusy ? "Confirming..." : "Confirm Action"}
            </button>
          </div>
        </div>
      )}

      {voiceEnabled && showHelp && catalogue.data && (
        <div className="max-h-60 w-[520px] overflow-y-auto rounded-xl border border-border-color bg-bg-card p-3 text-xs shadow-lg">
          <div className="mb-2 flex items-center justify-between">
            <p className="font-bold text-text-main">Supported English Commands</p>
            <button
              type="button"
              className="btn btn-ghost p-1"
              onClick={() => setShowHelp(false)}
              aria-label="Close commands list"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="space-y-1">
            {catalogue.data.map((item: Schemas["VoiceCommandCatalogItem"]) => (
              <button
                key={item.command_name}
                type="button"
                className="flex w-full items-center justify-between gap-3 rounded-md px-2 py-1 text-left hover:bg-bg-inset"
                onClick={() => {
                  setShowHelp(false);
                  void submitCommandText(item.canonical_phrase, 1.0);
                }}
              >
                <span className="font-semibold text-primary">"{item.canonical_phrase}"</span>
                <span className="truncate text-[11px] text-text-muted">{item.description}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {voiceEnabled && (showTextInput || !speechAvailable) && (
        <form
          onSubmit={handleManualSubmit}
          className="flex w-[440px] items-center gap-2 rounded-sm border border-border-color bg-bg-card px-3 py-1.5 shadow-lg"
        >
          <input
            type="text"
            className="h-7 min-w-0 flex-1 rounded-sm border border-border-input bg-bg-card px-2 text-xs text-text-main placeholder:text-text-muted focus:border-border-focus focus:outline-none focus:ring-2 focus:ring-border-focus"
            value={manualInput}
            onChange={(e) => setManualInput(e.target.value)}
            placeholder={
              fieldLabel
                ? `Type value for ${fieldLabel}...`
                : "Type a fixed command (e.g., Open Student Admission Page)"
            }
            aria-label="Voice command text input"
          />
          <button
            type="submit"
            className="btn btn-primary h-7 w-7 rounded-full p-0"
            disabled={isBusy || !manualInput.trim()}
            aria-label="Run fixed command"
          >
            <Send className="h-3 w-3" />
          </button>
        </form>
      )}

      {/* Compact YouTube-style floating voice bar */}
      <div className="flex items-center gap-2.5 rounded-full border border-border-color bg-bg-card py-1.5 ps-2 pe-2.5 shadow-lg">
        {isListening ? (
          <button
            type="button"
            className="flex h-8 w-8 shrink-0 animate-pulse items-center justify-center rounded-full bg-danger text-text-inverse"
            onClick={stopListening}
            aria-label="Stop Listening"
            title="Stop Listening"
          >
            <MicOff className="h-4 w-4" />
          </button>
        ) : (
          <button
            type="button"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-text-inverse hover:bg-primary-hover disabled:opacity-50"
            disabled={isBusy || !voiceEnabled}
            onClick={startListening}
            aria-label="Start Listening"
            title="Start Listening"
          >
            <Mic className="h-4 w-4" />
          </button>
        )}

        <div className="flex min-w-[200px] max-w-[420px] flex-col">
          <p
            className={`truncate text-xs font-medium ${
              interimText
                ? "text-primary"
                : voiceState === "error"
                  ? "text-danger"
                  : "text-text-main"
            }`}
            aria-live="polite"
            title={assistantMessage}
          >
            {liveCaption}
          </p>
          <p className="truncate text-[10px] text-text-muted">
            {fieldLabel ? (
              <>
                Field: <span className="font-semibold text-text-secondary">{fieldLabel}</span>
                {" · "}
              </>
            ) : null}
            {isListening
              ? "Listening continuously"
              : voiceState === "error"
                ? assistantMessage
                : recognizedText
                  ? assistantMessage
                  : "Audio never stored"}
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-0.5 border-s border-border-color ps-1.5">
          <button
            type="button"
            className="btn btn-primary h-7 w-7 rounded-full p-0"
            onClick={() => setShowTextInput((v) => !v)}
            aria-label="Toggle command text input"
            title="Type command"
          >
            <Keyboard className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            className="btn btn-primary h-7 w-7 rounded-full p-0"
            onClick={() => setShowHelp((v) => !v)}
            aria-label="Toggle supported voice commands"
            title="Commands"
          >
            <HelpCircle className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            className="btn btn-primary h-7 w-7 rounded-full p-0"
            onClick={() => {
              stopListening();
              setDrawerOpen(false);
            }}
            aria-label="Close voice assistant panel"
            title="Close"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </aside>
  );
}
