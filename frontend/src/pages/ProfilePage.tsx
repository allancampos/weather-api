import { useState } from "react";
import { useNavigate } from "react-router";

import { messageFor } from "../api/errors";
import { PageTitle } from "../components/layout/PageTitle";
import { Button } from "../components/ui/Button";
import { ErrorNotice, Loading } from "../components/ui/Notices";
import { useSession } from "../contexts/session";
import { useProfile } from "../hooks/useAccount";
import { visitorDate } from "../lib/time";

export function ProfilePage() {
  const profile = useProfile();
  return (
    <div className="max-w-xl">
      <PageTitle>Profile</PageTitle>
      {profile.data !== undefined ? (
        <dl>
          <div className="border-t border-line py-4">
            <dt className="text-sm text-muted">Email address</dt>
            <dd className="text-lg font-semibold break-words">{profile.data.email}</dd>
          </div>
          <div className="border-y border-line py-4">
            <dt className="text-sm text-muted">Member since</dt>
            <dd className="text-lg font-semibold">{visitorDate(profile.data.created_at)}</dd>
          </div>
        </dl>
      ) : profile.isError ? (
        <ErrorNotice error={profile.error} onRetry={profile.refetch} />
      ) : (
        <Loading label="Loading your profile" className="h-36" />
      )}
      <LogOutButton />
    </div>
  );
}

function LogOutButton() {
  const { logOut } = useSession();
  const navigate = useNavigate();
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const leave = async () => {
    setIsBusy(true);
    setError(null);
    try {
      await logOut();
      await navigate("/");
    } catch (reason) {
      setError(reason);
      setIsBusy(false);
    }
  };

  return (
    <div className="mt-8 grid justify-items-start gap-3">
      <Button variant="secondary" isBusy={isBusy} onClick={() => void leave()}>
        Log out
      </Button>
      {error !== null && (
        <p role="alert" className="text-danger">
          You are still logged in. {messageFor(error)}
        </p>
      )}
    </div>
  );
}
