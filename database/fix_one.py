"""Research + apply helpers for per-product manual fixes.

Usage:
  python fix_one.py find <pid> "<query>"   # list image candidates from sources
  python fix_one.py dl <pid> "<image_url>" # download to research/<pid>.jpg
  python fix_one.py apply <pid>            # upload research/<pid>.jpg + update DB
  python fix_one.py desc <pid> "<description>"   # set description
"""
import os, sys, json, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
import marketplace_sources as mkt
import psycopg
from psycopg.types.json import Jsonb
from dotenv import dotenv_values

env = dotenv_values(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))
SUPA = env["PROD_SUPABASE_URL"].rstrip("/")
SKEY = env["PROD_SUPABASE_SERVICE_ROLE_KEY"]
BUCKET = env.get("SUPABASE_PRODUCTS_BUCKET", "product-media")
OUT = os.path.join(os.path.dirname(__file__), "research")
os.makedirs(OUT, exist_ok=True)


def conn():
    return psycopg.connect(env["PROD_DATABASE_URL"], prepare_threshold=None)


def get_product(pid):
    with conn() as c:
        cur = c.cursor()
        cur.execute("""SELECT p.id, p.name, p.slug, b.name, p.description
                       FROM master_products p LEFT JOIN brands b ON b.id=p.brand_id
                       WHERE p.id=%s""", (pid,))
        return cur.fetchone()


def find(pid, query):
    print(get_product(pid)[:4])
    seen = set()
    for rec in (mkt.flipkart_search_scrape(query, max_pages=1) +
                mkt.opff_search(query, page_size=8)):
        if rec["title"] in seen:
            continue
        seen.add(rec["title"])
        src = (rec.get("images") or [{}])[0].get("src", "")
        print(f"[{rec['_site']}] {rec['title'][:80]}")
        print(f"    {src[:130]}")


def _cache():
    p = os.path.join(OUT, "cache.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def cand(pid, query, top=8):
    """Search the local Shopify cache + flipkart + opff; ranked by similarity."""
    import difflib
    pid_, name, slug, brand, desc = get_product(pid)
    print(f"#{pid} {name} | brand={brand}")
    q = mkt.norm(query)
    scored = []
    for r in _cache():
        s = difflib.SequenceMatcher(None, q, mkt.norm(r["title"])).ratio()
        if s >= 0.45:
            scored.append((s, r["site"], r["title"], (r["images"] or [""])[0],
                           r["variants"], r["body"]))
    scored.sort(key=lambda x: -x[0])
    for s, site, title, img, vars_, body in scored[:top]:
        print(f"  {s:.2f} [{site}] {title[:80]}")
        print(f"       {img[:120]}")
    # public sources
    for rec in mkt.flipkart_search_scrape(query, max_pages=1) + mkt.opff_search(query, page_size=6):
        s = difflib.SequenceMatcher(None, q, mkt.norm(rec["title"])).ratio()
        if s >= 0.40:
            src = (rec.get("images") or [{}])[0].get("src", "")
            print(f"  {s:.2f} [{rec['_site']}] {rec['title'][:80]}")
            print(f"       {src[:120]}")


def dl(pid, url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    data = urllib.request.urlopen(req, timeout=50).read()
    path = os.path.join(OUT, f"{pid}.jpg")
    open(path, "wb").write(data)
    print(f"{path} <- {len(data)} bytes")


def apply_img(pid):
    path = os.path.join(OUT, f"{pid}.jpg")
    data = open(path, "rb").read()
    pid_, name, slug, brand, _ = get_product(pid)
    url = mkt.upload_to_supabase(SUPA, SKEY, BUCKET, f"products/{slug}.jpg", data)
    with conn() as c:
        cur = c.cursor()
        cur.execute("UPDATE master_products SET image_url=%s WHERE id=%s", (url, pid))
        cur.execute("DELETE FROM product_images WHERE master_product_id=%s", (pid,))
        cur.execute("""INSERT INTO product_images (master_product_id,image_url,alt_text,is_primary,sort_order)
                       VALUES (%s,%s,%s,TRUE,0)""", (pid, url, name))
        cur.execute("SELECT specifications_json FROM master_products WHERE id=%s", (pid,))
        specs = cur.fetchone()[0] or {}
        specs.pop("_low_confidence", None)   # manually verified — no review needed
        specs["_image_verified"] = "manual"
        cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s",
                    (Jsonb(specs), pid))
        c.commit()
    print(f"#{pid} {slug}: image set -> {url}; all review flags cleared")


def set_desc(pid, text):
    with conn() as c:
        cur = c.cursor()
        cur.execute("UPDATE master_products SET description=%s WHERE id=%s", (text, pid))
        cur.execute("SELECT specifications_json FROM master_products WHERE id=%s", (pid,))
        specs = cur.fetchone()[0] or {}
        specs.pop("_low_confidence", None)   # manually verified — no review needed
        cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s",
                    (Jsonb(specs), pid))
        c.commit()
    print(f"#{pid}: description set ({len(text)} chars), all review flags cleared")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "find":
        find(int(sys.argv[2]), sys.argv[3])
    elif cmd == "cand":
        cand(int(sys.argv[2]), sys.argv[3])
    elif cmd == "dl":
        dl(int(sys.argv[2]), sys.argv[3])
    elif cmd == "apply":
        apply_img(int(sys.argv[2]))
    elif cmd == "desc":
        set_desc(int(sys.argv[2]), sys.argv[3])
    elif cmd == "info":
        print(get_product(int(sys.argv[2])))
    elif cmd == "approve":
        # clear all review flags for an already-verified product
        with conn() as c:
            cur = c.cursor()
            cur.execute("SELECT specifications_json FROM master_products WHERE id=%s", (int(sys.argv[2]),))
            specs = cur.fetchone()[0] or {}
            specs.pop("_low_confidence", None)
            specs["_image_verified"] = "manual"
            cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s",
                        (Jsonb(specs), int(sys.argv[2])))
            c.commit()
        print(f"#{sys.argv[2]}: all review flags cleared")
