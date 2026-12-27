"""QA run 3: uses pre-minted tokens (OTP already proven) to finish orders/delivery/pets/negative checks."""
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

def scan(obj, key, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                out.append(v)
            scan(v, key, out)
    elif isinstance(obj, list):
        for v in obj:
            scan(v, key, out)

# ---- negative checks first (cheap) ----
r = req("GET", "/api/shop/dashboard", CUST)
log("negative", "customer-on-shop-dashboard", "GET", "/api/shop/dashboard", r, ok=r.status_code == 403, note=f"want 403: {r.text[:120]}")
r = req("GET", "/api/shop/orders", CUST)
log("negative", "customer-on-shop-orders", "GET", "/api/shop/orders", r, ok=r.status_code == 403, note=f"want 403: {r.text[:120]}")
r = req("GET", "/api/shop/listings", CUST)
log("negative", "customer-on-shop-listings", "GET", "/api/shop/listings", r, ok=r.status_code == 403, note=f"want 403: {r.text[:120]}")
r = req("GET", "/api/shop/dashboard")
log("negative", "anon-dashboard", "GET", "/api/shop/dashboard", r, ok=r.status_code == 401, note=f"want 401")

# ---- listings state ----
r = req("GET", "/api/shop/listings", SHOP)
log("orders", "listings-prefetch", "GET", "/api/shop/listings", r, ok=r.status_code == 200)
lids = []
scan(r.json(), "listing_id", lids)
lids = list(dict.fromkeys(lids))
print("listing_ids:", lids[:6])

# ---- customer checkout ----
order_id, item_ids = None, []
if len(lids) >= 2:
    body = {"items": [{"listing_id": lids[0], "quantity": 2}, {"listing_id": lids[1], "quantity": 1}],
            "delivery_address": "42 QA Lane", "delivery_locality": "QA Nagar",
            "delivery_pincode": "625020", "customer_phone": "+910000000002",
            "lat": 9.9252, "lng": 78.149, "notes": "qa order"}
    r = req("POST", "/api/orders", CUST, json=body)
    log("orders", "customer-checkout", "POST", "/api/orders", r, ok=r.status_code in (200, 201), req=body)
    j = r.json() if r.status_code in (200, 201) else {}
    print("checkout resp:", json.dumps(j)[:600])
    scan(j, "order_id", item_ids_tmp := [])
    order_id = item_ids_tmp[0] if item_ids_tmp else (j.get("order_id") or j.get("id"))

r = req("GET", "/api/shop/orders", SHOP)
log("orders", "shop-list", "GET", "/api/shop/orders", r, ok=r.status_code == 200)
oj = r.json() if r.status_code == 200 else {}
if r.status_code == 200:
    for o in oj.get("orders", []):
        if (o.get("order_id") or o.get("id")) == order_id:
            for it in o.get("items") or []:
                iid = it.get("item_id") or it.get("id")
                if iid:
                    item_ids.append(iid)
            print("order", order_id, "status:", o.get("status"), "item_ids:", item_ids)

if order_id:
    # walk state machine, keeping transitions the API likely allows
    for st in ["confirmed", "accepted", "packed"]:
        r = req("PATCH", f"/api/shop/orders/{order_id}/status", SHOP, json={"status": st})
        log("orders", f"status->{st}", "PATCH", f"/api/shop/orders/{order_id}/status", r,
            ok=r.status_code == 200, req={"status": st}, note="" if r.status_code == 200 else r.text[:300])
        if r.status_code == 200:
            break
    # cancel one item while order is still open
    if item_ids:
        r = req("POST", f"/api/shop/orders/{order_id}/items/{item_ids[0]}/cancel-unavailable", SHOP,
                json={"reason": "qa item unavailable"})
        log("orders", "cancel-unavailable-item", "POST",
            f"/api/shop/orders/{order_id}/items/{item_ids[0]}/cancel-unavailable", r,
            ok=r.status_code in (200, 201), req={"reason": "qa item unavailable"},
            note="" if r.status_code in (200, 201) else r.text[:300])
    # continue transitions
    for st in ["packed", "out_for_delivery", "delivered"]:
        r = req("PATCH", f"/api/shop/orders/{order_id}/status", SHOP, json={"status": st})
        okk = r.status_code == 200
        log("orders", f"status->{st}", "PATCH", f"/api/shop/orders/{order_id}/status", r, ok=okk,
            req={"status": st}, note="" if okk else r.text[:300])
        if not okk:
            break
        if st == "delivered":
            break
    # invalid backwards transition
    r = req("PATCH", f"/api/shop/orders/{order_id}/status", SHOP, json={"status": "placed"})
    log("orders", "invalid-transition", "PATCH", f"/api/shop/orders/{order_id}/status", r,
        ok=r.status_code in (400, 409, 422), note=f"want 4xx got {r.status_code}: {r.text[:200]}")
    # final order state
    r = req("GET", "/api/shop/orders", SHOP)
    log("orders", "shop-list-final", "GET", "/api/shop/orders", r, ok=r.status_code == 200)
else:
    log("orders", "status-flow", "-", "-", requests.models.Response(), ok=False, note="no order placed")

# ---- delivery config retry with valid modes ----
for mode in ["radius", "both"]:
    dc = {"delivery_enabled": True, "delivery_mode": mode, "min_order_inr": 99,
          "default_eta_label": "Same day", "serviceable_pincodes": ["625020", "625001"], "excluded_pincodes": []}
    r = req("PUT", "/api/shop/delivery-config", SHOP, json=dc)
    log("delivery", f"put-config-{mode}", "PUT", "/api/shop/delivery-config", r, ok=r.status_code == 200,
        req=dc, note="" if r.status_code == 200 else r.text[:300])
    if r.status_code == 200:
        break
r = req("GET", "/api/shop/delivery-config", SHOP)
log("delivery", "get-config-after", "GET", "/api/shop/delivery-config", r, ok=r.status_code == 200)

# ---- pet listing ----
pb = {"pet_type_id": 1, "breed_id": 1, "pet_name": "qa-pup-1798316756", "age_months": 3,
      "gender": "Male", "color": "Brown", "description": "QA pet listing",
      "price_inr": 12000, "price_type": "fixed", "submit_for_approval": False}
r = req("POST", "/api/shop/pets", SHOP, json=pb)
log("pets", "create-pet", "POST", "/api/shop/pets", r, ok=r.status_code in (200, 201), req=pb,
    note="" if r.status_code in (200, 201) else r.text[:300])
pet_id = None
if r.status_code in (200, 201):
    j = r.json()
    t = []
    scan(j, "listing_id", t)
    pet_id = (j.get("listing_id") or j.get("id") or (t[0] if t else None))
    print("pet:", json.dumps(j)[:400], "-> id", pet_id)
if pet_id:
    r = req("PATCH", f"/api/shop/pets/{pet_id}", SHOP, json={"price_inr": 11500, "description": "QA pet listing updated"})
    log("pets", "patch-pet", "PATCH", f"/api/shop/pets/{pet_id}", r, ok=r.status_code == 200,
        req={"price_inr": 11500}, note="" if r.status_code == 200 else r.text[:300])
    try:
        r = req("POST", f"/api/shop/pets/{pet_id}/media", SHOP,
                files={"file": ("qa-photo.jpg", b"\xff\xd8\xff\xe0" + b"0" * 200, "image/jpeg")})
        log("pets", "media-upload", "POST", f"/api/shop/pets/{pet_id}/media", r,
            ok=r.status_code in (200, 201), note="" if r.status_code in (200, 201) else f"{r.status_code}: {r.text[:250]}")
    except Exception as e:
        RESULTS.append({"flow": "pets", "step": "media-upload", "method": "POST",
                        "path": f"/api/shop/pets/{pet_id}/media", "status": 0, "ok": False,
                        "note": f"exception {e}", "req": None, "resp": None})
        print("[ERR] media-upload exception", e)
r = req("GET", "/api/shop/pets", SHOP)
log("pets", "list-pets", "GET", "/api/shop/pets", r, ok=r.status_code == 200)

with open("qa-reports/qa_shop_results3.json", "w") as f:
    json.dump({"results": RESULTS}, f, indent=1, default=str)
print(f"\nDONE3: {sum(1 for x in RESULTS if x['ok'])}/{len(RESULTS)} ok")
