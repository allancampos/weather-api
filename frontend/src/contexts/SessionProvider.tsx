import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useSyncExternalStore, type ReactNode } from "react";

import { api } from "../api/client";
import { forgetPrivateDataAtLogout } from "../api/queryClient";
import { session } from "../api/session";
import type { Credentials } from "../api/types";
import { SessionContext } from "./session";

/** Makes the session, which lives outside React, available to components. */
export function SessionProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const status = useSyncExternalStore(session.subscribe, session.getStatus);

  useEffect(() => forgetPrivateDataAtLogout(client), [client]);

  useEffect(() => {
    if (session.getStatus() === "restoring") void session.restore();
    window.addEventListener("storage", session.followOtherTabs);
    return () => window.removeEventListener("storage", session.followOtherTabs);
  }, []);

  const value = useMemo(
    () => ({
      status,
      isLoggedIn: status === "authenticated",
      logIn: (credentials: Credentials) => session.logIn(credentials),
      register: async (credentials: Credentials) => {
        await api.register(credentials);
        await session.logIn(credentials);
      },
      logOut: () => session.logOut(),
      retry: () => session.restore(),
    }),
    [status],
  );
  return <SessionContext value={value}>{children}</SessionContext>;
}
