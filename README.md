# Property Watch: 25 miles around Oak Ridge (63769)
 
Every morning (first try around 5 AM Central, with backup tries at 9 AM and 1 PM), this checks active listings within 25 miles of Oak Ridge (ZIP 63769) and emails you what changed:
- **New listings**
- **Price changes** (drops in green, increases in red)
- **No longer listed** (sold, under contract, delisted, or priced out of range)
 
If nothing changed, you still get a short "no changes (N tracked)" email so you know it ran. Set `email_when_nothing_changed` to `false` in `config.json` to turn that off.
 
**Why 3 tries a day:** GitHub sometimes delays scheduled runs by hours or skips them. The first try that actually runs does the check; later tries that day see it's done and stop without using a RentCast request. Manual "Run workflow" clicks always do a full check (and use a request).
 
**Criteria** (edit in `config.json`):
- Within 25 miles of Oak Ridge, MO (37.5231, -89.7420)
- Single-family houses and land
- $250,000–$750,000
- 3+ acres
- Houses only: 4+ bedrooms and 2+ baths
 
## Setup (about 10 minutes)
 
1. **Create a public GitHub repo** (e.g. `property-watch`) and upload these files, keeping `.github/workflows/property-watch.yml` at that path. Before you do, read "What's public" below.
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
 
## What's public
 
This repo is public, so anyone can read every file in it and its full commit history.
 
| Item | Visible? |
|---|---|
| Secrets (RentCast key, Gmail app password, `EMAIL_TO`) | **No.** Encrypted, never shown in files or logs. Forks can't access them. |
| `config.json` (search center and radius, price range, acreage, beds and baths) | Yes |
| `seen.json` (the listings being tracked, prices and agent names) | Yes. The listing data itself is already public MLS data. |
| Workflow run logs (counts like "12 match; 1 new") | Yes |
| Your name or email in commits | Only on commits you make yourself. The nightly bot commits use a noreply address. |
 
Only people with write access (just you) can press "Run workflow," so strangers can't use up your RentCast requests.
 
**Keep it active:** GitHub turns off scheduled workflows on public repos after 60 days with no repo activity. The nightly `seen.json` commit counts as activity, so this keeps running on its own. If you ever get an email saying the workflow was disabled, re-enable it from the Actions tab.
 
**Never commit** an API key, a password or a `.env` file. Credentials go in secrets only.
 
## Notes
- **Actions minutes:** unlimited and free on public repos.
- **Links:** RentCast doesn't provide listing URLs, so each address links to a Zillow address search.
- **Lot size:** the lot-size filter runs on RentCast's side. Listings with no lot size recorded won't come through.
- **Changing the area:** edit `radius_miles` (max 100) or move `center_lat`/`center_lon` in `config.json`. It's still 1 request a night either way. Distance in the email is measured from the center point.
- **Other email providers:** set `SMTP_HOST` / `SMTP_PORT` secrets and add them to the workflow `env`. Defaults are Gmail SSL on port 465.
