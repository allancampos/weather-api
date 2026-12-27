import type { ReactNode } from "react";

import { messageFor } from "../../api/errors";
import { Button } from "./Button";

type ErrorNoticeProps = { error: unknown; onRetry?: (() => unknown) | undefined };

export function ErrorNotice({ error, onRetry }: ErrorNoticeProps) {
  return (
    <div
      role="alert"
      className="grid justify-items-start gap-3 rounded-lg border border-danger p-4"
    >
      <p>{messageFor(error)}</p>
      {onRetry && (
        <Button variant="secondary" onClick={() => void onRetry()}>
          Try again
        </Button>
      )}
    </div>
  );
}

type EmptyNoticeProps = { title: string; children: ReactNode };

export function EmptyNotice({ title, children }: EmptyNoticeProps) {
  return (
    <div className="grid justify-items-start gap-2 border-l-4 border-line py-1 pl-4">
      <p className="font-semibold">{title}</p>
      <div className="max-w-prose text-muted">{children}</div>
    </div>
  );
}

/** A grey shape where content will appear. The label is only for screen readers. */
export function Loading({ label, className }: { label: string; className: string }) {
  return (
    <div role="status" className={`animate-pulse rounded-lg bg-track ${className}`}>
      <span className="sr-only">{label}</span>
    </div>
  );
}
