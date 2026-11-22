"""Test-suite-wide safety net: no browser context made by a test or tool can reach the PRODUCTION Workers (medieval-ages-stats, medieval-ages-play,
or any *.workers.dev host). `import pw_common` (one line at the top of every script that imports playwright) patches playwright's Browser.new_context /
Browser.new_page / BrowserType.launch_persistent_context (sync and async APIs) so every context it creates starts with an abort route for those hosts.
Playwright runs the LAST registered route first, so a test that mocks a Worker host itself (the telemetry / remote-config / retention / referral / sign-in
tests do: ctx.route(host, handler)) simply takes precedence; only requests nobody mocked are aborted. Blocked URLs are recorded in BLOCKED and
counted at exit. The game also refuses to talk to the Workers under navigator.webdriver (ios/WebGame/notel.js), this is the second layer for old builds
and pages loaded from the live site. Opt out for one run: PW_ALLOW_PROD=1 (never for CI). docs/TELEMETRY_TESTING.md."""
import atexit, os, re, sys

PROD = re.compile(r"^https?://[^/?#]*(\.workers\.dev|medieval-ages-(stats|play)[^/?#]*)(:\d+)?([/?#]|$)", re.I)
BLOCKED = []


def _hit(route):
    BLOCKED.append(route.request.url)
    return route.abort()


def _arm(ctx):
    if os.environ.get("PW_ALLOW_PROD") != "1":
        ctx.route(PROD, _hit)
    return ctx


async def _arm_async(ctx):
    if os.environ.get("PW_ALLOW_PROD") != "1":
        await ctx.route(PROD, _hit)
    return ctx


def _patch_sync():
    try:
        from playwright import sync_api as S
    except Exception:
        return
    if getattr(S.Browser, "_pw_guard", False):
        return
    nc, np_ = S.Browser.new_context, S.Browser.new_page
    S.Browser.new_context = lambda self, *a, **k: _arm(nc(self, *a, **k))
    def new_page(self, *a, **k):
        p = np_(self, *a, **k); _arm(p.context); return p
    S.Browser.new_page = new_page
    lp = S.BrowserType.launch_persistent_context
    S.BrowserType.launch_persistent_context = lambda self, *a, **k: _arm(lp(self, *a, **k))
    S.Browser._pw_guard = True


def _patch_async():
    try:
        from playwright import async_api as A
    except Exception:
        return
    if getattr(A.Browser, "_pw_guard", False):
        return
    nc, np_, lp = A.Browser.new_context, A.Browser.new_page, A.BrowserType.launch_persistent_context
    async def new_context(self, *a, **k): return await _arm_async(await nc(self, *a, **k))
    async def new_page(self, *a, **k):
        p = await np_(self, *a, **k); await _arm_async(p.context); return p
    async def launch_persistent_context(self, *a, **k): return await _arm_async(await lp(self, *a, **k))
    A.Browser.new_context, A.Browser.new_page, A.BrowserType.launch_persistent_context = new_context, new_page, launch_persistent_context
    A.Browser._pw_guard = True


def _report():
    if BLOCKED:
        print(f"pw_common: blocked {len(BLOCKED)} request(s) to production Worker hosts (first: {BLOCKED[0][:90]})", file=sys.stderr)


_patch_sync(); _patch_async(); atexit.register(_report)
