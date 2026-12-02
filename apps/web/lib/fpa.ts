"use client";

import { createContext, useContext } from "react";
import useSWR from "swr";
import { API_URL, getToken } from "./api";

/** Cliente do módulo FP&A. Nenhum número é calculado aqui: tudo vem dos snapshots da API. */

export const FPA = "/api/fpa/v1";

export type CaseId = "lab_omni_brl" | "olist_brl" | "uci_gbp" | "cvm_public_brl";

export interface CaseInfo {
  case_id: CaseId;
  label: string;
  currency: string;
  base_origin: string;
  notes: string;
  badge: string | null;
  periods: [string, string] | null;
  cutoff: string | null;
  mode: string | null;
  limitations: string[];
  dimensions_available: string[];
  latest_run: { run_id: string; created_at: string; policy_version: string; code_version: string; dataset_hash: string } | null;
}

export interface Snapshot<T = any> {
  case_id: CaseId;
  key: string;
  run_id: string;
  created_at: string;
  origin: string;
  data: T;
}

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

export async function fpaRequest<T>(path: string, init?: { method?: string; body?: unknown; idempotencyKey?: string }): Promise<T> {
  const token = getToken();
  const res = await fetch(`${API_URL}${path}`, {
    method: init?.method ?? "GET",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.idempotencyKey ? { "Idempotency-Key": init.idempotencyKey } : {}),
    },
    body: init?.body === undefined ? undefined : JSON.stringify(init.body),
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(json.error ?? `Erro ${res.status}`, res.status);
  return json as T;
}

const fetcher = (path: string) => fpaRequest<any>(path);

export function useFpa<T = any>(path: string | null) {
  return useSWR<T>(path, fetcher, { revalidateOnFocus: false, shouldRetryOnError: false });
}

export function useSnapshot<T = any>(caseId: CaseId | null, key: string | null) {
  return useFpa<Snapshot<T>>(caseId && key ? `${FPA}/${caseId}/snapshots/${key}` : null);
}

// ------------------------------------------------------------------ contexto global

export interface FpaContextValue {
  caseId: CaseId;
  setCaseId: (c: CaseId) => void;
  cases: CaseInfo[];
  current: CaseInfo | null;
  user: { email: string; role: string } | null;
}

export const FpaContext = createContext<FpaContextValue | null>(null);

export function useFpaContext(): FpaContextValue {
  const ctx = useContext(FpaContext);
  if (!ctx) throw new Error("useFpaContext fora do FpaShell");
  return ctx;
}

export const CAN: Record<string, string[]> = {
  admin: ["scenario:run", "budget:edit", "budget:submit", "budget:approve", "close:prepare", "close:approve", "close:reopen", "actions:write", "comment"],
  fpa_analyst: ["scenario:run", "budget:edit", "budget:submit", "close:prepare", "actions:write", "comment"],
  commercial_manager: ["scenario:run", "budget:submit", "actions:write", "comment"],
  controller: ["budget:approve", "close:approve", "close:reopen", "actions:write", "comment"],
  viewer: [],
};
export const can = (role: string | undefined, perm: string) => !!role && (CAN[role] ?? []).includes(perm);

// ------------------------------------------------------------------ formatação

export function money(cents: number | null | undefined, currency = "BRL", compact = false): string {
  if (cents === null || cents === undefined || Number.isNaN(cents)) return "N/A";
  const v = cents / 100;
  if (compact && Math.abs(v) >= 1e6) {
    return `${v < 0 ? "−" : ""}${currency === "GBP" ? "£" : "R$"} ${(Math.abs(v) / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} mi`;
  }
  return v.toLocaleString("pt-BR", { style: "currency", currency });
}

export function pct(x: number | null | undefined, digits = 1): string {
  if (x === null || x === undefined || Number.isNaN(x)) return "N/A";
  return `${(x * 100).toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits })}%`;
}

export function num(x: number | null | undefined, digits = 0): string {
  if (x === null || x === undefined || Number.isNaN(x)) return "N/A";
  return x.toLocaleString("pt-BR", { maximumFractionDigits: digits });
}

export const millions = (cents: number | null | undefined) =>
  cents === null || cents === undefined ? null : Math.round(cents / 1e4) / 1e4; // R$ mi com 4 casas para gráficos

export function favorClass(delta: number | null | undefined): string {
  if (delta === null || delta === undefined || delta === 0) return "text-gray-300";
  return delta > 0 ? "text-emerald-400" : "text-rose-400";
}

export const GLOSSARY: Record<string, string> = {
  RL: "Receita líquida = receita bruta − descontos − devoluções − tributos sobre vendas.",
  LB: "Lucro bruto = receita líquida − CMV.",
  MC: "Margem de contribuição = lucro bruto − despesas variáveis (frete, meios de pagamento, comissões).",
  EBITDA: "Resultado antes de depreciação/amortização, juros e IR (gerencial).",
  EBIT: "EBITDA − depreciação e amortização.",
  LL: "Resultado líquido após resultado financeiro e IR/CSLL (simplificados no laboratório).",
  PVM: "Preço-Volume-Mix: decomposição exata da variação da receita (convenção sequencial).",
  WAPE: "Σ|real − previsto| / Σ|real| (erro absoluto ponderado).",
  GMV: "Valor bruto de mercadorias (preço dos itens) — não é receita líquida.",
  ROAS: "Receita atribuída / mídia — métrica de receita, não de lucro.",
};
