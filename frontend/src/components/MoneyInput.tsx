import React from "react";

interface MoneyInputProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type" | "value" | "onChange"> {
  value: string;
  onChange: (value: string) => void;
}

export const MoneyInput = React.forwardRef<HTMLInputElement, MoneyInputProps>(
  ({ value, onChange, className = "", ...rest }, ref) => {
    return (
      <div className="relative flex items-center">
        <span className="pointer-events-none absolute left-3 text-xs font-semibold text-text-muted">
          Rs.
        </span>
        <input
          ref={ref}
          type="text"
          inputMode="decimal"
          value={value}
          onChange={(e) => {
            const raw = e.target.value;
            if (raw === "" || /^\d*\.?\d{0,2}$/.test(raw)) {
              onChange(raw);
            }
          }}
          className={`h-10 w-full rounded-lg border border-border-input bg-bg-card pl-10 pr-3 text-sm tabular-nums text-text-main placeholder:text-text-muted focus:border-border-focus focus:outline-none focus:ring-2 focus:ring-border-focus ${className}`}
          {...rest}
        />
      </div>
    );
  },
);

MoneyInput.displayName = "MoneyInput";
