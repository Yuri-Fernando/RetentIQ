import type { ReactNode } from "react";
import { FpaShell } from "../../components/fpa/FpaShell";

export const metadata = { title: "RetentIQ · Retail FP&A" };

export default function FpaLayout({ children }: { children: ReactNode }) {
  return <FpaShell>{children}</FpaShell>;
}
