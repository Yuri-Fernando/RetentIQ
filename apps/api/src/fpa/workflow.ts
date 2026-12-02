/**
 * Máquinas de estado do workflow FP&A — funções puras, sem I/O (testadas em workflow.test.ts).
 * Os NÚMEROS nunca são calculados aqui: só estados, permissões e trilha.
 */
import { can, type Permission, type Role } from "./rbac";

export type BudgetStatus = "draft" | "submitted" | "approved" | "locked" | "rejected";
export type BudgetAction = "edit" | "submit" | "approve" | "reject" | "lock";

const BUDGET_RULES: Record<BudgetAction, { from: BudgetStatus[]; to: BudgetStatus; perm: Permission }> = {
  edit: { from: ["draft"], to: "draft", perm: "budget:edit" },
  submit: { from: ["draft"], to: "submitted", perm: "budget:submit" },
  approve: { from: ["submitted"], to: "approved", perm: "budget:approve" },
  reject: { from: ["submitted"], to: "rejected", perm: "budget:approve" },
  lock: { from: ["approved"], to: "locked", perm: "budget:approve" },
};

export class WorkflowError extends Error {
  constructor(message: string, public readonly status = 409) {
    super(message);
  }
}

export interface BudgetLike {
  status: BudgetStatus;
  created_by: string;
}

export function budgetTransition(b: BudgetLike, action: BudgetAction, actor: { email: string; role: Role }): BudgetStatus {
  const rule = BUDGET_RULES[action];
  if (!can(actor.role, rule.perm)) {
    throw new WorkflowError(`Papel ${actor.role} não pode executar '${action}' (exige ${rule.perm}).`, 403);
  }
  if (!rule.from.includes(b.status)) {
    throw new WorkflowError(`Transição inválida: '${action}' não é permitida a partir de '${b.status}'.`);
  }
  // segregação de funções: quem criou não aprova/rejeita/trava a própria versão
  if ((action === "approve" || action === "reject" || action === "lock") && actor.email === b.created_by) {
    throw new WorkflowError("Segregação de funções: o autor da versão não pode aprová-la, rejeitá-la ou travá-la.", 403);
  }
  return rule.to;
}

export type CloseStatus = "open" | "validating" | "reconciled" | "closed";
export type CloseAction = "validate" | "close" | "reopen";

export interface CloseCheckResult {
  can_close: boolean;
  critical_failures: string[];
}

export function closeTransition(
  current: CloseStatus,
  action: CloseAction,
  role: Role,
  lastCheck?: CloseCheckResult | null,
  reason?: string
): CloseStatus {
  if (action === "validate") {
    if (!can(role, "close:prepare")) throw new WorkflowError(`Papel ${role} não pode validar fechamento.`, 403);
    if (current === "closed") throw new WorkflowError("Período fechado: reabra antes de validar de novo.");
    return lastCheck?.can_close ? "reconciled" : "validating";
  }
  if (action === "close") {
    if (!can(role, "close:approve")) throw new WorkflowError(`Papel ${role} não pode fechar período.`, 403);
    if (current !== "reconciled") throw new WorkflowError(`Só é possível fechar um período reconciliado (atual: ${current}).`);
    if (!lastCheck?.can_close) {
      throw new WorkflowError(`Fechamento bloqueado por falhas críticas: ${(lastCheck?.critical_failures ?? []).join(", ")}.`);
    }
    return "closed";
  }
  if (action === "reopen") {
    if (!can(role, "close:reopen")) throw new WorkflowError(`Papel ${role} não pode reabrir período.`, 403);
    if (current !== "closed") throw new WorkflowError("Só um período fechado pode ser reaberto.");
    if (!reason || reason.trim().length < 10) throw new WorkflowError("Reabertura exige motivo (mín. 10 caracteres).", 400);
    return "validating";
  }
  throw new WorkflowError("Ação desconhecida.", 400);
}

export type ActionStatus = "aberta" | "em_andamento" | "concluida" | "cancelada";
const ACTION_NEXT: Record<ActionStatus, ActionStatus[]> = {
  aberta: ["em_andamento", "cancelada"],
  em_andamento: ["concluida", "cancelada", "aberta"],
  concluida: ["em_andamento"],
  cancelada: ["aberta"],
};

export function actionTransition(current: ActionStatus, next: ActionStatus, evidence?: string | null): ActionStatus {
  if (current === next) return current;
  if (!ACTION_NEXT[current].includes(next)) throw new WorkflowError(`Ação não pode ir de '${current}' para '${next}'.`);
  if (next === "concluida" && !(evidence && evidence.trim())) {
    throw new WorkflowError("Concluir uma ação exige evidência registrada.", 400);
  }
  return next;
}
