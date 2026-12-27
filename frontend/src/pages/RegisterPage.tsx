import { Link, useLocation } from "react-router";
import { z } from "zod";

import { AccountForm } from "../components/account/AccountForm";
import { useSession } from "../contexts/session";

// The same limits as the backend, which checks again. This only gives the answer sooner.
const schema = z.object({
  email: z.email("Enter an email address, such as name@example.com."),
  password: z
    .string()
    .min(12, "Use at least 12 characters.")
    .max(128, "Use at most 128 characters."),
});

export function RegisterPage() {
  const { register } = useSession();
  const location = useLocation();
  return (
    <AccountForm
      title="Create account"
      submitLabel="Create account"
      schema={schema}
      passwordHint="At least 12 characters. A few unrelated words work well."
      passwordAutoComplete="new-password"
      onSubmit={register}
    >
      Have an account already?{" "}
      <Link
        to="/login"
        state={location.state as unknown}
        className="font-semibold underline underline-offset-4"
      >
        Log in
      </Link>
    </AccountForm>
  );
}
