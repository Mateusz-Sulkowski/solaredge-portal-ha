"""Constants for SolarEdge Portal (unofficial)."""
from datetime import timedelta

DOMAIN = "solaredge_portal"
PLATFORMS = ["sensor"]

CONF_SITE_ID = "site_id"

BASE_URL = "https://monitoring.solaredge.com"

# Data endpoints - verified in a browser session (residential account, 2026-12-05).
# Session cookies are enough; no extra headers were needed.
LIVE_POWER_PATH = "/services/dashboard/live-power/sites/{site_id}"            # {"currentAcPower": W, "maxAcPower": W}
COMM_PATH = "/services/dashboard/site-details/{site_id}/communication"        # {"connectivityStatus": "ONLINE"}
ALERTS_PATH = "/services/alerts/site/{site_id}/alertTotalCount"               # {"totalAlertsCount": n}
SITES_PATH = "/services/sitelist/searchSites"  # POST {} -> {"page": [{"solarFieldId": id, "name": ...}]}
EQUIPMENT_PATH = "/services/dashboard/v2/site-details/{site_id}/equipment"    # inverter / optimizer counts
ENERGY_PATH = (
    "/services/dashboard/energy/sites/{site_id}?chart-time-unit={unit}"
    "&start-date={start}&end-date={end}&measurement-types=production&isCniViewer=true"
)  # summary.production [Wh] + chart.measurements[]

# Login: OIDC authorization code + PKCE (AWS Cognito, custom domain). Constant, public
# client_id of the portal web app (the same one the browser uses; not a secret).
IDP_HOST = "login.solaredge.com"
CLIENT_ID = "ugfnsujd3384sshcjehaphlh3"
REDIRECT_URI = f"{BASE_URL}/mfe/auth/callback"

DEFAULT_SCAN_INTERVAL = timedelta(minutes=5)
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
BACKOFF_BASE = 2  # seconds: 2, 4, 8
