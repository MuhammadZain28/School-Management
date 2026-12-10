import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { HelpCircle, Mic, MicOff, Send, ShieldAlert, Volume2, X } from "lucide-react";
import { useVoiceCatalogueQuery } from "./api";
import { useVoiceAssistant } from "./VoiceContext";
import type { Schemas } from "../../lib/api";

const STATE_BADGE: Record<string, { label: string; cls: string }> = {
  idle: { label: "Idle", cls: "badge-default" },
  listening: { label: "Listening", cls: "badge-danger" },
  recognizing: { label: "Recognizing", cls: "badge-info" },
  matching: { label: "Matching", cls: "badge-info" },
  executing: { label: "Executing", cls: "badge-info" },
  awaiting_input: { label: "Awaiting Field Value", cls: "badge-warning" },
  awaiting_confirmation: { label: "Confirmation Required", cls: "badge-warning" },
  completed: { label: "Completed", cls: "badge-success" },
  error: { label: "Attention Needed", cls: "badge-danger" },
};

export function VoiceAssistantPanel() {
  const {
    drawerOpen,
    setDrawerOpen,
    voiceEnabled,
    speechAvailable,
    voiceState,
    recognizedText,
    assistantMessage,
    targetField,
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
  const catalogue = useVoiceCatalogueQuery();

  if (!drawerOpen) return null;

  const badge = STATE_BADGE[voiceState] ?? STATE_BADGE.idle;
  const isListening = voiceState === "listening";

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
      className="no-print fixed bottom-5 right-5 z-50 w-[460px] rounded-2xl border border-border-color bg-bg-card p-5 shadow-lg"
    >
      <div className="flex items-center justify-between gap-2 border-b border-border-color pb-3">
        <div className="flex items-center gap-2.5">
          <div
            className={`flex h-9 w-9 items-center justify-center rounded-full ${
              isListening ? "animate-pulse bg-danger text-text-inverse" : "bg-primary text-text-inverse"
            }`}
          >
            <Volume2 className="h-4 w-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold text-text-main">English Voice Assistant</h2>
              <span className={`badge ${badge.cls}`}>{badge.label}</span>
            </div>
            <p className="text-[11px] text-text-muted">
              Fixed command catalogue · User-activated · Audio is never stored
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            className="btn btn-ghost p-1.5 text-xs"
            onClick={() => setShowHelp((v) => !v)}
            aria-label="Toggle supported voice commands"
            title="Supported commands"
          >
            <HelpCircle className="h-4 w-4" />
          </button>
          <button
            type="button"
            className="btn btn-ghost p-1.5 text-xs"
            onClick={() => {
              stopListening();
              setDrawerOpen(false);
            }}
            aria-label="Close voice assistant panel"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {!voiceEnabled ? (
        <div className="mt-4 space-y-3 rounded-xl border border-warning-border bg-warning-bg p-4 text-xs text-text-main">
          <p className="font-semibold">Voice Assistant is currently disabled.</p>
          <p className="text-text-secondary">
            Enable the fixed-command English Voice Assistant in Settings to activate microphone or
            voice-command entry. All workflows remain fully usable with mouse and keyboard.
          </p>
          <Link
            to="/settings"
            className="btn btn-primary inline-flex px-3 py-1.5 text-xs"
            onClick={() => setDrawerOpen(false)}
          >
            Open Settings
          </Link>
        </div>
      ) : (
        <div className="mt-4 space-y-3">
          {!speechAvailable && (
            <div className="rounded-lg border border-info-border bg-info-bg px-3 py-2 text-xs text-text-main">
              Browser Speech Recognition API is unavailable in this desktop webview. Use the command
              input below or complete forms with mouse and keyboard.
            </div>
          )}

          {/* Controls */}
          <div className="flex items-center gap-2">
            {isListening ? (
              <button
                type="button"
                className="btn btn-danger flex-1 justify-center px-3 py-2 text-xs"
                onClick={stopListening}
              >
                <MicOff className="h-4 w-4" />
                Stop Listening
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-primary flex-1 justify-center px-3 py-2 text-xs"
                disabled={isBusy}
                onClick={startListening}
              >
                <Mic className="h-4 w-4" />
                Start Listening
              </button>
            )}
            <button
              type="button"
              className="btn btn-secondary px-3 py-2 text-xs"
              onClick={() => setShowHelp((v) => !v)}
            >
              {showHelp ? "Hide Help" : "Commands"}
            </button>
          </div>

          {/* Visible recognized text & assistant feedback */}
          <div className="space-y-2 rounded-xl border border-border-color bg-bg-inset p-3 text-xs">
            <div>
              <span className="font-semibold uppercase tracking-wide text-text-muted">
                Recognized Speech:
              </span>{" "}
              <span className="font-medium text-text-main">
                {recognizedText || "—"}
              </span>
            </div>
            {targetField && (
              <div>
                <span className="font-semibold uppercase tracking-wide text-text-muted">
                  Target Field:
                </span>{" "}
                <span className="font-semibold text-primary">
                  {targetField.replace(/_/g, " ")}
                </span>
              </div>
            )}
            <p className="text-sm font-medium text-text-main">{assistantMessage}</p>
          </div>

          {/* Pending action confirmation */}
          {pendingConfirmation && (
            <div
              role="alertdialog"
              aria-label="Confirm voice action"
              className="space-y-2.5 rounded-xl border-2 border-warning bg-warning-bg p-3.5"
            >
              <div className="flex items-start gap-2">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
                <div className="text-xs">
                  <p className="font-bold text-text-main">Explicit Confirmation Required</p>
                  <p className="mt-0.5 text-text-secondary">{pendingConfirmation.summary}</p>
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  className="btn btn-secondary px-3 py-1.5 text-xs"
                  disabled={isBusy}
                  onClick={() => void cancelPending()}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className="btn btn-primary px-3 py-1.5 text-xs"
                  disabled={isBusy}
                  onClick={() => void confirmPending()}
                >
                  {isBusy ? "Confirming..." : "Confirm Action"}
                </button>
              </div>
            </div>
          )}

          {/* Command input / fallback */}
          <form onSubmit={handleManualSubmit} className="flex gap-2">
            <input
              type="text"
              className="h-9 flex-1 rounded-lg border border-border-input bg-bg-card px-3 text-xs text-text-main placeholder:text-text-muted focus:border-border-focus focus:outline-none focus:ring-2 focus:ring-border-focus"
              value={manualInput}
              onChange={(e) => setManualInput(e.target.value)}
              placeholder={
                targetField
                  ? `Enter value for ${targetField.replace(/_/g, " ")}...`
                  : "Type a fixed command (e.g., Open Student Admission Page)"
              }
              aria-label="Voice command text input"
            />
            <button
              type="submit"
              className="btn btn-secondary px-3 py-1.5 text-xs"
              disabled={isBusy || !manualInput.trim()}
              aria-label="Run fixed command"
            >
              <Send className="h-3.5 w-3.5" />
            </button>
          </form>

          {/* Supported commands reference */}
          {showHelp && catalogue.data && (
            <div className="max-h-56 overflow-y-auto rounded-xl border border-border-color bg-bg-inset p-3 text-xs">
              <p className="mb-2 font-bold text-text-main">Supported English Commands</p>
              <div className="space-y-1.5">
                {catalogue.data.map((item: Schemas["VoiceCommandCatalogItem"]) => (
                  <button
                    key={item.command_name}
                    type="button"
                    className="flex w-full items-center justify-between rounded-md px-2 py-1 text-left hover:bg-bg-card"
                    onClick={() => void submitCommandText(item.canonical_phrase, 1.0)}
                  >
                    <span className="font-semibold text-primary">"{item.canonical_phrase}"</span>
                    <span className="text-[11px] text-text-muted">{item.description}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
