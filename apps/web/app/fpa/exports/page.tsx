"use client";

import { useState } from "react";
import { API_URL, getToken } from "../../../lib/api";
import { Btn, Card, DataTable, StateBox } from "../../../components/fpa/ui";
import { FPA, num, useFpa } from "../../../lib/fpa";

const DESC: [RegExp, string][] = [
  [/^fpa_workbook_/, "Workbook Excel: Readme, Data, P&L (SUMIFS), Variance, PVM, Campaigns (simulador), Checks"],
  [/^management_pack_/, "Pacote executivo PPTX (mesmo run_id)"],
  [/^monthly_report_/, "Relatório mensal HTML"],
  [/^budget_import_template/, "Modelo de importação de premissas (aba Premissas)"],
  [/measures\.dax$/, "Medidas DAX (Power BI)"],
  [/load\.pq$/, "Power Query M (carga dos CSVs)"],
  [/\.parquet$/, "Tabela do star schema (Parquet)"],
  [/\.csv$/, "Tabela do star schema (CSV)"],
];

export default function ExportsPage() {
  const m = useFpa<any>(`${FPA}/exports`);
  const [msg, setMsg] = useState<string | null>(null);
  async function download(path: string) {
    try {
      const res = await fetch(`${API_URL}${FPA}/exports/file?path=${encodeURIComponent(path)}`, { headers: { Authorization: `Bearer ${getToken()}` } });
      if (!res.ok) throw new Error((await res.json()).error ?? `Erro ${res.status}`);
      const blob = await res.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = path.split("/").pop() ?? "arquivo";
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Export center</h1>
      <p className="text-sm text-gray-400">Arquivos gerados por <code>python data-platform/fpa/cli.py export</code> a partir dos snapshots publicados (mesmo run_id). Tabelas dinâmicas nativas e PBIX não são gerados — ver docs/fpa/BI_GUIDE.md.</p>
      {msg && <p role="alert" className="text-sm text-rose-400">{msg}</p>}
      <StateBox loading={m.isLoading} error={m.error}>
        {m.data && (
          <Card title={`run_id ${m.data.run_id} · gerado em ${m.data.generated_at}`}>
            <DataTable rows={m.data.files} pageSize={30} columns={[
              { key: "path", label: "Arquivo" },
              { key: "desc", label: "Conteúdo", render: (r: any) => DESC.find(([re]) => re.test(r.path))?.[1] ?? "—" },
              { key: "bytes", label: "Tamanho", align: "right", render: (r: any) => `${num(r.bytes / 1024, 1)} KB` },
              { key: "sha256", label: "SHA-256", render: (r: any) => <code className="text-xs" title={r.sha256}>{r.sha256.slice(0, 12)}…</code> },
              { key: "dl", label: "", render: (r: any) => <Btn tone="ghost" onClick={() => download(r.path)}>baixar</Btn> },
            ]} />
          </Card>
        )}
      </StateBox>
    </div>
  );
}
