"""Nightly property watcher.

Pulls active sale listings from the RentCast API, compares them with the
previous run (seen.json) and emails new listings, price changes and listings
that dropped off.

Env vars (set as GitHub Actions secrets):
  RENTCAST_API_KEY  RentCast API key
  SMTP_USER         sending address, e.g. you@gmail.com
  SMTP_PASSWORD     Gmail app password (not your normal password)
  EMAIL_TO          where the report goes (comma-separated for several)
  SMTP_HOST         optional, default smtp.gmail.com
  SMTP_PORT         optional, default 465 (SSL)
"""

import html
import json
import os
import smtplib
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.json"
SEEN_PATH = HERE / "seen.json"
API_URL = "https://api.rentcast.io/v1/listings/sale"
SQFT_PER_ACRE = 43560


def load_json(path, default):
    if path.exists():
        return json.loads(path.read_text())
    return default


def fetch_listings(cfg, api_key):
    """One API call per night (~31/month) keeps us inside the 50-request free tier.

    Price, lot size and property type are filtered by the API. Beds/baths are
    filtered here because they apply to houses only, and land has none.
    """
    min_lot_sqft = int(cfg["min_acres"] * SQFT_PER_ACRE)
    params = {
        "zipCode": cfg["zip_code"],
        "propertyType": "|".join(cfg["property_types"]),
        "price": f'{cfg["price_min"]}:{cfg["price_max"]}',
        "lotSize": f"{min_lot_sqft}:*",
        "status": "Active",
        "limit": 500,
    }
    url = f"{API_URL}?{urllib.parse.urlencode(params, safe='|:*')}"
    req = urllib.request.Request(
        url, headers={"X-Api-Key": api_key, "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def matches(listing, cfg):
    if listing.get("propertyType") == "Land":
        return True
    beds = listing.get("bedrooms") or 0
    baths = listing.get("bathrooms") or 0
    return beds >= cfg["house_min_beds"] and baths >= cfg["house_min_baths"]


def summarize(listing):
    lot = listing.get("lotSize")
    return {
        "address": listing.get("formattedAddress", "Unknown address"),
        "price": listing.get("price"),
        "type": listing.get("propertyType"),
        "beds": listing.get("bedrooms"),
        "baths": listing.get("bathrooms"),
        "sqft": listing.get("squareFootage"),
        "acres": round(lot / SQFT_PER_ACRE, 2) if lot else None,
        "year_built": listing.get("yearBuilt"),
        "listed": (listing.get("listedDate") or "")[:10],
        "days_on_market": listing.get("daysOnMarket"),
        "mls": listing.get("mlsNumber"),
        "agent": (listing.get("listingAgent") or {}).get("name"),
        "agent_phone": (listing.get("listingAgent") or {}).get("phone"),
        "office": (listing.get("listingOffice") or {}).get("name"),
    }


def diff(current, previous):
    new, changed, gone = [], [], []
    for lid, item in current.items():
        old = previous.get(lid)
        if old is None:
            new.append(item)
        elif old.get("price") != item.get("price"):
            changed.append((old.get("price"), item))
    for lid, old in previous.items():
        if lid not in current:
            gone.append(old)
    return new, changed, gone


def money(v):
    return f"${v:,.0f}" if isinstance(v, (int, float)) else "—"


def zillow_link(address):
    slug = urllib.parse.quote(address.replace(",", "").replace(" ", "-"))
    return f"https://www.zillow.com/homes/{slug}_rb/"


def card(item, extra=""):
    a = html.escape(item["address"])
    if item["type"] == "Land":
        specs = f'Land · {item["acres"] or "?"} acres'
    else:
        sqft = f'{item["sqft"]:,} sqft' if item["sqft"] else "? sqft"
        specs = (
            f'{item["beds"] or "?"} bd · {item["baths"] or "?"} ba · '
            f'{sqft} · {item["acres"] or "?"} acres'
        )
        if item["year_built"]:
            specs += f' · built {item["year_built"]}'
    agent = " · ".join(
        html.escape(str(x)) for x in (item["agent"], item["agent_phone"], item["office"]) if x
    )
    return f"""
    <div style="border:1px solid #ddd;border-radius:8px;padding:12px;margin:8px 0">
      <div style="font-size:18px;font-weight:bold">{money(item["price"])} {extra}</div>
      <div><a href="{zillow_link(item["address"])}">{a}</a></div>
      <div style="color:#555">{specs}</div>
      <div style="color:#777;font-size:13px">Listed {item["listed"] or "?"}
        {f'· MLS {html.escape(str(item["mls"]))}' if item["mls"] else ""}</div>
      {f'<div style="color:#777;font-size:13px">{agent}</div>' if agent else ""}
    </div>"""


def build_email(new, changed, gone, total, cfg, first_run):
    parts = [f'<h2>Property watch: {cfg["zip_code"]}</h2>']
    parts.append(
        f'<p style="color:#555">{total} active listings match your criteria '
        f'({money(cfg["price_min"])}–{money(cfg["price_max"])}, {cfg["min_acres"]}+ acres, '
        f'houses {cfg["house_min_beds"]}+ bd / {cfg["house_min_baths"]}+ ba).</p>'
    )
    if first_run:
        parts.append("<p><b>First run:</b> everything below is the starting list. "
                     "From now on you'll only get what changed.</p>")
    if new:
        parts.append(f"<h3>New listings ({len(new)})</h3>")
        parts += [card(i) for i in sorted(new, key=lambda x: x["price"] or 0)]
    if changed:
        parts.append(f"<h3>Price changes ({len(changed)})</h3>")
        for old_price, item in changed:
            delta = (item["price"] or 0) - (old_price or 0)
            color = "#1a7f37" if delta < 0 else "#cf222e"
            tag = f'<span style="color:{color};font-size:14px">({"▼" if delta < 0 else "▲"} {money(abs(delta))}, was {money(old_price)})</span>'
            parts.append(card(item, tag))
    if gone:
        parts.append(f"<h3>No longer listed ({len(gone)})</h3>")
        parts.append('<p style="color:#777;font-size:13px">Sold, under contract, '
                     "delisted, or price moved out of your range.</p>")
        parts += [card(i) for i in gone]
    if not (new or changed or gone):
        parts.append("<p>No changes since last night.</p>")
    return "\n".join(parts)


def send_email(subject, body_html):
    user = os.environ["SMTP_USER"]
    to = [x.strip() for x in os.environ["EMAIL_TO"].split(",") if x.strip()]
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = ", ".join(to)
    msg.attach(MIMEText(body_html, "html"))
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "465"))
    with smtplib.SMTP_SSL(host, port) as s:
        s.login(user, os.environ["SMTP_PASSWORD"])
        s.sendmail(user, to, msg.as_string())


REQUIRED_SECRETS = ["RENTCAST_API_KEY", "SMTP_USER", "SMTP_PASSWORD", "EMAIL_TO"]


def check_secrets():
    """Fail before spending an API request if a secret is missing or blank."""
    missing = [n for n in REQUIRED_SECRETS if not os.environ.get(n, "").strip()]
    if missing:
        sys.exit(
            "Missing or empty secret(s): " + ", ".join(missing) + ". Add them under "
            "Settings > Secrets and variables > Actions > Repository secrets, "
            "spelled exactly as shown."
        )


def main():
    check_secrets()
    cfg = load_json(CONFIG_PATH, {})
    seen = load_json(SEEN_PATH, None)
    first_run = seen is None
    previous = (seen or {}).get("listings", {})

    raw = fetch_listings(cfg, os.environ["RENTCAST_API_KEY"])
    current = {l["id"]: summarize(l) for l in raw if l.get("id") and matches(l, cfg)}
    new, changed, gone = diff(current, previous)
    print(f"{len(raw)} from API, {len(current)} match; "
          f"{len(new)} new, {len(changed)} price changes, {len(gone)} gone")

    if new or changed or gone or cfg.get("email_when_nothing_changed"):
        bits = []
        if new: bits.append(f"{len(new)} new")
        if changed: bits.append(f"{len(changed)} price change{'s' * (len(changed) != 1)}")
        if gone: bits.append(f"{len(gone)} off market")
        subject = f'Property watch {cfg["zip_code"]}: ' + (", ".join(bits) or "no changes")
        send_email(subject, build_email(new, changed, gone, len(current), cfg, first_run))
        print("Email sent:", subject)

    SEEN_PATH.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "listings": current,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        print(f"RentCast API error {e.code}: {e.read().decode()[:500]}", file=sys.stderr)
        sys.exit(1)
