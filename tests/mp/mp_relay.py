"""Starts the mp-worker relay under `wrangler dev --local` (never touches Cloudflare) for the client tests. The relay dir defaults to ../../mp-worker of this checkout
(override: MP_RELAY_DIR). It needs node_modules (wrangler, ws): symlink or npm ci it. Killed by process GROUP (never by name)."""
import os, re, signal, socket, subprocess, tempfile, time, shutil, urllib.request, random
from pathlib import Path

ROOT = Path(os.environ.get("MP_RELAY_DIR") or Path(__file__).resolve().parents[2] / "mp-worker")

def can_bind(port):
    """True when nothing on 127.0.0.1 holds `port` right now. Two soaks picking random ports from the same range used to land on the
       same number and the second wrangler died with `Address already in use (127.0.0.1:18960)`."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try: s.bind(("127.0.0.1", port)); return True
    except OSError: return False
    finally: s.close()

def free_port(lo=18900, hi=19400, tries=60):
    """A random port that is free, with its inspector (`--inspector-port port+1000`) free too."""
    for _ in range(tries):
        p = random.randint(lo, hi)
        if can_bind(p) and can_bind(p + 1000): return p
    raise RuntimeError(f"mp_relay: no port free in {lo}-{hi} (inspector +1000) after {tries} tries")

class Relay:
    def __init__(self, vars=None, port=None):
        self.persist = tempfile.mkdtemp(prefix="mpw-")
        env = dict(os.environ, WRANGLER_SEND_METRICS="false", CLOUDFLARE_API_TOKEN="", CLOUDFLARE_ACCOUNT_ID="", NO_COLOR="1")
        r = subprocess.run(["npx", "wrangler", "d1", "migrations", "apply", "DB", "--local", "--persist-to", self.persist], cwd=ROOT, env=env, capture_output=True, text=True)
        if r.returncode: raise RuntimeError("migrate failed: " + r.stdout + r.stderr)
        allv = {"MP_SECRET": "test-mp-secret-0123456789abcdef", "ADMIN_SECRET": "test-admin-secret-0123456789", "TEST_HOOKS": "1", "MP_DISABLED": "0", "CREATE_PER_MIN_IP": 1000, "JOIN_PER_MIN_IP": 1000, "WS_PER_MIN_IP": 1000, "MAX_ROOMS_PER_DAY": 1000, "ROOMS_PER_IP_DAY": 1000}
        allv.update(vars or {})
        self.p = None
        for attempt in range(3):
            self.port = port or free_port()
            self.log = tempfile.mktemp(prefix="mpw-log-")
            try: self._start(allv, env); break
            except RuntimeError as e:
                self._kill()
                # the bind check above is only a guess (another soak can take the port in between): a real collision gets another one
                if port or attempt == 2 or not re.search(r"Address already in use|trying another port", str(e)): raise
        self.base = f"http://127.0.0.1:{self.port}"

    def _start(self, allv, env):
        args = ["npx", "wrangler", "dev", "--local", "--ip", "127.0.0.1", "--port", str(self.port), "--persist-to", self.persist, "--inspector-port", str(self.port + 1000)]
        for k, v in allv.items(): args += ["--var", f"{k}:{v}"]
        self.p = subprocess.Popen(args, cwd=ROOT, env=env, stdout=open(self.log, "w"), stderr=subprocess.STDOUT, start_new_session=True)
        t0 = time.time()
        while time.time() - t0 < 90:
            txt = Path(self.log).read_text(errors="replace")
            if "Ready on" in txt:
                m = re.search(r"Ready on http://127\.0\.0\.1:(\d+)", txt)
                if m: self.port = int(m.group(1))   # wrangler may have quietly moved off a taken port; the tests must follow it
                return
            if self.p.poll() is not None: raise RuntimeError("wrangler exited: " + txt)
            time.sleep(0.3)
        raise RuntimeError("wrangler start timeout")

    def _kill(self):
        if not self.p: return
        try: os.killpg(self.p.pid, signal.SIGTERM)
        except Exception: pass
        try: self.p.wait(10)
        except Exception:
            try: os.killpg(self.p.pid, signal.SIGKILL)
            except Exception: pass
        self.p = None

    def stop(self):
        self._kill()
        shutil.rmtree(self.persist, ignore_errors=True)

    def __enter__(self): return self
    def __exit__(self, *a): self.stop()
