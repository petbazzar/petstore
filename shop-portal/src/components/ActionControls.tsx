"use client";

import React, { createContext, useContext, useRef, useState } from "react";
import { Loader2 } from "lucide-react";
import { useApp } from "@/context/AppContext";

const FormPending = createContext(false);

function useAction() {
  const [pending, setPending] = useState(false);
  const locked = useRef(false);
  const { showToast } = useApp();

  const run = (action: () => unknown) => {
    if (locked.current) return;
    locked.current = true;
    const release = () => {
      locked.current = false;
      setPending(false);
    };
    const fail = (error: unknown) => {
      showToast(error instanceof Error ? error.message : "Action failed. Please try again.");
    };
    try {
      const result = action();
      if (result && typeof (result as PromiseLike<unknown>).then === "function") {
        setPending(true);
        void Promise.resolve(result).catch(fail).finally(release);
      } else {
        release();
      }
    } catch (error) {
      fail(error);
      release();
    }
  };

  return { pending, run };
}

export function ActionButton({ children, disabled, onClick, type, ...props }: React.ComponentProps<"button">) {
  const { pending, run } = useAction();
  const formPending = useContext(FormPending);
  const busy = pending || (formPending && (type === undefined || type === "submit"));

  return (
    <button
      {...props}
      type={type}
      disabled={disabled || pending || formPending}
      aria-busy={busy || undefined}
      onClick={(event) => {
        if (disabled || pending || formPending) {
          event.preventDefault();
          return;
        }
        if (onClick) run(() => onClick(event));
      }}
    >
      {busy && <Loader2 aria-hidden="true" className="mr-2 inline-block h-4 w-4 shrink-0 animate-spin" />}
      {children}
      {busy && <span className="sr-only" role="status">Loading, please wait</span>}
    </button>
  );
}

export function ActionForm({ children, onSubmit, ...props }: React.ComponentProps<"form">) {
  const { pending, run } = useAction();

  return (
    <FormPending.Provider value={pending}>
      <form
        {...props}
        aria-busy={pending || undefined}
        onSubmit={(event) => {
          if (!onSubmit) return;
          event.preventDefault();
          run(() => onSubmit(event));
        }}
      >
        {children}
      </form>
    </FormPending.Provider>
  );
}
