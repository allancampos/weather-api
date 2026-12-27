import { Link, useLocation } from "react-router";
import { z } from "zod";

import { AccountForm } from "../components/account/AccountForm";
import { useSession } from "../contexts/session";

const schema = z.object({
  email: z.email("Enter an email address, such as name@example.com."),
  // Its length is not checked: a password that is too short is simply wrong.
  password: z.string().min(1, "Enter your password."),
});

export function LoginPage() {
  const { logIn } = useSession();
  const location = useLocation();
  return (
    <AccountForm
      title="Log in"
      submitLabel="Log in"
      schema={schema}
      passwordAutoComplete="current-password"
      onSubmit={logIn}
    >
      New here?{" "}
      <Link
        to="/register"
        state={location.state as unknown}
        className="font-semibold underline underline-offset-4"
      >
        Create an account
      </Link>
    </AccountForm>
  );
}
