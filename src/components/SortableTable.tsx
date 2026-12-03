"use client";

import { useMemo, useState, type ReactNode } from "react";
import { formatMoney, formatPct, formatScore } from "@/lib/format";
import { ManagerLink } from "./ManagerLink";

export type CellFormat = "text" | "int" | "money" | "profit" | "pct" | "score" | "dec" | "luck";
export type CellValue = string | number | null;

export interface Column {
  key: string;
  label: string;
  format?: CellFormat;
  /** Row field used for sorting when it differs from the displayed field. */
  sortKey?: string;
  /** Row field holding a manager id: the cell text then links to that manager's profile. */
  managerKey?: string;
}

export type Row = Record<string, CellValue>;
type Sort = { key: string; dir: "asc" | "desc" };

function formatCell(value: CellValue, format: CellFormat = "text"): string {
  if (value === null || value === undefined) return "–";
  if (typeof value === "string") return value;
  switch (format) {
    case "money":
      return formatMoney(value);
    case "profit":
      return value > 0 ? `+${formatMoney(value)}` : formatMoney(value);
    case "pct":
      return formatPct(value);
    case "score":
      return formatScore(value);
    case "dec":
      return value.toFixed(2);
    case "luck":
      return value > 0 ? `+${value.toFixed(2)}` : value.toFixed(2);
    default:
      return String(value);
  }
}

function toneClass(value: CellValue, format?: CellFormat): string {
  if (typeof value !== "number") return "";
  if (format === "money" && value > 0) return "text-amber-300";
  if (format === "luck") return value > 0 ? "text-emerald-300" : value < 0 ? "text-rose-300" : "";
  if (format === "profit") return value > 0 ? "text-emerald-300" : value < 0 ? "text-rose-300" : "";
  return "";
}

function renderCell(row: Row, c: Column): ReactNode {
  const text = formatCell(row[c.key], c.format);
  const id = c.managerKey ? row[c.managerKey] : null;
  return typeof id === "string" ? <ManagerLink id={id} name={text} /> : text;
}
export function SortableTable({
  columns,
  rows,
  rowKey,
  defaultSort,
  caption,
}: {
  columns: Column[];
  rows: Row[];
  rowKey: string;
  defaultSort?: Sort;
  caption: string;
}) {
  const [sort, setSort] = useState<Sort | null>(defaultSort ?? null);

  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.key === sort.key);
    const field = col?.sortKey ?? sort.key;
    const dir = sort.dir === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const av = a[field];
      const bv = b[field];
      if (av === bv) return 0;
      if (av === null || av === undefined) return 1;
      if (bv === null || bv === undefined) return -1;
      if (typeof av === "number" && typeof bv === "number") return (av - bv) * dir;
      return String(av).localeCompare(String(bv)) * dir;
    });
  }, [rows, columns, sort]);

  const firstKey = columns[0].key;
  const toggle = (key: string) =>
    setSort((cur) =>
      cur?.key === key
        ? { key, dir: cur.dir === "asc" ? "desc" : "asc" }
        : { key, dir: key === firstKey ? "asc" : "desc" },
    );

  if (rows.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-slate-700 p-4 text-slate-300" role="status">
        No rows to show.
      </p>
    );
  }

  return (
    <>
      <div className="hidden overflow-x-auto rounded-lg border border-slate-800 md:block">
        <table className="w-full border-collapse text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead className="bg-slate-900">
            <tr>
              {columns.map((c, i) => {
                const active = sort?.key === c.key;
                return (
                  <th
                    key={c.key}
                    scope="col"
                    aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}
                    className={`whitespace-nowrap border-b border-slate-700 px-3 py-2 ${
                      i === 0 ? "sticky left-0 z-10 bg-slate-900 text-left" : "text-right"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => toggle(c.key)}
                      className="inline-flex items-center gap-1 rounded font-semibold text-slate-200 hover:text-amber-300"
                    >
                      {c.label}
                      <span aria-hidden="true" className="w-3 text-amber-400">
                        {active ? (sort.dir === "asc" ? "▲" : "▼") : ""}
                      </span>
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {sorted.map((row) => (
              <tr key={String(row[rowKey])} className="border-b border-slate-800 odd:bg-slate-950 even:bg-slate-900/50">
                {columns.map((c, i) =>
                  i === 0 ? (
                    <th
                      key={c.key}
                      scope="row"
                      className="sticky left-0 z-10 whitespace-nowrap bg-slate-900 px-3 py-2 text-left font-semibold text-slate-100"
                    >
                      {renderCell(row, c)}
                    </th>
                  ) : (
                    <td
                      key={c.key}
                      className={`whitespace-nowrap px-3 py-2 text-right tabular-nums ${toneClass(row[c.key], c.format)}`}
                    >
                      {renderCell(row, c)}
                    </td>
                  ),
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="md:hidden">
        <label className="mb-3 flex items-center gap-2 text-sm text-slate-300">
          Sort by
          <select
            value={sort?.key ?? firstKey}
            onChange={(e) => setSort({ key: e.target.value, dir: e.target.value === firstKey ? "asc" : "desc" })}
            className="min-h-11 rounded-md border border-slate-600 bg-slate-900 px-2 py-1.5 text-slate-100"
          >
            {columns.map((c) => (
              <option key={c.key} value={c.key}>
                {c.label}
              </option>
            ))}
          </select>
        </label>
        <ul className="space-y-3">
          {sorted.map((row) => (
            <li key={String(row[rowKey])} className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <p className="mb-2 font-semibold text-slate-100">{renderCell(row, columns[0])}</p>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5 text-sm">
                {columns.slice(1).map((c) => (
                  <div key={c.key}>
                    <dt className="text-xs text-slate-400">{c.label}</dt>
                    <dd className={`tabular-nums ${toneClass(row[c.key], c.format)}`}>
                      {renderCell(row, c)}
                    </dd>
                  </div>
                ))}
              </dl>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
