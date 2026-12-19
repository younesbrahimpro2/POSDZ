import { AuthGate } from "@/features/auth/auth-gate";
import { WorkspacePage } from "@/features/workspace/workspace-page";

export default function HomePage() {
  return (
    <AuthGate>
      <WorkspacePage />
    </AuthGate>
  );
}
