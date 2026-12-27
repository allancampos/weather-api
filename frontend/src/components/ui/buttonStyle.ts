export type ButtonVariant = "primary" | "secondary" | "onSky";

const VARIANTS: Record<ButtonVariant, string> = {
  primary: "bg-ink text-page hover:opacity-85",
  secondary: "border border-control text-ink hover:bg-track",
  // On a coloured sky, whose text colour is set by the sky itself.
  onSky: "border border-current hover:bg-current/10",
};

/** Shared by buttons and by links that look like one. */
export function buttonStyle(variant: ButtonVariant): string {
  return `inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 py-2 text-[0.9375rem] font-semibold transition disabled:opacity-60 ${VARIANTS[variant]}`;
}
