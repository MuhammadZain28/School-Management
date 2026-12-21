import React, { useState } from "react";
import { Pagination } from "./CrudUI";

export interface ColumnDef<T> {
  key: string;
  header: string;
  align?: "left" | "right" | "center";
  render: (row: T) => React.ReactNode;
}

type DataTableSearch<T> = {
  label: string;
  placeholder: string;
  getSearchText: (row: T) => string;
};

export function DataTable<T>({
  columns,
  data,
  rowKey,
  onRowClick,
  empty,
  search,
  pageSize,
}: {
  columns: ColumnDef<T>[];
  data: T[];
  rowKey: (row: T) => string | number;
  onRowClick?: (row: T) => void;
  empty?: React.ReactNode;
  search?: DataTableSearch<T>;
  pageSize?: number;
}) {
  const [searchText, setSearchText] = useState("");
  const [page, setPage] = useState(1);
  const normalizedSearch = searchText.trim().toLocaleLowerCase();
  const filteredData = search && normalizedSearch
    ? data.filter((row) => search.getSearchText(row).toLocaleLowerCase().includes(normalizedSearch))
    : data;
  const totalPages = pageSize ? Math.max(1, Math.ceil(filteredData.length / pageSize)) : 1;
  const currentPage = Math.min(page, totalPages);
  const visibleData = pageSize
    ? filteredData.slice((currentPage - 1) * pageSize, currentPage * pageSize)
    : filteredData;

  return (
    <div>
      {search && (
        <div className="mb-3">
          <label className="field-wrap max-w-sm">
            <span>{search.label}</span>
            <input
              className="h-10 w-full rounded-sm border border-border-input bg-bg-card px-3 text-sm text-text-main placeholder:text-text-muted focus:border-border-focus focus:outline-none focus:ring-2 focus:ring-border-focus"
              type="search"
              aria-label={search.label}
              placeholder={search.placeholder}
              value={searchText}
              onChange={(event) => {
                setSearchText(event.target.value);
                setPage(1);
              }}
            />
          </label>
        </div>
      )}
      {visibleData.length === 0 && empty ? (
        empty
      ) : (
        <div className="table-container" tabIndex={0}>
          <table className="dwbi-table">
            <thead>
              <tr>
                {columns.map((col) => (
                  <th
                    key={col.key}
                    className={
                      col.align === "right"
                        ? "text-right"
                        : col.align === "center"
                          ? "text-center"
                          : "text-left"
                    }
                  >
                    {col.header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visibleData.map((row) => (
                <tr
                  key={rowKey(row)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={onRowClick ? "cursor-pointer" : undefined}
                >
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      className={
                        col.align === "right"
                          ? "text-right"
                          : col.align === "center"
                            ? "text-center"
                            : "text-left"
                      }
                    >
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {pageSize !== undefined && (
        <Pagination
          page={currentPage}
          pageSize={pageSize}
          total={filteredData.length}
          onChange={setPage}
        />
      )}
    </div>
  );
}
