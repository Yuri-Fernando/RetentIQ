"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { clearToken, getToken } from "../../lib/api";
import { FPA, FpaContext, useFpa, type CaseId, type CaseInfo } from "../../lib/fpa";
import { Badge } from "./ui";

const NAV: { href: string; label: string }[] = [
  { href: "/fpa", label: "1 · Overview" },
  { href: "/fpa/dre", label: "2 · DRE" },
  { href: "/fpa/budget", label: "3 · Budget" },
  { href: "/fpa/forecast", label: "4 · Forecast" },
  { href: "/fpa/variance", label: "5 · Variance/PVM" },
  { href: "/fpa/profitability", label: "6 · Rentabilidade" },
  { href: "/fpa/campaigns", label: "7 · Campanhas" },
  { href: "/fpa/closing", label: "8 · Fechamento" },
  { href: "/fpa/actions", label: "9 · Ações" },
  { href: "/fpa/benchmark", label: "10 · Benchmark CVM" },
  { href: "/fpa/quality", label: "11 · Qualidade e fontes" },
  { href: "/fpa/exports", label: "12 · Exportações" },
];

function badgeTone(c: CaseInfo | null): "green" | "amber" | "blue" | "red" {
  if (!c) return "amber";
  if (c.mode === "fixture") return "red";
  if (c.base_origin === "synthetic") return "amber";
  return c.case_id === "cvm_public_brl" ? "blue" : "green";
}

export function FpaShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [hasToken, setHasToken] = useState<boolean | null>(null);
  const [caseId, setCaseIdState] = useState<CaseId>("lab_omni_brl");
  const [showLimits, setShowLimits] = useState(false);

  useEffect(() => {
    setHasToken(!!getToken());
    const saved = window.localStorage.getItem("fpa_case") as CaseId | null;
    if (saved) setCaseIdState(saved);
  }, []);

  const setCaseId = (c: CaseId) => {
    setCaseIdState(c);
    window.localStorage.setItem("fpa_case", c);
  };

  const { data: cases, error } = useFpa<CaseInfo[]>(hasToken ? `${FPA}/cases` : null);
  const { data: user } = useFpa<{ email: string; role: string }>(hasToken ? `${FPA}/me` : null);
  const current = useMemo(() => cases?.find((c) => c.case_id === caseId) ?? null, [cases, caseId]);

  if (hasToken === false) {
    return (
      <main className="mx-auto max-w-xl px-6 py-16 text-center">
        <h1 className="text-2xl font-bold">Retail FP&A</h1>
        <p className="mt-2 text-gray-400">Faça login para acessar o módulo.</p>
        <Link href="/?next=/fpa" className="mt-6 inline-block rounded-lg bg-indigo-600 px-4 py-2 text-sm">Ir para o login</Link>
      </main>
    );
  }

  return (
    <FpaContext.Provider value={{ caseId, setCaseId, cases: cases ?? [], current, user: user ?? null }}>
      <div className="flex min-h-screen flex-col lg:flex-row">
        <nav aria-label="Navegação FP&A" className="border-b border-white/10 bg-black/30 p-4 lg:w-56 lg:shrink-0 lg:border-b-0 lg:border-r">
          <Link href="/fpa" className="block text-lg font-bold">RetentIQ <span className="text-indigo-400">FP&A</span></Link>
          <p className="mb-4 text-xs text-gray-500">Retail FP&A & Commercial Intelligence</p>
          <ul className="flex flex-wrap gap-1 lg:flex-col">
            {NAV.map((n) => {
              const active = pathname === n.href;
              return (
                <li key={n.href}>
                  <Link href={n.href} aria-current={active ? "page" : undefined}
                    className={`block rounded px-2 py-1 text-sm ${active ? "bg-indigo-600/30 text-white" : "text-gray-300 hover:bg-white/10"}`}>
                    {n.label}
                  </Link>
                </li>
              );
            })}
          </ul>
          <div className="mt-6 border-t border-white/10 pt-3 text-xs text-gray-500">
            <Link href="/dashboard" className="hover:text-white">← Dashboard de churn/retenção</Link>
          </div>
        </nav>

        <div className="flex-1">
          <header className="sticky top-0 z-10 border-b border-white/10 bg-[#0b0f19]/95 px-4 py-3 backdrop-blur">
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-sm">
                <span className="text-gray-400">Caso</span>
                <select
                  aria-label="Selecionar caso de dados"
                  className="rounded border border-white/10 bg-black/40 px-2 py-1"
                  value={caseId}
                  onChange={(e) => setCaseId(e.target.value as CaseId)}
                >
                  {(cases ?? []).map((c) => (
                    <option key={c.case_id} value={c.case_id}>{c.label}</option>
                  ))}
                </select>
              </label>
              {current && (
                <>
                  <Badge text={current.badge ?? current.base_origin} tone={badgeTone(current)} />
                  <span className="text-xs text-gray-400">moeda <strong className="text-gray-200">{current.currency}</strong></span>
                  {current.periods && <span className="text-xs text-gray-400">período <strong className="text-gray-200">{current.periods[0]} → {current.periods[1]}</strong></span>}
                  {current.cutoff && <span className="text-xs text-gray-400">corte do actual <strong className="text-gray-200">{current.cutoff}</strong></span>}
                  {current.latest_run && (
                    <span className="text-xs text-gray-500" title={`dataset ${current.latest_run.dataset_hash}`}>
                      run <code>{current.latest_run.run_id}</code> · {current.latest_run.policy_version} · v{current.latest_run.code_version}
                    </span>
                  )}
                  <button className="text-xs text-amber-300 underline" onClick={() => setShowLimits((s) => !s)} aria-expanded={showLimits}>
                    limitações ({current.limitations.length})
                  </button>
                </>
              )}
              <span className="ml-auto text-xs text-gray-400">
                {user ? <>{user.email} · <strong>{user.role}</strong></> : null}
                <button className="ml-3 underline hover:text-white" onClick={() => { clearToken(); window.location.href = "/"; }}>sair</button>
              </span>
            </div>
            {error && <p role="alert" className="mt-2 text-sm text-rose-400">{(error as Error).message}</p>}
            {current?.base_origin === "synthetic" && (
              <p className="mt-2 rounded bg-amber-500/10 px-2 py-1 text-xs text-amber-200">
                DADOS SINTÉTICOS — empresa fictícia de laboratório. Nenhum número representa empresa real.
              </p>
            )}
            {current?.mode === "fixture" && (
              <p className="mt-2 rounded bg-rose-500/10 px-2 py-1 text-xs text-rose-200">FIXTURE — não é o dado real.</p>
            )}
            {showLimits && current && (
              <ul className="mt-2 list-disc space-y-0.5 pl-5 text-xs text-gray-300">
                {current.limitations.map((l) => <li key={l}>{l}</li>)}
              </ul>
            )}
          </header>
          <main className="mx-auto max-w-7xl p-4">{children}</main>
        </div>
      </div>
    </FpaContext.Provider>
  );
}
