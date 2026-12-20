import { useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { ToastProvider, useToast } from "./components/ToastProvider";
import { LoadingState } from "./components/CrudUI";
import { DashboardPage } from "./features/reports/DashboardPage";
import { ReportsPage } from "./features/reports/ReportsPage";
import Header from "./components/layout/Header";
import Sidebar from "./components/layout/Sidebar";
import { AuthPage } from "./features/auth/AuthPage";
import { StudentsPage } from "./features/students/StudentsPage";
import { TeachersPage } from "./features/teachers/TeachersPage";
import { BooksPage } from "./features/books/BooksPage";
import { AcademicYearsPage } from "./features/academic/AcademicYearsPage";
import { ClassesPage } from "./features/academic/ClassesPage";
import { AttendancePage } from "./features/attendance/AttendancePage";
import { FeesPage } from "./features/fees/FeesPage";
import { SettingsPage } from "./features/settings/SettingsPage";
import { VoiceProvider } from "./features/voice/VoiceContext";
import { VoiceAssistantPanel } from "./features/voice/VoiceAssistantPanel";
import { UpdaterCheck } from "./components/UpdaterCheck";
import { PrintInvoicePage } from "./print/PrintInvoicePage";
import { PrintReceiptPage } from "./print/PrintReceiptPage";
import { apiRequest, clearAuthToken, type Schemas } from "./lib/api";
import { getFriendlyErrorMessage } from "./lib/errors";
import "./App.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function AppShell() {
  const [authMode, setAuthMode] = useState<"checking" | "setup" | "login" | "authenticated" | "error">("checking");
  const [setupRequired, setSetupRequired] = useState(false);
  const [authError, setAuthError] = useState("");
  const [checkAttempt, setCheckAttempt] = useState(0);
  const [resolvedTheme, setResolvedTheme] = useState<"light" | "dark">(() =>
    localStorage.getItem("school-theme") === "dark" ? "dark" : "light",
  );
  const toast = useToast();

  useEffect(() => {
    document.documentElement.classList.toggle("dark", resolvedTheme === "dark");
    localStorage.setItem("school-theme", resolvedTheme);
  }, [resolvedTheme]);

  useEffect(() => {
    let active = true;
    setAuthMode("checking");
    apiRequest<Schemas["AuthStatusResponse"]>("/api/v1/auth/status")
      .then((result) => {
        if (!active) return;
        setSetupRequired(result.setup_required);
        if (result.authenticated) {
          setAuthMode("authenticated");
        } else {
          clearAuthToken();
          setAuthMode(result.setup_required ? "setup" : "login");
        }
      })
      .catch((error: unknown) => {
        if (!active) return;
        setAuthError(getFriendlyErrorMessage(error));
        setAuthMode("error");
      });
    return () => {
      active = false;
    };
  }, [checkAttempt]);

  useEffect(() => {
    const onSessionExpired = () => {
      queryClient.clear();
      setSetupRequired(false);
      setAuthMode("login");
    };
    window.addEventListener("school-admin-session-expired", onSessionExpired);
    return () => window.removeEventListener("school-admin-session-expired", onSessionExpired);
  }, []);

  async function logout() {
    try {
      await apiRequest<void>("/api/v1/auth/logout", { method: "POST" });
    } catch (error) {
      toast.pushToast("error", `Could not end the server session: ${getFriendlyErrorMessage(error)}`);
    } finally {
      clearAuthToken();
      queryClient.clear();
      setAuthMode("login");
    }
  }

  if (authMode === "checking") {
    return <main className="min-h-screen bg-bg-main p-8"><LoadingState label="Checking administrator session..." /></main>;
  }
  if (authMode === "error") {
    return (
      <main className="flex min-h-screen items-center justify-center bg-bg-main px-4 text-text-main">
        <section className="card max-w-md space-y-4 p-6 text-center">
          <h1 className="text-lg font-bold">Unable to connect</h1>
          <p className="text-sm text-text-muted">{authError}</p>
          <button type="button" className="btn btn-primary px-4 py-2 text-sm" onClick={() => setCheckAttempt((attempt) => attempt + 1)}>Retry</button>
        </section>
      </main>
    );
  }
  if (authMode === "setup" || authMode === "login") {
    return (
      <AuthPage
        setupRequired={setupRequired}
        onAuthenticated={() => setAuthMode("authenticated")}
      />
    );
  }

  return (
    <VoiceProvider>
      <Routes>
        <Route path="/print/invoice/:id" element={<PrintInvoicePage />} />
        <Route path="/print/receipt/:id" element={<PrintReceiptPage />} />
        <Route
          path="*"
          element={
            <div className="min-h-screen bg-bg-main text-text-main">
              <Header admin={{ username: "admin" }} onLogout={() => void logout()} />
              <Sidebar
                admin={{ username: "admin" }}
                resolvedTheme={resolvedTheme}
                toggleTheme={() =>
                  setResolvedTheme((current) => (current === "light" ? "dark" : "light"))
                }
              />
              <div className="min-h-screen ps-17">
                <main className="mx-auto p-4">
                  <Routes>
                    <Route path="/" element={<DashboardPage />} />
                    <Route path="/students" element={<StudentsPage />} />
                    <Route path="/students/new" element={<StudentsPage defaultShowAdmission />} />
                    <Route path="/teachers" element={<TeachersPage />} />
                    <Route path="/attendance" element={<AttendancePage />} />
                    <Route
                      path="/attendance/students"
                      element={<AttendancePage defaultMode="students" />}
                    />
                    <Route
                      path="/attendance/teachers"
                      element={<AttendancePage defaultMode="teachers" />}
                    />
                    <Route path="/books" element={<BooksPage />} />
                    <Route path="/academic-years" element={<AcademicYearsPage />} />
                    <Route path="/classes" element={<ClassesPage />} />
                    <Route path="/fees" element={<FeesPage />} />
                    <Route path="/fees/invoices/new" element={<FeesPage defaultNewInvoice />} />
                    <Route path="/settings" element={<SettingsPage />} />
                    <Route path="/reports" element={<ReportsPage />} />
                  </Routes>
                </main>
              </div>
              <VoiceAssistantPanel />
            </div>
          }
        />
      </Routes>
    </VoiceProvider>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <UpdaterCheck />
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <BrowserRouter>
            <AppShell />
          </BrowserRouter>
        </ToastProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}
