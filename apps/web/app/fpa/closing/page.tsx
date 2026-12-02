"use client";

import { useState } from "react";
import { Badge, Btn, Card, DataTable, NA, StateBox } from "../../../components/fpa/ui";
import { can, FPA, fpaRequest, money, num, useFpa, useFpaContext, useSnapshot } from "../../../lib/fpa";

const tone = (s: string) => (s === "closed" ? "blue" : s === "reconciled" ? "green" : s === "blocked" || s === "validating" ? "red" : "gray") as any;

function Checks({ checks }: { checks: any[] }) {
  return (
    <DataTable rows={checks} pageSize={20} columns={[
      { key: "check_id", label: "ID" }, { key: "name", label: "Checagem" },
      { key: "severity", label: "Severidade", render: (r: any) => <Badge text={r.severity} tone={r.severity === "critical" ? "red" : r.severity === "warning" ? "amber" : "gray"} /> },
      { key: "status", label: "Status", render: (r: any) => <span className={r.status === "pass" ? "text-emerald-400" : "text-rose-400"}>{r.status}</span> },
      { key: "observed", label: "Observado", align: "right", render: (r: any) => (typeof r.observed === "number" && Math.abs(r.observed) > 1000 ? money(r.observed) : String(r.observed ?? "—")) },
      { key: "expected", label: "Esperado", align: "right", render: (r: any) => (typeof r.expected === "number" && Math.abs(r.expected) > 1000 ? money(r.expected) : String(r.expected ?? "—")) },
      { key: "difference", label: "Diferença", align: "right", render: (r: any) => (r.difference ? money(r.difference) : "—") },
    ]} />
  );
}

export default function ClosingPage() {
  const { caseId, user } = useFpaContext();
  const lab = caseId === "lab_omni_brl";
  const list = useFpa<any>(lab ? `${FPA}/lab_omni_brl/close-runs` : null);
  const olist = useSnapshot(caseId === "olist_brl" ? caseId : null, "closing");
  const [period, setPeriod] = useState<string>("2026-08");
  const det = useFpa<any>(lab ? `${FPA}/lab_omni_brl/close-runs/${period}` : null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const role = user?.role;

  async function act(path: string, body: any = {}) {
    setBusy(true);
    setMsg(null);
    try {
      await fpaRequest(`${FPA}/lab_omni_brl/close-runs/${period}${path}`, { method: "POST", body });
      setMsg("Registrado na trilha de auditoria.");
      det.mutate();
      list.mutate();
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (caseId === "olist_brl") {
    const r = olist.data?.data?.reconciliation;
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold">Conciliação (Olist)</h1>
        <p className="text-sm text-gray-400">Dado observado: só a conciliação que o dado suporta (pedidos × itens × pagamentos). Não há ledger — nenhum é inventado.</p>
        <StateBox loading={olist.isLoading} error={olist.error}>
          {r && (
            <>
              <Card title="Totais por grão">
                <div className="grid gap-2 text-sm md:grid-cols-3">
                  <p>Itens (price): <strong>{money(r.totals.items_price_cents, "BRL", true)}</strong></p>
                  <p>Frete informado: <strong>{money(r.totals.items_freight_cents, "BRL", true)}</strong></p>
                  <p>Pagamentos (agregados por pedido): <strong>{money(r.totals.payments_cents, "BRL", true)}</strong></p>
                  <p>Pedidos {num(r.totals.orders)} · itens {num(r.totals.items)} · linhas de pagamento {num(r.totals.payment_lines)}</p>
                </div>
              </Card>
              <Card title="Checagens"><Checks checks={r.checks} /></Card>
            </>
          )}
        </StateBox>
      </div>
    );
  }
  if (!lab) return <div className="space-y-4"><h1 className="text-2xl font-bold">Fechamento</h1><NA reason={caseId === "uci_gbp" ? "UCI: a conciliação suportada (warehouse × baseline documentada) está em 11 · Qualidade." : "CVM: demonstrações já publicadas; a validação trimestre × anual está em 11 · Qualidade."} /></div>;

  const d = det.data;
  const proposal = (list.data?.proposals ?? []).find((p: any) => p.period === period);
  const status = d?.status ?? "open";
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Fechamento gerencial e conciliação</h1>
      {msg && <p role="status" className="rounded bg-sky-500/10 px-3 py-2 text-sm text-sky-200">{msg}</p>}
      <StateBox loading={list.isLoading} error={list.error}>
        <Card title="Períodos (status do motor × workflow)">
          <div className="flex flex-wrap gap-1">
            {(list.data?.periods ?? []).map((p: any) => (
              <button key={p.period} onClick={() => setPeriod(p.period)} aria-pressed={p.period === period}
                className={`rounded border px-2 py-1 text-xs ${p.period === period ? "border-indigo-400" : "border-white/10"}`}>
                {p.period} <Badge text={p.workflow.status === "open" ? p.engine_status : p.workflow.status} tone={tone(p.workflow.status === "open" ? p.engine_status : p.workflow.status)} />
              </button>
            ))}
          </div>
        </Card>
      </StateBox>
      <StateBox loading={det.isLoading} error={det.error}>
        {d && (
          <>
            <Card title={`Período ${period}`} right={<Badge text={status} tone={tone(status)} />}>
              <div className="mb-3 flex flex-wrap gap-2">
                <Btn onClick={() => act("/validate")} disabled={busy || status === "closed" || !can(role, "close:prepare")}>Validar (rodar checagens)</Btn>
                <Btn onClick={() => act("/close")} disabled={busy || status !== "reconciled" || !can(role, "close:approve")}>Fechar período</Btn>
                <Btn tone="ghost" onClick={() => { const r = window.prompt("Motivo da reabertura (mín. 10 caracteres):"); if (r) act("/reopen", { reason: r }); }}
                  disabled={busy || status !== "closed" || !can(role, "close:reopen")}>Reabrir</Btn>
              </div>
              {d.last_check ? (
                <>
                  <p className="mb-2 text-sm">Última validação: {d.last_check.can_close ? <Badge text="pode fechar" tone="green" /> : <Badge text={`bloqueado: ${d.last_check.critical_failures.join(", ")}`} tone="red" />}</p>
                  <Checks checks={d.last_check.checks} />
                </>
              ) : d.engine_checks ? (
                <><p className="mb-2 text-xs text-gray-400">Checagens do snapshot (antes de validar no workflow):</p><Checks checks={d.engine_checks} /></>
              ) : <p className="text-sm text-gray-400">Rode a validação para ver as checagens.</p>}
            </Card>
            {proposal && (
              <Card title="Evidência e proposta de ajuste (gerada pela análise do GL)">
                {proposal.duplicates_found.map((x: any) => (
                  <p key={x.entry_id} className="text-sm">Lançamento <code>{x.entry_id}</code> tem as mesmas linhas de <code>{x.duplicate_of}</code> no mesmo período (candidato a duplicidade).</p>
                ))}
                <DataTable rows={proposal.adjustments} columns={[
                  { key: "account_code", label: "Conta" },
                  { key: "debit_cents", label: "Débito", align: "right", render: (r: any) => money(r.debit_cents) },
                  { key: "credit_cents", label: "Crédito", align: "right", render: (r: any) => money(r.credit_cents) },
                  { key: "reason", label: "Motivo" },
                ]} />
                <Btn onClick={() => fpaRequest(`${FPA}/lab_omni_brl/close-runs/${period}/adjustments`, { method: "POST", body: { lines: proposal.adjustments.map((a: any) => ({ account_code: a.account_code, debit_cents: a.debit_cents, credit_cents: a.credit_cents, reason: a.reason })) } }).then(() => { setMsg("Ajuste proposto; aguarda aprovação do controller."); det.mutate(); }).catch((e) => setMsg(e.message))}
                  disabled={status === "closed" || !can(role, "close:prepare")}>Propor este ajuste</Btn>
                <p className="mt-1 text-xs text-gray-500">Simulação aproximada pelo motor: após o ajuste, {proposal.after_adjustment.can_close ? "o período pode fechar" : `ainda falha em ${proposal.after_adjustment.critical_failures.join(", ")}`}.</p>
              </Card>
            )}
            <Card title="Ajustes do período">
              <DataTable rows={d.adjustments} columns={[
                { key: "id", label: "#" }, { key: "account_code", label: "Conta" },
                { key: "debit_cents", label: "Débito", align: "right", render: (r: any) => money(r.debit_cents) },
                { key: "credit_cents", label: "Crédito", align: "right", render: (r: any) => money(r.credit_cents) },
                { key: "status", label: "Status", render: (r: any) => <Badge text={r.status} tone={r.status === "approved" ? "green" : r.status === "rejected" ? "red" : "amber"} /> },
                { key: "author", label: "Autor" },
                { key: "act", label: "Decisão", render: (r: any) => r.status === "proposed" && can(role, "close:approve") ? (
                  <span className="flex gap-1">
                    <Btn tone="ghost" onClick={() => act(`/adjustments/${r.id}/approve`)} disabled={user?.email === r.author}>aprovar</Btn>
                    <Btn tone="ghost" onClick={() => act(`/adjustments/${r.id}/reject`)}>rejeitar</Btn>
                  </span>) : "—" },
              ]} />
            </Card>
            <Card title="Trilha de auditoria">
              <ul className="space-y-0.5 text-xs text-gray-300">
                {d.events.map((e: any, i: number) => <li key={i}>{e.created_at} · {e.event} {e.from_status ?? ""}{e.to_status ? ` → ${e.to_status}` : ""} · {e.actor} ({e.role})</li>)}
                {!d.events.length && <li className="text-gray-500">Sem eventos.</li>}
              </ul>
            </Card>
          </>
        )}
      </StateBox>
    </div>
  );
}
