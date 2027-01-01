"""Vercel project-domain provisioning for approved shop sites.

When an admin approves a shop's subdomain, we register "<sub>.<base>" as a
domain on the customer storefront Vercel project. GoDaddy holds a wildcard
CNAME (* -> cname.vercel-dns.com) so verification passes instantly and
Vercel auto-issues TLS — no cert work on our side.

Env (set where the backend runs):
  UYIMO_CUSTOMER_PORTAL_TOKEN       — Vercel access token (account or team scope)
  UYIMO_CUSTOMER_PORTAL_PROJECT_ID  — customer storefront project id (or name)
  UYIMO_VERCEL_TEAM_ID              — optional, when the project lives under a team

All helpers are fire-and-forget: they never raise; callers surface
{"ok": False} in the API response so an operator can add the domain
manually in the Vercel dashboard if provisioning failed.
"""
import json
import os
import urllib.request
import urllib.error

VERCEL_API = "https://api.vercel.com"


def _config():
    return (
        os.getenv("UYIMO_CUSTOMER_PORTAL_TOKEN", "").strip(),
        os.getenv("UYIMO_CUSTOMER_PORTAL_PROJECT_ID", "").strip(),
        os.getenv("UYIMO_VERCEL_TEAM_ID", "").strip(),
    )


def configured() -> bool:
    token, project, _ = _config()
    return bool(token and project)


def _request(method: str, path: str, body: dict = None):
    token, project, team = _config()
    qs = f"?teamId={team}" if team else ""
    req = urllib.request.Request(
        f"{VERCEL_API}{path.format(project=project)}{qs}",
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
        return resp.status, (json.loads(raw) if raw else {})


def add_project_domain(name: str) -> dict:
    """POST /v10/projects/{project}/domains — idempotent-ish: a domain that
    already exists/verified counts as success."""
    if not configured():
        return {"ok": False, "skipped": True, "reason": "UYIMO_CUSTOMER_PORTAL_TOKEN / UYIMO_CUSTOMER_PORTAL_PROJECT_ID not set"}
    try:
        status, data = _request("POST", "/v10/projects/{project}/domains", {"name": name})
        return {"ok": True, "status": status, "domain": data.get("name", name)}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")
        if "already" in detail.lower():
            return {"ok": True, "status": e.code, "domain": name, "existing": True}
        return {"ok": False, "status": e.code, "error": detail[:300]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


def remove_project_domain(name: str) -> dict:
    """DELETE /v9/projects/{project}/domains/{name} — frees a released
    subdomain so a Vercel project doesn't squat it forever."""
    if not configured():
        return {"ok": False, "skipped": True, "reason": "UYIMO_CUSTOMER_PORTAL_TOKEN / UYIMO_CUSTOMER_PORTAL_PROJECT_ID not set"}
    try:
        status, _ = _request("DELETE", f"/v9/projects/{{project}}/domains/{name}")
        return {"ok": True, "status": status}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"ok": True, "status": 404, "missing": True}
        return {"ok": False, "status": e.code, "error": e.read().decode("utf-8", errors="ignore")[:300]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}
