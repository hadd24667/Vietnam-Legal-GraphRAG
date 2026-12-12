import type { ReactNode } from "react";

export function MainContainer({ children }: { children: ReactNode }) {
  return <div className="workspace-grid">{children}</div>;
}
