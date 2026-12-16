import { AuthForm, AuthShell } from "@/components/auth-form";

export default function Page() {
  return (
    <AuthShell>
      <AuthForm mode="signup" />
    </AuthShell>
  );
}