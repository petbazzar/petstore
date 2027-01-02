"""Per-variant display names: "Master Name — 6 kg" instead of the shared
master_products.name on every pack size.

The master name often bakes one pack's size into the title ("… Puppy 2 Kg
2 Kg (Pack of 1)"), which misleads when a customer lands on the 6 kg
variant. We strip size/pack tokens out of the master title and append the
variant's own label, producing one clean, size-accurate name per variant.

NULL is the fallback — reads use COALESCE(pv.display_name, mp.name) so
unlabeled variants look exactly like before.
"""
import re

_SIZE_TOKENS = re.compile(
    r"\d+(?:\.\d+)?\s*(x\s*\d+(?:\.\d+)?\s*)?(kg|g|gm|gms|grams?|ml|l|ltr|litres?|liters?|pcs?|pieces?)\b"
    r"|\bpack of \d+\b|\bcombo\b|\bbuy \d+ get \d+\b",
    re.I,
)
_TRAILING_JUNK = re.compile(r"[\s|,\-–—:;()\[\]]+$")
_GENERIC_LABELS = {"", "standard", "default", "default title", "each", "single"}


def variant_display_name(master_name: str, label: str):
    """('… Puppy - 2 Kg (Pack of 1)', '6 kg') -> '… Puppy — 6 kg'.

    None when there's nothing meaningful to append — generic labels, an
    empty base after stripping, or a base that already contains the label.
    """
    label = (label or "").strip()
    if label.lower() in _GENERIC_LABELS:
        return None
    # Marketplace variant families label each option with the full listing
    # title ("Royal Canin Fit 32 … 1 kg (Pack of 1)") — that title already
    # carries the correct size, so it IS the display name.
    if len(label) >= 40:
        return label
    base = _SIZE_TOKENS.sub(" ", master_name or "")
    base = re.sub(r"\s{2,}", " ", _TRAILING_JUNK.sub("", base)).strip(" -–—|,.")
    if not base or label.lower() in base.lower():
        return None
    # Label already carries the whole product name plus its own size
    # ("Parle G Gold Biscuits 475g.") — use it as-is.
    if base.lower() in label.lower():
        return label
    return f"{base} — {label}"
