"""Manual live login check. Run it yourself in your terminal: the password is read via getpass,
nothing is stored or printed (except step status and the power reading).

    python tests/live_login_check.py <username> [site_id]

Without site_id it only tests site auto-detection (the way the config flow does it).
"""
import asyncio, getpass, importlib.util, pathlib, sys, types

import aiohttp

root = pathlib.Path(__file__).parent.parent / "custom_components" / "solaredge_portal"
pkg = types.ModuleType("sp"); pkg.__path__ = [str(root)]; sys.modules["sp"] = pkg
def load(n):
    s = importlib.util.spec_from_file_location("sp." + n, root / (n + ".py"))
    m = importlib.util.module_from_spec(s); sys.modules["sp." + n] = m; s.loader.exec_module(m); return m
const, api, parser = load("const"), load("api"), load("parser")


async def main(user: str, site: str | None) -> None:
    pw = getpass.getpass("Password (hidden): ")
    async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar()) as s:
        c = api.SolarEdgePortalClient(s, user, pw)
        try:
            await c.async_login()
            print("LOGIN OK")
            sites = await c.async_list_sites()
            print("detected sites:", sites)
            # same decision as the config flow
            print("config flow would:", "create entry automatically" if len(sites) == 1
                  else "ask to pick a site" if sites else "ask for Site ID manually")
            site = site or (sites[0]["id"] if sites else None)
            if site:
                raw = await c.async_get(const.LIVE_POWER_PATH.format(site_id=site))
                print("live-power:", parser.parse_live_power(raw))
        except Exception as err:  # noqa: BLE001
            print("ERROR:", type(err).__name__, err)

asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
