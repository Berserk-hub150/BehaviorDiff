import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from behaviordiff.cli import differences, endpoint, snapshot, compare, main

class Tests(unittest.TestCase):
    def test_nested(self):
        self.assertEqual(differences({"a":[1,2]},{"a":[1,3]})[0]["path"],"/a/1")
    def test_ignore(self):
        self.assertEqual(differences({"a/b":1},{"a/b":2},["/a~1b"]),[])
    def test_type(self):
        self.assertEqual(differences(True,1)[0]["kind"],"type_changed")
    def test_add_remove(self):
        self.assertEqual({x["kind"] for x in differences({"a":1},{"b":1})},{"added","removed"})
    def test_endpoint(self):
        self.assertEqual(endpoint("http://localhost:8000","/x"),"http://localhost:8000/x")
        with self.assertRaises(ValueError): endpoint("http://localhost","//other.test/x")
    def test_error(self):
        self.assertEqual(compare({"error":"timeout"}, {})["status"],"inconclusive")
    def test_http_and_cli(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path=="/redirect":
                    self.send_response(302); self.send_header("Location","/v1"); self.end_headers(); return
                self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
                self.wfile.write(json.dumps({"value":1 if self.path=="/v1" else 2}).encode())
            def log_message(self,*args): pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        base=f"http://127.0.0.1:{server.server_port}"
        try:
            self.assertEqual(snapshot(base+"/redirect")["status"],302)
            self.assertEqual(compare(snapshot(base+"/v1"),snapshot(base+"/v2"))["status"],"changed")
            with tempfile.TemporaryDirectory() as d:
                out=Path(d)/"report.json"
                self.assertEqual(main([base,base,"--path","/v1","--out",str(out)]),0)
                self.assertEqual(json.loads(out.read_text())["results"][0]["status"],"equal")
        finally:
            server.shutdown(); server.server_close(); thread.join()
