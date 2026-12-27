import { zodResolver } from "@hookform/resolvers/zod";
import type { ReactNode } from "react";
import { useForm } from "react-hook-form";
import { Navigate, useLocation, type To } from "react-router";
import { z } from "zod";

import { ApiError, messageFor } from "../../api/errors";
import type { Credentials } from "../../api/types";
import { useSession } from "../../contexts/session";
import { Button } from "../ui/Button";
import { Field } from "../ui/Field";
import { PageTitle } from "../layout/PageTitle";

// Zod would test whether it may turn text into code. Our security policy forbids that, and Firefox
// reports the attempt as an error.
z.config({ jitless: true });

type Props = {
  title: string;
  submitLabel: string;
  schema: z.ZodType<Credentials, Credentials>;
  passwordHint?: string;
  passwordAutoComplete: "current-password" | "new-password";
  onSubmit: (credentials: Credentials) => Promise<void>;
  /** Shown below the form, for example a link to the other form. */
  children: ReactNode;
};

/** The login and registration pages ask for the same two things. */
export function AccountForm(props: Props) {
  const { isLoggedIn } = useSession();
  const location = useLocation();
  const form = useForm({
    resolver: zodResolver(props.schema),
    defaultValues: { email: "", password: "" },
  });
  const { errors, isSubmitting } = form.formState;

  // Covers both a successful login and opening this page while logged in.
  if (isLoggedIn) return <Navigate to={destination(location.state)} replace />;

  const submit = form.handleSubmit(async (credentials) => {
    try {
      await props.onSubmit(credentials);
    } catch (error) {
      const field = fieldOf(error);
      form.setError(field ?? "root", { message: messageFor(error) }, { shouldFocus: true });
    }
  });

  return (
    <div className="mx-auto w-full max-w-md pt-6 sm:pt-14">
      <PageTitle>{props.title}</PageTitle>
      {/* noValidate: our own messages instead of the browser's. */}
      <form noValidate onSubmit={(event) => void submit(event)} className="grid gap-5">
        <Field
          label="Email address"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...form.register("email")}
        />
        <Field
          label="Password"
          type="password"
          autoComplete={props.passwordAutoComplete}
          error={errors.password?.message}
          {...(props.passwordHint === undefined ? {} : { hint: props.passwordHint })}
          {...form.register("password")}
        />
        {errors.root?.message !== undefined && (
          <p role="alert" className="text-danger">
            {errors.root.message}
          </p>
        )}
        <Button type="submit" isBusy={isSubmitting}>
          {props.submitLabel}
        </Button>
      </form>
      <div className="mt-6">{props.children}</div>
    </div>
  );
}

/** Which field the backend complains about, if it is one of ours. */
function fieldOf(error: unknown): "email" | "password" | undefined {
  if (!(error instanceof ApiError)) return undefined;
  if (error.code === "email_taken") return "email";
  const locations = error.fields.flatMap((field) => field.location);
  return (["email", "password"] as const).find((name) => locations.includes(name));
}

/** The page that sent the visitor here. MembersOnly and FavouriteButton put it in the state. */
function destination(state: unknown): To {
  if (typeof state === "object" && state !== null && "from" in state) return state.from as To;
  return "/dashboard";
}
