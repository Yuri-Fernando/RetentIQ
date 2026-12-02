import { Router } from "express";
import jwt from "jsonwebtoken";
import { z } from "zod";
import { DEMO_PERSONAS, type Role } from "../fpa/rbac";

export const authRouter = Router();

const loginSchema = z.object({
  email: z.string().email(),
  password: z.string().min(1),
});

/**
 * Login de demonstração — valida contra as credenciais em .env
 * (DEMO_ADMIN_EMAIL / DEMO_ADMIN_PASSWORD) e devolve um JWT.
 *
 * PENDENTE: substituir por tabela de usuários real + hash de senha antes de
 * qualquer uso além de portfólio/demo local. Ver docs/HISTORICO.md.
 */
authRouter.post("/login", (req, res) => {
  const parsed = loginSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "Payload inválido", details: parsed.error.flatten() });
  }

  const { email, password } = parsed.data;
  const validEmail = process.env.DEMO_ADMIN_EMAIL;
  const validPassword = process.env.DEMO_ADMIN_PASSWORD;
  const personaPassword = process.env.FPA_DEMO_PASSWORD;

  // admin de demo (todas as permissões) ou persona fictícia do FP&A (papel fixo)
  let role: Role | null = null;
  if (validEmail && validPassword && email === validEmail && password === validPassword) {
    role = "admin";
  } else if (personaPassword && DEMO_PERSONAS[email] && password === personaPassword) {
    role = DEMO_PERSONAS[email];
  }
  if (!role) {
    return res.status(401).json({ error: "Credenciais inválidas." });
  }

  const secret = process.env.JWT_SECRET ?? "";
  const expiresIn = (process.env.JWT_EXPIRES_IN ?? "8h") as jwt.SignOptions["expiresIn"];
  const token = jwt.sign({ email, role }, secret, { expiresIn });

  res.json({ token, expiresIn, role });
});
