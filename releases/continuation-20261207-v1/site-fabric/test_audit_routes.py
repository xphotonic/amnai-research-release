"""PRELIMINARY SYNTHETIC TESTS. No VPS8 access or public request occurs here."""
import json
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import audit_routes as m


def synthetic_dump(files):
    return "\n".join("# configuration file " + name + ":\n" + content for name, content in files.items())


def synthetic_routes(count):
    return "server { listen 443; server_name amnai.org; " + " ".join(
        f"location = /page-{i:03d}/ {{ }}" for i in range(count)
    ) + " }"


def synthetic_probe(path, budget):
    fixture = b"PRELIMINARY SYNTHETIC FIXTURE " + path.encode()
    limit = budget.reserve()
    if not limit: return {"status": "NOT_PROBED", "reason": "TOTAL_BODY_LIMIT"}, b"", []
    body = fixture[:limit]
    budget.release(limit - len(body))
    return {"status": "HTTP_OK", "http_status": 200, "fixture": True,
            "content_sha256": m.digest(body)}, body, []


class ParserTests(unittest.TestCase):
    def test_quotes_comments_empty_args_and_variables(self):
        ast = m.parse('server { # ignored }\n proxy_set_header Connection ""; set $x "a;{b}"; set $y ${name}; location = "/quoted" { return 200 "ok # x"; }}')
        children = ast[0].children
        self.assertEqual(children[0].args, ["Connection", ""])
        self.assertEqual(children[1].args, ["$x", "a;{b}"])
        self.assertEqual(children[2].args, ["$y", "${name}"])
        self.assertEqual(children[3].args, ["=", "/quoted"])

    def test_incomplete_config_fails_closed(self):
        for text in ('server { location / { }', 'server { a "x; }', 'server { include x }'):
            with self.assertRaises(ValueError): m.parse(text)

    def test_dump_context_not_flattened_and_unreferenced_server_ignored(self):
        files = {
            "/etc/nginx/nginx.conf": "http { include sites-enabled/*.conf; }",
            "/etc/nginx/sites-enabled/a.conf": "server { listen 443 ssl; server_name amnai.org www.amnai.org; include snippets/shared.conf; location = /target { } }",
            "/etc/nginx/sites-enabled/b.conf": "server { listen 443 ssl; server_name unrelated.example; include snippets/shared.conf; location /decoy { } }",
            "/etc/nginx/snippets/shared.conf": "location ^~ /shared/ { } location ~ \\.php$ { }",
            "/etc/nginx/unreferenced.conf": "server { listen 443; server_name amnai.org; location /unreferenced { } }",
        }
        source = m.Sources("/etc/nginx/nginx.conf", dump=synthetic_dump(files))
        found, info = m.locations(source.load(source.root))
        self.assertEqual({r["pattern"] for r in found}, {"/target", "/shared/", r"\.php$"})
        self.assertEqual(info["matching_server_blocks"], 1)
        self.assertNotIn("/etc/nginx/unreferenced.conf", source.used)
        self.assertEqual(len(source.used), 4)
        self.assertFalse(source.notes)

    def test_include_at_location_scope_does_not_create_foreign_server(self):
        files = {"/etc/nginx/a.conf": "server { listen 443; server_name amnai.org; location /outer/ { include snippets/nested.conf; } }",
                 "/etc/nginx/snippets/nested.conf": "location = /outer/child { }"}
        source = m.Sources("/etc/nginx/a.conf", dump=synthetic_dump(files))
        found, _ = m.locations(source.load(source.root))
        self.assertEqual({r["pattern"] for r in found}, {"/outer/", "/outer/child"})

    def test_dump_include_glob_stays_within_one_directory(self):
        files = {
            "/etc/nginx/a.conf": "server { listen 443 ssl; server_name amnai.org; include snippets/*.conf; }",
            "/etc/nginx/snippets/visible.conf": "location /visible/ { }",
            "/etc/nginx/snippets/nested/ghost.conf": "location /ghost/ { }",
            "/etc/nginx/snippets/.hidden.conf": "location /hidden/ { }",
        }
        source = m.Sources("/etc/nginx/a.conf", dump=synthetic_dump(files))
        found, _ = m.locations(source.load(source.root))
        self.assertEqual({r["pattern"] for r in found}, {"/visible/"})
        self.assertEqual(set(source.used), {
            "/etc/nginx/a.conf", "/etc/nginx/snippets/visible.conf"
        })

    def test_include_cycle_and_untrusted_paths_are_explicit(self):
        files = {"/etc/nginx/a.conf": "include b.conf; include /secrets/file.conf;", "/etc/nginx/b.conf": "include a.conf;"}
        source = m.Sources("/etc/nginx/a.conf", dump=synthetic_dump(files))
        source.load(source.root)
        self.assertIn("INCLUDE_CYCLE", {n["code"] for n in source.notes})
        # No source outside the trusted prefix is ever loaded.
        self.assertFalse(any(not p.startswith("/etc/nginx/") for p in source.used))

    def test_trusted_directory_glob_without_extension_preserves_scope(self):
        files = {"/etc/nginx/a.conf": "include sites-enabled/*;",
                 "/etc/nginx/sites-enabled/site.conf": synthetic_routes(1),
                 "/etc/nginx/sites-enabled/notes.txt": "location /must-not-appear/ { }"}
        source = m.Sources("/etc/nginx/a.conf", dump=synthetic_dump(files))
        routes, _ = m.locations(source.load(source.root))
        self.assertEqual([r["pattern"] for r in routes], ["/page-000/"])
        self.assertEqual(source.notes[0]["reason"], "UNSUPPORTED_EXTENSION")

    def test_exact_pinned_include_adds_three_locations_but_never_api_requests(self):
        # Fixture bytes and pin are synthetic; the production pin is not substituted on VPS8.
        external = "/opt/amnai-kernels-panel/1.0.0/panel-location.conf"
        fixture = "location = /labs/kernels { return 308 /labs/kernels/; } location ^~ /labs/kernels/ { } location = /labs/kernels/api/run { }"
        files = {"/etc/nginx/a.conf": f"server {{ listen 443; server_name amnai.org; include {external}; include /opt/other.conf; include /opt/*/panel-location.conf; }}",
                 "/opt/other.conf": "location /untrusted/ { }", external: fixture}
        with tempfile.TemporaryDirectory() as directory, patch.dict(m.TRUSTED_INCLUDE_SHA256, {external: m.digest(fixture.encode())}, clear=True), patch.object(m, "probe", wraps=synthetic_probe) as worker:
            graph, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump=synthetic_dump(files)), Path(directory))
            self.assertEqual(graph["coverage"]["configured_unique_nodes"], 3)
            self.assertEqual({call.args[0] for call in worker.call_args_list}, {"/labs/kernels", "/labs/kernels/"})
            api = next(n for n in graph["nodes"] if n["path"] == "/labs/kernels/api/run")
            self.assertEqual((api["status"], api["reason"]), ("NOT_PROBED", "SENSITIVE_API_OR_ACTION_PATH"))
            self.assertEqual(sum(s.get("trust") == "EXACT_PATH_AND_SHA256" for s in graph["sources"]), 1)
            self.assertTrue(all(n["reason"] == "OUTSIDE_TRUSTED_PREFIX" for n in graph["source_notes"]))
            self.assertEqual(len(graph["source_notes"]), 2)
            self.assertNotIn("/opt/", json.dumps(graph))

    def test_pinned_file_requires_exact_bytes_and_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); trusted = base / "etc"; trusted.mkdir()
            external = base / "panel-location.conf"
            fixture = b"location /pinned-page/ { }"
            external.write_bytes(fixture)
            main = trusted / "main.conf"
            main.write_text(f"server {{ listen 443; server_name amnai.org; include {external}; }}")
            with patch.dict(m.TRUSTED_INCLUDE_SHA256, {str(external): m.digest(fixture)}, clear=True):
                source = m.Sources(main, trusted)
                routes, _ = m.locations(source.load(source.root))
                self.assertEqual([r["pattern"] for r in routes], ["/pinned-page/"])
                external.write_bytes(fixture + b" location /unexpected/ { }")
                changed = m.Sources(main, trusted)
                routes, _ = m.locations(changed.load(changed.root))
                self.assertEqual(routes, [])
                self.assertEqual(changed.notes[0]["code"], "PINNED_INCLUDE_HASH_MISMATCH")
                self.assertNotIn(str(external), changed.used)
            alias = base / "alias.conf"; alias.symlink_to(external)
            with patch.dict(m.TRUSTED_INCLUDE_SHA256, {str(alias): m.digest(external.read_bytes())}, clear=True):
                source = m.Sources(main, trusted)
                self.assertEqual(source.load(str(alias)), [])
                self.assertEqual(source.notes[0]["code"], "PINNED_INCLUDE_SYMLINK_REJECTED")

    def test_pinned_dump_hash_mismatch_is_not_parsed(self):
        external = "/opt/amnai-kernels-panel/1.0.0/panel-location.conf"
        fixture = "location /expected/ { }"
        files = {"/etc/nginx/a.conf": f"server {{ listen 443; server_name amnai.org; location / {{ }} include {external}; }}",
                 external: fixture + " location /unexpected/ { }"}
        with tempfile.TemporaryDirectory() as directory, patch.dict(m.TRUSTED_INCLUDE_SHA256, {external: m.digest(fixture.encode())}, clear=True):
            graph, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump=synthetic_dump(files)), Path(directory), no_probe=True)
            self.assertEqual([n["path"] for n in graph["nodes"]], ["/"])
            self.assertEqual(graph["source_notes"][0]["code"], "PINNED_INCLUDE_HASH_MISMATCH")
            self.assertFalse(graph["limits"]["configuration_discovery_complete"])

    def test_duplicates_http_https_work_in_both_orders(self):
        http = "server { listen 80; server_name amnai.org; location / { } }"
        https = "server { listen 443 ssl; server_name amnai.org; location / { } }"
        for content in (http + https, https + http):
            with tempfile.TemporaryDirectory() as directory:
                graph, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump=content), Path(directory), no_probe=True)
                self.assertEqual(len(graph["nodes"]), 1)
                self.assertEqual(graph["nodes"][0]["reason"], "PRELIMINARY_NO_NETWORK")
                self.assertEqual(graph["coverage"]["configured_location_occurrences"], 2)

    def test_named_regex_parameter_and_internal_are_unprobed(self):
        content = "server { listen 443; server_name amnai.org; location @backend { } location ~ ^/x/[0-9]+$ { } location /items/$id { } location /hidden/ { internal; location /hidden/child { } } }"
        with tempfile.TemporaryDirectory() as directory:
            graph, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump=content), Path(directory), no_probe=True)
            reasons = {n["reason"] for n in graph["nodes"]}
            self.assertEqual(reasons, {"REGEX_OR_NAMED_LOCATION", "PARAMETER_OR_PATTERN", "INTERNAL_LOCATION"})
            self.assertTrue(all(n["functional_status"] == "NOT_RUN" for n in graph["nodes"]))
            self.assertEqual(graph["coverage"]["configured_unique_nodes"], 5)

    def test_real_file_include_hash_and_public_path_redaction(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.conf").write_text("server { listen 443; server_name amnai.org; include sub.conf; }")
            (root / "sub.conf").write_text("location /proof-arena/ { }")
            source = m.Sources(str(root / "main.conf"), str(root))
            graph, _ = m.audit(source, root / "output", no_probe=True)
            self.assertEqual(len(graph["sources"]), 2)
            self.assertEqual({s["sha256"] for s in graph["sources"]}, {m.digest((root / n).read_bytes()) for n in ("main.conf", "sub.conf")})
            self.assertNotIn(directory, json.dumps(graph))

    def test_explicit_json_location_is_not_probed(self):
        with tempfile.TemporaryDirectory() as directory:
            graph, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump="server { listen 443; server_name amnai.org; location /result { default_type application/json; return 200 '{}'; } }"), Path(directory), no_probe=True)
            self.assertEqual(graph["nodes"][0]["reason"], "CONFIGURED_JSON_ENDPOINT")


class SafetyAndEvidenceTests(unittest.TestCase):
    def test_386_routes_old_200_limit_and_new_600_default(self):
        for limit, expected, limited in ((200, 200, 186), (None, 386, 0)):
            with self.subTest(limit=limit), tempfile.TemporaryDirectory() as directory, patch.object(m, "probe", wraps=synthetic_probe) as worker:
                kwargs = {} if limit is None else {"max_probes": limit}
                graph, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump=synthetic_routes(386)), Path(directory), **kwargs)
                self.assertEqual(worker.call_count, expected)
                self.assertEqual(graph["coverage"]["http_requests_attempted"], expected)
                self.assertEqual(graph["coverage"]["configured_unique_nodes"], 386)
                self.assertEqual(sum(n.get("reason") == "REQUEST_COUNT_LIMIT" for n in graph["nodes"]), limited)
                self.assertEqual(graph["limits"]["maximum_requests"], limit or 600)
                self.assertTrue(all(n["functional_status"] == "NOT_RUN" for n in graph["nodes"]))

    def test_600_is_total_across_configured_routes_and_discovered_links(self):
        def fixture_probe(path, budget):
            result, body, links = synthetic_probe(path, budget)
            if path == "/page-000/":
                links = [(f"/discovered/{i:03d}/", "link") for i in range(20)]
                links += [(p, "link") for p in ("/api/data", "/login", "/admin", "/jobs")]
            elif path.startswith("/discovered/"):
                links = [("/too-deep/", "link")]
            return result, body, links
        with tempfile.TemporaryDirectory() as directory, patch.object(m, "probe", wraps=fixture_probe) as worker:
            graph, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump=synthetic_routes(590)), Path(directory))
            requested = {call.args[0] for call in worker.call_args_list}
            self.assertEqual((worker.call_count, len(requested)), (600, 600))
            self.assertEqual(graph["coverage"]["configured_nodes_probed"], 590)
            self.assertEqual(sum(n.get("reason") == "REQUEST_COUNT_LIMIT" for n in graph["nodes"]), 10)
            self.assertFalse(requested & {"/api/data", "/login", "/admin", "/jobs", "/too-deep/"})
            by_path = {n["path"]: n for n in graph["nodes"]}
            self.assertEqual(by_path["/too-deep/"]["reason"], "DEPTH_LIMIT")
            limits = graph["limits"]
            self.assertEqual((limits["workers"], limits["socket_timeout_seconds"], limits["depth"]), (4, 8, 1))
            self.assertEqual((limits["maximum_body_bytes_per_request"], limits["maximum_total_body_bytes"]), (2*1024*1024, 32*1024*1024))

    def test_request_limits_rejected_before_input_or_network(self):
        for limit in (0, 601):
            with self.subTest(limit=limit), patch.object(m, "Sources", side_effect=AssertionError("input opened")), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc: m.main(["--max-probes", str(limit)])
                self.assertEqual(exc.exception.code, 2)
            with self.assertRaisesRegex(ValueError, "1..600"):
                m.audit(None, Path("/unused"), max_probes=limit)

    def test_cli_default_and_explicit_600_are_accepted_without_network(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(m, "probe", side_effect=AssertionError("network attempted")):
            base = Path(directory); dump = base / "fixture.conf"; dump.write_text(synthetic_routes(386))
            for extra in ([], ["--max-probes", "600"]):
                out = base / ("explicit" if extra else "default")
                with contextlib.redirect_stdout(io.StringIO()):
                    m.main(["--config-dump", str(dump), "--out", str(out), "--no-probe", *extra])
                graph = json.loads((out / "graph.json").read_text())
                self.assertEqual(graph["limits"]["maximum_requests"], 600)
                self.assertEqual(graph["coverage"]["http_requests_attempted"], 0)
                self.assertEqual({n["reason"] for n in graph["nodes"]}, {"PRELIMINARY_NO_NETWORK"})

    def test_nested_percent_encoding_cannot_bypass_api_exclusion(self):
        for value in ("/%2561pi/status/", "/%252fapi/status/", "/%256cogin/", "/%252561pi/status/"):
            with self.subTest(value=value):
                self.assertEqual(m.canonical_path(value), (None, "NESTED_PERCENT_ENCODING"))
        self.assertEqual(m.canonical_path("/proof%2darena/"), ("/proof-arena/", None))
        path, reason = m.canonical_path("/%61pi/status/")
        self.assertIsNone(reason)
        self.assertEqual(m.probe_exclusion(path), "SENSITIVE_API_OR_ACTION_PATH")

    def test_origin_queries_userinfo_and_encoded_paths(self):
        for value in ("https://evil.example/x", "http://amnai.org/x", "https://user@amnai.org/x", "/x?q=1", "/x%3fq=1", "/a/%2e%2e/b", "/@somebody", "https://amnai.org:444/x", "javascript:alert(1)"):
            self.assertIsNone(m.canonical_path(value)[0], value)
        self.assertEqual(m.canonical_path("../other#title", "https://amnai.org/a/page"), ("/other", None))
        self.assertEqual(m.canonical_path("//amnai.org/proof-arena/"), ("/proof-arena/", None))

    def test_api_actions_and_assets_are_not_requested(self):
        for path in ("/api/x", "/nova-api/x", "/login", "/foo/execute", "/v1/data", "/x.json", "/x.png", "/users/person", "/x/$id"):
            self.assertIsNotNone(m.probe_exclusion(path), path)
        for path in ("/", "/proof-arena/adventures/", "/imtithal/", "/some-page.html"):
            self.assertIsNone(m.probe_exclusion(path), path)

    def test_html_parser_records_anchors_only(self):
        parser = m.Links(); parser.feed('<a href="/x">X</a><script src="/execute"></script><form action="/send"></form><a href="https://elsewhere.test">Y</a>')
        self.assertEqual(parser.links, ["/x", "https://elsewhere.test"])

    def test_base_tag_resolution_still_rejects_other_origin(self):
        parser = m.Links(); parser.feed('<base href="https://elsewhere.test/"><a href="relative">X</a><a href="https://amnai.org/allowed">Y</a>')
        self.assertIsNone(m.canonical_path(parser.links[0], parser.base_href)[0])
        self.assertEqual(m.canonical_path(parser.links[1], parser.base_href)[0], "/allowed")

    def test_no_redirect_handler_cannot_follow_external_location(self):
        self.assertIsNone(m.NoRedirect().redirect_request(None, None, 302, "", {}, "https://elsewhere.test"))

    def test_changes_distinguish_regression_from_not_run_and_content(self):
        previous = {"run_id": "old", "nodes": [{"id": "a", "status": "HTTP_OK", "content_sha256": "x"}, {"id": "b", "status": "HTTP_OK"}, {"id": "c", "status": "HTTP_OK", "content_sha256": "x"}], "edges": []}
        current = [{"id": "a", "status": "HTTP_NOT_FOUND"}, {"id": "b", "status": "NOT_PROBED"}, {"id": "c", "status": "HTTP_OK", "content_sha256": "y"}]
        result = m.changes(previous, current, [])
        self.assertEqual(result["reachability_regressions"], ["a"])
        self.assertEqual(result["newly_unprobed"], ["b"])
        self.assertEqual(len(result["changed"]), 3)

    def test_immutable_write_refuses_conflicting_content(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "same.bin"
            m.immutable_write(p, b"first"); m.immutable_write(p, b"first")
            with self.assertRaises(ValueError): m.immutable_write(p, b"second")
            self.assertEqual(p.read_bytes(), b"first")

    def test_synthetic_probe_graph_depth_and_snapshot(self):
        # Synthetic response values are explicitly fixtures, never deployed evidence.
        def fake_probe(path, budget):
            fixture = b"SYNTHETIC TEST FIXTURE " + path.encode()
            links = [("/next", "link"), ("/api/data", "link")] if path == "/" else [("/third", "link")]
            return {"status": "HTTP_OK", "http_status": 200, "content_sha256": m.digest(fixture), "fixture": True}, fixture, links
        source_text = "server { listen 443; server_name amnai.org; location / { } }"
        with tempfile.TemporaryDirectory() as directory, patch.object(m, "probe", fake_probe):
            graph, checksum = m.audit(m.Sources("/etc/nginx/a.conf", dump=source_text), Path(directory))
            by_path = {n["path"]: n for n in graph["nodes"]}
            self.assertEqual(by_path["/third"]["reason"], "DEPTH_LIMIT")
            self.assertEqual(by_path["/api/data"]["reason"], "SENSITIVE_API_OR_ACTION_PATH")
            self.assertEqual(graph["coverage"]["http_requests_attempted"], 2)
            self.assertEqual(m.digest((Path(directory) / "graph.json").read_bytes()), checksum)
            self.assertTrue((Path(directory)/"history"/(graph["run_id"]+".json")).is_file())
            second, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump=source_text), Path(directory))
            self.assertEqual(second["changes"]["previous_run_id"], graph["run_id"])
            self.assertFalse(second["changes"]["changed"])
            self.assertTrue(all(n["functional_status"] == "NOT_RUN" for n in second["nodes"]))

    def test_no_network_run_never_calls_probe(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(m, "probe", side_effect=AssertionError("network attempted")):
            graph, _ = m.audit(m.Sources("/etc/nginx/a.conf", dump="server { listen 443; server_name amnai.org; location / { } }"), Path(directory), no_probe=True)
            self.assertEqual(graph["execution_status"], "PRELIMINARY_NO_NETWORK")
            self.assertEqual(graph["coverage"]["http_requests_attempted"], 0)


if __name__ == "__main__": unittest.main(verbosity=2)
