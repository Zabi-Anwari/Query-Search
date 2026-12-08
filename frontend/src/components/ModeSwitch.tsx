import { MODES, type Mode } from "../api/types";
import { MODE_INFO } from "../lib/format";
import { InkDot } from "./Ink";

/** Native radio buttons (arrow keys work), drawn as three labelled inks. */
export function ModeSwitch({ value, onChange }: { value: Mode; onChange: (mode: Mode) => void }) {
  return (
    <fieldset>
      <legend className="sr-only">Search by</legend>
      <div className="flex flex-wrap gap-x-5 gap-y-2 sm:gap-x-6">
        {MODES.map((mode) => (
          <label key={mode} className="cursor-pointer">
            <input
              type="radio"
              name="mode"
              value={mode}
              checked={value === mode}
              onChange={() => onChange(mode)}
              className="peer sr-only"
            />
            <span className="flex items-baseline gap-2 border-b-2 border-transparent pb-1 text-graphite peer-checked:border-current peer-checked:text-ink peer-focus-visible:outline-2 peer-focus-visible:outline-offset-4 peer-focus-visible:outline-words hover:text-ink">
              <InkDot mode={mode} className="translate-y-[-1px]" />
              <span className="font-medium">{MODE_INFO[mode].label}</span>
              <span className="hidden text-sm text-graphite sm:inline">{MODE_INFO[mode].hint}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
