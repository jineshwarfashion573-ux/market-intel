"""Self-hosted mode: serves the app and collects every N minutes.  python serve.py [--port 8000] [--every 20] [--lan]"""
import argparse, functools, http.server, socket, threading, time, traceback
from pathlib import Path
from collector import run

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8000)
ap.add_argument("--every", type=int, default=20)
ap.add_argument("--lan", action="store_true", help="let phones on your Wi-Fi open it")
a = ap.parse_args()

def loop():
    while True:
        try:
            s = run.run()
            print(f"collected: ok={len(s['ok'])} failed={len(s['failed'])} new={s['new_items']}")
        except Exception:
            traceback.print_exc()
        time.sleep(max(15, a.every) * 60)

threading.Thread(target=loop, daemon=True).start()
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parent / "web"))
print(f"Open http://localhost:{a.port}")
if a.lan:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))      # sends nothing; only picks the Wi-Fi/LAN address
            print(f"\n  ON YOUR PHONES, type this in the browser:   http://{s.getsockname()[0]}:{a.port}\n", flush=True)
        except OSError:
            print("This computer is not connected to a network, so phones cannot reach it.")
http.server.ThreadingHTTPServer(("0.0.0.0" if a.lan else "127.0.0.1", a.port), handler).serve_forever()
