GPS FAIL airfield data refresher
================================
What it does: every Thursday GitHub downloads the public-domain OurAirports lists, merges your
hand-verified entries (overlay/*.json) over them, and writes docs/data/index.json plus one
airfields-<CC>.json per country. The app (v5.7b) will fetch those files over wifi/cell.

One-time set-up (about 5 minutes)
1. Create a new GitHub repository (public is simplest), e.g. gps-fail-data. Upload everything in this folder.
2. Settings > Pages > Source: "Deploy from a branch", branch main, folder /docs. Note the address it gives,
   e.g. https://YOURNAME.github.io/gps-fail-data/data/index.json
3. Actions tab > "Refresh airfield data" > Run workflow. Check docs/data now exists.
4. Give me that address; v5.7b will use it.

Keeping verified data: put entries in overlay/verified.json, keyed by ICAO id:
  "EGHA": { "freq": [{"type":"A/G","mhz":"122.700"}], "ppr": true, "verified": "2026-12-06", "notes": "PPR by phone" }
- Anything you give for an airfield replaces the downloaded value for that field (a "freq" list replaces ALL its frequencies).
- "verified" is the date YOU checked it against the AIP. Entries without one show as unverified.
- "remove": true drops an airfield. An entry with lat/lon and "country" adds one that is not in OurAirports.
Valid types: TWR, APP, RAD, AFIS, A/G, CTAF, UNIC, INFO.

Honest limits
- OurAirports is community data, NOT the AIP. Its frequencies can be wrong or stale; only overlay entries are verified.
- No NOTAMs, closures or opening hours.
- Countries covered: edit DEFAULT_COUNTRIES in tools/build_dataset.py, or pass --countries.

Test locally: python3 tools/build_dataset.py --src sample --overlay overlay --out docs/data --countries GB,IE
