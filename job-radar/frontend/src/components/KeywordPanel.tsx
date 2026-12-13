import { X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useKeywordMutations, useKeywords } from "../hooks";

export function KeywordPanel() {
  const { data, isPending, isError } = useKeywords();
  const { add, toggle, remove } = useKeywordMutations();
  const [term, setTerm] = useState("");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const value = term.trim();
    if (!value) return;
    add.mutate(value, { onSuccess: () => setTerm("") });
  };

  return (
    <section aria-labelledby="kw-title">
      <h2 id="kw-title" className="font-display text-lg font-bold">
        Keywords
      </h2>
      <p className="mt-1 text-sm text-muted">Every scan searches each active keyword on every source.</p>

      {isError && <p role="alert" className="mt-3 text-sm text-bad">Keywords didn't load. Refresh the page to try again.</p>}

      <ul className="mt-4 divide-y divide-line/70">
        {isPending && <li className="py-2 text-sm text-muted">Loading…</li>}
        {data?.length === 0 && (
          <li className="py-2 text-sm text-muted">No keywords yet. Add one below to start searching.</li>
        )}
        {data?.map((k) => (
          <li key={k.id} className="flex items-center gap-3 py-2">
            <button
              type="button"
              role="switch"
              aria-checked={k.active}
              aria-label={`Search for ${k.term}`}
              onClick={() => toggle.mutate({ id: k.id, active: !k.active })}
              className={`relative h-5 w-9 shrink-0 rounded-full transition-colors ${k.active ? "bg-link" : "bg-line"}`}
            >
              <span
                aria-hidden
                className={`absolute top-0.5 size-4 rounded-full bg-ink transition-all ${k.active ? "left-[18px]" : "left-0.5 bg-muted"}`}
              />
            </button>
            <span className={`min-w-0 flex-1 break-words text-sm ${k.active ? "" : "text-muted line-through"}`}>
              {k.term}
            </span>
            <button
              type="button"
              onClick={() => remove.mutate(k.id)}
              aria-label={`Remove ${k.term}`}
              className="rounded-md p-1 text-muted hover:bg-raise hover:text-bad"
            >
              <X size={16} aria-hidden />
            </button>
          </li>
        ))}
      </ul>

      <form onSubmit={submit} className="mt-3 flex gap-2">
        <label className="min-w-0 flex-1">
          <span className="sr-only">New keyword</span>
          <input
            value={term}
            onChange={(e) => {
              setTerm(e.target.value);
              if (add.isError) add.reset();
            }}
            placeholder="e.g. Next.js developer"
            maxLength={200}
            className="w-full rounded-lg border border-line bg-slate px-3 py-2 text-sm placeholder:text-muted/80 hover:border-muted/60"
          />
        </label>
        <button
          type="submit"
          disabled={add.isPending || term.trim().length < 2}
          className="rounded-lg border border-line px-4 py-2 text-sm font-medium text-link hover:bg-raise disabled:opacity-40"
        >
          Add
        </button>
      </form>
      {add.isError && (
        <p role="alert" className="mt-2 text-sm text-bad">
          {add.error.message}
        </p>
      )}
    </section>
  );
}
