import type { ComponentProps } from "react";

import { buttonStyle, type ButtonVariant } from "./buttonStyle";

type Props = ComponentProps<"button"> & {
  variant?: ButtonVariant;
  /** Blocks a second click while the first is being handled. */
  isBusy?: boolean;
};

export function Button({
  variant = "primary",
  isBusy = false,
  disabled,
  className = "",
  ...rest
}: Props) {
  return (
    <button
      type="button"
      disabled={isBusy || disabled}
      aria-busy={isBusy || undefined}
      className={`${buttonStyle(variant)} ${className}`}
      {...rest}
    />
  );
}
