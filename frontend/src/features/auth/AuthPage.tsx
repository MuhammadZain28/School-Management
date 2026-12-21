import { useState, type FormEvent } from "react";
import { Eye, EyeOff, LockKeyhole, School, ShieldCheck } from "lucide-react";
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
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);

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
    <main className="flex min-h-screen items-center justify-center bg-bg-main p-5 text-text-main lg:p-8">
      <section className="grid w-full max-w-5xl overflow-hidden rounded-xl border border-border-color bg-bg-card shadow-lg lg:grid-cols-[1.08fr_0.92fr]">
        <div className="relative hidden min-h-[620px] flex-col justify-between overflow-hidden bg-primary p-12 text-text-inverse lg:flex">
          <div className="absolute -end-24 -top-24 h-72 w-72 rounded-full border border-white/10" />
          <div className="absolute -end-8 top-20 h-44 w-44 rounded-full border border-white/10" />
          <div className="relative flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-md bg-white/10 ring-1 ring-white/15">
              <School className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight">School Manager</p>
              <p className="text-xs text-white/60">Administration workspace</p>
            </div>
          </div>

          <div className="relative max-w-md">
            <p className="mb-4 text-xs font-semibold uppercase tracking-[0.24em] text-white/55">
              One secure workspace
            </p>
            <h2 className="text-4xl font-bold leading-tight tracking-tight">
              Keep every school operation moving.
            </h2>
            <p className="mt-5 max-w-sm text-sm leading-6 text-white/65">
              Manage admissions, attendance, fees and reports from a focused desktop workspace.
            </p>
          </div>

          <div className="relative grid grid-cols-3 gap-3">
            {["Admissions", "Attendance", "Finance"].map((item) => (
              <div key={item} className="border-t border-white/15 pt-3">
                <p className="text-xs font-semibold text-white/85">{item}</p>
                <p className="mt-1 text-[11px] text-white/45">Managed securely</p>
              </div>
            ))}
          </div>
        </div>

        <div className="flex min-h-[620px] flex-col justify-center px-7 py-10 sm:px-12">
          <div className="mx-auto w-full max-w-sm">
            <div className="mb-8 lg:hidden">
              <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-md bg-primary text-text-inverse">
                <School className="h-5 w-5" />
              </div>
              <p className="text-sm font-bold">School Manager</p>
            </div>

            <div className="mb-7">
              <p className="mb-2 text-xs font-semibold uppercase tracking-[0.18em] text-primary">
                {setupRequired ? "Initial setup" : "Administrator"}
              </p>
              <h1 className="text-3xl font-bold tracking-tight">
                {setupRequired ? "Create your account" : "Welcome back"}
              </h1>
              <p className="mt-2 text-sm text-text-muted">
                {setupRequired
                  ? "Set a secure password for the administrator account."
                  : "Sign in to open your school workspace."}
              </p>
            </div>

            {setupRequired && (
              <div className="mb-5 flex gap-3 rounded-md border border-border-color bg-bg-inset p-3 text-xs leading-5 text-text-muted">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                <p>
                  The administrator username is <strong className="text-text-main">admin</strong>.
                </p>
              </div>
            )}

            <form className="space-y-5" onSubmit={(event) => void submit(event)}>
              {!setupRequired && (
                <div className="space-y-1.5">
                  <label htmlFor="admin-username" className="text-sm font-semibold">Username</label>
                  <input id="admin-username" className={`${inputClass} bg-bg-muted`} value="admin" disabled />
                </div>
              )}

              <div className="space-y-1.5">
                <label htmlFor="admin-password" className="text-sm font-semibold">Password</label>
                <div className="relative">
                  <LockKeyhole className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" />
                  <input
                    id="admin-password"
                    className={`${inputClass} ps-10 pe-11`}
                    type={showPassword ? "text" : "password"}
                    autoComplete={setupRequired ? "new-password" : "current-password"}
                    minLength={setupRequired ? 8 : 1}
                    maxLength={128}
                    required
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                  />
                  <button
                    type="button"
                    className="absolute end-2 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-md text-text-muted hover:bg-bg-muted hover:text-text-main"
                    onClick={() => setShowPassword((visible) => !visible)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {setupRequired && <p className="text-xs text-text-muted">Use at least 8 characters.</p>}
              </div>

              {setupRequired && (
                <div className="space-y-1.5">
                  <label htmlFor="admin-password-confirm" className="text-sm font-semibold">Confirm password</label>
                  <div className="relative">
                    <LockKeyhole className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" />
                    <input
                      id="admin-password-confirm"
                      className={`${inputClass} ps-10 pe-11`}
                      type={showConfirmation ? "text" : "password"}
                      autoComplete="new-password"
                      minLength={8}
                      maxLength={128}
                      required
                      value={confirmation}
                      onChange={(event) => setConfirmation(event.target.value)}
                    />
                    <button
                      type="button"
                      className="absolute end-2 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-md text-text-muted hover:bg-bg-muted hover:text-text-main"
                      onClick={() => setShowConfirmation((visible) => !visible)}
                      aria-label={showConfirmation ? "Hide confirmed password" : "Show confirmed password"}
                    >
                      {showConfirmation ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
              )}

              {error && (
                <p role="alert" className="rounded-sm border border-danger-border bg-danger-bg p-3 text-sm text-danger">
                  {error}
                </p>
              )}

              <button type="submit" className="btn btn-primary w-full justify-center rounded-md px-4 py-3 text-sm" disabled={pending}>
                {pending ? "Please wait..." : setupRequired ? "Create administrator account" : "Sign in"}
              </button>
            </form>

            <p className="mt-7 text-center text-[11px] text-text-muted">
              Authorized personnel only
            </p>
          </div>
        </div>
      </section>
    </main>
  );
}
