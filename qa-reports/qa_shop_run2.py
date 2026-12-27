"""QA follow-up: orders flow, delivery-config retry, pet listing, negative checks."""
import json, time
import requests

BASE = "http://127.0.0.1:8000"
RESULTS = []

def log(flow, step, method, path, resp, ok=True, note="", req=None):
    try:
        body = resp.json()
    except Exception:
        body = resp.text[:2000]
    RESULTS.append({"flow": flow, "step": step, "method": method, "path": path,
                    "status": resp.status_code, "ok": bool(ok), "note": note,
                    "req": req, "resp": body})
    print(f"[{'OK ' if ok else 'ERR'}] {flow} | {step} | {method} {path} -> {resp.status_code} {note}")

def req(method, path, token=None, **kw):
    h = kw.pop("headers", {}) or {}
    if token:
        h["Authorization"] = f"Bearer {token}"
    if "json" in kw:
        h.setdefault("Content-Type", "application/json")
    return requests.request(method, BASE + path, headers=h, timeout=30, **kw)

# re-login as QA shop owner (same identity as run 1)
r = req("POST", "/api/auth/otp/request", json={"email": "qa-shop-1798316756@uyimo.test", "phone": "+919998316756", "role": "shop_owner"})
log("auth", "shop-relogin-request", "POST", "/api/auth/otp/request", r, ok=r.status_code == 200)
ch = r.json().get("challenge_id")
r = req("POST", "/api/auth/otp/verify", json={"challenge_id": ch, "otp": "091295", "role": "shop_owner", "full_name": "QA Shop Owner"})
log("auth", "shop-relogin-verify", "POST", "/api/auth/otp/verify", r, ok=r.status_code == 200)
shop_token = r.json().get("access_token")

# login as customer test2 (test destination -> fixed OTP 482619)
r = req("POST", "/api/auth/otp/request", json={"email": "test2@uyimo.test", "phone": "+910000000002", "role": "customer"})
if r.status_code == 429:
    time.sleep(62)
    r = req("POST", "/api/auth/otp/request", json={"email": "test2@uyimo.test", "phone": "+910000000002", "role": "customer"})
log("auth", "cust-request", "POST", "/api/auth/otp/request", r, ok=r.status_code == 200)
ch = r.json().get("challenge_id")
r = req("POST", "/api/auth/otp/verify", json={"challenge_id": ch, "otp": "482619", "role": "customer", "full_name": "QA Customer"})
log("auth", "cust-verify", "POST", "/api/auth/otp/verify", r, ok=r.status_code == 200)
cust_token = r.json().get("access_token")

# get my listings
r = req("GET", "/api/shop/listings", shop_token)
log("orders", "listings-prefetch", "GET", "/api/shop/listings", r, ok=r.status_code == 200)
lids = []
def scan(obj, key, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                out.append(v)
            scan(v, key, out)
    elif isinstance(obj, list):
        for v in obj:
            scan(v, key, out)
scan(r.json(), "listing_id", lids)
lids = list(dict.fromkeys(lids))
print("listings:", lids)

# negative: customer token on shop endpoint -> expect 403
r = req("GET", "/api/shop/dashboard", cust_token)
log("negative", "customer-on-shop-dashboard", "GET", "/api/shop/dashboard", r, ok=r.status_code == 403, note=f"expected 403, got {r.status_code}: {r.text[:150]}")
r = req("GET", "/api/shop/orders", cust_token)
log("negative", "customer-on-shop-orders", "GET", "/api/shop/orders", r, ok=r.status_code == 403, note=f"expected 403, got {r.status_code}: {r.text[:150]}")
# unauthenticated -> 401
r = req("GET", "/api/shop/orders")
log("negative", "anon-shop-orders", "GET", "/api/shop/orders", r, ok=r.status_code == 401, note=f"expected 401 got {r.status_code}")

# checkout as customer (2 items for multi-item cancel test)
order_id = None
if len(lids) >= 2 and cust_token:
    body = {"items": [{"listing_id": lids[0], "quantity": 2}, {"listing_id": lids[1], "quantity": 1}],
            "delivery_address": "42 QA Lane", "delivery_locality": "QA Nagar",
            "delivery_pincode": "625020", "customer_phone": "+910000000002",
            "lat": 9.9252, "lng": 78.149, "notes": "qa order"}
    r = req("POST", "/api/orders", cust_token, json=body)
    log("orders", "customer-checkout", "POST", "/api/orders", r, ok=r.status_code in (200, 201), req=body)
    j = r.json() if r.status_code in (200, 201) else {}
    order_id = j.get("order_id") or j.get("id")
    if not order_id and isinstance(j.get("orders"), list) and j["orders"]:
        order_id = j["orders"][0].get("order_id") or j["orders"][0].get("id")
    print("order_id:", order_id, "| resp keys:", list(j.keys()))

# shop order list
r = req("GET", "/api/shop/orders", shop_token)
log("orders", "shop-list", "GET", "/api/shop/orders", r, ok=r.status_code == 200)
orders_payload = r.json() if r.status_code == 200 else {}
# resolve items of our order
item_ids = []
if r.status_code == 200:
    for o in orders_payload.get("orders", []):
        if order_id is None or o.get("order_id") == order_id or o.get("id") == order_id:
            order_id = order_id or o.get("order_id") or o.get("id")
            for it in o.get("items") or []:
                item_ids.append(it.get("item_id") or it.get("id"))

if order_id:
    # status machine: check current status first
    cur_status = None
    for o in orders_payload.get("orders", []):
        if (o.get("order_id") or o.get("id")) == order_id:
            cur_status = o.get("status")
    print("order status:", cur_status, "items:", item_ids)
    for st in ["confirmed", "packed", "out_for_delivery"]:
        r = req("PATCH", f"/api/shop/orders/{order_id}/status", shop_token, json={"status": st})
        okk = r.status_code == 200
        log("orders", f"status->{st}", "PATCH", f"/api/shop/orders/{order_id}/status", r, ok=okk,
            req={"status": st}, note="" if okk else r.text[:250])
        if not okk:
            break
    # cancel-unavailable on one item before delivered
    if item_ids:
        r = req("POST", f"/api/shop/orders/{order_id}/items/{item_ids[0]}/cancel-unavailable", shop_token,
                json={"reason": "qa item unavailable"})
        log("orders", "cancel-unavailable-item", "POST",
            f"/api/shop/orders/{order_id}/items/{item_ids[0]}/cancel-unavailable", r,
            ok=r.status_code in (200, 201), req={"reason": "qa item unavailable"},
            note="" if r.status_code in (200, 201) else r.text[:300])
    # finish the machine
    for st in ["out_for_delivery", "delivered"]:
        r = req("PATCH", f"/api/shop/orders/{order_id}/status", shop_token, json={"status": st})
        log("orders", f"status->{st}", "PATCH", f"/api/shop/orders/{order_id}/status", r, ok=r.status_code == 200,
            req={"status": st}, note="" if r.status_code == 200 else r.text[:250])
        if r.status_code != 200:
            break
    # invalid transition check: delivered -> placed should fail
    r = req("PATCH", f"/api/shop/orders/{order_id}/status", shop_token, json={"status": "placed"})
    log("orders", "invalid-transition", "PATCH", f"/api/shop/orders/{order_id}/status", r,
        ok=r.status_code in (400, 409, 422), note=f"expected 4xx, got {r.status_code}: {r.text[:200]}")
else:
    log("orders", "status-flow", "-", "-", requests.models.Response(), ok=False, note="no order placed")

# delivery-config retry with valid mode
for mode in ["radius", "both"]:
    dc = {"delivery_enabled": True, "delivery_mode": mode, "min_order_inr": 99,
          "default_eta_label": "Same day", "serviceable_pincodes": ["625020", "625001"], "excluded_pincodes": []}
    r = req("PUT", "/api/shop/delivery-config", shop_token, json=dc)
    log("delivery", f"put-config-{mode}", "PUT", "/api/shop/delivery-config", r, ok=r.status_code == 200,
        req=dc, note="" if r.status_code == 200 else r.text[:250])
    if r.status_code == 200:
        break
r = req("GET", "/api/shop/delivery-config", shop_token)
log("delivery", "get-config-after", "GET", "/api/shop/delivery-config", r, ok=r.status_code == 200)

# pet listing: pet_type_id=1 (Dogs), breed_id=1 (Labrador)
pb = {"pet_type_id": 1, "breed_id": 1, "pet_name": "qa-pup-1798316756", "age_months": 3,
      "gender": "Male", "color": "Brown", "description": "QA pet listing",
      "price_inr": 12000, "price_type": "fixed", "submit_for_approval": False}
r = req("POST", "/api/shop/pets", shop_token, json=pb)
log("pets", "create-pet", "POST", "/api/shop/pets", r, ok=r.status_code in (200, 201), req=pb,
    note="" if r.status_code in (200, 201) else r.text[:300])
pet_id = None
if r.status_code in (200, 201):
    j = r.json()
    pet_id = j.get("listing_id") or j.get("id") or (j.get("listing") or {}).get("id")
    print("pet_listing_id:", pet_id)
if pet_id:
    r = req("PATCH", f"/api/shop/pets/{pet_id}", shop_token, json={"price_inr": 11500, "description": "QA pet listing updated"})
    log("pets", "patch-pet", "PATCH", f"/api/shop/pets/{pet_id}", r, ok=r.status_code == 200,
        req={"price_inr": 11500}, note="" if r.status_code == 200 else r.text[:300])
    # media upload attempt (multipart)
    try:
        r = req("POST", f"/api/shop/pets/{pet_id}/media", shop_token,
                files={"file": ("qa-photo.jpg", b"\xff\xd8\xff\xe0" + b"0" * 200, "image/jpeg")},
                data={"media_type": "PHOTO"})
        log("pets", "media-upload", "POST", f"/api/shop/pets/{pet_id}/media", r,
            ok=r.status_code in (200, 201), note="" if r.status_code in (200, 201) else f"{r.status_code}: {r.text[:200]}")
    except Exception as e:
        log("pets", "media-upload", "POST", f"/api/shop/pets/{pet_id}/media", r if 'r' in dir() else requests.models.Response(),
            ok=False, note=f"exception {e}")
r = req("GET", "/api/shop/pets", shop_token)
log("pets", "list-pets", "GET", "/api/shop/pets", r, ok=r.status_code == 200)

with open("qa-reports/qa_shop_results2.json", "w") as f:
    json.dump({"results": RESULTS}, f, indent=1, default=str)
print(f"\nDONE2: {sum(1 for x in RESULTS if x['ok'])}/{len(RESULTS)} ok")
