import { useState } from "react";
import { Plus } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/ToastProvider";
import { ErrorState, FormField, inputClass, LoadingState, PageHeading } from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { formatMoney } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import { useAcademicYearsQuery, useClassesQuery } from "../academic/api";
import {
  useBooksQuery,
  useCreateBookMutation,
  useCreatePackageMutation,
  usePackagesQuery,
  useReplacePackageItemsMutation,
  useUpdateBookMutation,
  useUpdatePackageMutation,
} from "./api";

type Book = Schemas["BookRead"];
type BookPackage = Schemas["BookPackageRead"];

export function BooksPage() {
  const [classFilter, setClassFilter] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [bookFormOpen, setBookFormOpen] = useState(false);
  const [packageFormOpen, setPackageFormOpen] = useState(false);
  const [editingBook, setEditingBook] = useState<Book | null>(null);
  const [editingPackage, setEditingPackage] = useState<BookPackage | null>(null);
  const classes = useClassesQuery();
  const years = useAcademicYearsQuery();
  const books = useBooksQuery();
  const packages = usePackagesQuery(classFilter ? Number(classFilter) : undefined, yearFilter ? Number(yearFilter) : undefined);
  const createBook = useCreateBookMutation();
  const updateBook = useUpdateBookMutation();
  const createPackage = useCreatePackageMutation();
  const updatePackage = useUpdatePackageMutation();
  const replaceItems = useReplacePackageItemsMutation();
  const toast = useToast();
  const visibleBooks = books.data?.filter((book: Book) => !classFilter || book.class_id === Number(classFilter)) ?? [];

  if (classes.isLoading || years.isLoading || books.isLoading || packages.isLoading) return <LoadingState label="Loading books and course packages..." />;
  if (classes.isError || years.isError || books.isError || packages.isError || !classes.data || !years.data || !books.data || !packages.data) {
    return <ErrorState label="Unable to load books and packages. Check the backend connection and try again." />;
  }

  const bookColumns: ColumnDef<Book>[] = [
    { key: "name", header: "Book", render: (row) => <span className="font-semibold">{row.book_name}</span> },
    { key: "class", header: "Class", render: (row) => classes.data?.find((item: Schemas["SchoolClassRead"]) => item.id === row.class_id)?.class_name ?? "—" },
    { key: "price", header: "Individual price", align: "right", render: (row) => formatMoney(row.individual_price) },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.is_active ? "active" : "inactive"} /> },
    { key: "actions", header: "Actions", align: "right", render: (row) => <button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={() => { setEditingBook(row); setBookFormOpen(true); setPackageFormOpen(false); }}>Edit</button> },
  ];
  const packageColumns: ColumnDef<BookPackage>[] = [
    { key: "package", header: "Package", render: (row) => <><span className="font-semibold">{row.package_name}</span><span className="block text-xs text-text-muted">{row.items.length} book(s)</span></> },
    { key: "class", header: "Class / year", render: (row) => `${row.class_name} · ${row.year_name}` },
    { key: "price", header: "Package price", align: "right", render: (row) => formatMoney(row.package_price) },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.is_active ? "active" : "inactive"} /> },
    { key: "actions", header: "Actions", align: "right", render: (row) => <button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={() => { setEditingPackage(row); setPackageFormOpen(true); setBookFormOpen(false); }}>Edit</button> },
  ];

  async function submitBook(payload: Schemas["BookCreate"] | Schemas["BookUpdate"]) {
    try {
      if (editingBook) await updateBook.mutateAsync({ id: editingBook.id, payload: payload as Schemas["BookUpdate"] });
      else await createBook.mutateAsync(payload as Schemas["BookCreate"]);
      toast.pushToast("success", editingBook ? "Book updated." : "Book added.");
      setBookFormOpen(false);
      setEditingBook(null);
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  async function submitPackage(payload: Schemas["BookPackageCreate"] | Schemas["BookPackageUpdate"], bookIds: number[]) {
    try {
      if (editingPackage) {
        await updatePackage.mutateAsync({ id: editingPackage.id, payload: payload as Schemas["BookPackageUpdate"] });
        await replaceItems.mutateAsync({ id: editingPackage.id, book_ids: bookIds });
      } else {
        await createPackage.mutateAsync(payload as Schemas["BookPackageCreate"]);
      }
      toast.pushToast("success", editingPackage ? "Course package updated." : "Course package created.");
      setPackageFormOpen(false);
      setEditingPackage(null);
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  return (
    <div className="space-y-5">
      <PageHeading title="Books & packages" description="Manage the class book catalogue and academic-year course packages." action={<div className="flex gap-2"><button type="button" className="btn btn-secondary px-3 py-2 text-sm" onClick={() => { setEditingBook(null); setBookFormOpen((value) => !value); setPackageFormOpen(false); }}><Plus className="h-4 w-4" />Add book</button><button type="button" className="btn btn-primary px-3 py-2 text-sm" onClick={() => { setEditingPackage(null); setPackageFormOpen((value) => !value); setBookFormOpen(false); }}><Plus className="h-4 w-4" />New package</button></div>} />
      <section className="card flex flex-wrap items-end gap-3 p-4">
        <FormField label="Filter by class"><select className={`${inputClass} min-w-40`} value={classFilter} onChange={(e) => setClassFilter(e.target.value)}><option value="">All classes</option>{classes.data.map((item: Schemas["SchoolClassRead"]) => <option key={item.id} value={item.id}>{item.class_name}</option>)}</select></FormField>
        <FormField label="Academic year"><select className={`${inputClass} min-w-44`} value={yearFilter} onChange={(e) => setYearFilter(e.target.value)}><option value="">All years</option>{years.data.map((year: Schemas["AcademicYearRead"]) => <option key={year.id} value={year.id}>{year.year_name}{year.is_current ? " (Current)" : ""}</option>)}</select></FormField>
        <span className="pb-2 text-xs text-text-muted">{books.data.length} book(s) · {packages.data.length} package(s)</span>
      </section>
      {bookFormOpen && <BookForm key={editingBook?.id ?? "new-book"} classes={classes.data} book={editingBook} pending={createBook.isPending || updateBook.isPending} onCancel={() => { setBookFormOpen(false); setEditingBook(null); }} onSubmit={submitBook} />}
      {packageFormOpen && <PackageForm key={editingPackage?.id ?? "new-package"} classes={classes.data} years={years.data} books={books.data} selectedClassId={classFilter ? Number(classFilter) : undefined} pkg={editingPackage} pending={createPackage.isPending || updatePackage.isPending || replaceItems.isPending} onCancel={() => { setPackageFormOpen(false); setEditingPackage(null); }} onSubmit={submitPackage} />}
      <section className="card p-4 sm:p-5"><h2 className="mb-3 text-lg font-bold">Book catalogue</h2><DataTable columns={bookColumns} data={visibleBooks} rowKey={(row) => row.id} empty={<EmptyState title="No books yet" description="Add books to make them available for packages and invoices." />} /></section>
      <section className="card p-4 sm:p-5"><h2 className="mb-3 text-lg font-bold">Course packages</h2><DataTable columns={packageColumns} data={packages.data} rowKey={(row) => row.id} empty={<EmptyState title="No course packages" description="Packages combine books for a class and academic year." />} /></section>
    </div>
  );
}

function BookForm({ classes, book, pending, onCancel, onSubmit }: {
  classes: Schemas["SchoolClassRead"][];
  book: Book | null;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (payload: Schemas["BookCreate"] | Schemas["BookUpdate"]) => Promise<void>;
}) {
  const [classId, setClassId] = useState(String(book?.class_id ?? ""));
  const [name, setName] = useState(book?.book_name ?? "");
  const [price, setPrice] = useState(book?.individual_price ?? "");
  const [active, setActive] = useState(book?.is_active ?? true);
  return (
    <form className="card space-y-4 p-5" onSubmit={(event) => {
      event.preventDefault();
      if (book) void onSubmit({ book_name: name.trim(), individual_price: price, is_active: active });
      else void onSubmit({ class_id: Number(classId), book_name: name.trim(), individual_price: price, is_active: active });
    }}>
      <div className="flex items-center justify-between"><h2 className="text-lg font-bold">{book ? "Edit book" : "Add book"}</h2><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={onCancel}>Close</button></div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FormField label="Class"><select className={inputClass} required disabled={Boolean(book)} value={classId} onChange={(e) => setClassId(e.target.value)}><option value="">Select class</option>{classes.map((item: Schemas["SchoolClassRead"]) => <option key={item.id} value={item.id}>{item.class_name}</option>)}</select></FormField>
        <FormField label="Book name"><input className={inputClass} required maxLength={150} value={name} onChange={(e) => setName(e.target.value)} /></FormField>
        <FormField label="Individual price (Rs.)"><input className={inputClass} required inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} /></FormField>
        <label className="checkbox-field self-end pb-2"><input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />Active</label>
      </div>
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending}>{pending ? "Saving..." : book ? "Save book" : "Create book"}</button></div>
    </form>
  );
}

function PackageForm({ classes, years, books, selectedClassId, pkg, pending, onCancel, onSubmit }: {
  classes: Schemas["SchoolClassRead"][];
  years: Schemas["AcademicYearRead"][];
  books: Book[];
  selectedClassId?: number;
  pkg: BookPackage | null;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (payload: Schemas["BookPackageCreate"] | Schemas["BookPackageUpdate"], bookIds: number[]) => Promise<void>;
}) {
  const [classId, setClassId] = useState(String(pkg?.class_id ?? selectedClassId ?? ""));
  const [yearId, setYearId] = useState(String(pkg?.academic_year_id ?? years.find((year: Schemas["AcademicYearRead"]) => year.is_current)?.id ?? ""));
  const [name, setName] = useState(pkg?.package_name ?? "");
  const [price, setPrice] = useState(pkg?.package_price ?? "");
  const [active, setActive] = useState(pkg?.is_active ?? true);
  const [bookIds, setBookIds] = useState<number[]>(pkg?.items.map((item) => item.book_id) ?? []);
  const availableBooks = books.filter((book) => book.class_id === Number(classId));
  const setSelected = (id: number, checked: boolean) => setBookIds((current) => checked ? [...current, id] : current.filter((value) => value !== id));
  return (
    <form className="card space-y-4 p-5" onSubmit={(event) => {
      event.preventDefault();
      if (pkg) void onSubmit({ package_name: name.trim(), package_price: price, is_active: active }, bookIds);
      else void onSubmit({ class_id: Number(classId), academic_year_id: Number(yearId), package_name: name.trim(), package_price: price, is_active: active, book_ids: bookIds }, bookIds);
    }}>
      <div className="flex items-center justify-between"><div><h2 className="text-lg font-bold">{pkg ? "Edit course package" : "Create course package"}</h2><p className="text-xs text-text-muted">Books must belong to the selected class.</p></div><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={onCancel}>Close</button></div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FormField label="Class"><select className={inputClass} required disabled={Boolean(pkg)} value={classId} onChange={(e) => { setClassId(e.target.value); setBookIds([]); }}><option value="">Select class</option>{classes.map((item: Schemas["SchoolClassRead"]) => <option key={item.id} value={item.id}>{item.class_name}</option>)}</select></FormField>
        <FormField label="Academic year"><select className={inputClass} required disabled={Boolean(pkg)} value={yearId} onChange={(e) => setYearId(e.target.value)}><option value="">Select year</option>{years.map((year: Schemas["AcademicYearRead"]) => <option key={year.id} value={year.id}>{year.year_name}</option>)}</select></FormField>
        <FormField label="Package name"><input className={inputClass} required maxLength={150} value={name} onChange={(e) => setName(e.target.value)} /></FormField>
        <FormField label="Package price (Rs.)"><input className={inputClass} required inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} /></FormField>
      </div>
      <label className="checkbox-field"><input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />Package active</label>
      <fieldset className="rounded-lg border border-border-color p-3"><legend className="px-1 text-sm font-semibold">Included books</legend>{availableBooks.length ? <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{availableBooks.map((book) => <label key={book.id} className="checkbox-field"><input type="checkbox" checked={bookIds.includes(book.id)} onChange={(e) => setSelected(book.id, e.target.checked)} />{book.book_name} <span className="text-xs text-text-muted">({formatMoney(book.individual_price)})</span></label>)}</div> : <p className="text-sm text-text-muted">No books configured for this class yet.</p>}</fieldset>
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending || !classId || !yearId}>{pending ? "Saving..." : pkg ? "Save package" : "Create package"}</button></div>
    </form>
  );
}
