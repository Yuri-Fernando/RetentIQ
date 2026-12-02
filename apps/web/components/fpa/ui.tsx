"use client";

import { useMemo, useState, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError, GLOSSARY } from "../../lib/fpa";

/** Componentes de apresentação do FP&A (sem cálculo financeiro). */

export function Card({ title, children, right, className = "" }: { title?: ReactNode; children: ReactNode; right?: ReactNode; className?: string }) {
  return (
    <section className={`rounded-xl border border-white/10 bg-white/5 p-4 ${className}`}>
      {(title || right) && (
        <div className="mb-3 flex items-center justify-between gap-2">
          {title && <h2 className="text-sm font-semibold uppercase tracking-wide text-gray-300">{title}</h2>}
          {right}
        </div>
      )}
      {children}
    </section>
  );
}

export function StateBox({ loading, error, empty, children }: { loading?: boolean; error?: unknown; empty?: boolean | string; children?: ReactNode }) {
  if (loading) return <p role="status" className="animate-pulse py-6 text-sm text-gray-400">Carregando…</p>;
  if (error) {
    const e = error as ApiError;
    const na = e?.status === 404;
    return (
      <p role="alert" className={`py-4 text-sm ${na ? "text-amber-300" : "text-rose-400"}`}>
        {na ? "N/A para este caso: " : "Erro: "}
        {e?.message ?? String(error)}
      </p>
    );
  }
  if (empty) return <p className="py-4 text-sm text-gray-400">{typeof empty === "string" ? empty : "Sem dados para os filtros escolhidos."}</p>;
  return <>{children}</>;
}

export function NA({ reason }: { reason: string }) {
  return (
    <div className="rounded-lg border border-amber-400/30 bg-amber-400/5 p-4 text-sm text-amber-200">
      <strong>N/A neste caso.</strong> {reason}
    </div>
  );
}

export function Term({ k, children }: { k: string; children?: ReactNode }) {
  return (
    <abbr title={GLOSSARY[k] ?? k} className="cursor-help no-underline decoration-dotted hover:underline">
      {children ?? k}
    </abbr>
  );
}

export function Kpi({ label, value, sub, tone }: { label: ReactNode; value: string; sub?: ReactNode; tone?: string }) {
  return (
    <div className="rounded-xl border border-white/10 bg-black/20 p-4">
      <p className="text-xs uppercase tracking-wide text-gray-400">{label}</p>
      <p className={`mt-1 text-xl font-semibold ${tone ?? ""}`}>{value}</p>
      {sub && <div className="mt-1 text-xs text-gray-400">{sub}</div>}
    </div>
  );
}

export function Badge({ text, tone = "gray" }: { text: string; tone?: "gray" | "green" | "amber" | "red" | "blue" }) {
  const cls = {
    gray: "bg-white/10 text-gray-200",
    green: "bg-emerald-500/15 text-emerald-300",
    amber: "bg-amber-500/15 text-amber-300",
    red: "bg-rose-500/15 text-rose-300",
    blue: "bg-sky-500/15 text-sky-300",
  }[tone];
  return <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${cls}`}>{text}</span>;
}

export interface Column<T> {
  key: string;
  label: ReactNode;
  render?: (row: T) => ReactNode;
  sortValue?: (row: T) => number | string | null;
  align?: "left" | "right";
}

/** Tabela ordenável e paginada (cliente). */
export function DataTable<T extends Record<string, any>>({ rows, columns, pageSize = 15, caption }: { rows: T[]; columns: Column<T>[]; pageSize?: number; caption?: string }) {
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 } | null>(null);
  const [page, setPage] = useState(0);
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.key === sort.key);
    const val = (r: T) => (col?.sortValue ? col.sortValue(r) : r[sort.key]);
    return [...rows].sort((a, b) => {
      const va = val(a), vb = val(b);
      if (va === vb) return 0;
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      return (va > vb ? 1 : -1) * sort.dir;
    });
  }, [rows, sort, columns]);
  const pages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const view = sorted.slice(page * pageSize, page * pageSize + pageSize);
  if (!rows.length) return <StateBox empty />;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr className="border-b border-white/10 text-xs uppercase text-gray-400">
            {columns.map((c) => (
              <th key={c.key} scope="col" className={`px-2 py-2 ${c.align === "right" ? "text-right" : "text-left"}`}>
                <button
                  type="button"
                  className="hover:text-white"
                  onClick={() => setSort((s) => ({ key: c.key, dir: s?.key === c.key && s.dir === 1 ? -1 : 1 }))}
                  aria-label={`ordenar por ${typeof c.label === "string" ? c.label : c.key}`}
                >
                  {c.label}
                  {sort?.key === c.key ? (sort.dir === 1 ? " ▲" : " ▼") : ""}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {view.map((r, i) => (
            <tr key={i} className="border-b border-white/5 hover:bg-white/5">
              {columns.map((c) => (
                <td key={c.key} className={`px-2 py-1.5 ${c.align === "right" ? "text-right tabular-nums" : ""}`}>
                  {c.render ? c.render(r) : String(r[c.key] ?? "N/A")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {pages > 1 && (
        <div className="mt-2 flex items-center justify-end gap-2 text-xs text-gray-400">
          <button className="rounded border border-white/10 px-2 py-1 disabled:opacity-40" disabled={page === 0} onClick={() => setPage(page - 1)}>
            ← anterior
          </button>
          <span>
            página {page + 1} de {pages} · {rows.length} linhas
          </span>
          <button className="rounded border border-white/10 px-2 py-1 disabled:opacity-40" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>
            próxima →
          </button>
        </div>
      )}
    </div>
  );
}

export interface BridgeStep {
  step: string;
  value_cents: number;
  kind: "total" | "delta";
}

/** Waterfall: barras invisíveis de base + barras visíveis do passo (posicionamento apenas). */
export function Waterfall({ steps, currency = "BRL", height = 300, hideZero = true }: { steps: BridgeStep[]; currency?: string; height?: number; hideZero?: boolean }) {
  const data = useMemo(() => {
    let running = 0;
    return steps
      .filter((s) => !(hideZero && s.kind === "delta" && s.value_cents === 0))
      .map((s) => {
        const v = s.value_cents / 1e8; // milhões
        if (s.kind === "total") {
          running = v;
          return { name: s.step, base: 0, value: v, kind: "total", raw: s.value_cents };
        }
        const start = running;
        running += v;
        return { name: s.step, base: Math.min(start, running), value: Math.abs(v), kind: v >= 0 ? "up" : "down", raw: s.value_cents };
      });
  }, [steps, hideZero]);
  const sym = currency === "GBP" ? "£" : "R$";
  return (
    <div style={{ width: "100%", height }} role="img" aria-label="gráfico de ponte (waterfall)">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ left: 10, right: 10, top: 10, bottom: 40 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#ffffff14" />
          <XAxis dataKey="name" tick={{ fill: "#9ca3af", fontSize: 11 }} interval={0} angle={-20} textAnchor="end" />
          <YAxis tick={{ fill: "#9ca3af", fontSize: 11 }} tickFormatter={(v) => `${sym} ${v.toLocaleString("pt-BR")} mi`} width={90} />
          <Tooltip
            contentStyle={{ background: "#111827", border: "1px solid #374151" }}
            formatter={(_v: any, name: any, item: any) =>
              name === "base" ? [null, null] : [`${sym} ${(item.payload.raw / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}`, item.payload.name]
            }
          />
          <Bar dataKey="base" stackId="w" fill="transparent" isAnimationActive={false} />
          <Bar dataKey="value" stackId="w" isAnimationActive={false}>
            {data.map((d, i) => (
              <Cell key={i} fill={d.kind === "total" ? "#6366f1" : d.kind === "up" ? "#10b981" : "#f43f5e"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Btn({ children, onClick, disabled, tone = "primary", type = "button", title }: { children: ReactNode; onClick?: () => void; disabled?: boolean; tone?: "primary" | "ghost" | "danger"; type?: "button" | "submit"; title?: string }) {
  const cls = {
    primary: "bg-indigo-600 hover:bg-indigo-500",
    ghost: "border border-white/15 hover:bg-white/10",
    danger: "bg-rose-600 hover:bg-rose-500",
  }[tone];
  return (
    <button type={type} title={title} onClick={onClick} disabled={disabled} className={`rounded-lg px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-40 ${cls}`}>
      {children}
    </button>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-xs text-gray-400">
      {label}
      {children}
    </label>
  );
}

export const inputCls = "rounded-lg border border-white/10 bg-black/30 px-2 py-1.5 text-sm text-gray-100";
