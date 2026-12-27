import { useId, type ComponentProps } from "react";

type Props = ComponentProps<"input"> & {
  label: string;
  hint?: string;
  error?: string | undefined;
};

/** A text input with its label, hint and error tied together for screen readers. */
export function Field({ label, hint, error, ...input }: Props) {
  const id = useId();
  const noteId = `${id}-note`;
  const note = error ?? hint;
  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error !== undefined}
        aria-describedby={note === undefined ? undefined : noteId}
        className="min-h-12 rounded-lg border border-control bg-surface px-3.5 aria-invalid:border-danger"
        {...input}
      />
      {note !== undefined && (
        <p id={noteId} className={`text-sm ${error === undefined ? "text-muted" : "text-danger"}`}>
          {note}
        </p>
      )}
    </div>
  );
}
