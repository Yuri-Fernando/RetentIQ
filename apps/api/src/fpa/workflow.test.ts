import { describe, expect, it } from "vitest";
import { can, isRole } from "./rbac";
import { actionTransition, budgetTransition, closeTransition, WorkflowError } from "./workflow";

const analyst = { email: "analista@retentiq.dev", role: "fpa_analyst" as const };
const controller = { email: "controller@retentiq.dev", role: "controller" as const };
const viewer = { email: "viewer@retentiq.dev", role: "viewer" as const };

describe("RBAC", () => {
  it("viewer só lê; controller aprova mas não edita budget", () => {
    expect(can("viewer", "read")).toBe(true);
    expect(can("viewer", "budget:edit")).toBe(false);
    expect(can("controller", "budget:approve")).toBe(true);
    expect(can("controller", "budget:edit")).toBe(false);
    expect(can(undefined, "read")).toBe(false);
    expect(isRole("hacker")).toBe(false);
  });
});

describe("budget workflow", () => {
  it("draft → submitted → approved → locked com papéis corretos", () => {
    const b = { status: "draft" as const, created_by: analyst.email };
    expect(budgetTransition(b, "submit", analyst)).toBe("submitted");
    expect(budgetTransition({ ...b, status: "submitted" }, "approve", controller)).toBe("approved");
    expect(budgetTransition({ ...b, status: "approved" }, "lock", controller)).toBe("locked");
  });

  it("viewer não edita e aprovado/travado é imutável", () => {
    const b = { status: "draft" as const, created_by: analyst.email };
    expect(() => budgetTransition(b, "edit", viewer)).toThrow(WorkflowError);
    expect(() => budgetTransition({ ...b, status: "locked" }, "edit", analyst)).toThrow(/Transição inválida/);
    expect(() => budgetTransition({ ...b, status: "approved" }, "edit", analyst)).toThrow(/Transição inválida/);
    expect(() => budgetTransition({ ...b, status: "locked" }, "approve", controller)).toThrow(/Transição inválida/);
  });

  it("segregação de funções: autor não aprova a própria versão", () => {
    const own = { status: "submitted" as const, created_by: controller.email };
    expect(() => budgetTransition(own, "approve", controller)).toThrow(/Segregação/);
    const adminOwn = { status: "submitted" as const, created_by: "admin@retentiq.dev" };
    expect(() => budgetTransition(adminOwn, "approve", { email: "admin@retentiq.dev", role: "admin" })).toThrow(/Segregação/);
  });

  it("analista não aprova (403)", () => {
    try {
      budgetTransition({ status: "submitted", created_by: "outro@x" }, "approve", analyst);
      throw new Error("deveria falhar");
    } catch (e) {
      expect(e).toBeInstanceOf(WorkflowError);
      expect((e as WorkflowError).status).toBe(403);
    }
  });
});

describe("close workflow", () => {
  const ok = { can_close: true, critical_failures: [] };
  const fail = { can_close: false, critical_failures: ["C02", "C03"] };

  it("validação com falha crítica fica em validating e não fecha", () => {
    expect(closeTransition("open", "validate", "fpa_analyst", fail)).toBe("validating");
    expect(() => closeTransition("validating", "close", "controller", fail)).toThrow(/reconciliado/);
    expect(() => closeTransition("reconciled", "close", "controller", fail)).toThrow(/bloqueado/);
  });

  it("validação ok → reconciled → closed só pelo controller", () => {
    expect(closeTransition("validating", "validate", "fpa_analyst", ok)).toBe("reconciled");
    expect(() => closeTransition("reconciled", "close", "fpa_analyst", ok)).toThrow(/não pode fechar/);
    expect(closeTransition("reconciled", "close", "controller", ok)).toBe("closed");
  });

  it("reabertura exige papel e motivo; fechado não é revalidado", () => {
    expect(() => closeTransition("closed", "validate", "fpa_analyst", ok)).toThrow(/reabra/);
    expect(() => closeTransition("closed", "reopen", "fpa_analyst", ok, "motivo suficiente")).toThrow(/não pode reabrir/);
    expect(() => closeTransition("closed", "reopen", "controller", ok, "curto")).toThrow(/motivo/);
    expect(closeTransition("closed", "reopen", "controller", ok, "ajuste de competência identificado")).toBe("validating");
  });
});

describe("actions workflow", () => {
  it("concluir exige evidência", () => {
    expect(() => actionTransition("em_andamento", "concluida", "")).toThrow(/evidência/);
    expect(actionTransition("em_andamento", "concluida", "relatório X anexado")).toBe("concluida");
    expect(() => actionTransition("aberta", "concluida", "x")).toThrow(/não pode ir/);
  });
});
