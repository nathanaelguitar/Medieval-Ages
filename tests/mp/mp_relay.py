"""Starts the mp-worker relay under `wrangler dev --local` (never touches Cloudflare) for the client tests. The relay dir defaults to ../../mp-worker of this checkout
(override: MP_RELAY_DIR). It needs node_modules (wrangler, ws): symlink or npm ci it. Killed by process GROUP (never by name)."""
import os, signal, subprocess, tempfile, time, shutil, urllib.request, random
from pathlib import Path

ROOT = Path(os.environ.get("MP_RELAY_DIR") or Path(__file__).resolve().parents[2] / "mp-worker")

class Relay:
    def __init__(self, vars=None, port=None):
        self.port = port or random.randint(18900, 19400)
        self.persist = tempfile.mkdtemp(prefix="mpw-")
        env = dict(os.environ, WRANGLER_SEND_METRICS="false", CLOUDFLARE_API_TOKEN="", CLOUDFLARE_ACCOUNT_ID="", NO_COLOR="1")
        r = subprocess.run(["npx", "wrangler", "d1", "migrations", "apply", "DB", "--local", "--persist-to", self.persist], cwd=ROOT, env=env, capture_output=True, text=True)
        if r.returncode: raise RuntimeError("migrate failed: " + r.stdout + r.stderr)
        allv = {"MP_SECRET": "test-mp-secret-0123456789abcdef", "ADMIN_SECRET": "test-admin-secret-0123456789", "TEST_HOOKS": "1", "MP_DISABLED": "0", "CREATE_PER_MIN_IP": 1000, "JOIN_PER_MIN_IP": 1000, "WS_PER_MIN_IP": 1000, "MAX_ROOMS_PER_DAY": 1000, "ROOMS_PER_IP_DAY": 1000}
        allv.update(vars or {})
        args = ["npx", "wrangler", "dev", "--local", "--ip", "127.0.0.1", "--port", str(self.port), "--persist-to", self.persist, "--inspector-port", str(self.port + 1000)]
        for k, v in allv.items(): args += ["--var", f"{k}:{v}"]
        self.log = tempfile.mktemp(prefix="mpw-log-")
        self.p = subprocess.Popen(args, cwd=ROOT, env=env, stdout=open(self.log, "w"), stderr=subprocess.STDOUT, start_new_session=True)
        t0 = time.time()
        while time.time() - t0 < 90:
            if "Ready on" in open(self.log).read(): break
            if self.p.poll() is not None: raise RuntimeError("wrangler exited: " + open(self.log).read())
            time.sleep(0.3)
        else: raise RuntimeError("wrangler start timeout")
        self.base = f"http://127.0.0.1:{self.port}"

    def stop(self):
        try: os.killpg(self.p.pid, signal.SIGTERM)
        except Exception: pass
        try: self.p.wait(10)
        except Exception:
            try: os.killpg(self.p.pid, signal.SIGKILL)
            except Exception: pass
        shutil.rmtree(self.persist, ignore_errors=True)

    def __enter__(self): return self
    def __exit__(self, *a): self.stop()
