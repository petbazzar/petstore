"use client";

import { useEffect, useRef, useState } from "react";
import { ActionButton, ActionForm } from "@/components/ActionControls";
import { formatINR } from "@/lib/api";

export interface UnavailableItemTarget {
  orderId: number;
  itemId: number;
  productName: string;
  variantLabel: string;
  remainingQuantity: number;
  orderRemainingQuantity: number;
  unitPrice: number;
  orderTotal: number;
  deliveryCharge: number;
  version: number;
}

export function UnavailableItemDialog({ target, busy, onDismiss, onConfirm }: {
  target: UnavailableItemTarget;
  busy: boolean;
  onDismiss: () => void;
  onConfirm: (quantity: number) => Promise<void>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [inputQuantity, setInputQuantity] = useState("1");
  const quantity = Number(inputQuantity);
  const valid = Number.isInteger(quantity) && quantity > 0 && quantity <= target.remainingQuantity;
  const endsOrder = valid && quantity === target.orderRemainingQuantity;
  const revisedTotal = endsOrder ? 0 : (Math.round(target.orderTotal * 100) - Math.round(target.unitPrice * 100) * quantity) / 100;

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      aria-labelledby="unavailable-item-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onDismiss();
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-2xl bg-white p-6 text-left shadow-2xl backdrop:bg-black/50"
    >
      <h2 id="unavailable-item-title" className="text-lg font-extrabold">Cancel unavailable item</h2>
      <p className="mt-2 text-sm">{target.productName} ({target.variantLabel})</p>
      <ActionForm
        className="mt-4 space-y-4"
        onSubmit={() => valid ? onConfirm(quantity) : undefined}
      >
        <label className="block text-sm font-bold">
          Quantity to cancel
          <input
            type="number"
            min={1}
            max={target.remainingQuantity}
            step={1}
            required
            disabled={busy}
            value={inputQuantity}
            onChange={(event) => setInputQuantity(event.target.value)}
            className="ml-3 w-20 rounded-lg border border-neutral-300 px-2 py-1"
          />
        </label>
        <p className="text-sm text-neutral-700">
          The customer will see the cancelled quantity in My Orders. Sellable stock for this listing will be set to zero until you update inventory.
        </p>
        {valid && (
          <div className="rounded-xl bg-amber-50 p-3 text-sm text-amber-950" aria-live="polite">
            <p className="font-extrabold">Revised COD amount: {formatINR(revisedTotal, 2)}</p>
            <p className="mt-1">
              {endsOrder
                ? "This cancels the entire order. No delivery charge will apply."
                : `The remaining items stay in this order. Delivery charge stays ${formatINR(target.deliveryCharge, 2)}.`}
            </p>
          </div>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <ActionButton type="button" onClick={onDismiss} className="rounded-xl border px-3 py-2 text-xs font-bold">
            Keep items as ordered
          </ActionButton>
          <ActionButton type="submit" disabled={!valid} className="pb-btn-primary rounded-xl px-3 py-2 text-xs font-bold disabled:opacity-50">
            Confirm item cancellation
          </ActionButton>
        </div>
      </ActionForm>
    </dialog>
  );
}
