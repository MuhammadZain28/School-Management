import React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || "Unexpected rendering error" };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-bg-main p-8">
          <div className="card-strong max-w-lg p-6">
            <div className="flex items-center gap-3 text-danger">
              <AlertTriangle className="h-6 w-6" />
              <h2 className="text-lg font-bold">Something went wrong</h2>
            </div>
            <p className="mt-2 text-sm text-text-secondary">{this.state.message}</p>
            <button
              type="button"
              className="btn btn-primary mt-4 px-4 py-2 text-sm"
              onClick={() => window.location.reload()}
            >
              <RefreshCw className="h-4 w-4" />
              Reload Application
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export function BackendOfflineScreen({
  error,
  onRetry,
}: {
  error: string;
  onRetry: () => void;
}) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-bg-main p-8">
      <div className="card-strong w-full max-w-lg p-8">
        <div className="flex items-center gap-3 text-danger">
          <AlertTriangle className="h-7 w-7" />
          <h2 className="text-xl font-bold text-text-main">Backend Service Unavailable</h2>
        </div>
        <p className="mt-3 text-sm text-text-secondary">
          The desktop application could not connect to the local School Management System API or
          PostgreSQL database.
        </p>
        <div className="mt-3 rounded-lg bg-bg-inset p-3 text-xs text-text-muted">{error}</div>
        <div className="mt-6 flex items-center gap-3">
          <button type="button" className="btn btn-primary px-4 py-2 text-sm" onClick={onRetry}>
            <RefreshCw className="h-4 w-4" />
            Retry Connection
          </button>
        </div>
      </div>
    </div>
  );
}
