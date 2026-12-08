#!/usr/bin/env python3
"""Audit public AMNAI routes; HTTP reachability is never functional verification.

No shell commands, credentials, external-origin requests, API requests, or mutation
requests. nginx -T dumps are parsed as a source map with contextual include expansion.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import fnmatch
import glob
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import ssl
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
import fcntl

VERSION = "1.0.1"
ORIGIN = "https://amnai.org"
DEFAULT_CONFIG = "/etc/nginx/sites-enabled/amnai-network.conf"
MAX_PROBES = 600
MAX_BODY = 2 * 1024 * 1024
MAX_TOTAL_BODY = 32 * 1024 * 1024
MAX_NODES = 2000
TRUSTED_INCLUDE_SHA256 = {
    "/opt/amnai-kernels-panel/1.0.0/panel-location.conf":
        "55c7ca1ff8789fa15cc2b7614a036de448bb1749def590c4852276717d590ecd",
}
BLOCKED_SEGMENTS = {
    "admin", "auth", "login", "logout", "signin", "sign-in", "signout", "sign-out",
    "oauth", "sso", "token", "tokens", "session", "sessions", "account", "accounts",
    "user", "users", "username", "profile", "profiles", "api", "graphql", "rpc",
    "webhook", "webhooks", "mcp", "internal", "metrics", "debug", ".env", ".git",
    "server-status", "phpmyadmin", "wp-admin", "wp-login.php", "xpanel", "cpanel",
    "terminal", "run", "exec", "execute", "delete", "remove", "reset", "reboot",
    "restart", "start", "stop", "deploy", "trigger", "jobs", "queue", "cron",
    "callback", "command", "commands", "submit", "send", "unsubscribe", "approve",
    "calculate", "compute", "evaluate", "eval", "upload", "download",
}


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def encoded(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


class Word(str):
    pass


def symbol(value, allowed="{};"):
    return type(value) is str and value in allowed


def tokens(text):
    """Small nginx lexer: preserve quoted arguments and ${variables}."""
    out, i = [], 0
    while i < len(text):
        if text[i].isspace(): i += 1; continue
        if text[i] == "#":
            i = text.find("\n", i)
            if i < 0: break
            continue
        if text[i] in "{};": out.append(text[i]); i += 1; continue
        word = []
        while i < len(text) and not text[i].isspace() and text[i] not in "{};#":
            c = text[i]
            if c in "\"'":
                quote = c; i += 1
                while i < len(text) and text[i] != quote:
                    if text[i] == "\\" and i + 1 < len(text):
                        # Escaped regex punctuation must retain its backslash.
                        if text[i+1] in (quote, "\\"):
                            word.append(text[i+1]); i += 2; continue
                    word.append(text[i]); i += 1
                if i == len(text): raise ValueError("unterminated quoted argument")
                i += 1
            elif c == "$" and i + 1 < len(text) and text[i+1] == "{":
                end = text.find("}", i+2)
                if end < 0: raise ValueError("unterminated variable")
                word.append(text[i:end+1]); i = end+1
            elif c == "\\" and i+1 < len(text):
                nxt = text[i+1]
                if nxt.isspace() or nxt in "{};#\"'\\": word.append(nxt)
                else: word.extend(("\\", nxt))
                i += 2
            else: word.append(c); i += 1
        out.append(Word("".join(word)))
    return out


@dataclass
class Directive:
    name: str
    args: list
    children: list | None
    source: str


def parse(text, source="source"):
    ts = tokens(text); index = 0
    def block(nested=False):
        nonlocal index
        result = []
        while index < len(ts):
            if symbol(ts[index], "}"):
                if not nested: raise ValueError("unexpected closing brace")
                index += 1; return result
            words = []
            while index < len(ts) and not symbol(ts[index]):
                words.append(ts[index]); index += 1
            if not words or index >= len(ts) or symbol(ts[index], "}"):
                raise ValueError("incomplete directive")
            end = ts[index]; index += 1
            result.append(Directive(words[0], words[1:], block(True) if end == "{" else None, source))
        if nested: raise ValueError("unclosed block")
        return result
    return block()


def config_glob_matches(path, pattern):
    actual = Path(path).parts
    wanted = Path(pattern).parts
    if len(actual) != len(wanted):
        return False
    return all(
        fnmatch.fnmatchcase(a, w)
        and (not a.startswith(".") or w.startswith("."))
        for a, w in zip(actual, wanted)
    )


class Sources:
    def __init__(self, root, prefix="/etc/nginx", dump=None):
        self.root = os.path.normpath(str(root)); self.prefix = os.path.normpath(str(prefix))
        self.dump = dump; self.raw = {}; self.used = {}; self.notes = []; self.total = 0
        if dump is not None:
            current = None; chunks = {}
            for line in dump.splitlines(keepends=True):
                match = re.match(r"^# configuration file (.+):\s*$", line)
                if match:
                    current = os.path.normpath(match[1]); chunks.setdefault(current, [])
                elif current is not None: chunks[current].append(line)
            if chunks:
                self.raw = {p: "".join(v).encode() for p, v in chunks.items()}
                if self.root not in self.raw:
                    raise ValueError("requested root configuration is absent from the dump")
            else: self.raw[self.root] = dump.encode()

    def exclusion_reason(self, path):
        path = os.path.normpath(path)
        if path in TRUSTED_INCLUDE_SHA256: return None
        try: inside = os.path.commonpath([path, self.prefix]) == self.prefix
        except ValueError: inside = False
        if not inside: return "OUTSIDE_TRUSTED_PREFIX"
        if not (path.endswith(".conf") or path == self.root): return "UNSUPPORTED_EXTENSION"
        return None

    def allowed(self, path):
        return self.exclusion_reason(path) is None

    def load(self, path, stack=()):
        path = os.path.normpath(path)
        source_id = "cfg_" + digest(path.encode())[:16]
        if path in stack:
            self.notes.append({"code": "INCLUDE_CYCLE", "source_id": source_id}); return []
        why = self.exclusion_reason(path)
        if why:
            self.notes.append({"code": "UNTRUSTED_OR_UNSUPPORTED_INCLUDE", "source_id": source_id, "reason": why}); return []
        if len(self.used) >= 128 and path not in self.used:
            self.notes.append({"code": "SOURCE_COUNT_LIMIT", "source_id": source_id}); return []
        if path not in self.used:
            if self.dump is not None:
                content = self.raw.get(path)
                if content is None:
                    self.notes.append({"code": "INCLUDE_MISSING_FROM_DUMP", "source_id": source_id}); return []
            else:
                real = str(Path(path).resolve())
                if path in TRUSTED_INCLUDE_SHA256 and real != path:
                    self.notes.append({"code": "PINNED_INCLUDE_SYMLINK_REJECTED", "source_id": source_id}); return []
                if path not in TRUSTED_INCLUDE_SHA256 and os.path.commonpath([real, self.prefix]) != self.prefix:
                    self.notes.append({"code": "INCLUDE_SYMLINK_OUTSIDE_PREFIX", "source_id": source_id}); return []
                try:
                    with open(path, "rb") as stream: content = stream.read(1024*1024+1)
                except OSError:
                    self.notes.append({"code": "INCLUDE_UNREADABLE", "source_id": source_id}); return []
            if len(content) > 1024*1024 or self.total + len(content) > 8*1024*1024:
                self.notes.append({"code": "SOURCE_BYTES_LIMIT", "source_id": source_id}); return []
            pin = TRUSTED_INCLUDE_SHA256.get(path)
            if pin and digest(content) != pin:
                self.notes.append({"code": "PINNED_INCLUDE_HASH_MISMATCH", "source_id": source_id,
                                   "expected_sha256": pin, "observed_sha256": digest(content)}); return []
            self.raw[path] = content; self.total += len(content)
            self.used[path] = {"source_id": source_id, "sha256": digest(content), "bytes": len(content)}
            if pin: self.used[path]["trust"] = "EXACT_PATH_AND_SHA256"
        nodes = parse(self.raw[path].decode("utf-8", "replace"), source_id)
        def expand(items):
            result = []
            for item in items:
                if item.name == "include":
                    if len(item.args) != 1 or "$" in item.args[0]:
                        self.notes.append({"code": "DYNAMIC_INCLUDE_NOT_EXPANDED", "source_id": item.source}); continue
                    pattern = item.args[0]
                    if not os.path.isabs(pattern): pattern = os.path.join(self.prefix, pattern)
                    pattern = os.path.normpath(pattern)
                    why = self.exclusion_reason(pattern)
                    if why and not (why == "UNSUPPORTED_EXTENSION" and glob.has_magic(pattern)):
                        self.notes.append({"code": "UNTRUSTED_OR_UNSUPPORTED_INCLUDE",
                                           "source_id": "cfg_" + digest(pattern.encode())[:16], "reason": why}); continue
                    matches = sorted(
                        p for p in self.raw if config_glob_matches(p, pattern)
                    ) if self.dump is not None else sorted(glob.glob(pattern))
                    if not matches: self.notes.append({"code": "INCLUDE_PATTERN_HAS_NO_MATCH", "source_id": item.source})
                    for match in matches: result.extend(self.load(match, (*stack, path)))
                else:
                    if item.children is not None: item.children = expand(item.children)
                    result.append(item)
            return result
        return expand(nodes)


def directive_values(nodes, name):
    return [arg for d in nodes if d.name == name for arg in d.args]


def locations(ast):
    servers = []
    def find(items):
        for node in items:
            if node.name == "server" and node.children is not None:
                if "amnai.org" in [x.lower() for x in directive_values(node.children, "server_name")]:
                    servers.append(node)
            elif node.children is not None: find(node.children)
    find(ast)
    routes = []; https_servers = 0
    for number, server in enumerate(servers):
        listens = directive_values(server.children, "listen")
        https = any(re.search(r"(^|:)443$", x) for x in listens)
        https_servers += int(https)
        sid = "srv_" + digest((server.source + str(number)).encode())[:16]
        def collect(items, inherited_internal=False):
            for d in items:
                if d.name == "location" and d.children is not None:
                    args = d.args
                    if not args: continue
                    modifier = args[0] if args[0] in ("=", "^~", "~", "~*") else ""
                    pattern = args[1] if modifier and len(args) > 1 else args[0]
                    kind = "regex" if modifier in ("~", "~*") else "exact" if modifier == "=" else "named" if pattern.startswith("@") else "prefix"
                    json_response = any(x.name == "default_type" and any("json" in a.lower() for a in x.args) for x in d.children)
                    routes.append({"pattern": pattern, "kind": kind, "https_server": https, "json_response": json_response,
                                   "internal": inherited_internal or any(x.name == "internal" for x in d.children),
                                   "source_id": d.source, "server_id": sid})
                    collect(d.children, routes[-1]["internal"])
                elif d.children is not None and d.name not in ("server",): collect(d.children, inherited_internal)
        collect(server.children)
    return routes, {"matching_server_blocks": len(servers), "https_server_blocks": https_servers,
                    "multiple_https_server_blocks": https_servers > 1}


def canonical_path(value, base=ORIGIN + "/"):
    if not isinstance(value, str) or any(ord(c) < 32 or ord(c) == 127 for c in value): return None, "CONTROL_CHARACTER"
    try: parsed = urllib.parse.urlsplit(urllib.parse.urljoin(base, value))
    except ValueError: return None, "INVALID_URL"
    try: port = parsed.port
    except ValueError: return None, "INVALID_PORT"
    if parsed.username is not None or parsed.password is not None: return None, "USERINFO"
    if parsed.scheme != "https" or parsed.hostname != "amnai.org" or port not in (None, 443): return None, "OUTSIDE_FIXED_ORIGIN"
    if parsed.query: return None, "QUERY_EXCLUDED"
    path = parsed.path or "/"
    if not path.startswith("/") or "\\" in path: return None, "INVALID_PATH"
    if re.search(r"%[0-9A-Fa-f]{2}", urllib.parse.unquote(path)):
        return None, "NESTED_PERCENT_ENCODING"
    decoded = path
    for _ in range(3): decoded = urllib.parse.unquote(decoded)
    if any(c in decoded for c in "\\?") or any(ord(c) < 32 or ord(c) == 127 for c in decoded) or "//" in decoded or any(s in (".", "..") for s in decoded.split("/")):
        return None, "ENCODED_OR_AMBIGUOUS_PATH"
    if "@" in decoded: return None, "USERNAME_PATH_EXCLUDED"
    return urllib.parse.quote(urllib.parse.unquote(path), safe="/-._~!$&'()*+,;=:@"), None


def probe_exclusion(path):
    decoded = urllib.parse.unquote(path).lower()
    if any(c in decoded for c in "$:{}*~"): return "PARAMETER_OR_PATTERN"
    segments = [s for s in decoded.split("/") if s]
    if any(s in BLOCKED_SEGMENTS or re.search(r"(^|[-_.])api($|[-_.])", s) or re.fullmatch(r"v\d+", s) for s in segments):
        return "SENSITIVE_API_OR_ACTION_PATH"
    suffix = Path(decoded).suffix
    if suffix and suffix not in (".html", ".htm"): return "NON_HTML_RESOURCE"
    return None


class Links(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.links = []; self.limited = False; self.base_href = None
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "base" and self.base_href is None:
            self.base_href = next((v for k,v in attrs if k.lower() == "href" and v), None)
        if tag.lower() != "a": return
        for key, value in attrs:
            if key.lower() == "href" and value:
                if len(self.links) < 1000: self.links.append(value)
                else: self.limited = True


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None


class ByteBudget:
    def __init__(self): self.remaining = MAX_TOTAL_BODY; self.lock = threading.Lock()
    def reserve(self):
        with self.lock:
            amount = min(MAX_BODY, self.remaining); self.remaining -= amount; return amount
    def release(self, unused):
        with self.lock: self.remaining += unused


def probe(path, budget):
    # Callers and redirects cannot change this origin or supply credentials.
    safe, reason = canonical_path(ORIGIN + path)
    if reason or safe != path or probe_exclusion(path):
        return {"status": "NOT_PROBED", "reason": reason or probe_exclusion(path) or "NONCANONICAL"}, b"", []
    limit = budget.reserve()
    if not limit: return {"status": "NOT_PROBED", "reason": "TOTAL_BODY_LIMIT"}, b"", []
    body = b""; found = []; result = {"status": "NETWORK_ERROR"}
    try:
        opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        request = urllib.request.Request(ORIGIN + path, headers={"User-Agent": "AMNAI-Route-Audit/1.0 (+https://amnai.org)", "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1", "Accept-Encoding": "identity"}, method="GET")
        try: response = opener.open(request, timeout=8)
        except urllib.error.HTTPError as exc: response = exc
        with response:
            code = response.code
            result = {"http_status": code, "status": "HTTP_OK" if 200 <= code < 300 else "HTTP_REDIRECT" if 300 <= code < 400 else "HTTP_PROTECTED" if code in (401,403) else "HTTP_NOT_FOUND" if code == 404 else "HTTP_ERROR",
                      "tls": "CERTIFICATE_VERIFIED", "authentication": "CHALLENGE_OBSERVED" if code == 401 else "ACCESS_DENIED_OBSERVED" if code == 403 else "NOT_RUN"}
            if 300 <= code < 400:
                destination, why = canonical_path(response.headers.get("Location", ""), ORIGIN + path)
                if destination and response.headers.get("Location"): result["redirect_path"] = destination; found.append((destination, "redirect"))
                elif why: result["redirect_excluded"] = why
            if 200 <= code < 300:
                body = response.read(limit)
                limited = len(body) == limit
                result.update({"bytes_read": len(body), "body_truncated": limited,
                               "content_sha256": digest(body), "content_hash_scope": "PREFIX_ONLY" if limited else "COMPLETE_RESPONSE_BODY"})
                ctype = response.headers.get_content_type()
                result["content_type"] = ctype
                encoding = response.headers.get("Content-Encoding", "identity").lower()
                result["content_encoding"] = encoding
                if ctype in ("text/html", "application/xhtml+xml") and encoding in ("", "identity"):
                    parser = Links()
                    try: html = body.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
                    except LookupError: html = body.decode("utf-8", errors="replace"); result["charset_fallback"] = True
                    parser.feed(html)
                    result["html_links_limited"] = parser.limited
                    exclusions = {}
                    link_base = urllib.parse.urljoin(ORIGIN + path, parser.base_href) if parser.base_href else ORIGIN + path
                    for value in parser.links:
                        destination, why = canonical_path(value, link_base)
                        if destination: found.append((destination, "link"))
                        else: exclusions[why] = exclusions.get(why, 0) + 1
                    result["excluded_link_counts"] = exclusions
                elif ctype in ("text/html", "application/xhtml+xml"):
                    result["links_not_parsed"] = "COMPRESSED_BODY"
    except urllib.error.URLError as exc:
        result = {"status": "TLS_ERROR" if isinstance(exc.reason, ssl.SSLError) else "NETWORK_ERROR", "reason": type(exc.reason).__name__}
    except ssl.SSLError:
        result = {"status": "TLS_ERROR", "reason": "SSLError"}
    except (OSError, ValueError, LookupError):
        result = {"status": "NETWORK_ERROR", "reason": "REQUEST_OR_BODY_ERROR"}
    finally: budget.release(limit - len(body))
    return result, body, found


def new_node(path, kind, depth=0):
    return {"id": "route_" + digest(path.encode())[:20], "path": path, "kinds": [kind], "discovery_depth": depth,
            "status": "NOT_PROBED", "reason": "PENDING", "functional_status": "NOT_RUN", "authentication": "NOT_RUN",
            "source_ids": [], "server_ids": [], "configured": kind != "link"}


def changes(previous, nodes, edges):
    before = {n["id"]: n for n in previous.get("nodes", [])}; after = {n["id"]: n for n in nodes}
    changed, regressions, unprobed = [], [], []
    for key in sorted(before.keys() & after.keys()):
        a, b = before[key], after[key]
        fields = [f for f in ("status", "http_status", "content_sha256", "content_hash_scope", "reason") if a.get(f) != b.get(f)]
        if fields: changed.append({"id": key, "fields": fields, "previous_status": a.get("status"), "current_status": b.get("status")})
        if a.get("status") == "HTTP_OK" and b.get("status") in ("HTTP_NOT_FOUND", "HTTP_ERROR", "TLS_ERROR", "NETWORK_ERROR"):
            regressions.append(key)
        if a.get("status") != "NOT_PROBED" and b.get("status") == "NOT_PROBED": unprobed.append(key)
    old_edges = {(e["from"], e["to"], e["type"]) for e in previous.get("edges", [])}
    new_edges = {(e["from"], e["to"], e["type"]) for e in edges}
    return {"baseline_available": bool(previous), "previous_run_id": previous.get("run_id"), "added": sorted(after.keys()-before.keys()),
            "removed": sorted(before.keys()-after.keys()), "changed": changed, "reachability_regressions": regressions,
            "newly_unprobed": unprobed, "edges_added": len(new_edges-old_edges), "edges_removed": len(old_edges-new_edges)}


def immutable_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream: stream.write(data)
    except FileExistsError:
        if path.read_bytes() != data: raise ValueError("immutable content conflict")


def atomic_write(path, data):
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    with temporary.open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


def audit(sources, out, max_probes=MAX_PROBES, no_probe=False):
    if not 1 <= max_probes <= MAX_PROBES:
        raise ValueError(f"max-probes must be 1..{MAX_PROBES}")
    ast = sources.load(sources.root)
    configured, server_info = locations(ast)
    if not configured: raise ValueError("no configured locations found for explicit server_name amnai.org")
    nodes = {}; edges = set(); budget = ByteBudget(); graph_limit = 0
    configured_keys = set(); configured_omitted = 0
    for route in configured:
        pattern = route["pattern"]
        path, why = canonical_path(ORIGIN + pattern) if pattern.startswith("/") else (None, "NON_LITERAL_ROUTE")
        if route["kind"] in ("regex", "named"): path = None; why = "REGEX_OR_NAMED_LOCATION"
        key = path if path is not None else "pattern:" + digest(pattern.encode())
        configured_keys.add(key)
        if key not in nodes and len(nodes) >= MAX_NODES:
            configured_omitted += 1; continue
        if path is None:
            node = nodes.setdefault(key, new_node(key, route["kind"]))
            node["path"] = None
            node["display"] = "موقع مسمّى" if route["kind"] == "named" else pattern[:300] if route["kind"] == "regex" else "مسار مستبعد من النشر والفحص"
            node["reason"] = why
        else:
            node = nodes.setdefault(path, new_node(path, route["kind"]))
            if route["kind"] not in node["kinds"]: node["kinds"].append(route["kind"])
            node["https_occurrence"] = node.get("https_occurrence", False) or route["https_server"]
            node["internal_occurrence"] = node.get("internal_occurrence", False) or route["internal"]
            node["json_response_configured"] = node.get("json_response_configured", False) or route["json_response"]
            node["reason"] = probe_exclusion(path) or ("CONFIGURED_JSON_ENDPOINT" if node["json_response_configured"] else None) or ("INTERNAL_LOCATION" if node["internal_occurrence"] else None) or (None if node["https_occurrence"] else "HTTP_ONLY_CONFIGURATION") or "PENDING"
        for prop, value in (("source_ids", route["source_id"]), ("server_ids", route["server_id"])):
            if value not in node[prop]: node[prop].append(value)
    attempted = 0
    for depth in (0, 1):
        eligible = [n for n in nodes.values() if n.get("reason") == "PENDING" and n["discovery_depth"] == depth]
        eligible.sort(key=lambda n: (n["path"] != "/", n["path"]))
        selected = eligible[:max(0, max_probes-attempted)]
        for node in eligible[len(selected):]: node["reason"] = "REQUEST_COUNT_LIMIT"
        if no_probe:
            for node in selected: node["reason"] = "PRELIMINARY_NO_NETWORK"
            continue
        def work(node): return node["path"], probe(node["path"], budget)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for path, (result, body, found) in pool.map(work, selected):
                node = nodes[path]; attempted += int(result.get("reason") != "TOTAL_BODY_LIMIT")
                node.pop("reason", None); node.update(result)
                if body:
                    ref = "history/blobs/" + digest(body) + ".bin"
                    immutable_write(out / ref, body); node["content_blob"] = ref
                for destination, typ in found:
                    if destination not in nodes:
                        if len(nodes) >= MAX_NODES: graph_limit += 1; continue
                        other = new_node(destination, "link", depth+1)
                        other["reason"] = probe_exclusion(destination) or ("DEPTH_LIMIT" if depth >= 1 else "PENDING")
                        nodes[destination] = other
                    edges.add((node["id"], nodes[destination]["id"], typ))
    for node in nodes.values():
        if node.get("reason") == "PENDING": node["reason"] = "DEPTH_LIMIT"
    entries = sorted(nodes.values(), key=lambda n: n["id"])
    connections = [{"from": a, "to": b, "type": c} for a,b,c in sorted(edges)]
    previous = {}; previous_error = None
    try:
        previous = json.loads((out / "graph.json").read_text())
        if not isinstance(previous, dict): raise ValueError("invalid previous graph")
    except FileNotFoundError: pass
    except (OSError, ValueError): previous = {}; previous_error = "PREVIOUS_SNAPSHOT_UNREADABLE"
    config_nodes = [n for n in entries if n["configured"]]
    counts = {}
    for n in entries: counts[n["status"]] = counts.get(n["status"], 0)+1
    config_probed = sum(n["status"] != "NOT_PROBED" for n in config_nodes)
    run_id = datetime.now(timezone.utc).strftime("route_%Y%m%dT%H%M%S") + "_" + uuid.uuid4().hex[:12]
    for node in entries: node["run_id"] = run_id
    graph = {"schema": "amnai.site-fabric/1", "generator_version": VERSION, "run_id": run_id,
             "observed_at": datetime.now(timezone.utc).isoformat(), "origin": ORIGIN,
             "execution_status": "PRELIMINARY_NO_NETWORK" if no_probe else "EXECUTED", "functional_status": "NOT_RUN",
             "sources": sorted(sources.used.values(), key=lambda x:x["source_id"]), "source_notes": sources.notes,
             "source_mode": "contextual_nginx_dump" if sources.dump is not None else "recursive_config_includes",
             "server_selection": server_info,
             "coverage": {"configured_location_occurrences": len(configured), "configured_unique_nodes": len(configured_keys),
                          "configured_nodes_represented": len(config_nodes), "configured_occurrences_omitted_by_node_limit": configured_omitted,
                          "configured_nodes_probed": config_probed, "configured_coverage_percent": 100*config_probed/len(configured_keys) if configured_keys else 0,
                          "total_nodes": len(entries), "observed_link_nodes": len(entries)-len(config_nodes), "http_requests_attempted": attempted,
                          "functional_not_run": len(entries), "functional_verified": 0, "status_counts": counts,
                          "denominator_includes_regex_named_internal_and_excluded_routes": True},
             "limits": {"fixed_origin": ORIGIN, "methods": ["GET"], "depth": 1, "maximum_requests": max_probes,
                        "workers": 4, "socket_timeout_seconds": 8, "maximum_body_bytes_per_request": MAX_BODY,
                        "maximum_total_body_bytes": MAX_TOTAL_BODY, "body_bytes_retained": MAX_TOTAL_BODY-budget.remaining,
                        "maximum_graph_nodes": MAX_NODES, "links_omitted_by_node_limit": graph_limit,
                        "external_redirects_followed": False, "configuration_discovery_complete": not bool(sources.notes),
                        "scope": "literal configured routes and bounded observed HTML links; unenumerated application paths are outside this denominator"},
             "previous_snapshot_note": previous_error, "nodes": entries, "edges": connections,
             "changes": changes(previous, entries, connections)}
    payload = encoded(graph)
    immutable_write(out / "history" / (run_id + ".json"), payload)
    atomic_write(out / "graph.json", payload)
    return graph, digest(payload)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--nginx-prefix", default="/etc/nginx")
    parser.add_argument("--config-dump", type=Path)
    parser.add_argument("--out", type=Path, default=Path("/var/lib/amnai-site-fabric/public"))
    parser.add_argument("--max-probes", type=int, default=MAX_PROBES,
                        help=f"Total configured-route and depth-1 requests, 1..{MAX_PROBES} (default: {MAX_PROBES})")
    parser.add_argument("--no-probe", action="store_true", help="Synthetic/preliminary parser runs only; every node remains NOT_PROBED")
    args = parser.parse_args(argv)
    if not 1 <= args.max_probes <= MAX_PROBES: parser.error(f"max-probes must be 1..{MAX_PROBES}")
    dump = args.config_dump.read_text() if args.config_dump else None
    sources = Sources(args.config, args.nginx_prefix, dump)
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".audit.lock").open("a") as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise SystemExit("An audit is already active")
        graph, checksum = audit(sources, args.out, args.max_probes, args.no_probe)
        template = Path(__file__).with_name("index.html")
        if template.is_file(): atomic_write(args.out / "index.html", template.read_bytes())
    print(json.dumps({"run_id": graph["run_id"], "status": graph["execution_status"], "sha256": checksum,
                      "coverage": graph["coverage"], "source_notes": graph["source_notes"]}, ensure_ascii=False))


if __name__ == "__main__": main()
