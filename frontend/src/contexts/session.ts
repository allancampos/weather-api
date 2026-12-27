import { createContext, useContext } from "react";

import type { SessionStatus } from "../api/session";
import type { Credentials } from "../api/types";

export type SessionActions = {
  status: SessionStatus;
  isLoggedIn: boolean;
  logIn: (credentials: Credentials) => Promise<void>;
  register: (credentials: Credentials) => Promise<void>;
  logOut: () => Promise<void>;
  retry: () => Promise<void>;
};

export const SessionContext = createContext<SessionActions | null>(null);

export function useSession(): SessionActions {
  const value = useContext(SessionContext);
  if (value === null) throw new Error("useSession needs a SessionProvider");
  return value;
}
