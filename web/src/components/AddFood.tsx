import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { api } from "../api";
import { gramsFor, scaleMacros, unitOptions } from "../nutrition";
import type { LookupResult, Macros, Portion } from "../types";

interface Props {
  date: string;
  onClose: () => void;
  onSaved: () => void;
}

interface Fields {
  name: string;
  calories: string;
  protein: string;
  carbs: string;
  fat: string;
}

const EMPTY: Fields = { name: "", calories: "", protein: "", carbs: "", fat: "" };

const toNumber = (value: string) => {
  const number = parseFloat(value);
  return Number.isFinite(number) && number >= 0 ? number : 0;
};

export default function AddFood({ date, onClose, onSaved }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<LookupResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState("");

  const [selected, setSelected] = useState<LookupResult | null>(null);
  const [portions, setPortions] = useState<Portion[]>([]);
  const [qty, setQty] = useState("100");
  const [unit, setUnit] = useState("g");

  const [fields, setFields] = useState<Fields>(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  // Autofill macros whenever the chosen food, amount or unit changes.
  useEffect(() => {
    if (!selected) return;
    const macros = scaleMacros(selected.per_100g, gramsFor(toNumber(qty), unit, portions));
    setFields((current) => ({ ...current, ...stringify(macros) }));
  }, [selected, portions, qty, unit]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const search = async (event: FormEvent) => {
    event.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setSearchError("");
    try {
      const found = await api.lookup(query.trim());
      setResults(found);
      if (found.length === 0) setSearchError("No matches. Try a simpler name, or enter the numbers yourself.");
    } catch (err) {
      setSearchError((err as Error).message);
    } finally {
      setSearching(false);
    }
  };

  const choose = async (food: LookupResult) => {
    setSelected(food);
    setPortions(food.portions);
    setResults([]);
    setFields((current) => ({ ...current, name: food.brand ? `${food.name} (${food.brand})` : food.name }));
    const serving = food.portions[0];
    setQty(serving ? "1" : "100");
    setUnit(serving ? serving.label : "g");

    // Search results only include label servings; the detail call adds
    // household measures such as "1 cup" or "1 medium".
    if (food.data_type !== "Branded") {
      try {
        const detail = await api.lookupFood(food.fdc_id);
        if (detail.portions.length > 0) {
          setPortions(detail.portions);
          setQty("1");
          setUnit(detail.portions[0].label);
        }
      } catch {
        // Grams still work without the detailed portions.
      }
    }
  };

  const clearSelection = () => {
    setSelected(null);
    setPortions([]);
    setQty("100");
    setUnit("g");
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (!fields.name.trim()) {
      setError("Give the food a name.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      await api.addFood({
        name: fields.name.trim(),
        calories: toNumber(fields.calories),
        protein: toNumber(fields.protein),
        carbs: toNumber(fields.carbs),
        fat: toNumber(fields.fat),
        serving_qty: selected ? toNumber(qty) : 1,
        serving_unit: selected ? unit : "serving",
        fdc_id: selected?.fdc_id ?? null,
        date,
      });
      onSaved();
    } catch (err) {
      setError((err as Error).message);
      setSaving(false);
    }
  };

  const set = (key: keyof Fields) => (event: ChangeEvent<HTMLInputElement>) =>
    setFields({ ...fields, [key]: event.target.value });

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" role="dialog" aria-modal="true" aria-label="Add food" onClick={(e) => e.stopPropagation()}>
        <div className="row-between">
          <h2>Add food</h2>
          <button className="icon" aria-label="Close" onClick={onClose}>
            ✕
          </button>
        </div>

        <form className="search" onSubmit={search}>
          <input
            type="search"
            placeholder="Look up a food, e.g. banana"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            autoFocus
          />
          <button disabled={searching}>{searching ? "…" : "Search"}</button>
        </form>
        {searchError && <p className="error small">{searchError}</p>}

        {results.length > 0 && (
          <ul className="results">
            {results.map((food) => (
              <li key={food.fdc_id}>
                <button type="button" onClick={() => choose(food)}>
                  <span>
                    <span className="entry-name">{food.name}</span>
                    {food.brand && <span className="muted small"> · {food.brand}</span>}
                  </span>
                  <span className="muted small">{Math.round(food.per_100g.calories)} kcal / 100 g</span>
                </button>
              </li>
            ))}
          </ul>
        )}

        <form className="stack" onSubmit={save}>
          {selected && (
            <div className="portion">
              <label>
                Amount
                <input type="number" inputMode="decimal" min="0" step="any" value={qty} onChange={(e) => setQty(e.target.value)} />
              </label>
              <label>
                Unit
                <select value={unit} onChange={(e) => setUnit(e.target.value)}>
                  {unitOptions(portions).map((p) => (
                    <option key={p.label} value={p.label}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </label>
              <button type="button" className="link small" onClick={clearSelection}>
                Enter manually
              </button>
            </div>
          )}

          <label>
            Name
            <input value={fields.name} onChange={set("name")} required />
          </label>
          <div className="grid4">
            <NumberField label="Calories" value={fields.calories} onChange={set("calories")} />
            <NumberField label="Protein (g)" value={fields.protein} onChange={set("protein")} />
            <NumberField label="Carbs (g)" value={fields.carbs} onChange={set("carbs")} />
            <NumberField label="Fat (g)" value={fields.fat} onChange={set("fat")} />
          </div>
          {selected && <p className="muted small">Values from USDA FoodData Central. You can edit them before saving.</p>}
          {error && <p className="error">{error}</p>}
          <button className="primary" disabled={saving}>
            {saving ? "Saving…" : "Save"}
          </button>
        </form>
      </div>
    </div>
  );
}

function stringify(macros: Macros): Omit<Fields, "name"> {
  return {
    calories: String(macros.calories),
    protein: String(macros.protein),
    carbs: String(macros.carbs),
    fat: String(macros.fat),
  };
}

function NumberField(props: { label: string; value: string; onChange: (e: ChangeEvent<HTMLInputElement>) => void }) {
  return (
    <label>
      {props.label}
      <input type="number" inputMode="decimal" min="0" step="any" placeholder="0" value={props.value} onChange={props.onChange} />
    </label>
  );
}
