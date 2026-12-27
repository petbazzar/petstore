"""QA run 4: checkout -> order state machine -> cancel-unavailable; pet PATCH + media."""
import json
import requests

BASE = "http://127.0.0.1:8000"
SHOP = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIzNyIsImVtYWlsIjoieC5zaG9wX293bmVyQGVtYWlsLmludmFsaWQiLCJyb2xlIjoic2hvcF9vd25lciIsImZ1bGxfbmFtZSI6IlFBIFNob3AgT3duZXIiLCJleHAiOjE3OTgzMjQyMDN9.HaV6KyLJOJJd5c7l6Ms5V8fq2usVVmvwQSQD1GpGRIM"
CUST = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI0MCIsImVtYWlsIjoieC5jdXN0b21lckBlbWFpbC5pbnZhbGlkIiwicm9sZSI6ImN1c3RvbWVyIiwiZnVsbF9uYW1lIjoiUUEgQ3VzdG9tZXIiLCJleHAiOjE3OTgzMjQyMDN9.FzlHqRylkP-SBL4bcde-5_AytAugT_0e20VpAYGgmqM"
RESULTS = []

def log(flow, step, method, path, resp, ok=True, note="", req=None):
    try:
        body = resp.json()
    except Exception:
        body = resp.text[:2000]
    RESULTS.append({"flow": flow, "step": step, "method": method, "path": path,
                    "status": resp.status_code, "ok": bool(ok), "note": note, "req": req, "resp": body})
    print(f"[{'OK ' if ok else 'ERR'}] {flow} | {step} | {method} {path} -> {resp.status_code} {note}")

def req(method, path, token=None, **kw):
    h = kw.pop("headers", {}) or {}
    if token:
        h["Authorization"] = f"Bearer {token}"
    if "json" in kw:
        h.setdefault("Content-Type", "application/json")
    return requests.request(method, BASE + path, headers=h, timeout=30, **kw)

# listings
r = req("GET", "/api/shop/listings", SHOP)
lids = [x["id"] for x in r.json().get("listings", [])]
print("listings:", lids)

# checkout: 2 items
body = {"items": [{"listing_id": lids[0], "quantity": 2}, {"listing_id": lids[1], "quantity": 1}],
        "delivery_address": "42 QA Lane", "delivery_locality": "QA Nagar",
        "delivery_pincode": "625020", "customer_phone": "+910000000002",
        "lat": 9.9252, "lng": 78.149, "notes": "qa order"}
r = req("POST", "/api/orders", CUST, json=body)
log("orders", "customer-checkout", "POST", "/api/orders", r, ok=r.status_code in (200, 201), req=body)
j = r.json() if r.status_code in (200, 201) else {}
print("checkout:", json.dumps(j)[:700])
order_id = j.get("order_id") or j.get("id")
if not order_id:
    for o in (j.get("orders") or []):
        order_id = o.get("order_id") or o.get("id")
        break

# shop order view
r = req("GET", "/api/shop/orders", SHOP)
log("orders", "shop-list", "GET", "/api/shop/orders", r, ok=r.status_code == 200)
item_ids, cur_status = [], None
if r.status_code == 200:
    for o in r.json().get("orders", []):
        if (o.get("order_id") or o.get("id")) == order_id:
            cur_status = o.get("status")
            item_ids = [(it.get("item_id") or it.get("id")) for it in (o.get("items") or [])]
print("order_id:", order_id, "status:", cur_status, "item_ids:", item_ids)

if order_id:
    # forward transitions until we reach a state accepting 'packed'
    seq = ["confirmed", "accepted", "packed"]
    i = 0
    while i < len(seq):
        st = seq[i]
        r = req("PATCH", f"/api/shop/orders/{order_id}/status", SHOP, json={"status": st})
        log("orders", f"status->{st}", "PATCH", f"/api/shop/orders/{order_id}/status", r,
            ok=r.status_code == 200, req={"status": st}, note="" if r.status_code == 200 else r.text[:300])
        if r.status_code == 200:
            i += 1
        else:
            i += 1  # record and continue trying next
    # cancel one item
    if item_ids:
        r = req("POST", f"/api/shop/orders/{order_id}/items/{item_ids[0]}/cancel-unavailable", SHOP,
                json={"reason": "qa item unavailable"})
        log("orders", "cancel-unavailable-item", "POST",
            f"/api/shop/orders/{order_id}/items/{item_ids[0]}/cancel-unavailable", r,
            ok=r.status_code in (200, 201), req={"reason": "qa item unavailable"},
            note="" if r.status_code in (200, 201) else r.text[:300])
    for st in ["out_for_delivery", "delivered"]:
        r = req("PATCH", f"/api/shop/orders/{order_id}/status", SHOP, json={"status": st})
        log("orders", f"status->{st}", "PATCH", f"/api/shop/orders/{order_id}/status", r, ok=r.status_code == 200,
            req={"status": st}, note="" if r.status_code == 200 else r.text[:300])
        if r.status_code != 200:
            break
    r = req("PATCH", f"/api/shop/orders/{order_id}/status", SHOP, json={"status": "placed"})
    log("orders", "invalid-transition-back", "PATCH", f"/api/shop/orders/{order_id}/status", r,
        ok=r.status_code in (400, 409, 422), note=f"want 4xx got {r.status_code}: {r.text[:200]}")
    r = req("GET", "/api/shop/orders", SHOP)
    log("orders", "shop-list-final", "GET", "/api/shop/orders", r, ok=r.status_code == 200)
    if r.status_code == 200:
        for o in r.json().get("orders", []):
            if (o.get("order_id") or o.get("id")) == order_id:
                print("final order:", json.dumps(o, default=str)[:800])

# ---- pet patch + media ----
pet_id = 11
r = req("PATCH", f"/api/shop/pets/{pet_id}", SHOP, json={"price_inr": 11500, "description": "QA pet listing updated"})
log("pets", "patch-pet", "PATCH", f"/api/shop/pets/{pet_id}", r, ok=r.status_code == 200,
    req={"price_inr": 11500}, note="" if r.status_code == 200 else r.text[:300])
try:
    r = req("POST", f"/api/shop/pets/{pet_id}/media", SHOP,
            files={"file": ("qa-photo.jpg", b"\xff\xd8\xff\xe0" + b"0" * 200, "image/jpeg")})
    log("pets", "media-upload", "POST", f"/api/shop/pets/{pet_id}/media", r,
        ok=r.status_code in (200, 201), note="" if r.status_code in (200, 201) else f"{r.status_code}: {r.text[:300]}")
except Exception as e:
    RESULTS.append({"flow": "pets", "step": "media-upload", "method": "POST",
                    "path": f"/api/shop/pets/{pet_id}/media", "status": 0, "ok": False,
                    "note": f"exception {e}", "req": None, "resp": None})
    print("[ERR] media exception", e)
r = req("GET", "/api/shop/pets", SHOP)
log("pets", "list-pets", "GET", "/api/shop/pets", r, ok=r.status_code == 200)

with open("qa-reports/qa_shop_results4.json", "w") as f:
    json.dump({"results": RESULTS}, f, indent=1, default=str)
print(f"\nDONE4: {sum(1 for x in RESULTS if x['ok'])}/{len(RESULTS)} ok")
