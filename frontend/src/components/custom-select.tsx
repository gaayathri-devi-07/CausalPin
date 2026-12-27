"use client";

import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown } from "lucide-react";

export type SelectOption = { value: string; label: string };

export function CustomSelect({
  value,
  options,
  onChange,
  label,
}: {
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  label: string;
}) {
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(
    Math.max(
      0,
      options.findIndex((option) => option.value === value),
    ),
  );
  const rootRef = useRef<HTMLDivElement>(null);
  const optionRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const selected =
    options.find((option) => option.value === value) ?? options[0];

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (
        event.target instanceof Node &&
        !rootRef.current?.contains(event.target)
      )
        setOpen(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    optionRefs.current[activeIndex]?.focus();
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [activeIndex, open]);

  function onKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    if (
      !open &&
      (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ")
    ) {
      event.preventDefault();
      setActiveIndex(
        Math.max(
          0,
          options.findIndex((option) => option.value === value),
        ),
      );
      setOpen(true);
      return;
    }
    if (!open) return;
    if (event.key === "Escape") {
      event.preventDefault();
      setOpen(false);
      rootRef.current
        ?.querySelector<HTMLButtonElement>(".select-trigger")
        ?.focus();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex(
        (index) =>
          (index + (event.key === "ArrowDown" ? 1 : -1) + options.length) %
          options.length,
      );
    } else if (event.key === "Enter") {
      event.preventDefault();
      onChange(options[activeIndex].value);
      setOpen(false);
      rootRef.current
        ?.querySelector<HTMLButtonElement>(".select-trigger")
        ?.focus();
    }
  }

  return (
    <div className="custom-select" ref={rootRef} onKeyDown={onKeyDown}>
      <span className="sr-only" id={`${label.replaceAll(" ", "-")}-label`}>
        {label}
      </span>
      <button
        className="select-trigger"
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-labelledby={`${label.replaceAll(" ", "-")}-label`}
        onClick={() => setOpen((state) => !state)}
      >
        <span>{selected?.label}</span>
        <ChevronDown
          size={14}
          className={open ? "select-chevron open" : "select-chevron"}
        />
      </button>
      {open && (
        <div className="select-options" role="listbox" aria-label={label}>
          {options.map((option, index) => (
            <button
              key={option.value}
              ref={(element) => {
                optionRefs.current[index] = element;
              }}
              type="button"
              role="option"
              aria-selected={value === option.value}
              className={`select-option ${activeIndex === index ? "active" : ""}`}
              onFocus={() => setActiveIndex(index)}
              onClick={() => {
                onChange(option.value);
                setOpen(false);
                rootRef.current
                  ?.querySelector<HTMLButtonElement>(".select-trigger")
                  ?.focus();
              }}
            >
              <span>{option.label}</span>
              {value === option.value && <Check size={14} />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
