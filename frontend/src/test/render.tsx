import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";

import { createQueryClient } from "../api/queryClient";
import { session } from "../api/session";
import { Providers } from "../Providers";
import { routes } from "../routes";
import { CREDENTIALS } from "./data";

/** Opens the real application at an address, with only the network replaced. */
export function openApp(path: string) {
  const client = createQueryClient();
  client.setDefaultOptions({ queries: { ...client.getDefaultOptions().queries, retry: false } });
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  const view = render(
    <Providers client={client}>
      <RouterProvider router={router} />
    </Providers>,
  );
  return { ...view, client, router, user: userEvent.setup() };
}

export async function openAppLoggedIn(path: string) {
  await session.logIn(CREDENTIALS);
  return openApp(path);
}
