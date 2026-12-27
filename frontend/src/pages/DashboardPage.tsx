import type { ReactNode } from "react";
import { Link } from "react-router";

import { SearchList } from "../components/places/SearchList";
import { SkyTile } from "../components/places/SkyTile";
import { EmptyNotice, ErrorNotice, Loading } from "../components/ui/Notices";
import { PlaceWeather } from "../components/weather/PlaceWeather";
import { useFavourites, useHistory } from "../hooks/useAccount";
import { toPlace } from "../lib/place";

const RECENT = 5;

/** Opens with the place looked at last, or else the first favourite. */
export function DashboardPage() {
  const history = useHistory();
  const favourites = useFavourites();
  const isLoading = history.isPending || favourites.isPending;
  const place = history.data?.[0]?.place ?? favourites.data?.[0];

  return (
    <div className="grid gap-12">
      <title>Dashboard | Atmos</title>
      {place !== undefined ? (
        <PlaceWeather where={place} place={toPlace(place)} detail="summary" />
      ) : isLoading ? (
        <Loading label="Loading your dashboard" className="h-112 rounded-3xl" />
      ) : (
        <div>
          <h1 className="mb-6 text-3xl">Dashboard</h1>
          <EmptyNotice title="No city to show yet">
            Search for a city above. The one you looked at last appears here the next time you
            visit.
          </EmptyNotice>
        </div>
      )}

      <DashboardSection title="Favourites" link={{ to: "/favourites", label: "Manage favourites" }}>
        {favourites.data === undefined ? (
          <Pending
            error={favourites.error}
            onRetry={favourites.refetch}
            label="Loading favourites"
          />
        ) : favourites.data.length === 0 ? (
          <EmptyNotice title="No favourites yet">
            Open a city and choose “Save favourite” to keep it here.
          </EmptyNotice>
        ) : (
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {favourites.data.map((favourite) => (
              <li key={favourite.id} className="grid">
                <SkyTile place={favourite} />
              </li>
            ))}
          </ul>
        )}
      </DashboardSection>

      <DashboardSection
        title="Recent searches"
        link={{ to: "/history", label: "See all searches" }}
      >
        {history.data === undefined ? (
          <Pending error={history.error} onRetry={history.refetch} label="Loading searches" />
        ) : history.data.length === 0 ? (
          <EmptyNotice title="No searches yet">Cities you search for are listed here.</EmptyNotice>
        ) : (
          <SearchList entries={history.data.slice(0, RECENT)} />
        )}
      </DashboardSection>
    </div>
  );
}

type SectionProps = { title: string; link: { to: string; label: string }; children: ReactNode };

function DashboardSection({ title, link, children }: SectionProps) {
  return (
    <section className="grid gap-4">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="text-xl">{title}</h2>
        <Link to={link.to} className="font-semibold underline underline-offset-4">
          {link.label}
        </Link>
      </div>
      {children}
    </section>
  );
}

type PendingProps = { error: Error | null; onRetry: () => unknown; label: string };

function Pending({ error, onRetry, label }: PendingProps) {
  if (error !== null) return <ErrorNotice error={error} onRetry={onRetry} />;
  return <Loading label={label} className="h-36" />;
}
