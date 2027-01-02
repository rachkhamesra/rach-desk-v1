import gzip, importlib.util, json, subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).parent.parent
spec = importlib.util.spec_from_file_location("private_publish", ROOT / "private_site/publish.py"); P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)


def test_worker_refuses_without_login_and_serves_with_it():
    js = """
import w, {keyFor} from './private_site/worker.mjs';
const calls=[]; const body=()=>new ReadableStream({start(c){c.enqueue(new Uint8Array([1]));c.close()}});
const env={SITE:{getWithMetadata:async k=>{calls.push(k);return k==='index.html'||k==='catalysts/index.html'?{value:body(),metadata:{type:'text/html',etag:'W/"a"'}}:{value:null,metadata:null}}}};
const go=async(p,ctx,o)=>{const r=await w.fetch(new Request('https://x.dev'+p,o),env,ctx);return [r.status,r.headers.get('content-encoding'),r.headers.get('cache-control')]};
const out={anon:await go('/',{}),forged:await go('/',{},{headers:{'Cf-Access-Jwt-Assertion':'x','Cf-Access-Authenticated-User-Email':'a@b.c'}}),anonReads:calls.length};
const ok={access:{aud:'a'}};
out.home=await go('/',ok);out.cat=await go('/catalysts/index.html?embed=1',ok);out.dir=keyFor('/catalysts/');out.none=(await go('/nope',ok))[0];out.bad=(await go('/%E0%A4%A',ok))[0];
out.same=(await go('/',ok,{headers:{'If-None-Match':'W/"a"'}}))[0];out.post=(await go('/',ok,{method:'POST'}))[0];
console.log(JSON.stringify(out));"""
    r = subprocess.run(["node", "--input-type=module", "-e", js], cwd=ROOT, capture_output=True, text=True); assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o["anon"][0] == o["forged"][0] == 403 and o["anonReads"] == 0          # the store is not even read
    assert o["home"] == [200, "gzip", "private, no-cache"] and o["cat"][0] == 200 and o["dir"] == "catalysts/index.html"
    assert (o["none"], o["bad"], o["same"], o["post"]) == (404, 404, 304, 405)


def test_pack_keeps_every_file_and_its_type(tmp_path):
    (tmp_path / "catalysts").mkdir(); (tmp_path / "index.html").write_text("<p>a"); (tmp_path / "catalysts/index.html").write_text("b"); (tmp_path / "x.csv").write_text("c")
    got = {k: (gzip.decompress(b), m["type"][:8]) for k, b, m in P.pack(str(tmp_path))}
    assert got == {"index.html": (b"<p>a", "text/htm"), "catalysts/index.html": (b"b", "text/htm"), "x.csv": (b"c", "text/csv")}


def test_an_open_page_fails_the_check():
    assert P.verdict(403)[0] and P.verdict(302, "https://t.cloudflareaccess.com/login")[0]
    assert not P.verdict(200)[0] and not P.verdict(302, "https://elsewhere.com")[0] and not P.verdict(404)[0]


def test_missing_secrets_fail_the_run(monkeypatch):
    for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"): monkeypatch.delenv(k, raising=False)
    with pytest.raises(SystemExit): P.main("nowhere")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "x")
    with pytest.raises(SystemExit): P.main("nowhere")


def test_a_failed_command_is_tried_again(monkeypatch):
    codes = [1, 1, 0]; R = lambda c: type("R", (), {"returncode": c, "stdout": "ok", "stderr": ""})()
    monkeypatch.setattr(P.subprocess, "run", lambda *a, **k: R(codes.pop(0)))
    assert P.run("x", wait=0) == "ok" and codes == []
    codes = [1, 1, 1]
    with pytest.raises(SystemExit): P.run("x", wait=0)


def test_nothing_is_published_to_github_pages():
    y = (ROOT / ".github/workflows/daily.yml").read_text()
    assert "deploy-pages" not in y and "upload-pages-artifact" not in y and "private_site/publish.py" in y
