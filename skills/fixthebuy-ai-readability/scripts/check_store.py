#!/usr/bin/env python3
"""FixTheBuy AI readability check for online stores.

Checks whether AI crawlers can read a store's public pages and key facts
(shipping, returns, contact/about/FAQ). Python 3 standard library only.

What it does NOT do:
- It never asks ChatGPT, Claude, Gemini, Perplexity or Meta AI anything.
- It never outputs Visibility or Accuracy scores.
- It never calls any FixTheBuy server or API. The only FixTheBuy reference is a
  normal website link in the report.

Usage:
  python3 check_store.py <store-url> [--json] [--out DIR] [--timeout SECONDS]
"""

import argparse
import shutil
import subprocess
import tempfile
import datetime as _dt
import gzip
import http.client
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import zlib
from html.parser import HTMLParser

VERSION = "0.1.0"
USER_AGENT = "Mozilla/5.0 (compatible; FixTheBuyAIReadabilityCheck/%s; +https://fixthebuy.com)" % VERSION
HANDOFF_URL = "https://fixthebuy.com/?utm_source=claude-skill&utm_medium=skill&utm_campaign=ai-readiness-check"
MAX_BYTES = 6_000_000
MAX_REQUESTS = 45

AI_CRAWLERS = [
    ("GPTBot", "ChatGPT"),
    ("OAI-SearchBot", "ChatGPT search"),
    ("ClaudeBot", "Claude"),
    ("PerplexityBot", "Perplexity"),
    ("Google-Extended", "Gemini (training/grounding token)"),
    ("Meta-ExternalAgent", "Meta AI"),
]

PASS, PROBLEM, UNKNOWN, INFO = "pass", "problem", "could not check", "info"
ICON = {PASS: "PASS", PROBLEM: "PROBLEM", UNKNOWN: "COULD NOT CHECK", INFO: "INFO"}


# ---------------------------------------------------------------- fetching

def _detect_curl_http2():
    exe = shutil.which("curl")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return None
    return exe if "HTTP2" in out else None


CURL_HTTP2 = _detect_curl_http2()


def _curl_get(url, timeout):
    """Fetch with curl over HTTP/2. Returns a result dict like Fetcher, or None."""
    t0 = time.time()
    try:
        with tempfile.TemporaryDirectory() as d:
            body_path = os.path.join(d, "body")
            hdr_path = os.path.join(d, "headers")
            cmd = [CURL_HTTP2, "-sS", "-L", "--http2", "--compressed", "--max-redirs", "8",
                   "--max-time", str(int(max(5, timeout))), "-A", USER_AGENT,
                   "-H", "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8,*/*;q=0.5",
                   "-H", "Accept-Language: en-US,en;q=0.9",
                   "-D", hdr_path, "-o", body_path,
                   "-w", "%{http_code}\n%{url_effective}", "--", url]
            pr = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 10)
            lines = pr.stdout.strip().splitlines()
            if not lines:
                return None
            status = int(lines[0]) if lines[0].isdigit() else 0
            final = lines[1] if len(lines) > 1 else url
            raw = b""
            if os.path.exists(body_path):
                with open(body_path, "rb") as fh:
                    raw = fh.read(MAX_BYTES)
            headers = {}
            if os.path.exists(hdr_path):
                with open(hdr_path, "r", encoding="latin-1") as fh:
                    for line in fh.read().splitlines():
                        if ":" in line:
                            k, v = line.split(":", 1)
                            headers[k.strip().lower()] = v.strip()
            # curl --compressed already decompressed the body
            headers.pop("content-encoding", None)
            if status == 0:
                err = (pr.stderr or "").strip()
                return {"url": url, "final_url": url, "status": None, "headers": {}, "body": "", "partial": False,
                        "redirects": [], "error": _short_err(err) if err else "curl failed", "seconds": round(time.time() - t0, 2)}
            return {"url": url, "final_url": final or url, "status": status, "headers": headers,
                    "body": _decode(raw, headers), "partial": pr.returncode == 18, "redirects": [],
                    "error": None, "seconds": round(time.time() - t0, 2)}
    except Exception:
        return None


class Fetcher:
    def __init__(self, timeout=15.0):
        self.timeout = timeout
        self.count = 0
        self.log = []
        self.ctx = ssl.create_default_context()

    def get(self, url, allow_redirects=True):
        res = self._get_stdlib(url)
        # Some stores refuse Python's HTTP/1.1 requests (for example HTTP 429 on product pages)
        # but answer the same request over HTTP/2. If curl with HTTP/2 is installed, retry once with it.
        retry = (res["status"] in (403, 429, 503) or res["partial"] or
                 (res["status"] is None and res["error"] in ("connection closed by the server", "timed out")))
        if retry and CURL_HTTP2 and url.startswith("http"):
            alt = _curl_get(url, self.timeout)
            self.count += 1
            if alt and alt["status"] is not None and alt["status"] < 400 and not looks_like_challenge(alt):
                alt["via"] = "curl-http2"
                self.log.append({"url": url, "status": alt["status"], "error": None, "seconds": alt["seconds"], "via": "curl-http2"})
                return alt
            if alt and alt["status"] is not None and res["status"] is None:
                return alt
        return res

    def _get_stdlib(self, url):
        """Return dict: url, final_url, status, headers, body (str), error, partial, redirects."""
        res = {"url": url, "final_url": url, "status": None, "headers": {}, "body": "",
               "error": None, "partial": False, "redirects": []}
        if self.count >= MAX_REQUESTS:
            res["error"] = "request limit reached"
            return res
        self.count += 1
        t0 = time.time()
        current = url
        try:
            for _hop in range(8):
                req = urllib.request.Request(current, headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8,*/*;q=0.5",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate",
                })
                try:
                    resp = _OPENER.open(req, timeout=self.timeout)
                    status = resp.status
                    headers = {k.lower(): v for k, v in resp.headers.items()}
                    final = resp.geturl()
                    raw = _read_body(resp, res)
                    resp.close()
                    res["status"] = status
                    res["headers"] = headers
                    res["final_url"] = final
                    res["body"] = _decode(raw, headers)
                    break
                except urllib.error.HTTPError as e:
                    if e.code in (301, 302, 303, 307, 308) and not allow_redirects:
                        res["status"] = e.code
                        break
                    headers = {k.lower(): v for k, v in (e.headers or {}).items()}
                    try:
                        raw = e.read(MAX_BYTES)
                    except Exception:
                        raw = b""
                    res["status"] = e.code
                    res["headers"] = headers
                    res["final_url"] = e.geturl() if hasattr(e, "geturl") else current
                    res["body"] = _decode(raw, headers)
                    break
            else:
                res["error"] = "too many redirects"
        except urllib.error.URLError as e:
            res["error"] = _short_err(e.reason)
        except (socket.timeout, TimeoutError):
            res["error"] = "timed out"
        except (http.client.HTTPException, ConnectionError, ssl.SSLError, OSError) as e:
            res["error"] = _short_err(e)
        except Exception as e:  # never crash on one bad page
            res["error"] = _short_err(e)
        res["seconds"] = round(time.time() - t0, 2)
        self.log.append({"url": url, "status": res["status"], "error": res["error"], "seconds": res["seconds"]})
        return res


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener()


def _short_err(e):
    s = str(e)
    if "CERTIFICATE_VERIFY_FAILED" in s:
        return "TLS certificate could not be verified"
    if "timed out" in s.lower():
        return "timed out"
    if "Name or service not known" in s or "nodename nor servname" in s or "Temporary failure in name" in s:
        return "domain name did not resolve"
    if "EOF occurred" in s or "Connection reset" in s or "Remote end closed" in s:
        return "connection closed by the server"
    return s[:120]


def _read_body(resp, res, attempts=3):
    """Read the body; if the connection drops mid-stream, keep the partial bytes and retry once."""
    raw = b""
    for attempt in range(attempts):
        try:
            return resp.read(MAX_BYTES)
        except http.client.IncompleteRead as e:
            if len(e.partial) > len(raw):
                raw = e.partial
            res["partial"] = True
            break
    return raw


def _inflate(raw, wbits):
    """Decompress; if the stream is cut short, return what could be decompressed."""
    try:
        return zlib.decompress(raw, wbits)
    except zlib.error:
        d = zlib.decompressobj(wbits)
        try:
            return d.decompress(raw)
        except zlib.error:
            return b""


def _decode(raw, headers):
    enc = (headers.get("content-encoding") or "").lower()
    if "gzip" in enc or raw[:2] == b"\x1f\x8b":
        raw = _inflate(raw, 16 + zlib.MAX_WBITS)
    elif "deflate" in enc:
        raw = _inflate(raw, zlib.MAX_WBITS) or _inflate(raw, -zlib.MAX_WBITS)
    charset = "utf-8"
    m = re.search(r"charset=([\w\-]+)", headers.get("content-type", ""), re.I)
    if m:
        charset = m.group(1)
    else:
        m = re.search(rb"<meta[^>]+charset=[\"']?([\w\-]+)", raw[:4000], re.I)
        if m:
            charset = m.group(1).decode("ascii", "ignore")
    try:
        return raw.decode(charset, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


# ---------------------------------------------------------------- HTML parsing

class PageParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self.meta = []          # list of attr dicts
        self.links_rel = []     # <link> attr dicts
        self.anchors = []       # (href, text)
        self._anchor_stack = []
        self.jsonld = []
        self._in_jsonld = False
        self._jsonld_buf = []
        self.text_parts = []
        self._skip_depth = 0
        self.scripts = 0
        self.mount_nodes = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script":
            self.scripts += 1
            if "ld+json" in a.get("type", "").lower():
                self._in_jsonld = True
                self._jsonld_buf = []
        if tag in self.SKIP:
            self._skip_depth += 1
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            self.meta.append(a)
        elif tag == "link":
            self.links_rel.append(a)
        elif tag == "a":
            self._anchor_stack.append([a.get("href", ""), []])
            if a.get("aria-label"):
                self._anchor_stack[-1][1].append(a["aria-label"])
        if a.get("id", "").lower() in {"root", "app", "__next", "__nuxt", "___gatsby"} and not self.text_parts:
            self.mount_nodes += 1

    def handle_endtag(self, tag):
        if tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.jsonld.append("".join(self._jsonld_buf))
        if tag in self.SKIP and self._skip_depth:
            self._skip_depth -= 1
        if tag == "title":
            self._in_title = False
        elif tag == "a" and self._anchor_stack:
            href, parts = self._anchor_stack.pop()
            self.anchors.append((href, " ".join(parts).strip()))

    def handle_data(self, data):
        if self._in_jsonld:
            self._jsonld_buf.append(data)
            return
        if self._in_title:
            self.title += data
        if self._skip_depth:
            return
        if data.strip():
            self.text_parts.append(data.strip())
            if self._anchor_stack:
                self._anchor_stack[-1][1].append(data.strip())

    @property
    def text(self):
        return " ".join(self.text_parts)


def parse_html(body):
    p = PageParser()
    try:
        p.feed(body)
        p.close()
    except Exception:
        pass
    return p


def jsonld_types(blocks):
    """Return (set of @type strings found, number of blocks that failed to parse)."""
    types, bad = set(), 0

    def walk(o):
        if isinstance(o, dict):
            t = o.get("@type")
            if isinstance(t, str):
                types.add(t.split("/")[-1])
            elif isinstance(t, list):
                for x in t:
                    if isinstance(x, str):
                        types.add(x.split("/")[-1])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for b in blocks:
        s = b.strip()
        if not s:
            continue
        try:
            walk(json.loads(s))
            continue
        except Exception:
            pass
        # Some stores emit slightly invalid JSON (trailing commas, HTML comments).
        s2 = re.sub(r"<!--|-->|/\*.*?\*/", "", s, flags=re.S)
        s2 = re.sub(r",\s*([}\]])", r"\1", s2)
        try:
            walk(json.loads(s2))
        except Exception:
            bad += 1
            for m in re.findall(r'"@type"\s*:\s*"([^"]+)"', s):
                types.add(m.split("/")[-1])
    return types, bad


# ---------------------------------------------------------------- helpers

CHALLENGE_MARKERS = [
    "verifying your connection", "cf-chl", "challenge-platform", "just a moment...",
    "attention required! | cloudflare", "px-captcha", "perimeterx", "_incapsula_resource",
    "access denied", "request unsuccessful. incapsula", "enable javascript and cookies to continue",
]


def looks_like_challenge(res):
    if res["headers"].get("cf-mitigated", "").lower() == "challenge":
        return True
    body = res["body"][:20000].lower()
    if res["status"] in (401, 403, 429, 503) and any(m in body for m in CHALLENGE_MARKERS):
        return True
    if res["status"] == 200 and len(body) < 30000 and any(m in body for m in CHALLENGE_MARKERS[:6]):
        return True
    return False


def looks_like_password_page(res):
    path = urllib.parse.urlparse(res["final_url"]).path.rstrip("/")
    return path.endswith("/password") or ("opening soon" in res["body"][:5000].lower() and "password" in res["body"][:20000].lower())


def looks_like_parked(res):
    b = res["body"]
    return len(b) < 1500 and ("/lander" in b or "domain is for sale" in b.lower() or "buy this domain" in b.lower())


def normalize_input(raw):
    raw = raw.strip().strip("<>").strip()
    if not re.match(r"^https?://", raw, re.I):
        raw = "https://" + raw
    u = urllib.parse.urlparse(raw)
    if u.scheme not in ("http", "https") or not u.hostname or "." not in u.hostname:
        raise ValueError("Please give a public store web address, for example https://example-store.com")
    host = u.hostname.lower()
    if host in ("localhost",) or host.endswith(".local") or re.match(r"^\d+\.\d+\.\d+\.\d+$", host):
        raise ValueError("Please give a public store web address, not a local or IP address.")
    return u


def reg_domain(host):
    host = host.lower().split(":")[0]
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in {"co", "com", "org", "net"} and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def same_site(url, base_host):
    h = urllib.parse.urlparse(url).hostname or ""
    return reg_domain(h) == reg_domain(base_host)


FACT_KINDS = {
    "shipping": {
        "label": "Shipping policy",
        "url": re.compile(r"ship|deliver", re.I),
        "text": re.compile(r"\bshipping\b|\bdelivery\b", re.I),
        "content": re.compile(r"ship|deliver", re.I),
        "guesses": ["/policies/shipping-policy", "/shipping", "/shipping-policy", "/shipping-information",
                    "/pages/shipping", "/pages/shipping-policy", "/shipping.html", "/customer-service/shipping"],
    },
    "returns": {
        "label": "Returns / refund policy",
        "url": re.compile(r"return|refund|exchange", re.I),
        "text": re.compile(r"\breturns?\b|\brefunds?\b|\bexchanges?\b", re.I),
        "content": re.compile(r"return|refund|exchange", re.I),
        "guesses": ["/policies/refund-policy", "/returns", "/return-policy", "/refund-policy", "/pages/returns",
                    "/pages/returns-exchanges", "/returns-exchanges", "/returnandexchanges.html"],
    },
    "contact": {
        "label": "Contact, About or FAQ page",
        "url": re.compile(r"contact|about|faq|help|support|customer-service", re.I),
        "text": re.compile(r"\bcontact\b|\babout\b|\bfaqs?\b|\bhelp\b|\bsupport\b|customer service", re.I),
        "content": re.compile(r"contact|about|faq|help|support|question", re.I),
        "guesses": ["/pages/contact", "/contact", "/contact-us", "/pages/about", "/about", "/about-us",
                    "/pages/faq", "/faq", "/faqs"],
    },
}

ASSET_EXT = re.compile(r"\.(css|js|png|jpe?g|gif|svg|webp|ico|pdf|xml|json|zip|mp4|woff2?)(\?|$)", re.I)
SKIP_HREF = re.compile(r"^(mailto:|tel:|javascript:|#|sms:)", re.I)
NOISE_URL = re.compile(r"wp-content|wp-includes|/cdn/|privacy|cookie|terms|product-category|/collections/|"
                       r"returned|add-to-cart|wishlist|/account|/cart|/checkout", re.I)


def find_fact_links(pages, base_host):
    """pages: list of (page_url, PageParser). Returns {kind: [(url, source)]}."""
    found = {k: [] for k in FACT_KINDS}
    for page_url, p in pages:
        for href, text in p.anchors:
            if not href or SKIP_HREF.match(href.strip()):
                continue
            full = urllib.parse.urljoin(page_url, href.strip())
            pu = urllib.parse.urlparse(full)
            if pu.scheme not in ("http", "https") or ASSET_EXT.search(pu.path):
                continue
            full = urllib.parse.urlunparse(pu._replace(fragment=""))
            path_q = pu.path + ("?" + pu.query if pu.query else "")
            for kind, spec in FACT_KINDS.items():
                if NOISE_URL.search(path_q) and not re.search(r"policies/(shipping|refund)", path_q):
                    continue
                text_clean = (text or "").strip()
                if spec["text"].search(text_clean) or ((not text_clean or len(text_clean) > 80) and spec["url"].search(pu.path)):
                    if full not in [u for u, _ in found[kind]]:
                        found[kind].append((full, "linked from " + urllib.parse.urlparse(page_url).path))
    def rank(kind, item):
        url, src = item
        path = urllib.parse.urlparse(url).path.lower()
        r = 0
        if not same_site(url, base_host):
            r += 10
        if src.startswith("linked") and "linked from /" not in src:
            r += 1
        if kind == "shipping" and "policies/shipping-policy" in path:
            r -= 3
        if kind == "returns" and "policies/refund-policy" in path:
            r -= 3
        if kind == "contact" and re.search(r"contact", path):
            r -= 3
        elif kind == "contact" and re.search(r"faq|help", path):
            r -= 2
        if re.search(r"blog|/article|coupon|promo", path):
            r += 4
        return r
    for kind in found:
        found[kind].sort(key=lambda x: rank(kind, x))
    return found


def product_links(page_url, p, base_host):
    out = []
    for href, _ in p.anchors:
        if not href:
            continue
        full = urllib.parse.urljoin(page_url, href.strip())
        pu = urllib.parse.urlparse(full)
        if pu.scheme not in ("http", "https") or not same_site(full, base_host):
            continue
        if re.search(r"/products?/[^/?#]+", pu.path) and "add-to-cart" not in pu.query:
            clean = urllib.parse.urlunparse(pu._replace(query="", fragment=""))
            if clean not in out and not re.search(r"\.(js|css|json)$", pu.path):
                out.append(clean)
    out.sort(key=lambda x: 1 if re.search(r"gift[-_]?card", x, re.I) else 0)
    return out


def xml_locs(body):
    return [html_unescape(x.strip()) for x in re.findall(r"<loc>\s*(.*?)\s*</loc>", body, re.S | re.I)]


def html_unescape(s):
    import html as _h
    return _h.unescape(s.replace("<![CDATA[", "").replace("]]>", "")).strip()


def is_sitemap_body(res):
    b = res["body"].lstrip()[:500].lower()
    return res["status"] == 200 and ("<urlset" in b or "<sitemapindex" in b or "<?xml" in b and "<loc>" in res["body"].lower())


# ---------------------------------------------------------------- robots

def robots_groups(text):
    """Parse robots.txt into groups: list of (agents, rules[(kind, path)])."""
    groups, agents, rules, last_was_agent = [], [], [], False
    sitemaps = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, val = [x.strip() for x in line.split(":", 1)]
        key = key.lower()
        if key == "sitemap":
            sitemaps.append(val)
            continue
        if key == "user-agent":
            if agents and not last_was_agent:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(val.lower())
            last_was_agent = True
        elif key in ("allow", "disallow"):
            if agents:
                rules.append((key, val))
            last_was_agent = False
        else:
            last_was_agent = False
    if agents:
        groups.append((agents, rules))
    return groups, sitemaps


def crawler_rules(groups, token):
    token = token.lower()
    def matches(a):
        # robots.txt product tokens match by case-insensitive prefix (e.g. "googlebot").
        return a != "*" and (a == token or token.startswith(a))
    if any(matches(a) for agents, rules in groups for a in agents):
        merged = []
        for agents, rules in groups:
            if any(matches(a) for a in agents):
                merged.extend(rules)
        return merged, True
    merged = []
    for agents, rules in groups:
        if "*" in agents:
            merged.extend(rules)
    return merged, False


def rule_allows(rules, path):
    rp = urllib.robotparser.RobotFileParser()
    lines = ["User-agent: *"]
    for kind, val in rules:
        lines.append("%s: %s" % (kind.capitalize(), val))
    rp.parse(lines)
    return rp.can_fetch("*", path)


# ---------------------------------------------------------------- main check

def check(store_input, timeout=15.0):
    started = time.time()
    f = Fetcher(timeout)
    notes = []
    checks = []
    u = normalize_input(store_input)
    origin = "%s://%s" % (u.scheme, u.netloc)
    if u.path not in ("", "/"):
        notes.append("The address included a path (%s). The check always starts from the site's home page, %s/."
                     % (u.path, origin))

    def add(cid, name, status, detail, evidence=None):
        checks.append({"id": cid, "check": name, "status": status, "detail": detail, "evidence": evidence or []})

    # ---- homepage
    home = f.get(origin + "/")
    if home["partial"] or (home["status"] == 200 and "</html>" not in home["body"].lower() and len(home["body"]) > 0):
        again = f.get(origin + "/")
        if again["status"] == 200 and len(again["body"]) > len(home["body"]):
            home = again
    final_host = urllib.parse.urlparse(home["final_url"]).hostname or u.hostname
    base = "%s://%s" % (urllib.parse.urlparse(home["final_url"]).scheme or "https", urllib.parse.urlparse(home["final_url"]).netloc or u.netloc)
    store_state = "ok"
    home_ok = home["status"] == 200 and not home["error"]

    if home["error"] and home["status"] is None:
        store_state = "unreachable"
        add("fetch", "Plain fetch of the home page", UNKNOWN,
            "The home page could not be fetched from this machine (%s). This can be a temporary network problem here, "
            "or the store refusing automated requests." % home["error"], [origin + "/"])
    elif looks_like_challenge(home):
        store_state = "challenge"
        add("fetch", "Plain fetch of the home page", PROBLEM,
            "The home page answered HTTP %s with a bot-check or firewall page instead of the store. AI crawlers may be "
            "treated differently, but a plain automated fetch could not read the page." % home["status"], [origin + "/"])
    elif looks_like_password_page(home):
        store_state = "password"
        add("fetch", "Plain fetch of the home page", PROBLEM,
            "The store redirected to a password page, so its public pages and facts are not readable without the password.",
            [home["final_url"]])
    elif looks_like_parked(home):
        store_state = "parked"
        add("fetch", "Plain fetch of the home page", PROBLEM,
            "The address shows a parked-domain or placeholder page, not a store.", [home["final_url"]])
    elif home["status"] in (401, 403, 429):
        store_state = "blocked"
        add("fetch", "Plain fetch of the home page", PROBLEM,
            "The home page refused a plain automated fetch (HTTP %s)." % home["status"], [origin + "/"])
    elif not home_ok:
        store_state = "error"
        add("fetch", "Plain fetch of the home page", PROBLEM,
            "The home page answered HTTP %s." % home["status"], [origin + "/"])
    else:
        detail = "The home page answered HTTP 200 to a plain automated fetch."
        if reg_domain(final_host) != reg_domain(u.hostname):
            detail += " It redirected to %s." % home["final_url"]
            notes.append("The address redirected to a different domain: %s" % home["final_url"])
        if home["partial"]:
            detail += " The response ended early; the part received was checked."
        add("fetch", "Plain fetch of the home page", PASS, detail, [home["final_url"]])

    page_readable = store_state == "ok"
    hp = parse_html(home["body"]) if page_readable else None

    # ---- robots.txt
    robots = f.get(base + "/robots.txt")
    robots_text = ""
    groups, robots_sitemaps = [], []
    robots_state = "missing"
    if robots["status"] == 200 and "<html" not in robots["body"][:500].lower():
        robots_text = robots["body"]
        groups, robots_sitemaps = robots_groups(robots_text)
        robots_state = "found"
    elif robots["status"] in (404, 410):
        robots_state = "missing"
    else:
        robots_state = "error"

    key_paths = {"home page": "/"}

    # platform guess
    platform = "unknown"
    hb = home["body"].lower() if page_readable else ""
    if "cdn.shopify.com" in hb or "shopify.theme" in hb or "shopify-features" in hb:
        platform = "Shopify"
    elif "wp-content/plugins/woocommerce" in hb or "woocommerce-page" in hb or re.search(
            r'<meta[^>]+name=["\']generator["\'][^>]+woocommerce', hb):
        platform = "WooCommerce"
    elif "bigcommerce" in hb:
        platform = "BigCommerce"
    elif "demandware" in hb:
        platform = "Salesforce Commerce Cloud"
    elif re.search(r"mage/cookies|magento_|/static/version\d+/frontend|x-magento", hb):
        platform = "Magento"
    else:
        g = re.search(r'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']+)', home["body"], re.I)
        if g and re.search(r"drupal|wix|squarespace|wordpress|shopware|prestashop", g.group(1), re.I):
            platform = g.group(1).split("(")[0].strip()[:40]

    # ---- product page discovery (needed for rendering and schema checks)
    product_url, product = None, None
    product_confirmed = False
    pp = None
    sitemap_urls = []
    sitemap_found = None
    sitemap_children = []

    candidates = list(robots_sitemaps) + [base + "/sitemap.xml"]
    seen = set()
    sitemap_status_notes = []
    for sm in candidates:
        sm = sm.strip()
        if not sm or sm in seen:
            continue
        seen.add(sm)
        r = f.get(sm)
        if r["body"][:2] == "\x1f\x8b" or sm.endswith(".gz"):
            try:
                r["body"] = gzip.decompress(r["body"].encode("latin-1", "ignore")).decode("utf-8", "replace")
            except Exception:
                pass
        if is_sitemap_body(r):
            sitemap_found = r["final_url"]
            locs = xml_locs(r["body"])
            if "<sitemapindex" in r["body"][:2000].lower():
                sitemap_children = locs
                # prefer product sitemaps, then pages sitemaps
                def child_rank(x):
                    xl = x.lower()
                    if re.search(r"product_cat|product-cat|categor|collection|brand|blog|news|image|video|agentic|giftregistry|optiversal", xl):
                        return 3
                    if "product" in xl:
                        return 0
                    if "page" in xl:
                        return 1
                    return 2
                ordered = [x for x in sorted(locs, key=child_rank) if child_rank(x) < 3] or locs
                for child in ordered[:3]:
                    c = f.get(child)
                    if c["body"][:2] == "\x1f\x8b" or child.endswith(".gz"):
                        try:
                            c["body"] = gzip.decompress(c["body"].encode("latin-1", "ignore")).decode("utf-8", "replace")
                        except Exception:
                            pass
                    if is_sitemap_body(c):
                        sitemap_urls.extend(xml_locs(c["body"]))
            else:
                sitemap_urls.extend(locs)
            sitemap_urls = [x for x in sitemap_urls if not ASSET_EXT.search(urllib.parse.urlparse(x).path)
                            and not re.search(r"(^|//)(assets?|cdn|images?|img)", urllib.parse.urlparse(x).netloc, re.I)]
            break
        else:
            sitemap_status_notes.append("%s -> %s" % (sm, r["status"] if r["status"] else r["error"]))
        if len(seen) >= 4:
            break

    if page_readable:
        def is_productish(x):
            path = urllib.parse.urlparse(x).path
            if re.search(r"gift[-_]?card|/products?/[^/]+/brands?/|/collections?/|/categor|/blog", path, re.I):
                return False
            return bool(re.search(r"/products?/[^/?#]+", path) or re.search(r"/shop/[^/?#]+", path))

        home_prods = [x for x in product_links(home["final_url"], hp, final_host)
                      if not re.search(r"gift[-_]?card", x, re.I)]
        sm_prods = [x for x in sitemap_urls if same_site(x, final_host) and is_productish(x)]
        if not sm_prods:
            # platforms with flat product URLs (e.g. Magento, BigCommerce): use sitemap URLs that are not
            # obvious category, policy, blog or account pages, and confirm by Product markup.
            sm_prods = [x for x in sitemap_urls if same_site(x, final_host)
                        and not ASSET_EXT.search(urllib.parse.urlparse(x).path)
                        and not re.search(r"policy|shipping|return|about|contact|faq|privacy|terms|blog|account|cart|"
                                          r"gift|review|/pages?/|\?|categor|collection|brands?/?$", x, re.I)
                        and urllib.parse.urlparse(x).path.strip("/")]
            sm_prods = sm_prods[len(sm_prods) // 2:] + sm_prods[:len(sm_prods) // 2]  # middle entries are less likely categories
        queue = []
        for x in home_prods[:2] + sm_prods[:6]:
            if x not in queue:
                queue.append(x)
        fallback = None
        tried = 0
        for cand in queue:
            if tried >= 4:
                break
            tried += 1
            r = f.get(cand)
            if r["status"] != 200 or looks_like_challenge(r) or looks_like_password_page(r):
                continue
            cp = parse_html(r["body"])
            types, _bad = jsonld_types(cp.jsonld)
            micro = re.search(r'itemtype=["\']?https?://schema\.org/(Product|ProductGroup)', r["body"], re.I) is not None
            if "Product" in types or "ProductGroup" in types or micro:
                product_url, product, pp = r["final_url"], r, cp
                product_confirmed = True
                break
            if fallback is None and is_productish(r["final_url"]):
                fallback = (r["final_url"], r, cp)
        if not product_url and fallback:
            product_url, product, pp = fallback
        if product_url:
            key_paths["product page"] = urllib.parse.urlparse(product_url).path

    # ---- fact pages
    fact_results = {}
    link_pages = []
    if page_readable:
        link_pages.append((home["final_url"], hp))
        if pp:
            link_pages.append((product_url, pp))
    found_links = find_fact_links(link_pages, final_host) if page_readable else {k: [] for k in FACT_KINDS}

    for kind, spec in FACT_KINDS.items():
        fr = {"label": spec["label"], "status": UNKNOWN, "url": None, "detail": "", "tried": []}
        if not page_readable:
            fr["detail"] = "The home page could not be read, so links to this page could not be collected."
            fact_results[kind] = fr
            continue
        cands = [x for x in found_links[kind]]
        # sitemap pages as extra candidates
        for su in sitemap_urls:
            spath = urllib.parse.urlparse(su).path
            seg_ok = spec["url"].search(spath)
            if kind == "contact":
                seg_ok = re.search(r"(^|[/\\-])(contact|contact-us|contactus|about|about-us|aboutus|faqs?)([/\\.-]|$)", spath, re.I)
            if same_site(su, final_host) and seg_ok \
                    and not NOISE_URL.search(spath) and not re.search(r"/blogs?/|/articles?/", spath, re.I) \
                    and su not in [c for c, _ in cands]:
                cands.append((su, "listed in the sitemap"))
        n_linked = len(cands)
        # Always also try the platform's standard addresses (e.g. Shopify /policies/shipping-policy)
        # after the linked and sitemap candidates, in case those fail to open.
        for g in spec["guesses"]:
            gu = base + g
            if gu not in [c for c, _ in cands]:
                cands.append((gu, "common address tried"))
        guessed = n_linked == 0
        best_problem = None
        unreachable = []
        budget = 6
        for cand, src in cands[:budget]:
            is_guess = src == "common address tried"
            r = f.get(cand)
            fr["tried"].append("%s (%s)" % (cand, r["status"] if r["status"] else r["error"]))
            if r["status"] is None and r["error"]:
                unreachable.append(cand)
                continue
            if r["status"] != 200 or looks_like_challenge(r) or looks_like_password_page(r):
                continue
            cp = parse_html(r["body"])
            text = cp.text
            final_path = urllib.parse.urlparse(r["final_url"]).path.rstrip("/") or "/"
            if is_guess and (final_path == "/" or not spec["content"].search(cp.title + " " + text[:3000])):
                continue  # redirected home or unrelated page
            words = len(text.split())
            offsite = not same_site(r["final_url"], final_host)
            if words < 40:
                best_problem = (r["final_url"], "Found (%s)%s, but the raw HTML has almost no readable text (%d words), "
                                "so the facts are probably loaded by JavaScript or shown as images." % (
                                    src, " on another domain, " + (urllib.parse.urlparse(r["final_url"]).hostname or "")
                                    if offsite else "", words))
                continue
            if not spec["content"].search(text):
                best_problem = (r["final_url"], "found, but the page text does not mention %s." % spec["label"].split()[0].lower())
                continue
            fr.update(status=PASS, url=r["final_url"],
                      detail="Found (%s) and readable as text in the raw HTML (%d words).%s" % (
                          src, words, " It is hosted on another domain." if offsite else ""))
            if offsite:
                fr["status"] = INFO
                fr["detail"] = "Found (%s), but hosted on another domain: %s. It is readable as text (%d words)." % (
                    src, urllib.parse.urlparse(r["final_url"]).hostname, words)
            break
        if fr["status"] == UNKNOWN:
            if best_problem:
                fr.update(status=PROBLEM, url=best_problem[0], detail=best_problem[1])
            elif unreachable and not guessed:
                fr.update(status=UNKNOWN, detail="Links were found, but they could not be fetched from this machine (%s)."
                          % ", ".join(unreachable[:2]))
            elif guessed:
                fr.update(status=PROBLEM, detail="No link to this page was found on the home page%s, and common addresses "
                          "did not lead to one." % (" or product page" if pp else ""))
            else:
                fr.update(status=PROBLEM, detail="Links were found, but none opened as a readable page.")
        fact_results[kind] = fr
        if fr["url"]:
            key_paths[spec["label"].lower()] = urllib.parse.urlparse(fr["url"]).path or "/"

    # ---- check: AI crawlers in robots.txt
    if robots_state == "found":
        rows, blocked = [], []
        for token, who in AI_CRAWLERS:
            rules, named = crawler_rules(groups, token)
            denied = [label for label, path in key_paths.items() if not rule_allows(rules, path)]
            rows.append({"crawler": token, "used_by": who, "own_group": named,
                         "blocked_on": denied})
            if denied:
                blocked.append("%s (%s)" % (token, ", ".join(denied)))
        if blocked:
            add("robots", "robots.txt rules for AI crawlers", PROBLEM,
                "robots.txt asks these AI crawlers not to fetch some key pages: " + "; ".join(blocked) + ".",
                [base + "/robots.txt"])
        else:
            named = [r["crawler"] for r in rows if r["own_group"]]
            d = "robots.txt does not block GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended or Meta-ExternalAgent from the key pages checked (%s)." % ", ".join(key_paths)
            if named:
                d += " Crawlers with their own rules group: " + ", ".join(named) + "."
            add("robots", "robots.txt rules for AI crawlers", PASS, d, [base + "/robots.txt"])
        checks[-1]["crawlers"] = rows
    elif robots_state == "missing":
        add("robots", "robots.txt rules for AI crawlers", PASS,
            "No robots.txt file was found (HTTP %s), so crawlers are allowed by default." % robots["status"],
            [base + "/robots.txt"])
    else:
        add("robots", "robots.txt rules for AI crawlers", UNKNOWN,
            "robots.txt could not be fetched (%s)." % (robots["error"] or ("HTTP %s" % robots["status"])),
            [base + "/robots.txt"])

    # ---- check: HTML readability vs JavaScript-only shell
    if not page_readable:
        add("render", "Page content in the raw HTML (not only loaded by JavaScript)", UNKNOWN,
            "The home page could not be read, so this could not be checked.")
    else:
        hw = len(hp.text.split())
        pw = len(pp.text.split()) if pp else None
        shell = hw < 60 or (hp.scripts >= 3 and hw < 120)
        ev = [home["final_url"]] + ([product_url] if product_url else [])
        parts = ["Home page raw HTML contains about %d words of readable text." % hw]
        if pw is not None:
            parts.append("Product page raw HTML contains about %d words." % pw)
        else:
            parts.append("No product page could be opened for this check.")
        if shell or (pw is not None and pw < 40):
            add("render", "Page content in the raw HTML (not only loaded by JavaScript)", PROBLEM,
                " ".join(parts) + " Little text in the raw HTML suggests key content is added by JavaScript, which some crawlers do not run.", ev)
        elif pw is None:
            add("render", "Page content in the raw HTML (not only loaded by JavaScript)", INFO,
                " ".join(parts), ev)
        else:
            add("render", "Page content in the raw HTML (not only loaded by JavaScript)", PASS,
                " ".join(parts) + " The store's content is present before JavaScript runs.", ev)

    # ---- check: structured data
    if not page_readable:
        add("schema", "Schema.org structured data (JSON-LD)", UNKNOWN, "The home page could not be read, so this could not be checked.")
    else:
        home_types, bad_h = jsonld_types(hp.jsonld)
        prod_types, bad_p = jsonld_types(pp.jsonld) if pp else (set(), 0)
        all_types = home_types | prod_types
        wanted = ["Product", "Organization", "OnlineStore", "Offer", "AggregateOffer", "MerchantReturnPolicy",
                  "OfferShippingDetails", "ShippingDeliveryTime"]
        present = [t for t in wanted if t in all_types]
        micro = "itemtype=\"http://schema.org/product\"" in hb or "itemtype=\"https://schema.org/product\"" in hb \
            or (product is not None and re.search(r"itemtype=[\"']https?://schema\.org/Product", product["body"], re.I) is not None)
        ev = [home["final_url"]] + ([product_url] if product_url else [])
        org_ok = "Organization" in all_types or "OnlineStore" in all_types
        prod_ok = "Product" in all_types or "ProductGroup" in all_types or micro
        offer_ok = "Offer" in all_types or "AggregateOffer" in all_types
        missing = []
        if not prod_ok:
            missing.append("Product")
        if not offer_ok:
            missing.append("Offer")
        if not org_ok:
            missing.append("Organization")
        desc = "Found: %s." % (", ".join(present) if present else "none of the checked types")
        if micro and "Product" not in all_types:
            desc += " Product markup found as microdata."
        if "MerchantReturnPolicy" not in all_types:
            desc += " MerchantReturnPolicy not found."
        if "OfferShippingDetails" not in all_types:
            desc += " OfferShippingDetails not found."
        if bad_h + bad_p:
            desc += " %d JSON-LD block(s) could not be parsed as JSON." % (bad_h + bad_p)
        if not pp:
            desc += " Only the home page was checked because no product page could be opened."
        if prod_ok and offer_ok and org_ok:
            add("schema", "Schema.org structured data (JSON-LD)", PASS, desc, ev)
        elif prod_ok or org_ok or offer_ok:
            add("schema", "Schema.org structured data (JSON-LD)", PROBLEM if (not prod_ok and pp) else INFO,
                desc + " Missing: %s." % ", ".join(missing), ev)
        else:
            add("schema", "Schema.org structured data (JSON-LD)", PROBLEM, desc + " Missing: %s." % ", ".join(missing), ev)
        checks[-1]["types_found"] = sorted(all_types)

    # ---- check: sitemap, canonical, meta
    if store_state == "parked":
        add("index", "Sitemap, canonical tag and meta description", UNKNOWN,
            "The address shows a parked-domain page, so this was not checked.")
    elif not page_readable and not sitemap_found:
        add("index", "Sitemap, canonical tag and meta description", UNKNOWN,
            "The home page was not readable (%s), and no sitemap could be read, so this could not be checked."
            % {"unreachable": "store not reachable", "challenge": "bot-check page", "password": "password page",
               "blocked": "request refused"}.get(store_state, "HTTP error"))
    else:
        issues, oks, ev = [], [], []
        if sitemap_found:
            n = len(sitemap_urls)
            oks.append("Sitemap found at %s%s." % (sitemap_found, " (%d URLs in the parts read)" % n if n else ""))
            ev.append(sitemap_found)
            if robots_state == "found" and not robots_sitemaps:
                issues.append("robots.txt does not list the sitemap.")
        else:
            issues.append("No sitemap found at the usual addresses%s." % (
                " or those listed in robots.txt" if robots_sitemaps else ""))
        if page_readable:
            canon = [l.get("href") for l in hp.links_rel if "canonical" in l.get("rel", "").lower()]
            if canon and canon[0]:
                oks.append("Canonical tag present.")
            else:
                issues.append("No canonical tag on the home page.")
            desc = [m.get("content", "") for m in hp.meta if m.get("name", "").lower() == "description"]
            if desc and desc[0].strip():
                oks.append("Meta description present.")
            else:
                issues.append("No meta description on the home page.")
            robots_meta = " ".join(m.get("content", "") for m in hp.meta
                                   if m.get("name", "").lower() in ("robots", "googlebot")).lower()
            if "noindex" in robots_meta:
                issues.append("The home page has a noindex robots meta tag.")
            if "nosnippet" in robots_meta:
                issues.append("The home page has a nosnippet robots meta tag.")
            if not hp.title.strip():
                issues.append("The home page has no title.")
            ev.append(home["final_url"])
        else:
            issues.append("Canonical tag and meta description could not be checked because the home page was not readable.")
        status = PASS if not issues else PROBLEM
        add("index", "Sitemap, canonical tag and meta description", status, " ".join(oks + issues), ev)

    # ---- fact page checks
    for kind in ("shipping", "returns", "contact"):
        fr = fact_results[kind]
        add("fact_" + kind, fr["label"] + " discoverable and readable", fr["status"], fr["detail"],
            [fr["url"]] if fr["url"] else fr["tried"][:3])

    counts = {PASS: 0, PROBLEM: 0, UNKNOWN: 0, INFO: 0}
    for c in checks:
        counts[c["status"]] += 1

    return {
        "tool": "fixthebuy-ai-readability",
        "version": VERSION,
        "checked_at_utc": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat(),
        "input": store_input,
        "store": base,
        "platform_guess": platform,
        "store_state": store_state,
        "summary": {"pass": counts[PASS], "problem": counts[PROBLEM], "could_not_check": counts[UNKNOWN], "info": counts[INFO]},
        "checks": checks,
        "notes": notes,
        "requests_made": f.count,
        "seconds": round(time.time() - started, 2),
        "scope": "Crawler readability and fact discoverability only. No AI assistant was asked anything. "
                 "This is not a Visibility or Accuracy score.",
        "handoff_url": HANDOFF_URL,
    }


# ---------------------------------------------------------------- output

def to_markdown(r):
    L = []
    L.append("# AI readability check: %s" % (urllib.parse.urlparse(r["store"]).hostname or r["input"]))
    L.append("")
    L.append("Checked %s (UTC). Platform guess: %s. %d requests, %.1f seconds." % (
        r["checked_at_utc"], r["platform_guess"], r["requests_made"], r["seconds"]))
    L.append("")
    s = r["summary"]
    L.append("**Result:** %d pass, %d problem, %d could not check%s." % (
        s["pass"], s["problem"], s["could_not_check"], (", %d info" % s["info"]) if s["info"] else ""))
    L.append("")
    L.append("This check looks at whether AI crawlers can read the store's public pages and key facts. "
             "It does not ask any AI assistant anything, and it is not a Visibility or Accuracy score.")
    L.append("")
    L.append("| Check | Result | What was found |")
    L.append("|---|---|---|")
    for c in r["checks"]:
        detail = c["detail"].replace("|", "\\|")
        if c["evidence"]:
            detail += " Source: " + ", ".join(c["evidence"][:3])
        L.append("| %s | %s | %s |" % (c["check"], ICON[c["status"]], detail))
    robots = next((c for c in r["checks"] if c["id"] == "robots" and c.get("crawlers")), None)
    if robots:
        L.append("")
        L.append("## AI crawlers in robots.txt")
        L.append("")
        L.append("| Crawler | Used by | Own rules group | Blocked on |")
        L.append("|---|---|---|---|")
        for row in robots["crawlers"]:
            L.append("| %s | %s | %s | %s |" % (row["crawler"], row["used_by"], "yes" if row["own_group"] else "no",
                                               ", ".join(row["blocked_on"]) if row["blocked_on"] else "none"))
    if r["notes"]:
        L.append("")
        for n in r["notes"]:
            L.append("- Note: " + n)
    L.append("")
    L.append("## What this check cannot tell you")
    L.append("")
    L.append("Readable pages do not show what AI assistants actually answer. To see what ChatGPT, Claude, Gemini, "
             "Perplexity and Meta AI say about your store, who they name instead, and which facts they get wrong, "
             "get the free report at %s" % HANDOFF_URL)
    L.append("")
    L.append("Enter your store address. Next, we ask for your email and send your free report there. "
             "No account or credit card needed.")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="AI readability check for an online store (local checks only).")
    ap.add_argument("store", help="Store web address, for example https://example-store.com")
    ap.add_argument("--json", action="store_true", help="Print JSON instead of Markdown")
    ap.add_argument("--out", help="Directory to save report.md and report.json")
    ap.add_argument("--timeout", type=float, default=15.0, help="Seconds to wait per request (default 15)")
    a = ap.parse_args(argv)
    try:
        r = check(a.store, a.timeout)
    except ValueError as e:
        print("Error: %s" % e, file=sys.stderr)
        return 2
    md = to_markdown(r)
    js = json.dumps(r, indent=2, ensure_ascii=False)
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        with open(os.path.join(a.out, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(md)
        with open(os.path.join(a.out, "report.json"), "w", encoding="utf-8") as fh:
            fh.write(js + "\n")
    print(js if a.json else md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
