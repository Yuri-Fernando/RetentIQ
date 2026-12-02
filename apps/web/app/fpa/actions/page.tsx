"use client";

import { useState } from "react";
import { Badge, Btn, Card, DataTable, Field, inputCls, StateBox } from "../../../components/fpa/ui";
import { can, FPA, fpaRequest, money, useFpa, useFpaContext } from "../../../lib/fpa";

const NEXT: Record<string, string[]> = { aberta: ["em_andamento", "cancelada"], em_andamento: ["concluida", "cancelada", "aberta"], concluida: ["em_andamento"], cancelada: ["aberta"] };
const tone = (s: string) => (s === "concluida" ? "green" : s === "em_andamento" ? "blue" : s === "cancelada" ? "gray" : "amber") as any;

export default function ActionsPage() {
  const { caseId, user } = useFpaContext();
  const list = useFpa<any[]>(`${FPA}/${caseId}/actions`);
  const [form, setForm] = useState({ kpi: "", title: "", hypothesis: "", owner: "", due_date: "", impact: "" });
  const [sel, setSel] = useState<number | null>(null);
  const comments = useFpa<any>(sel ? `${FPA}/${caseId}/actions/${sel}/comments` : null);
  const [msg, setMsg] = useState<string | null>(null);
  const [comment, setComment] = useState("");
  const [evidence, setEvidence] = useState("");
  const role = user?.role;

  async function create() {
    try {
      const body: any = { kpi: form.kpi, title: form.title };
      if (form.hypothesis) body.hypothesis = form.hypothesis;
      if (form.owner) body.owner = form.owner;
      if (form.due_date) body.due_date = form.due_date;
      if (form.impact) body.impact_estimated_cents = Math.round(parseFloat(form.impact.replace(",", ".")) * 100);
      await fpaRequest(`${FPA}/${caseId}/actions`, { method: "POST", body });
      setForm({ kpi: "", title: "", hypothesis: "", owner: "", due_date: "", impact: "" });
      setMsg("Ação criada.");
      list.mutate();
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  async function move(id: number, status: string) {
    try {
      await fpaRequest(`${FPA}/${caseId}/actions/${id}`, { method: "PATCH", body: { status, ...(evidence ? { evidence } : {}) } });
      setMsg(`Status → ${status}.`);
      list.mutate();
      comments.mutate();
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  async function addComment() {
    if (!sel || !comment.trim()) return;
    try {
      await fpaRequest(`${FPA}/${caseId}/actions/${sel}/comments`, { method: "POST", body: { message: comment } });
      setComment("");
      comments.mutate();
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  const current = list.data?.find((a) => a.id === sel);
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Business partnering e plano de ações</h1>
      <p className="text-sm text-gray-400">Workflow SIMULADO (usuários fictícios): hipóteses, donos, prazos e evidências. Não representa reuniões ou clientes reais.</p>
      {msg && <p role="status" className="rounded bg-sky-500/10 px-3 py-2 text-sm text-sky-200">{msg}</p>}
      {can(role, "actions:write") && (
        <Card title="Nova ação">
          <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
            <Field label="KPI / tema"><input className={inputCls} value={form.kpi} onChange={(e) => setForm({ ...form, kpi: e.target.value })} /></Field>
            <Field label="Título"><input className={inputCls} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
            <Field label="Hipótese (não é causa)"><input className={inputCls} value={form.hypothesis} onChange={(e) => setForm({ ...form, hypothesis: e.target.value })} /></Field>
            <Field label="Dono (fictício)"><input className={inputCls} value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })} /></Field>
            <Field label="Prazo"><input type="date" className={inputCls} value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} /></Field>
            <Field label="Impacto estimado (moeda do caso)"><input className={inputCls} inputMode="decimal" value={form.impact} onChange={(e) => setForm({ ...form, impact: e.target.value })} /></Field>
          </div>
          <div className="mt-2"><Btn onClick={create} disabled={form.kpi.length < 2 || form.title.length < 5}>Criar</Btn></div>
        </Card>
      )}
      <StateBox loading={list.isLoading} error={list.error}>
        <Card title={`Ações (${list.data?.length ?? 0})`}>
          <DataTable rows={list.data ?? []} columns={[
            { key: "id", label: "#" },
            { key: "title", label: "Ação", render: (r: any) => <button className="text-left hover:underline" onClick={() => setSel(r.id)}>{r.title}</button> },
            { key: "kpi", label: "KPI" }, { key: "owner", label: "Dono", render: (r: any) => r.owner ?? "—" },
            { key: "due_date", label: "Prazo", render: (r: any) => r.due_date ?? "—" },
            { key: "status", label: "Status", render: (r: any) => <Badge text={r.status} tone={tone(r.status)} /> },
            { key: "impact_estimated_cents", label: "Impacto est.", align: "right", render: (r: any) => money(r.impact_estimated_cents) },
          ]} />
        </Card>
      </StateBox>
      {current && (
        <Card title={`Ação #${current.id} — ${current.title}`} right={<Badge text={current.status} tone={tone(current.status)} />}>
          <p className="text-sm">Hipótese: {current.hypothesis ?? "—"} · Causa confirmada: {current.confirmed_cause ?? "não confirmada"} · Evidência: {current.evidence ?? "—"}</p>
          {can(role, "actions:write") && (
            <div className="mt-2 flex flex-wrap items-end gap-2">
              <Field label="Evidência (obrigatória para concluir)"><input className={`${inputCls} w-80`} value={evidence} onChange={(e) => setEvidence(e.target.value)} /></Field>
              {NEXT[current.status].map((s) => <Btn key={s} tone="ghost" onClick={() => move(current.id, s)}>{s}</Btn>)}
            </div>
          )}
          <h3 className="mt-3 text-xs uppercase text-gray-400">Comentários</h3>
          <ul className="text-sm">{(comments.data?.comments ?? []).map((c: any) => <li key={c.id}><span className="text-gray-400">{c.created_at.slice(0, 16)} {c.author}:</span> {c.message}</li>)}</ul>
          {can(role, "comment") && (
            <div className="mt-2 flex gap-2"><input aria-label="comentário" className={`${inputCls} flex-1`} value={comment} onChange={(e) => setComment(e.target.value)} /><Btn onClick={addComment}>Comentar</Btn></div>
          )}
          <h3 className="mt-3 text-xs uppercase text-gray-400">Histórico</h3>
          <ul className="text-xs text-gray-400">{(comments.data?.events ?? []).map((e: any, i: number) => <li key={i}>{e.created_at} · {e.event} {e.from_status ?? ""} → {e.to_status ?? ""} · {e.actor}</li>)}</ul>
        </Card>
      )}
    </div>
  );
}
