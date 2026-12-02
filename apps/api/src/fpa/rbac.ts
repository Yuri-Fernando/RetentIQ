import type { NextFunction, Response } from "express";
import type { AuthedRequest } from "../middleware/auth";

/**
 * RBAC do módulo FP&A (docs/fpa/ARCHITECTURE.md §RBAC). Usuários e papéis são
 * FICTÍCIOS (demo local). Segregação de funções: quem cria um budget não o aprova;
 * quem propõe um ajuste de fechamento não o aprova.
 */
export type Role = "admin" | "fpa_analyst" | "commercial_manager" | "controller" | "viewer";

export type Permission =
  | "read"
  | "scenario:run"
  | "budget:edit"
  | "budget:submit"
  | "budget:approve"
  | "close:prepare"
  | "close:approve"
  | "close:reopen"
  | "actions:write"
  | "comment";

export const ROLE_PERMISSIONS: Record<Role, Permission[]> = {
  admin: ["read", "scenario:run", "budget:edit", "budget:submit", "budget:approve", "close:prepare", "close:approve", "close:reopen", "actions:write", "comment"],
  fpa_analyst: ["read", "scenario:run", "budget:edit", "budget:submit", "close:prepare", "actions:write", "comment"],
  commercial_manager: ["read", "scenario:run", "budget:submit", "actions:write", "comment"],
  controller: ["read", "budget:approve", "close:approve", "close:reopen", "actions:write", "comment"],
  viewer: ["read"],
};

export const ROLES = Object.keys(ROLE_PERMISSIONS) as Role[];

export function isRole(value: unknown): value is Role {
  return typeof value === "string" && (ROLES as string[]).includes(value);
}

export function can(role: Role | undefined, perm: Permission): boolean {
  if (!role) return false;
  return ROLE_PERMISSIONS[role]?.includes(perm) ?? false;
}

/** Middleware: exige a permissão; 403 com mensagem clara quando o papel não tem. */
export function requirePermission(perm: Permission) {
  return (req: AuthedRequest, res: Response, next: NextFunction) => {
    if (!can(req.user?.role, perm)) {
      return res.status(403).json({ error: `Seu papel (${req.user?.role ?? "nenhum"}) não tem a permissão ${perm}.` });
    }
    next();
  };
}

/** Personas de demonstração (fictícias). A senha vem de FPA_DEMO_PASSWORD no .env. */
export const DEMO_PERSONAS: Record<string, Role> = {
  "analista@retentiq.dev": "fpa_analyst",
  "gestor@retentiq.dev": "commercial_manager",
  "controller@retentiq.dev": "controller",
  "viewer@retentiq.dev": "viewer",
};
