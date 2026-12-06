import { useQuery } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const reportKeys = {
  dashboard: ["dashboard"] as const,
  feeCollection: (granularity: string, from: string, to: string) =>
    ["report-fee-collection", granularity, from, to] as const,
  outstanding: (classId?: number) => ["report-outstanding", classId ?? "all"] as const,
  studentAtt: (scope: string, date: string, month: number, year: number, classId?: number) =>
    ["report-student-att", scope, date, month, year, classId ?? "all"] as const,
  teacherAtt: (scope: string, date: string, month: number, year: number) =>
    ["report-teacher-att", scope, date, month, year] as const,
  bookSales: (from: string, to: string) => ["report-book-sales", from, to] as const,
  admissions: (from: string, to: string, classId?: number) =>
    ["report-admissions", from, to, classId ?? "all"] as const,
};

export function useDashboardQuery() {
  return useQuery({
    queryKey: reportKeys.dashboard,
    queryFn: () => apiRequest<Schemas["DashboardResponse"]>("/api/v1/dashboard"),
  });
}

export function useFeeCollectionReportQuery(
  granularity: "daily" | "monthly" | "yearly",
  fromDate: string,
  toDate: string,
) {
  return useQuery({
    queryKey: reportKeys.feeCollection(granularity, fromDate, toDate),
    queryFn: () => {
      const params = new URLSearchParams({ granularity });
      if (fromDate) params.set("from_date", fromDate);
      if (toDate) params.set("to_date", toDate);
      return apiRequest<Schemas["FeeCollectionReport"]>(
        `/api/v1/reports/fee-collection?${params.toString()}`,
      );
    },
  });
}

export function useOutstandingReportQuery(classId?: number) {
  return useQuery({
    queryKey: reportKeys.outstanding(classId),
    queryFn: () => {
      const qs = classId ? `?class_id=${classId}` : "";
      return apiRequest<Schemas["OutstandingReport"]>(`/api/v1/reports/outstanding${qs}`);
    },
  });
}

export function useStudentAttendanceReportQuery(
  scope: "daily" | "monthly" | "class",
  date: string,
  month: number,
  year: number,
  classId?: number,
) {
  return useQuery({
    queryKey: reportKeys.studentAtt(scope, date, month, year, classId),
    queryFn: () => {
      const params = new URLSearchParams({ scope, month: String(month), year: String(year) });
      if (date) params.set("date", date);
      if (classId) params.set("class_id", String(classId));
      return apiRequest<Schemas["StudentAttendanceReport"]>(
        `/api/v1/reports/attendance/students?${params.toString()}`,
      );
    },
  });
}

export function useTeacherAttendanceReportQuery(
  scope: "daily" | "monthly",
  date: string,
  month: number,
  year: number,
) {
  return useQuery({
    queryKey: reportKeys.teacherAtt(scope, date, month, year),
    queryFn: () => {
      const params = new URLSearchParams({ scope, month: String(month), year: String(year) });
      if (date) params.set("date", date);
      return apiRequest<Schemas["TeacherAttendanceReport"]>(
        `/api/v1/reports/attendance/teachers?${params.toString()}`,
      );
    },
  });
}

export function useBookSalesReportQuery(fromDate: string, toDate: string) {
  return useQuery({
    queryKey: reportKeys.bookSales(fromDate, toDate),
    queryFn: () => {
      const params = new URLSearchParams();
      if (fromDate) params.set("from_date", fromDate);
      if (toDate) params.set("to_date", toDate);
      return apiRequest<Schemas["BookSalesReport"]>(
        `/api/v1/reports/book-sales?${params.toString()}`,
      );
    },
  });
}

export function useAdmissionsReportQuery(fromDate: string, toDate: string, classId?: number) {
  return useQuery({
    queryKey: reportKeys.admissions(fromDate, toDate, classId),
    queryFn: () => {
      const params = new URLSearchParams();
      if (fromDate) params.set("from_date", fromDate);
      if (toDate) params.set("to_date", toDate);
      if (classId) params.set("class_id", String(classId));
      return apiRequest<Schemas["AdmissionsReport"]>(
        `/api/v1/reports/admissions?${params.toString()}`,
      );
    },
  });
}
