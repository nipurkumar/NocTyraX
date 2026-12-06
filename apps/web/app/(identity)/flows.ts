export const flows = {
  "sign-in": { title: "Sign in", action: "login", submit: "Sign in" },
  register: { title: "Create your account", action: "register", submit: "Create account" },
  "verify-email": { title: "Verify your email", action: "verify-email", submit: "Verify email" },
  "resend-verification": { title: "Resend verification", action: "resend-verification", submit: "Send verification link" },
  "forgot-password": { title: "Recover your account", action: "forgot-password", submit: "Send reset link" },
  "reset-password": { title: "Choose a new password", action: "reset-password", submit: "Reset password" },
  "accept-invitation": { title: "Accept invitation", action: "accept-invitation", submit: "Accept invitation" },
  account: { title: "Account security", action: "change-password", submit: "Change password" },
} as const;

export type Flow = keyof typeof flows;
