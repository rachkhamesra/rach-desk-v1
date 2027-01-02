"""Publish site/ to the private Cloudflare Worker (see README, "Private site")."""
import gzip, hashlib, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "the-daily-tape"
WRANGLER = ["npx", "--yes", "wrangler@4.177.0"]
TYPES = {".html": "text/html; charset=utf-8", ".csv": "text/csv; charset=utf-8"}
LIMIT = 25 * 1024 * 1024                                   # the largest value Workers KV stores


def pack(folder):
    """[(key, gzipped bytes, metadata)] for every file in the built site."""
    out = []
    for root, _, names in os.walk(folder):
        for n in sorted(names):
            path = os.path.join(root, n); raw = open(path, "rb").read(); body = gzip.compress(raw, 9, mtime=0)
            key = os.path.relpath(path, folder).replace(os.sep, "/")
            if len(body) > LIMIT: sys.exit(f"{key} is {len(body) / 1048576:.1f} MiB compressed; the limit is 25")
            out.append((key, body, {"type": TYPES.get(os.path.splitext(n)[1], "application/octet-stream"),
                                    "etag": 'W/"' + hashlib.sha256(raw).hexdigest()[:20] + '"'}))
    return out


def config(kv_id):
    return {"name": NAME, "main": os.path.join(HERE, "worker.mjs"), "compatibility_date": "2026-12-01", "workers_dev": True,
            "preview_urls": False, "kv_namespaces": [{"binding": "SITE", "id": kv_id}]}


def run(*args, tries=3, wait=20):
    """One wrangler command. Retried, because the next scheduled build skips when no market data is new and would not repeat it."""
    for i in range(tries):
        r = subprocess.run([*WRANGLER, *args], capture_output=True, text=True)
        if not r.returncode: break
        if i < tries - 1: time.sleep(wait)
    if r.returncode: sys.exit(f"wrangler {' '.join(args[:3])} failed:\n{(r.stdout + r.stderr)[-3000:]}")
    return r.stdout


def namespace():
    """The id of the KV store, created on the first run."""
    find = lambda: next((x["id"] for x in json.loads(re.search(r"\[.*\]", run("kv", "namespace", "list"), re.S).group(0)) if x["title"] == NAME), None)
    got = find()
    if not got: run("kv", "namespace", "create", NAME); got = find()
    return got or sys.exit("could not create the KV store")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None


def verdict(status, location=""):
    """What an anonymous visitor gets: (is it private, words for the log)."""
    if status in (301, 302, 303, 307) and "cloudflareaccess.com" in location: return True, "login is on: a stranger is sent to the sign-in page"
    if status == 403: return True, "closed to everyone: login is not switched on yet"
    return False, f"unexpected answer {status} to a visitor who is not signed in"


def stranger(url, tries=8, wait=10):
    for i in range(tries):
        try:
            r = urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 daily-tape-check"}), timeout=30)
            got = verdict(r.status)
            return got                                     # an open page is never retried away
        except urllib.error.HTTPError as e: got = verdict(e.code, e.headers.get("Location") or "")
        except OSError as e: got = (None, f"published, but the address did not answer ({type(e).__name__}), so the login was not checked")
        if got[0]: return got
        if i < tries - 1: time.sleep(wait)                 # a new address takes a minute to appear
    return got


def main(folder):
    have = [bool(os.environ.get(k)) for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")]
    if not all(have): sys.exit("Nothing published: the CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID secrets are both needed.")
    files = pack(folder)
    if "index.html" not in [f[0] for f in files]: sys.exit("no index.html to publish")
    with tempfile.TemporaryDirectory() as tmp:
        kv = namespace(); cfg = os.path.join(tmp, "wrangler.json"); json.dump(config(kv), open(cfg, "w"))
        found = re.search(r"https://\S+\.workers\.dev", run("deploy", "--config", cfg))   # the guard goes up before any file
        if not found: sys.exit("deployed, but no workers.dev address came back")
        for key, body, meta in files:
            f = os.path.join(tmp, "body"); open(f, "wb").write(body)
            run("kv", "key", "put", key, "--path", f, "--metadata", json.dumps(meta), "--namespace-id", kv, "--remote")
            print(f"  {key}: {len(body) / 1e6:.1f} MB")
    ok, words = stranger(found.group(0))
    print("Private site:", words)
    if ok is False: sys.exit(1)                            # None: a new address can take a while to answer


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "site"))
