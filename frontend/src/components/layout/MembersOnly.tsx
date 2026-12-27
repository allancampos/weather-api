import { Navigate, Outlet, useLocation } from "react-router";

import { networkError } from "../../api/errors";
import { useSession } from "../../contexts/session";
import { ErrorNotice, Loading } from "../ui/Notices";

/**
 * Sends visitors to the login page and remembers where they were going. This is for convenience
 * only: the backend checks the access token on every request, whatever the browser shows.
 */
export function MembersOnly() {
  const { status, retry } = useSession();
  const location = useLocation();
  switch (status) {
    case "authenticated":
      return <Outlet />;
    case "restoring":
      return <Loading label="Checking your session" className="h-112 rounded-3xl" />;
    case "unavailable":
      return <ErrorNotice error={networkError()} onRetry={retry} />;
    case "anonymous":
      return <Navigate to="/login" replace state={{ from: location }} />;
  }
}
