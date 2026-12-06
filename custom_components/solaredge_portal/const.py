"""Constants for SolarEdge Portal (unofficial)."""
from datetime import timedelta

DOMAIN = "solaredge_portal"
PLATFORMS = ["sensor"]

CONF_SITE_ID = "site_id"

BASE_URL = "https://monitoring.solaredge.com"

# Endpointy danych - ZWERYFIKOWANE w przeglądarce (konto residential, 2026-12-05).
# Wystarczają same ciasteczka sesji, dodatkowe nagłówki nie były potrzebne.
LIVE_POWER_PATH = "/services/dashboard/live-power/sites/{site_id}"            # {"currentAcPower": W, "maxAcPower": W}
COMM_PATH = "/services/dashboard/site-details/{site_id}/communication"        # {"connectivityStatus": "ONLINE"}
ALERTS_PATH = "/services/alerts/site/{site_id}/alertTotalCount"               # {"totalAlertsCount": n}
SITES_PATH = "/services/sitelist/searchSites"  # POST {} -> {"page": [{"solarFieldId": id, "name": ...}]}
EQUIPMENT_PATH = "/services/dashboard/v2/site-details/{site_id}/equipment"    # liczba falowników/optymalizatorów
ENERGY_PATH = (
    "/services/dashboard/energy/sites/{site_id}?chart-time-unit={unit}"
    "&start-date={start}&end-date={end}&measurement-types=production&isCniViewer=true"
)  # summary.production [Wh] + chart.measurements[]

# Logowanie: OIDC authorization code + PKCE (AWS Cognito, własna domena). Stały, publiczny
# client_id aplikacji webowej portalu (ten sam, którego używa przeglądarka; nie jest sekretem).
IDP_HOST = "login.solaredge.com"
CLIENT_ID = "ugfnsujd3384sshcjehaphlh3"
REDIRECT_URI = f"{BASE_URL}/mfe/auth/callback"

DEFAULT_SCAN_INTERVAL = timedelta(minutes=5)
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
BACKOFF_BASE = 2  # sekundy: 2, 4, 8
