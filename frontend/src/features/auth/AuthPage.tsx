import { useState, type FormEvent } from "react";
import { School } from "lucide-react";
import { inputClass } from "../../components/CrudUI";
import { apiRequest, setAuthToken, type Schemas } from "../../lib/api";

export function AuthPage({
  setupRequired,
  onAuthenticated,
}: {
  setupRequired: boolean;
  onAuthenticated: () => void;
}) {
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (setupRequired && password !== confirmation) {
      setError("Passwords do not match.");
      return;
    }

    setPending(true);
    try {
      const response = setupRequired
        ? await apiRequest<Schemas["AdminAuthResponse"]>("/api/v1/auth/setup", {
            method: "POST",
            body: JSON.stringify({ password }),
          })
        : await apiRequest<Schemas["AdminAuthResponse"]>("/api/v1/auth/login", {
            method: "POST",
            body: JSON.stringify({ username: "admin", password }),
          });
      setAuthToken(response.access_token);
      onAuthenticated();
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Unable to sign in.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-bg-main px-4 py-10 text-text-main">
      <section className="card w-full max-w-md space-y-6 p-6 sm:p-8">
        <div className="flex flex-col items-center gap-3 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary text-text-inverse">
            <School className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold">School Manager</h1>
            <p className="mt-1 text-sm text-text-muted">
              {setupRequired ? "Set up the administrator account" : "Sign in to continue"}
            </p>
          </div>
        </div>
        {setupRequired && (
          <p className="rounded-lg border border-border-color bg-bg-inset p-3 text-sm text-text-muted">
            Create a password for the single administrator account. The username is <strong>admin</strong>.
          </p>
        )}
        {!setupRequired && (
          <div className="space-y-1">
            <label htmlFor="admin-username" className="block text-sm font-medium">Username</label>
            <input id="admin-username" className={inputClass} value="admin" disabled />
          </div>
        )}
        <form className="space-y-4" onSubmit={(event) => void submit(event)}>
          <div className="space-y-1">
            <label htmlFor="admin-password" className="block text-sm font-medium">Password</label>
            <input
              id="admin-password"
              className={inputClass}
              type="password"
              autoComplete={setupRequired ? "new-password" : "current-password"}
              minLength={setupRequired ? 8 : 1}
              maxLength={128}
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            {setupRequired && <p className="text-xs text-text-muted">Use at least 8 characters.</p>}
          </div>
          {setupRequired && (
            <div className="space-y-1">
              <label htmlFor="admin-password-confirm" className="block text-sm font-medium">Confirm password</label>
              <input
                id="admin-password-confirm"
                className={inputClass}
                type="password"
                autoComplete="new-password"
                minLength={8}
                maxLength={128}
                required
                value={confirmation}
                onChange={(event) => setConfirmation(event.target.value)}
              />
            </div>
          )}
          {error && <p role="alert" className="rounded-lg border border-danger-border bg-danger-bg p-3 text-sm text-danger">{error}</p>}
          <button type="submit" className="btn btn-primary w-full px-4 py-2.5 text-sm" disabled={pending}>
            {pending ? "Please wait..." : setupRequired ? "Create administrator account" : "Sign in"}
          </button>
        </form>
      </section>
    </main>
  );
}
