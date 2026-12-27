import { screen } from "@testing-library/react";
import { HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { queryKeys } from "../api/queryClient";
import { CREDENTIALS } from "../test/data";
import { openApp, openAppLoggedIn } from "../test/render";
import { answer, fail, tokens } from "../test/server";

type User = ReturnType<typeof openApp>["user"];

async function fillIn(user: User, { email, password } = CREDENTIALS) {
  await user.type(await screen.findByLabelText("Email address"), email);
  await user.type(screen.getByLabelText("Password"), password);
}

const mainButton = (name: string) => screen.getByRole("button", { name });

describe("logging in", () => {
  it("returns to the page that asked for it", async () => {
    const { user, router } = openApp("/favourites");
    await screen.findByRole("heading", { name: "Log in" });
    await fillIn(user);
    await user.click(mainButton("Log in"));
    expect(await screen.findByRole("heading", { name: "Favourite cities" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/favourites");
  });

  it("says when the email address or password is wrong", async () => {
    answer("post", "/auth/login", () => fail(401, "invalid_credentials"));
    const { user } = openApp("/login");
    await fillIn(user);
    await user.click(mainButton("Log in"));
    expect(await screen.findByRole("alert")).toHaveTextContent("address or password is wrong");
  });

  it("asks for what is missing before sending anything", async () => {
    const { user } = openApp("/login");
    await screen.findByRole("heading", { name: "Log in" });
    await user.click(mainButton("Log in"));
    const email = screen.getByLabelText("Email address");
    expect(email).toHaveAccessibleDescription(/Enter an email address/);
    expect(email).toHaveFocus();
    expect(screen.getByLabelText("Password")).toBeInvalid();
  });
});

describe("creating an account", () => {
  it("logs in as well and opens the dashboard", async () => {
    const { user } = openApp("/register");
    await fillIn(user);
    await user.click(mainButton("Create account"));
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeVisible();
    expect(await screen.findByText("No favourites yet")).toBeVisible();
  });

  it("refuses a short password", async () => {
    const { user } = openApp("/register");
    await fillIn(user, { ...CREDENTIALS, password: "short" });
    await user.click(mainButton("Create account"));
    expect(await screen.findByText("Use at least 12 characters.")).toBeVisible();
  });

  it("shows a used email address next to that field", async () => {
    answer("post", "/auth/register", () => fail(409, "email_taken"));
    const { user } = openApp("/register");
    await fillIn(user);
    await user.click(mainButton("Create account"));
    await screen.findByText(/already an account/);
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(
      /already an account/,
    );
  });

  it("shows what only the backend checks next to that field", async () => {
    answer("post", "/auth/register", () =>
      fail(422, "validation_error", {
        errors: [{ location: ["body", "email"], message: "not valid" }],
      }),
    );
    const { user } = openApp("/register");
    await fillIn(user);
    await user.click(mainButton("Create account"));
    await screen.findByText(/isn’t valid/);
    expect(screen.getByLabelText("Email address")).toBeInvalid();
  });
});

describe("opening the app again", () => {
  it("restores the session from the cookie", async () => {
    localStorage.setItem("atmos.session", "1");
    answer("post", "/auth/refresh", () => tokens("restored-token"));
    const { session } = await import("../api/session");
    const restoring = session.restore();
    openApp("/profile");
    expect(screen.queryByRole("heading", { name: "Log in" })).not.toBeInTheDocument();
    await restoring;
    expect(await screen.findByText(CREDENTIALS.email)).toBeVisible();
  });

  it("offers another try when the server does not answer, instead of asking to log in", async () => {
    localStorage.setItem("atmos.session", "1");
    answer("post", "/auth/refresh", () => HttpResponse.error());
    const { session } = await import("../api/session");
    await session.restore();
    const { user } = openApp("/profile");
    expect(await screen.findByRole("alert")).toHaveTextContent("can’t be reached");

    answer("post", "/auth/refresh", () => tokens("restored-token"));
    await user.click(mainButton("Try again"));
    expect(await screen.findByText(CREDENTIALS.email)).toBeVisible();
  });
});

describe("logging out", () => {
  it("returns to the start page and forgets everything personal", async () => {
    const { user, router, client } = await openAppLoggedIn("/profile");
    await screen.findByText(CREDENTIALS.email);
    await user.click(mainButton("Log out"));
    expect(await screen.findByRole("heading", { name: /See the sky/ })).toBeVisible();
    expect(router.state.location.pathname).toBe("/");
    expect(client.getQueriesData({ queryKey: queryKeys.mine })).toEqual([]);
  });

  it("says so when it did not work", async () => {
    answer("post", "/auth/logout", () => HttpResponse.error());
    const { user } = await openAppLoggedIn("/profile");
    await user.click(await screen.findByRole("button", { name: "Log out" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("You are still logged in");
  });
});
