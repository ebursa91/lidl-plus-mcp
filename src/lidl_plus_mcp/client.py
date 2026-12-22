"""Minimal Lidl Plus client: receipts (tickets) and coupons.

Tokens live in the OS keychain (via `keyring`), never in files or in this repo.
This module never handles your password: the login happens in your own browser
(see login.py) and only the resulting OAuth tokens are stored.
"""
from __future__ import annotations

import base64
import html as _html
import json
import os
import re
import time
import uuid
from pathlib import Path

import keyring
import requests

SERVICE = "lidl-plus-mcp"
AUTH = "https://accounts.lidl.com"
TICKETS = "https://tickets.lidlplus.com"
COUPONS = "https://coupons.lidlplus.com/app/api"
STORES = "https://stores.lidlplus.com"
OFFERS = "https://offers.lidlplus.com/app/api"
BROCHURES = "https://brochures.lidlplus.com"
OPENGIFT = "https://opengift.lidlplus.com"
LOTTERY = "https://purchaselottery.lidlplus.com"
# Public OAuth client constants of the Lidl Plus mobile app (identical in other open-source clients).
CLIENT_ID, CLIENT_SECRET = "LidlPlusNativeClient", "secret"
REDIRECT = "com.lidlplus.app://callback"
SCOPES = "openid profile offline_access lpprofile lpapis"

COUNTRY = os.getenv("LIDL_COUNTRY", "PL").upper()
HOME_STORE = os.getenv("LIDL_HOME_STORE", "")  # free text label, e.g. "Berlin, Alexanderplatz 1"
CACHE_DIR = Path(os.getenv("LIDL_CACHE_DIR", Path.home() / ".cache" / "lidl-plus-mcp"))


def basic_auth() -> str:
    return "Basic " + base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()


def load_tokens() -> dict:
    raw = keyring.get_password(SERVICE, "tokens")
    if not raw:
        raise RuntimeError("Not logged in. Run: lidl-plus-login")
    return json.loads(raw)


def save_tokens(t: dict) -> None:
    keyring.set_password(SERVICE, "tokens", json.dumps(t))


class Client:
    def __init__(self) -> None:
        self.t = load_tokens()
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": "lidl-plus-mcp/0.2 (unofficial)",
            "Accept-Language": f"{COUNTRY.lower()}-{COUNTRY}",
            "Deviceid": self.t.get("device_id") or str(uuid.uuid4()).upper(),
        })

    # -- auth -------------------------------------------------------------
    def _refresh(self) -> None:
        r = self.s.post(f"{AUTH}/connect/token", headers={"Authorization": basic_auth()},
                        data={"grant_type": "refresh_token", "refresh_token": self.t["refresh_token"]}, timeout=30)
        r.raise_for_status()
        d = r.json()
        self.t["access_token"] = d["access_token"]
        if d.get("refresh_token"):  # refresh tokens rotate: always persist the new one
            self.t["refresh_token"] = d["refresh_token"]
        save_tokens(self.t)

    def _auth_headers(self, extra: dict | None = None) -> dict:
        h = {"Authorization": f"Bearer {self.t.get('access_token', '')}"}
        h.update(extra or {})
        return h

    def request(self, method: str, url: str, extra_headers: dict | None = None, **kw):
        for attempt in (0, 1):
            r = self.s.request(method, url, headers=self._auth_headers(extra_headers), timeout=30, **kw)
            if r.status_code == 401 and attempt == 0:
                self._refresh()
                continue
            r.raise_for_status()
            return r
        raise RuntimeError("unreachable")

    # -- receipts -----------------------------------------------------------
    def tickets(self, page: int = 1, only_favorite: bool = False) -> dict:
        return self.request("GET", f"{TICKETS}/api/v2/{COUNTRY}/tickets",
                            params={"onlyFavorite": str(only_favorite).lower(), "pageNumber": page}).json()

    def ticket(self, ticket_id: str) -> dict:
        """Receipt detail. Receipts never change, so they are cached on disk (outside the repo)."""
        f = CACHE_DIR / "tickets" / f"{COUNTRY}_{re.sub(r'[^A-Za-z0-9_-]', '', ticket_id)}.json"
        if f.exists():
            return json.loads(f.read_text())
        d = self.request("GET", f"{TICKETS}/api/v3/{COUNTRY}/tickets/{ticket_id}",
                         {"Accept-Language": COUNTRY.lower()}).json()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d))
        os.chmod(f, 0o600)
        return d

    def all_tickets(self, max_pages: int = 20) -> list[dict]:
        out: list[dict] = []
        for page in range(1, max_pages + 1):
            d = self.tickets(page)
            batch = d.get("tickets") or []
            out += batch
            if not batch or len(out) >= d.get("totalCount", 0):
                break
        return out

    # -- coupons ------------------------------------------------------------
    def _coupon_headers(self) -> dict:
        return {"App": "com.lidl.eci.lidl.plus", "Operating-System": "iOS", "App-Version": "16.40.20",
                "Accept-Language": f"{COUNTRY.lower()}-{COUNTRY}", "Country": COUNTRY}

    def favorite_store(self) -> str | None:
        """Store id (e.g. PL1827) marked as favorite in the app; LIDL_STORE_ID overrides."""
        if os.getenv("LIDL_STORE_ID"):
            return os.getenv("LIDL_STORE_ID")
        try:
            d = self.request("GET", f"{STORES}/api/v1/users/me/favorite/{COUNTRY}").json()
            return d.get("storeKey") if isinstance(d, dict) else (d[0].get("storeKey") if d else None)
        except Exception:
            return None

    def coupons(self, query: str = "", only_inactive: bool = False) -> list[dict]:
        """Coupons usable in your store: AllStores, FavoriteStore (deals only for your favorite store) and OnlineShop.
        Sections for other stores' openings are not returned by v4 with a Store-Id."""
        h = self._coupon_headers()
        store = self.favorite_store()
        if store:
            h["Store-Id"] = store
        data = self.request("GET", f"{COUPONS}/v4/promotionslist", h).json()
        q, out = query.lower(), []
        for s in data.get("sections", []):
            if s["name"] == "OtherStores":  # deals for other branches (openings), not yours
                continue
            for p in s.get("promotions", []):
                if q and q not in p["title"].lower():
                    continue
                if only_inactive and p.get("isActivated"):
                    continue
                disc = p.get("discount") or {}
                out.append({"id": p["id"], "title": p["title"], "discount": disc.get("title"),
                            "details": disc.get("description"), "activated": p.get("isActivated"),
                            "personal": p.get("type") == "AssignablePromotion",
                            "valid_to": (p.get("validity") or {}).get("end"), "section": s["name"]})
        return out

    def coupon_details(self, coupon_id: str) -> dict:
        return self.request("GET", f"{COUPONS}/v4/promotionsdetails/{coupon_id}", self._coupon_headers()).json()

    def deactivate(self, coupon_id: str) -> None:
        self.request("DELETE", f"{COUPONS}/v2/promotions/{coupon_id}/activation", self._coupon_headers())

    # -- offers, leaflets, stores, countdown ---------------------------------
    def offers(self) -> list | dict:
        store = self.favorite_store()
        if not store:
            raise RuntimeError("No favorite store. Set one in the app or export LIDL_STORE_ID.")
        return self.request("GET", f"{OFFERS}/v4/{COUNTRY}/{store}/offers", self._coupon_headers()).json()

    def brochures(self) -> list | dict:
        return self.request("GET", f"{BROCHURES}/api/v2/{COUNTRY}/Brochures", self._coupon_headers(),
                            params={"store": self.favorite_store() or ""}).json()

    def store_details(self, store_id: str | None = None) -> list | dict:
        sid = store_id or self.favorite_store()
        return self.request("GET", f"{STORES}/api/v5/{COUNTRY}/details", {"storesIds": sid or ""}).json()

    def _sub(self) -> str:
        part = self.t["access_token"].split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))["sub"]

    def countdown(self) -> dict:
        """Seasonal 'opengift' calendar (e.g. Christmas countdown): boxes and which are opened. Read-only."""
        return self.request("GET", f"{OPENGIFT}/api/v6/{COUNTRY}/users/{self._sub()}/opengift/current/detail",
                            {"Accept-Language": COUNTRY.lower()}).json()

    def open_boxes(self, box_id: str = "") -> dict:
        """Open countdown boxes. Without box_id: every unopened box whose date has already come
        (includes missed days; the server decides whether an old box can still be opened).
        Changes your Lidl Plus account."""
        from datetime import datetime, timezone
        d = self.countdown()
        now = datetime.now(timezone.utc)
        todo = [b for b in d.get("boxes", []) if not b.get("isOpened") and
                (b["id"] == box_id if box_id else datetime.fromisoformat(b["availableDate"]) <= now)]
        res = []
        for b in todo:
            try:
                self.request("PATCH", f"{OPENGIFT}/api/v6/{COUNTRY}/users/{self._sub()}/opengift/current/boxes/{b['id']}/opened",
                             {"Accept-Language": COUNTRY.lower()})
                res.append({"date": b["availableDate"][:10], "result": "opened"})
            except requests.HTTPError as e:
                res.append({"date": b["availableDate"][:10], "result": f"refused {e.response.status_code}"})
        return {"tried": len(res), "results": res, "countdown": self.countdown().get("status")}

    def lotteries(self) -> list | dict:
        """Scratch cards (purchase lottery) waiting for you. Read-only."""
        return self.request("GET", f"{LOTTERY}/api/v2/{COUNTRY}/lotteries", {"Accept-Language": COUNTRY.lower()},
                            params={"userId": self._sub()}).json()

    def redeem_lottery(self, lottery_id: str) -> dict:
        """Scratch one card. Changes your Lidl Plus account. Returns the card detail after scratching."""
        self.request("PATCH", f"{LOTTERY}/api/v2/{COUNTRY}/lotteries/{lottery_id}/redeemed", {"Accept-Language": COUNTRY.lower()})
        return self.request("GET", f"{LOTTERY}/api/v2/{COUNTRY}/lotteries/{lottery_id}", {"Accept-Language": COUNTRY.lower()}).json()

    def activate(self, coupon_id: str) -> None:
        self.request("POST", f"{COUPONS}/v1/promotions/{coupon_id}/activation", self._coupon_headers())

    def activate_all(self) -> dict:
        done, failed = 0, []
        for p in self.coupons(only_inactive=True):
            try:
                self.activate(p["id"])
                done += 1
            except Exception as e:  # keep going, report at the end
                failed.append({"title": p["title"], "error": str(e)[:80]})
        return {"activated": done, "failed": failed, "left_inactive": len(self.coupons(only_inactive=True))}


# -- receipt parsing ----------------------------------------------------------
_ITEM = re.compile(r"^(?P<name>.+?)\s+(?P<qty>[\d,.]+)\s*(?:\*|kg x|x)\s*(?P<unit>[\d.,]+)\s+(?P<sum>[\d.,]+)\s+[A-D]$")
_DISCOUNT = re.compile(r"^(Lidl Plus|KDR|Rabat|Coupon|Kupon|Discount)", re.I)


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def parse_receipt(detail: dict) -> dict:
    """Extract items from the printed HTML receipt (Poland returns receipts as HTML).
    Layout can differ per country; items that do not match are simply skipped."""
    h = re.sub(r"<style.*?</style>", "", detail.get("htmlPrintedReceipt") or "", flags=re.S)
    t = _html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>|</(div|span|p)>", "\n", h)))
    items, discounts = [], []
    for line in (ln.strip() for ln in t.splitlines()):
        m = _ITEM.match(line)
        if m:
            items.append({"name": m["name"].strip(), "qty": _num(m["qty"]),
                          "unit_price": _num(m["unit"]), "sum": _num(m["sum"])})
        elif _DISCOUNT.match(line):
            discounts.append(line)
    return {"id": detail.get("id"), "date": detail.get("date"), "total": _num(str(detail.get("totalAmount", 0))),
            "store": (detail.get("store") or {}).get("name"), "items": items, "discount_lines": discounts}


# -- analytics ------------------------------------------------------------------
def _receipts(c: Client, max_tickets: int) -> list[dict]:
    out = []
    for t in c.all_tickets()[:max_tickets]:
        try:
            r = parse_receipt(c.ticket(t["id"]))
            r["date"] = r["date"] or t.get("date")
            out.append(r)
        except Exception:
            continue
    return out


def price_history(c: Client, product: str, max_tickets: int = 60) -> list[dict]:
    q, rows = product.lower(), []
    for r in _receipts(c, max_tickets):
        for it in r["items"]:
            if q in it["name"].lower():
                rows.append({"date": (r["date"] or "")[:10], "store": r["store"], **it})
    return sorted(rows, key=lambda x: x["date"])


def spending_summary(c: Client, max_tickets: int = 100) -> dict:
    by_month: dict[str, float] = {}
    by_store: dict[str, dict] = {}
    for t in c.all_tickets()[:max_tickets]:
        m = (t.get("date") or "")[:7]
        amt = _num(str(t.get("totalAmount", 0)))
        by_month[m] = round(by_month.get(m, 0) + amt, 2)
        sid = t.get("storeCode") or "?"
        s = by_store.setdefault(sid, {"visits": 0, "spent": 0.0})
        s["visits"] += 1
        s["spent"] = round(s["spent"] + amt, 2)
    return {"by_month": dict(sorted(by_month.items(), reverse=True)),
            "by_store": dict(sorted(by_store.items(), key=lambda kv: -kv[1]["visits"]))}


def frequent_products(c: Client, max_tickets: int = 30, top: int = 30) -> list[dict]:
    from collections import Counter
    cnt: Counter = Counter()
    for r in _receipts(c, max_tickets):
        for it in r["items"]:
            cnt[it["name"]] += 1
    return [{"name": n, "times": k} for n, k in cnt.most_common(top)]


def savings_summary(c: Client, max_tickets: int = 60) -> dict:
    """How much coupons/discounts saved you, per month, from the discount lines on your receipts."""
    by_month: dict[str, float] = {}
    for r in _receipts(c, max_tickets):
        m = (r["date"] or "")[:7]
        for line in r["discount_lines"]:
            mt = re.search(r"-\s*([\d]+[.,]\d{2})\s*$", line)
            if mt:
                by_month[m] = round(by_month.get(m, 0) + _num(mt.group(1)), 2)
    return {"saved_by_month": dict(sorted(by_month.items(), reverse=True)),
            "saved_total": round(sum(by_month.values()), 2)}
