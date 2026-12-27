import { Link, NavLink, useLocation } from "react-router";

import { usePreferences } from "../../contexts/preferences";
import { useSession } from "../../contexts/session";
import { PlaceSearch } from "../places/PlaceSearch";
import { buttonStyle } from "../ui/buttonStyle";
import { Choice } from "../ui/Choice";
import { MEMBER_LINKS } from "./navigation";

const PAGES_WITHOUT_SEARCH = new Set(["/", "/login", "/register"]);

export function Header() {
  const { pathname } = useLocation();
  const { status, isLoggedIn } = useSession();
  const { units, setUnits } = usePreferences();
  return (
    <header className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-4 sm:px-6">
      <Link
        to={isLoggedIn ? "/dashboard" : "/"}
        className="mr-auto text-2xl font-bold tracking-tight [font-stretch:125%]"
      >
        Atmos
      </Link>
      {isLoggedIn && (
        <nav aria-label="Main" className="hidden gap-5 md:flex">
          {MEMBER_LINKS.map(({ to, label }) => (
            <NavLink
              key={to}
              to={to}
              className="py-2 font-semibold text-muted decoration-2 underline-offset-8 hover:text-ink aria-[current=page]:text-ink aria-[current=page]:underline"
            >
              {label}
            </NavLink>
          ))}
        </nav>
      )}
      {status === "anonymous" && (
        <nav aria-label="Account" className="flex items-center gap-4">
          <Link to="/login" className="py-2 font-semibold">
            Log in
          </Link>
          <Link to="/register" className={`${buttonStyle("primary")} max-sm:hidden`}>
            Create account
          </Link>
        </nav>
      )}
      <Choice
        legend="Units"
        value={units}
        onChange={setUnits}
        options={[
          { value: "metric", label: "°C", name: "Celsius" },
          { value: "imperial", label: "°F", name: "Fahrenheit" },
        ]}
      />
      {!PAGES_WITHOUT_SEARCH.has(pathname) && (
        // A new key per page, so a result list never stays open over the next page.
        <div className="order-last w-full lg:order-none lg:max-w-md lg:flex-1">
          <PlaceSearch key={pathname} />
        </div>
      )}
    </header>
  );
}
