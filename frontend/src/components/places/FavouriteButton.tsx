import { Link, useLocation } from "react-router";

import { messageFor } from "../../api/errors";
import type { Place } from "../../api/types";
import { useSession } from "../../contexts/session";
import { useAddFavourite, useFavourites, useRemoveFavourite } from "../../hooks/useAccount";
import { isSamePlace } from "../../lib/place";
import { Button } from "../ui/Button";
import { buttonStyle } from "../ui/buttonStyle";

/** Lies on a sky panel. Visitors without an account get a link to log in and come back. */
export function FavouriteButton({ place }: { place: Place }) {
  const { status } = useSession();
  const location = useLocation();
  const favourites = useFavourites();
  const add = useAddFavourite();
  const remove = useRemoveFavourite();

  if (status === "anonymous") {
    return (
      <Link to="/login" state={{ from: location }} className={buttonStyle("onSky")}>
        Log in to save
      </Link>
    );
  }
  // Without the list we cannot tell whether this button should add or remove.
  if (favourites.data === undefined) return null;

  const favourite = favourites.data.find((saved) => isSamePlace(saved, place));
  const error = add.error ?? remove.error;
  const toggle = () => {
    add.reset();
    remove.reset();
    if (favourite === undefined) add.mutate(place);
    else remove.mutate(favourite.id);
  };

  return (
    <div className="grid max-w-72 justify-items-start gap-2 sm:justify-items-end">
      <Button variant="onSky" isBusy={add.isPending || remove.isPending} onClick={toggle}>
        <Star isFilled={favourite !== undefined} />
        {favourite === undefined ? "Save favourite" : "Remove favourite"}
      </Button>
      {error !== null && (
        <p role="alert" className="text-sm font-semibold">
          {messageFor(error)}
        </p>
      )}
    </div>
  );
}

function Star({ isFilled }: { isFilled: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      className="size-5"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinejoin="round"
      fill={isFilled ? "currentColor" : "none"}
    >
      <path d="m12 3 2.7 5.8 6.3.8-4.6 4.4 1.2 6.3L12 17.2l-5.6 3.1 1.2-6.3L3 9.6l6.3-.8Z" />
    </svg>
  );
}
