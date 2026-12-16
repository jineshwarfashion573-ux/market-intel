"""Polite HTTP fetching: robots.txt, conditional GET cache, size cap, per-host delay."""
import gzip, hashlib, json, os, re, ssl, subprocess, time, urllib.error, urllib.request, urllib.robotparser
from pathlib import Path
from urllib.parse import urlsplit

UA = "IndiaMarketIntel/1.0 (personal news reader; +%s)" % os.getenv("CONTACT", "no-contact-set")
MAX_BYTES = 8 * 1024 * 1024
_robots, _last = {}, {}

class Blocked(Exception):
    """robots.txt does not allow this URL."""

def _system_curl(url, timeout):
    """Python on Windows only sees root certificates Windows has already downloaded. Windows' own
    curl fetches missing roots on demand and still verifies the certificate."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")
    r = subprocess.run([exe, "-sSfL", "--compressed", "--proto", "=http,https", "--max-time", str(timeout),
                        "--max-filesize", str(MAX_BYTES), "-A", UA, "--url", url],
                       capture_output=True, timeout=timeout + 5)
    if r.returncode:
        raise OSError(f"curl error {r.returncode}")
    if len(r.stdout) > MAX_BYTES:
        raise ValueError("response larger than 8 MB")
    return r.stdout, {}

def _raw(url, headers=None, timeout=20):
    host = urlsplit(url).netloc
    gap = 6 if "gdeltproject" in host else 1   # GDELT asks for at most 1 request / 5s
    wait = _last.get(host, 0) + gap - time.time()
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*",
                                               "Accept-Encoding": "gzip", **(headers or {})})
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError:
        _last[host] = time.time()       # the gap counts from the answer: GDELT can take 10s+ to reply
        raise
    except urllib.error.URLError as e:
        if os.name == "nt" and isinstance(e.reason, ssl.SSLCertVerificationError):
            return _system_curl(url, timeout)
        raise
    with resp as r:
        data = r.read(MAX_BYTES + 1)
        _last[host] = time.time()
        if r.headers.get("Content-Encoding") == "gzip":
            data = gzip.GzipFile(fileobj=__import__("io").BytesIO(data)).read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("response larger than 8 MB")
        return data, r.headers

def robots_lines(data):
    # urllib.robotparser decodes %2F to "/", which turns "Disallow: /*%2F" into a ban on nearly every path.
    return re.sub("%2[Ff]", "%252F", data.decode("utf-8", "replace")).splitlines()

def allowed(url):
    p = urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(robots_lines(_raw(base + "/robots.txt", timeout=25)[0]))
        except urllib.error.HTTPError as e:
            if e.code >= 500:
                return False
            rp.parse([])            # no robots.txt: nothing is disallowed
        except Exception:
            return False            # cannot read the rules: do not fetch
        _robots[base] = rp
    return _robots[base].can_fetch(UA, url)

def get(url, cache_dir=None, check_robots=True):
    """Return bytes. Uses ETag/Last-Modified so unchanged feeds are not downloaded again."""
    if urlsplit(url).scheme not in ("http", "https"):
        raise ValueError("only http(s) URLs")
    if check_robots and not allowed(url):
        raise Blocked("disallowed by robots.txt, or robots.txt unreachable")
    headers, meta, body = {}, None, None
    if cache_dir:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        key = hashlib.sha1(url.encode()).hexdigest()
        meta, body = Path(cache_dir, key + ".json"), Path(cache_dir, key + ".bin")
        if meta.exists() and body.exists():
            m = json.loads(meta.read_text())
            if m.get("etag"):
                headers["If-None-Match"] = m["etag"]
            if m.get("modified"):
                headers["If-Modified-Since"] = m["modified"]
    try:
        data, h = _raw(url, headers)
    except urllib.error.HTTPError as e:
        if e.code == 304 and body:
            return body.read_bytes()
        raise
    if meta:
        body.write_bytes(data)
        meta.write_text(json.dumps({"etag": h.get("ETag"), "modified": h.get("Last-Modified")}))
    return data
