import { useEffect, useId, useRef, useState } from "react";
import { getPlaceLocation, isPlaceSearchConfigurationError, isPlaceSearchLimit, searchPlaces, type PlaceResult } from "../lib/placeSearch";

type Props = { focus: () => [number, number]; onSelect: (place: PlaceResult) => void };

export function PlaceSearch({ focus, onSelect }: Props) {
  const inputId = useId();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PlaceResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [active, setActive] = useState(-1);
  const [open, setOpen] = useState(false);
  const [mobileExpanded, setMobileExpanded] = useState(false);
  const sequence = useRef(0);
  const selectedController = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const skipNextQueryRef = useRef<string | null>(null);
  const focusRef = useRef(focus);
  focusRef.current = focus;
  const listId = `${inputId}-results`;

  useEffect(() => {
    if (skipNextQueryRef.current === query) {
      skipNextQueryRef.current = null;
      return;
    }
    const term = query.trim();
    const requestId = ++sequence.current;
    if (term.length < 3) {
      setResults([]); setLoading(false); setMessage(""); setActive(-1);
      return;
    }
    const controller = new AbortController();
    setLoading(true); setMessage(""); setActive(-1);
    const timer = window.setTimeout(() => {
      void searchPlaces(term, focusRef.current(), controller.signal).then((places) => {
        if (requestId !== sequence.current) return;
        setResults(places); setMessage(places.length ? "" : "No places found in this region.");
      }).catch((error: unknown) => {
        if (controller.signal.aborted || requestId !== sequence.current) return;
        setResults([]);
        setMessage(isPlaceSearchLimit(error) ? "Place search is temporarily limited. Try again later." : isPlaceSearchConfigurationError(error) ? "Place search is not enabled for this provider account or domain." : "Place search is unavailable. Check your connection and try again.");
      }).finally(() => { if (requestId === sequence.current) setLoading(false); });
    }, 300);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [query]);

  const choose = (place: PlaceResult) => {
    selectedController.current?.abort();
    const controller = new AbortController();
    selectedController.current = controller;
    setLoading(true); setMessage(""); setActive(-1);
    void getPlaceLocation(place.gid, controller.signal).then((center) => {
      if (controller.signal.aborted) return;
      onSelect({ ...place, center });
      skipNextQueryRef.current = place.name;
      setQuery(place.name); setResults([]); setOpen(false); setMessage(""); setMobileExpanded(false);
      inputRef.current?.blur();
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      setMessage(isPlaceSearchLimit(error) ? "Place lookup is temporarily limited. Try again later." : isPlaceSearchConfigurationError(error) ? "Place search is not enabled for this provider account or domain." : "Could not locate this place. Try another result.");
      setOpen(true);
    }).finally(() => { if (selectedController.current === controller) setLoading(false); });
  };

  return <div className={mobileExpanded ? "place-search is-mobile-expanded" : "place-search"} onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}>
    <button type="button" className="place-search-toggle" aria-label={mobileExpanded ? "Close place search" : "Open place search"} aria-expanded={mobileExpanded}
      onClick={() => {
        if (mobileExpanded) {
          setMobileExpanded(false); setOpen(false); inputRef.current?.blur();
        } else {
          setMobileExpanded(true); window.requestAnimationFrame(() => inputRef.current?.focus());
        }
      }}>
      {mobileExpanded
        ? <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
        : <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.7" fill="none" stroke="currentColor" strokeWidth="2"/><path d="m16 16 5 5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>}
    </button>
    <label className="sr-only" htmlFor={inputId}>Search places in this region</label>
    <input ref={inputRef} id={inputId} type="search" role="combobox" aria-autocomplete="list" aria-expanded={open && results.length > 0} aria-controls={listId}
      aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined} placeholder="Search places…" value={query}
      onFocus={() => setOpen(true)} onChange={(event) => { setQuery(event.target.value); setOpen(true); }}
      onKeyDown={(event) => {
        if (event.key === "ArrowDown" && results.length) { event.preventDefault(); setOpen(true); setActive((value) => (value + 1) % results.length); }
        else if (event.key === "ArrowUp" && results.length) { event.preventDefault(); setOpen(true); setActive((value) => (value <= 0 ? results.length - 1 : value - 1)); }
        else if (event.key === "Enter" && active >= 0) { event.preventDefault(); choose(results[active]!); }
        else if (event.key === "Escape") { setOpen(false); setActive(-1); }
      }} />
    {open && (loading || message || results.length > 0) ? <div className="place-search-results" id={listId} role="listbox" aria-label="Place suggestions">
      {loading ? <div className="place-search-state" role="status">Searching places…</div> : null}
      {results.map((place, index) => <button type="button" role="option" aria-selected={active === index} id={`${listId}-${index}`} key={place.id}
        className={active === index ? "place-search-option is-active" : "place-search-option"} onMouseDown={(event) => event.preventDefault()} onClick={() => choose(place)}>
        <span>{place.name}</span>{place.context ? <small>{place.context}</small> : null}
      </button>)}
      {!loading && message ? <div className="place-search-state" role="status">{message}</div> : null}
    </div> : null}
  </div>;
}
