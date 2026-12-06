"""Ręczny test logowania na żywo. Uruchom SAM w swoim terminalu: hasło wpisujesz przez getpass,
nic nie jest zapisywane ani wypisywane (poza statusem kroków i wartością mocy).

    python tests/live_login_check.py <login> <site_id>
"""
import asyncio, getpass, importlib.util, pathlib, sys, types

import aiohttp

root = pathlib.Path(__file__).parent.parent / "custom_components" / "solaredge_portal"
pkg = types.ModuleType("sp"); pkg.__path__ = [str(root)]; sys.modules["sp"] = pkg
def load(n):
    s = importlib.util.spec_from_file_location("sp." + n, root / (n + ".py"))
    m = importlib.util.module_from_spec(s); sys.modules["sp." + n] = m; s.loader.exec_module(m); return m
const, api, parser = load("const"), load("api"), load("parser")


async def main(user: str, site: str) -> None:
    pw = getpass.getpass("Hasło (nie będzie widoczne): ")
    async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar()) as s:
        c = api.SolarEdgePortalClient(s, user, pw)
        try:
            await c.async_login()
            print("LOGOWANIE OK")
            raw = await c.async_get(const.LIVE_POWER_PATH.format(site_id=site))
            print("live-power:", parser.parse_live_power(raw))
        except Exception as err:  # noqa: BLE001
            print("BŁĄD:", type(err).__name__, err)

asyncio.run(main(sys.argv[1], sys.argv[2]))
