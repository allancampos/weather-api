import type { Favourite } from "../api/types";
import { messageFor } from "../api/errors";
import { PageTitle } from "../components/layout/PageTitle";
import { SkyTile } from "../components/places/SkyTile";
import { Button } from "../components/ui/Button";
import { EmptyNotice, ErrorNotice, Loading } from "../components/ui/Notices";
import { useFavourites, useRemoveFavourite } from "../hooks/useAccount";
import { regionOf } from "../lib/place";

export function FavouritesPage() {
  const favourites = useFavourites();
  return (
    <>
      <PageTitle>Favourite cities</PageTitle>
      {favourites.data !== undefined ? (
        <FavouriteList favourites={favourites.data} />
      ) : favourites.isError ? (
        <ErrorNotice error={favourites.error} onRetry={favourites.refetch} />
      ) : (
        <Loading label="Loading favourites" className="h-60" />
      )}
    </>
  );
}

function FavouriteList({ favourites }: { favourites: Favourite[] }) {
  if (favourites.length === 0) {
    return (
      <EmptyNotice title="No favourites yet">
        Search for a city above, then choose “Save favourite”. You can save ten.
      </EmptyNotice>
    );
  }
  return (
    <ul className="grid gap-x-4 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
      {favourites.map((favourite) => (
        <FavouriteItem key={favourite.id} favourite={favourite} />
      ))}
    </ul>
  );
}

function FavouriteItem({ favourite }: { favourite: Favourite }) {
  const remove = useRemoveFavourite();
  return (
    <li className="grid content-start gap-2">
      <SkyTile place={favourite} />
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm text-muted">{regionOf(favourite)}</span>
        <Button
          variant="secondary"
          isBusy={remove.isPending}
          onClick={() => remove.mutate(favourite.id)}
          aria-label={`Remove ${favourite.name}, ${regionOf(favourite)}`}
        >
          Remove
        </Button>
      </div>
      {remove.isError && (
        <p role="alert" className="text-sm text-danger">
          {messageFor(remove.error)}
        </p>
      )}
    </li>
  );
}
