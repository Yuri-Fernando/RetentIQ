"use client";

import { Badge, Card, DataTable, StateBox } from "../../../components/fpa/ui";
import { FPA, useFpa, useFpaContext, useSnapshot } from "../../../lib/fpa";

const originTone = (o: string) => (o === "real_observed" ? "green" : o === "derived_real" ? "blue" : o === "synthetic" ? "amber" : o === "derived_mixed" ? "red" : "gray") as any;

export default function QualityPage() {
  const { caseId, current } = useFpaContext();
  const q = useSnapshot(caseId, "quality");
  const src = useFpa<any>(`${FPA}/${caseId}/sources`);
  const runs = useFpa<any[]>(`${FPA}/${caseId}/runs`);
  const d = q.data?.data;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Qualidade de dados, fontes e proveniência</h1>
      <StateBox loading={q.isLoading} error={q.error}>
        {d && (
          <Card title="Gates de qualidade do último run publicado (críticos bloqueiam publicação)">
            <DataTable rows={d.checks} pageSize={20} columns={[
              { key: "check_id", label: "ID" }, { key: "name", label: "Regra" },
              { key: "severity", label: "Severidade", render: (r: any) => <Badge text={r.severity} tone={r.severity === "critical" ? "red" : r.severity === "warning" ? "amber" : "gray"} /> },
              { key: "status", label: "Status", render: (r: any) => <span className={r.status === "pass" ? "text-emerald-400" : "text-rose-400"}>{r.status}</span> },
              { key: "observed", label: "Observado", render: (r: any) => String(r.observed ?? "—") },
              { key: "expected", label: "Esperado", render: (r: any) => String(r.expected ?? "—") },
            ]} />
          </Card>
        )}
      </StateBox>
      <div className="grid gap-4 lg:grid-cols-2">
        <StateBox loading={src.isLoading} error={src.error}>
          <Card title="Fontes (manifesto)">
            <ul className="space-y-2 text-sm">
              {(src.data?.sources ?? []).map((s: any) => (
                <li key={s.source_id}>
                  <strong>{s.source_id}</strong> · <Badge text={s.status} /> · {s.license}<br />
                  {s.url && <a className="text-xs text-indigo-300 hover:underline" href={s.url} target="_blank" rel="noreferrer">{s.url}</a>}
                  {s.fetched_at && <span className="ml-2 text-xs text-gray-500">obtido em {s.fetched_at}</span>}
                </li>
              ))}
            </ul>
          </Card>
          <Card title="Proveniência por métrica">
            <DataTable rows={src.data?.provenance ?? []} columns={[
              { key: "metric", label: "Métrica" },
              { key: "origin", label: "Origem", render: (r: any) => <Badge text={r.origin} tone={originTone(r.origin)} /> },
              { key: "inputs", label: "Insumos" }, { key: "note", label: "Nota" },
            ]} />
          </Card>
        </StateBox>
      </div>
      {d?.anomalies_gabarito && (
        <Card title="Gabarito das anomalias injetadas no laboratório (para validar a análise)">
          <DataTable rows={d.anomalies_gabarito} columns={[
            { key: "id", label: "ID" }, { key: "type", label: "Tipo" }, { key: "period_from", label: "Desde" },
            { key: "scope", label: "Escopo" }, { key: "magnitude", label: "Magnitude" }, { key: "expected_signal", label: "Sinal esperado" },
          ]} />
        </Card>
      )}
      {d?.reconciliation && (
        <Card title="Conciliação com a baseline documentada (UCI)">
          <pre className="overflow-x-auto text-xs text-gray-300">{JSON.stringify(d.reconciliation, null, 2)}</pre>
        </Card>
      )}
      {d?.q_vs_annual && (
        <Card title="CVM: soma dos trimestres × DFP anual (diferença deve ser 0)">
          <DataTable rows={d.q_vs_annual} columns={[
            { key: "cd_cvm", label: "CD_CVM" }, { key: "fy", label: "Exercício" }, { key: "account_code", label: "Conta" },
            { key: "diff", label: "Diferença (centavos)", align: "right", render: (r: any) => <span className={r.diff === 0 ? "text-emerald-400" : "text-rose-400"}>{r.diff}</span> },
          ]} />
        </Card>
      )}
      <StateBox loading={runs.isLoading} error={runs.error}>
        <Card title={`Histórico de runs — ${current?.label ?? caseId}`}>
          <DataTable rows={runs.data ?? []} columns={[
            { key: "run_id", label: "run_id" }, { key: "status", label: "Status", render: (r: any) => <Badge text={r.status} tone={r.status === "published" ? "green" : "red"} /> },
            { key: "created_at", label: "Criado" }, { key: "policy_version", label: "Política" }, { key: "code_version", label: "Código" },
            { key: "dataset_hash", label: "Dataset (SHA)", render: (r: any) => <code className="text-xs">{String(r.dataset_hash).slice(0, 12)}…</code> },
            { key: "duration_s", label: "Duração (s)", align: "right" },
          ]} />
        </Card>
      </StateBox>
    </div>
  );
}
