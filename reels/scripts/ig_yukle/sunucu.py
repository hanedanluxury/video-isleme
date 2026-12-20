"""Yalnız 127.0.0.1: /aktar.html?f=<ad> sayfası Reels klasöründeki dosyayı okuyup açan Instagram sekmesine postMessage ile verir."""
import http.server, functools, sys, os
REELS = sys.argv[1]; SAYFA = sys.argv[2]
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = path.split("?")[0]
        if p == "/aktar.html": return SAYFA
        return os.path.join(REELS, os.path.basename(p))
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever()
