import { Link } from "react-router";

import type { Place } from "../api/types";
import { PlaceSearch } from "../components/places/PlaceSearch";
import { SkyTile } from "../components/places/SkyTile";
import { buttonStyle } from "../components/ui/buttonStyle";
import { useSession } from "../contexts/session";

// Spread around the globe, so that it is always day in one of them and night in another.
const PLACES: Place[] = [
  {
    name: "Los Angeles",
    state: "California",
    country_code: "US",
    latitude: 34.0537,
    longitude: -118.2428,
  },
  { name: "São Paulo", state: null, country_code: "BR", latitude: -23.5507, longitude: -46.6334 },
  { name: "Dublin", state: null, country_code: "IE", latitude: 53.3498, longitude: -6.2603 },
  { name: "Nairobi", state: null, country_code: "KE", latitude: -1.2833, longitude: 36.8172 },
  { name: "Tokyo", state: null, country_code: "JP", latitude: 35.6769, longitude: 139.7639 },
];

export function LandingPage() {
  const { isLoggedIn } = useSession();
  return (
    <div className="grid gap-10 pt-4 sm:gap-12 sm:pt-10">
      <title>Atmos: the weather in any city</title>
      <div className="grid items-end gap-6 lg:grid-cols-[3fr_2fr] lg:gap-14">
        <h1 className="text-4xl leading-[1.05] sm:text-6xl">See the sky over any city</h1>
        <PlaceSearch />
      </div>
      <section aria-labelledby="skies">
        <h2 id="skies" className="mb-4 text-base">
          Five cities at this moment
        </h2>
        <ul className="grid gap-2 sm:grid-cols-5 sm:gap-0">
          {PLACES.map((place) => (
            <li key={place.name} className="group">
              <SkyTile
                place={place}
                className="sm:min-h-104 sm:rounded-none sm:group-first:rounded-l-3xl sm:group-last:rounded-r-3xl"
              />
            </li>
          ))}
        </ul>
      </section>
      <div className="flex flex-wrap items-center justify-between gap-6">
        <p className="max-w-prose text-lg">
          Weather now, the next five days and every three hours in between. With a free account, you
          can save ten favourite cities and look back at your searches.
        </p>
        <Link to={isLoggedIn ? "/dashboard" : "/register"} className={buttonStyle("primary")}>
          {isLoggedIn ? "Open dashboard" : "Create account"}
        </Link>
      </div>
    </div>
  );
}
