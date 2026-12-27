import type { CSSProperties } from "react";

import type { Sky } from "../../lib/sky";

export function skyStyle({ top, bottom, ink }: Sky): CSSProperties {
  return {
    backgroundImage: `linear-gradient(${top}, ${bottom})`,
    backgroundColor: top,
    color: ink,
  };
}
