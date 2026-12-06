# SolarEdge Portal (nieoficjalna integracja HA)

*[English version](README.md)*

> **Projekt nieoficjalny.** Nie jest powiązany z firmą SolarEdge ani przez nią wspierany. SolarEdge oraz logo SolarEdge są znakami towarowymi ich właściciela. Integracja korzysta z wewnętrznych endpointów portalu, które mogą się zmienić; używasz jej na własne ryzyko i odpowiedzialność, zgodnie z regulaminem portalu.

Czyta dane z portalu monitoring.solaredge.com po loginie i haśle (dla kont bez klucza API / panelu Admin).

## Instalacja przez HACS
HACS → menu (⋮) → Własne repozytoria → adres tego repo, kategoria *Integracja* → pobierz → restart HA.

## Instalacja ręczna (HA w kontenerze, Odroid C4)
1. Skopiuj `custom_components/solaredge_portal` do `<config>/custom_components/` (katalog zamontowany jako `/config` w kontenerze).
2. Zrestartuj HA (`docker restart homeassistant`).
3. Ustawienia → Urządzenia i usługi → Dodaj integrację → "SolarEdge Portal (unofficial)". Podaj login, hasło, Site ID.

## Logi
Ustawienia → System → Logi, albo `docker logs -f homeassistant | grep solaredge_portal`.
Więcej szczegółów — w `configuration.yaml`:
```yaml
logger:
  logs:
    custom_components.solaredge_portal: debug
```
Hasło nigdy nie trafia do logów.

## Encje
Current power (W), Energy today / yesterday / this month / this year / lifetime (kWh), Site status, Alerts oraz Optimizer count (diagnostyczna). Moc i "Energia dziś" działają w panelu Energia.

## Ograniczenia - WAŻNE
- Nieoficjalne: portal używa wewnętrznych endpointów JSON, które mogą się zmienić bez uprzedzenia.
- **Endpointy danych są zweryfikowane** (`/services/dashboard/...`, patrz `const.py`) na koncie residential; wystarczają im ciasteczka sesji.
- **Logowanie** odtwarza przeglądarkę: OIDC authorization code + PKCE na `login.solaredge.com` (AWS Cognito) -> `/oauth2/token` -> `POST /services/auth/token?legacy=false` (ciasteczka sesji). Kroki GET formularza i `csrf` zweryfikowane; **POST z hasłem i wymiana tokenów nie były jeszcze testowane na żywo** - użyj `python tests/live_login_check.py <login> <site_id>`. Jeśli konto wymaga CAPTCHA/MFA, logowanie samym loginem i hasłem się nie uda. Kolejne logowania używają refresh tokena (hasło nie jest wysyłane ponownie).
- Portal residential nie zwraca mocy na optymalizator, tylko ich liczbę (28).
- Odpytywanie co 5 min; przy wygaśnięciu sesji klient loguje się ponownie, backoff 2/4/8 s.

## Testy
```
pip install pytest
python -m pytest tests
```

## Znaki towarowe
Logo i nazwa SolarEdge są znakami towarowymi SolarEdge Technologies Ltd. i są użyte wyłącznie w celu identyfikacji usługi, z którą integracja współpracuje (`custom_components/solaredge_portal/brand/`). Projekt nie jest powiązany z firmą ani przez nią popierany. Na żądanie właściciela znaku grafiki zostaną usunięte.
