import { NavLink } from "react-router";

import { useSession } from "../../contexts/session";
import { MEMBER_LINKS } from "./navigation";

/** The main navigation on phones, within reach of a thumb. The header shows it on wider screens. */
export function TabBar() {
  const { isLoggedIn } = useSession();
  if (!isLoggedIn) return null;
  return (
    <nav
      aria-label="Main"
      className="sticky bottom-0 z-10 grid grid-cols-4 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden"
    >
      {MEMBER_LINKS.map(({ to, label }) => (
        <NavLink
          key={to}
          to={to}
          className="border-t-3 border-transparent py-3.5 text-center text-sm font-semibold text-muted aria-[current=page]:border-ink aria-[current=page]:text-ink"
        >
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
