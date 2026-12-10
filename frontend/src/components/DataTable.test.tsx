import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { DataTable, type ColumnDef } from "./DataTable";

type Row = {
  id: number;
  name: string;
};

const rows: Row[] = [
  { id: 1, name: "Class 1" },
  { id: 2, name: "Class 2" },
  { id: 3, name: "Class 3" },
];

const columns: ColumnDef<Row>[] = [
  { key: "name", header: "Name", render: (row) => row.name },
];

it("filters rows and paginates the filtered results", () => {
  render(
    <DataTable
      columns={columns}
      data={rows}
      rowKey={(row) => row.id}
      pageSize={2}
      search={{
        label: "Search classes",
        placeholder: "Class name",
        getSearchText: (row) => row.name,
      }}
    />,
  );

  const table = screen.getByRole("table");
  expect(within(table).getByText("Class 1")).toBeInTheDocument();
  expect(within(table).getByText("Class 2")).toBeInTheDocument();
  expect(within(table).queryByText("Class 3")).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Next" }));
  expect(within(table).getByText("Class 3")).toBeInTheDocument();

  fireEvent.change(screen.getByRole("searchbox", { name: "Search classes" }), {
    target: { value: "class 1" },
  });
  expect(within(table).getByText("Class 1")).toBeInTheDocument();
  expect(within(table).queryByText("Class 3")).not.toBeInTheDocument();
  expect(screen.getByText("1 / 1")).toBeInTheDocument();
});
