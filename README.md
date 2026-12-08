# Property Watch: 63775

Every morning around 5 AM Central, this checks active listings in ZIP 63775 and emails you what changed:
- **New listings**
- **Price changes** (drops in green, increases in red)
- **No longer listed** (sold, under contract, delisted, or priced out of range)

If nothing changed, no email is sent. Change `email_when_nothing_changed` in `config.json` to get one anyway.

**Criteria** (edit in `config.json`):
- Single-family houses and land
- $250,000–$750,000
- 3+ acres
- Houses only: 4+ bedrooms and 2+ baths

## Setup (about 10 minutes)

1. **Create a private GitHub repo** (e.g. `property-watch`) and upload these files, keeping `.github/workflows/property-watch.yml` at that path.
2. **Get a RentCast API key.** Sign up at https://app.rentcast.io/app/api and pick the free Developer plan (50 requests/month). The script makes 1 request a night, about 31 a month. RentCast asks for a card on file for overages, so don't run it manually more than about 15 extra times a month.
3. **Get a Gmail app password.** Go to Google Account → Security → 2-Step Verification (must be on) → App passwords, and create one named "property-watch". You'll get a 16-character code.
4. **Add repo secrets.** Go to Settings → Secrets and variables → Actions → New repository secret:

   | Secret | Value |
   |---|---|
   | `RENTCAST_API_KEY` | your RentCast key |
   | `SMTP_USER` | the Gmail address that sends the email |
   | `SMTP_PASSWORD` | the 16-character app password |
   | `EMAIL_TO` | where the report goes (comma-separate for more than one) |

5. **Run it once.** Go to the Actions tab → "Nightly property watch" → Run workflow. The first email lists everything currently on the market as your baseline. After that you only get changes.

## Notes
- **Links:** RentCast doesn't provide listing URLs, so each address links to a Zillow address search.
- **Lot size:** the lot-size filter runs on RentCast's side. Listings with no lot size recorded won't come through.
- **Widening the search:** to go beyond the ZIP (e.g. a 15-mile radius around Perryville), ask Claude to switch the query to `latitude`/`longitude` + `radius`. It still uses 1 request a night.
- **Other email providers:** set `SMTP_HOST` / `SMTP_PORT` secrets and add them to the workflow `env`. Defaults are Gmail SSL on port 465.
