import { useId, useRef, useState, type SubmitEvent, type KeyboardEvent } from "react";
import { Link } from "react-router";

import type { Place } from "../../api/types";
import { useRecordSearch, useSearchPlaces } from "../../hooks/usePlaces";
import { regionOf, weatherPath } from "../../lib/place";
import { Button } from "../ui/Button";
import { ErrorNotice } from "../ui/Notices";

/**
 * Searches when the person asks for it, not at every letter. OpenWeather only knows whole names, so
 * "Dubl" finds nothing, and each attempt would count towards the request limit.
 */
export function PlaceSearch() {
  const id = useId();
  const form = useRef<HTMLFormElement>(null);
  const [text, setText] = useState("");
  const [submitted, setSubmitted] = useState("");
  const [isOpen, setIsOpen] = useState(false);
  const search = useSearchPlaces(submitted);
  const recordSearch = useRecordSearch();

  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    const wanted = text.trim();
    if (wanted === "") return;
    setSubmitted(wanted);
    setIsOpen(true);
  };

  const pick = (place: Place) => {
    recordSearch(submitted, place);
    setIsOpen(false);
    setText("");
  };

  const closeOnEscape = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !isOpen) return;
    setIsOpen(false);
    form.current?.querySelector("input")?.focus();
  };

  return (
    <form
      ref={form}
      role="search"
      onSubmit={submit}
      onKeyDown={closeOnEscape}
      // Focus moving to a result stays inside the form. Focus moving elsewhere closes the list.
      onBlur={(event) => {
        if (event.relatedTarget !== null && !event.currentTarget.contains(event.relatedTarget)) {
          setIsOpen(false);
        }
      }}
      className="relative w-full text-ink"
    >
      <label htmlFor={id} className="sr-only">
        Search for a city
      </label>
      <div className="flex items-center rounded-full border border-control bg-surface pr-1 has-[input:focus-visible]:outline-3 has-[input:focus-visible]:outline-offset-2">
        <input
          id={id}
          type="search"
          value={text}
          maxLength={100}
          autoComplete="off"
          placeholder="Search for a city"
          onChange={(event) => setText(event.target.value)}
          className="min-h-11 w-full min-w-0 bg-transparent pl-5 outline-none placeholder:text-muted"
        />
        <Button type="submit" className="min-h-9! shrink-0">
          Search
        </Button>
      </div>
      {isOpen && (
        <div className="absolute inset-x-0 top-full z-20 mt-2 rounded-2xl border border-line bg-surface p-2 shadow-xl">
          <SearchResults search={search} text={submitted} onPick={pick} />
        </div>
      )}
    </form>
  );
}

type ResultsProps = {
  search: ReturnType<typeof useSearchPlaces>;
  text: string;
  onPick: (place: Place) => void;
};

function SearchResults({ search, text, onPick }: ResultsProps) {
  if (search.isError) return <ErrorNotice error={search.error} onRetry={search.refetch} />;
  if (search.isPending) {
    return (
      <p role="status" className="p-3 text-muted">
        Searching for “{text}”…
      </p>
    );
  }
  if (search.data.length === 0) {
    return (
      <p role="status" className="p-3">
        No city called “{text}”. Check the spelling, or add a country, such as “Dublin,IE”.
      </p>
    );
  }
  return (
    <>
      <p role="status" className="sr-only">
        {search.data.length === 1 ? "1 place found" : `${search.data.length} places found`}
      </p>
      <ul>
        {search.data.map((place) => (
          <li key={weatherPath(place)}>
            <Link
              to={weatherPath(place)}
              state={{ place }}
              onClick={() => onPick(place)}
              className="block rounded-xl px-3 py-2.5 hover:bg-track"
            >
              <span className="block font-semibold">{place.name}</span>
              <span className="block text-sm text-muted">{regionOf(place)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
