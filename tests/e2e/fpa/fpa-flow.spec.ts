/**
 * E2E do Retail FP&A pela interface (personas fictícias). Fluxo da spec §11:
 * login → filtro de caso → DRE → budget draft → submit/approve/lock → forecast → PVM → export;
 * fechamento bloqueado → ajuste → aprovação → fechamento; viewer impedido de editar.
 * Cada página visitada gera uma screenshot real em docs/fpa/evidence/screenshots/.
 */
import { expect, test, type Page } from "@playwright/test";
import path from "node:path";

const PWD = process.env.E2E_FPA_PASSWORD ?? "";
const SHOTS = path.resolve(__dirname, "../../../docs/fpa/evidence/screenshots");
let n = 0;

async function shot(page: Page, name: string) {
  n += 1;
  await page.waitForLoadState("networkidle");
  await page.screenshot({ path: path.join(SHOTS, `${String(n).padStart(2, "0")}-${name}.png`), fullPage: true });
}

async function loginAs(page: Page, email: string) {
  await page.goto("/");
  await page.evaluate(() => window.localStorage.clear());
  await page.goto("/?next=/fpa");
  await page.getByPlaceholder("email").fill(email);
  await page.getByPlaceholder("senha").fill(PWD);
  await page.getByRole("button", { name: /entrar/i }).click();
  await expect(page).toHaveURL(/\/fpa/);
  await expect(page.getByText(email)).toBeVisible();
}

async function selectCase(page: Page, caseId: string) {
  await page.getByLabel("Selecionar caso de dados").selectOption(caseId);
}

test.describe.configure({ mode: "serial" });

test("viewer: navega as 12 páginas do laboratório e não consegue editar", async ({ page }) => {
  test.skip(!PWD, "defina E2E_FPA_PASSWORD");
  await loginAs(page, "viewer@retentiq.dev");
  await selectCase(page, "lab_omni_brl");
  await expect(page.getByText("DADOS SINTÉTICOS — empresa fictícia")).toBeVisible();
  await expect(page.getByText("Receita líquida").first()).toBeVisible();
  await shot(page, "overview-lab");
  const pages: [string, RegExp][] = [
    ["/fpa/dre", /DRE gerencial/], ["/fpa/budget", /Budget driver-based/], ["/fpa/forecast", /Forecast e backtests/],
    ["/fpa/variance", /Variance analysis/], ["/fpa/profitability", /Rentabilidade comercial/], ["/fpa/campaigns", /Campanhas, promoções/],
    ["/fpa/closing", /Fechamento gerencial/], ["/fpa/actions", /Business partnering/], ["/fpa/benchmark", /Benchmark público/],
    ["/fpa/quality", /Qualidade de dados/], ["/fpa/exports", /Export center/],
  ];
  for (const [url, title] of pages) {
    await page.goto(url);
    await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
    await expect(page.getByText(/^Erro:/)).toHaveCount(0);
    await shot(page, url.split("/").pop()!);
  }
  await page.goto("/fpa/budget");
  await expect(page.getByRole("button", { name: "Calcular cenário" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Salvar como draft" })).toBeDisabled();
});

test("analista: what-if e salva draft; gestor submete; controller aprova e trava", async ({ browser }) => {
  test.skip(!PWD, "defina E2E_FPA_PASSWORD");
  const page = await browser.newPage();
  await loginAs(page, "analista@retentiq.dev");
  await selectCase(page, "lab_omni_brl");
  await page.goto("/fpa/budget");
  await page.getByLabel("Preço (%)").fill("5");
  await page.getByRole("button", { name: "Calcular cenário" }).click();
  await expect(page.getByText(/Resultado do cenário/)).toBeVisible();
  await page.getByLabel("nome da versão").fill("Revisão E2E FY2027");
  await page.getByRole("button", { name: "Salvar como draft" }).click();
  await expect(page.getByText(/salva como draft/)).toBeVisible();
  await shot(page, "budget-draft-analista");

  await loginAs(page, "gestor@retentiq.dev");
  await page.goto("/fpa/budget");
  await page.getByRole("button", { name: /Revisão E2E FY2027/ }).first().click();
  await page.getByRole("button", { name: "Submeter" }).click();
  await expect(page.getByText("Ação 'submit' registrada.")).toBeVisible();

  await loginAs(page, "controller@retentiq.dev");
  await page.goto("/fpa/budget");
  await page.getByRole("button", { name: /Revisão E2E FY2027/ }).first().click();
  await page.getByRole("button", { name: "Aprovar" }).click();
  await expect(page.getByText("Ação 'approve' registrada.")).toBeVisible();
  await page.getByRole("button", { name: "Travar" }).click();
  await expect(page.getByText("Ação 'lock' registrada.")).toBeVisible();
  await expect(page.getByText(/lock submitted|approved → locked|lock approved → locked/)).toBeVisible();
  await shot(page, "budget-travado-controller");
  await page.close();
});

test("fechamento: 2026-08 bloqueado → ajuste proposto → aprovado → reconciliado → fechado", async ({ browser }) => {
  test.skip(!PWD, "defina E2E_FPA_PASSWORD");
  const page = await browser.newPage();
  await loginAs(page, "analista@retentiq.dev");
  await page.goto("/fpa/closing");
  await page.getByRole("button", { name: /^2026-08/ }).click();
  await page.getByRole("button", { name: "Validar (rodar checagens)" }).click();
  await expect(page.getByText(/bloqueado: C02, C03/)).toBeVisible();
  await shot(page, "fechamento-bloqueado");
  await page.getByRole("button", { name: "Propor este ajuste" }).click();
  await expect(page.getByText(/Ajuste proposto/)).toBeVisible();

  await loginAs(page, "controller@retentiq.dev");
  await page.goto("/fpa/closing");
  await page.getByRole("button", { name: /^2026-08/ }).click();
  const approve = page.getByRole("button", { name: "aprovar", exact: true });
  await expect(approve.first()).toBeVisible();
  // a tabela re-renderiza após cada decisão: espera a contagem cair antes do próximo clique
  for (let left = await approve.count(); left > 0; left--) {
    await approve.first().click();
    await expect(approve).toHaveCount(left - 1);
  }

  await loginAs(page, "analista@retentiq.dev");
  await page.goto("/fpa/closing");
  await page.getByRole("button", { name: /^2026-08/ }).click();
  await page.getByRole("button", { name: "Validar (rodar checagens)" }).click();
  // texto exato do badge (um parágrafo da proposta também contém "pode fechar" — falso positivo real)
  await expect(page.getByText("pode fechar", { exact: true })).toBeVisible();

  await loginAs(page, "controller@retentiq.dev");
  await page.goto("/fpa/closing");
  await page.getByRole("button", { name: /^2026-08/ }).click();
  await page.getByRole("button", { name: "Fechar período" }).click();
  await expect(page.getByText(/close reconciled → closed/)).toBeVisible();
  await shot(page, "fechamento-fechado");
  await page.close();
});

test("casos reais: Olist, UCI e CVM com selo e N/A corretos", async ({ page }) => {
  test.skip(!PWD, "defina E2E_FPA_PASSWORD");
  await loginAs(page, "viewer@retentiq.dev");
  await selectCase(page, "olist_brl");
  await expect(page.getByText("REAL — OBSERVADO").first()).toBeVisible();
  await expect(page.getByText(/GMV \(itens/)).toBeVisible();
  await shot(page, "overview-olist");
  await page.goto("/fpa/variance");
  await expect(page.getByText(/PVM YoY do GMV por produto/)).toBeVisible();
  await shot(page, "variance-olist");
  await page.goto("/fpa/budget");
  await expect(page.getByText(/N\/A neste caso/)).toBeVisible();
  await selectCase(page, "uci_gbp");
  await page.goto("/fpa/forecast");
  await expect(page.getByText(/Campeão/).first()).toBeVisible();
  await shot(page, "forecast-uci");
  await selectCase(page, "cvm_public_brl");
  await page.goto("/fpa/dre");
  await expect(page.getByText(/DRE pública/)).toBeVisible();
  await shot(page, "dre-cvm");
});
