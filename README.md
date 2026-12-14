# SolarEdge Portal (unofficial Home Assistant integration)

*[Wersja polska](README.pl.md)*

> **Unofficial project.** Not affiliated with, endorsed by or supported by SolarEdge. "SolarEdge" and the SolarEdge logo are trademarks of their respective owner. The integration uses internal endpoints of the monitoring portal, which can change without notice. Use at your own risk and in accordance with the portal's terms of use.

Reads data from the SolarEdge monitoring portal (monitoring.solaredge.com) using a **username and password**. It is meant for accounts that have no API key and no Admin panel (for example a residential owner account), where the official API and public site links are not available.

## Entities

| Entity | Unit | Notes |
|---|---|---|
| Current power | W | `device_class: power`, `state_class: measurement` |
| Energy today | kWh | `device_class: energy`, `total_increasing` (works in the Energy dashboard) |
| Energy yesterday | kWh | |
| Energy this month / this year / lifetime | kWh | `total_increasing` |
| Site status | Online / Offline | |
| Alerts | count | |
| Optimizer count | count | diagnostic |

The residential portal view does not expose per-optimizer power, only the number of optimizers.

## Installation

### HACS (custom repository)
1. HACS → menu (⋮) → **Custom repositories**.
2. Add `https://github.com/Mateusz-Sulkowski/solaredge-portal-ha`, category **Integration**.
3. Download it and restart Home Assistant.

### Manual
Copy `custom_components/solaredge_portal` into the `custom_components` folder of your Home Assistant configuration (`/config` in a container) and restart.

## Setup
Settings → Devices & services → **Add integration** → "SolarEdge Portal (unofficial)". Enter the portal username and password. The site is detected automatically (you are asked to pick one if the account has several; Site ID entry is the fallback).

The password is stored only in the Home Assistant config entry and is never logged.

## How it works
The login mirrors the browser: OIDC authorization code + PKCE on `login.solaredge.com` (AWS Cognito) → token exchange → `POST /services/auth/token`, which sets the portal session cookies. Data is polled every 5 minutes from `/services/dashboard/...` endpoints. When the session expires, the client logs in again (using the refresh token when possible, with backoff on errors). If the portal changes its format, a clear message ("portal format changed") is logged and only the affected entities become unavailable; Home Assistant itself is not affected.

## Limitations
- Unofficial: endpoints and the login flow may change at any time.
- If the account requires CAPTCHA or MFA, logging in with just a username and password will not work.
- No per-optimizer power in the residential view.
- Not yet tested on many accounts; reports are welcome (please remove any sensitive data from logs).

## Debug logging
```yaml
logger:
  logs:
    custom_components.solaredge_portal: debug
```

## Tests
```
pip install pytest aiohttp
python -m pytest tests
```
`tests/live_login_check.py <username> [site_id]` is a manual live check (the password is read via `getpass`).

## Trademarks
The SolarEdge name and logo are trademarks of SolarEdge Technologies Ltd., used here only to identify the service this integration works with (`custom_components/solaredge_portal/brand/`). This project is not affiliated with or endorsed by the company. The graphics will be removed on request of the trademark owner.

## License
MIT
