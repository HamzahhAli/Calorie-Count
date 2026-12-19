import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { api } from "../api";
import type { LookupResult } from "../types";
import FoodThumb from "./FoodThumb";

interface Props {
  onChoose: (food: LookupResult) => void;
}

const MIN_CHARS = 2;
const DEBOUNCE_MS = 300;

/** Search box that suggests USDA foods in a dropdown as you type. */
export default function FoodSearch({ onChoose }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<LookupResult[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const listId = useId();
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const text = query.trim();
    if (text.length < MIN_CHARS) {
      setResults([]);
      setLoading(false);
      setError("");
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    const timer = window.setTimeout(async () => {
      try {
        const found = await api.lookup(text, controller.signal);
        setResults(found);
        setActive(-1);
        setError(found.length === 0 ? "No matches. Try a simpler name, or enter the numbers yourself." : "");
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        setResults([]);
        setError((err as Error).message);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, DEBOUNCE_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  // Close the dropdown on a click outside it.
  useEffect(() => {
    const onPointer = (event: PointerEvent) => {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    return () => document.removeEventListener("pointerdown", onPointer);
  }, []);

  const choose = (food: LookupResult) => {
    onChoose(food);
    setOpen(false);
    setQuery("");
    setResults([]);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown" && results.length) {
      event.preventDefault();
      setOpen(true);
      setActive((i) => (i + 1) % results.length);
    } else if (event.key === "ArrowUp" && results.length) {
      event.preventDefault();
      setActive((i) => (i <= 0 ? results.length - 1 : i - 1));
    } else if (event.key === "Enter") {
      event.preventDefault();
      const food = results[active] ?? results[0];
      if (open && food) choose(food);
    } else if (event.key === "Escape" && open && query) {
      // First Escape closes the dropdown; the next one closes the sheet.
      event.stopPropagation();
      event.nativeEvent.stopImmediatePropagation();
      setOpen(false);
    }
  };

  const showList = open && query.trim().length >= MIN_CHARS && (results.length > 0 || loading || Boolean(error));

  return (
    <div className="combo" ref={wrapRef}>
      <div className="combo-field">
        <svg className="combo-icon" viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="m20 20-3.5-3.5" />
        </svg>
        <input
          type="search"
          role="combobox"
          aria-expanded={showList}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
          placeholder="Search foods, e.g. banana"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
          autoComplete="off"
          autoFocus
        />
        {loading && <span className="spinner" aria-label="Searching" />}
      </div>

      {showList && (
        <ul className="combo-list" id={listId} role="listbox" aria-label="Suggested foods">
          {results.map((food, index) => (
            <li
              key={food.fdc_id}
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === active}
              className={index === active ? "active" : ""}
              onPointerDown={(e) => e.preventDefault()}
              onClick={() => choose(food)}
              onMouseEnter={() => setActive(index)}
            >
              <FoodThumb name={food.name} gtin={food.gtin} />
              <span className="combo-text">
                <span className="entry-name">{food.name}</span>
                <span className="muted small">{food.brand || food.data_type}</span>
              </span>
              <span className="combo-kcal">
                {Math.round(food.per_100g.calories)}
                <span className="muted small"> kcal/100g</span>
              </span>
            </li>
          ))}
          {results.length === 0 && loading && <li className="combo-note muted small">Searching…</li>}
          {results.length === 0 && !loading && error && <li className="combo-note error small">{error}</li>}
        </ul>
      )}
    </div>
  );
}
