"""Run inside a private network namespace with only loopback."""

import socketserver, socket, threading, subprocess, sys, select


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        with socket.socket(socket.AF_UNIX) as peer:
            peer.connect("/mnt/relay")
            while True:
                ready, _, _ = select.select([peer, self.request], [], [], 600)
                if not ready:
                    return
                for src in ready:
                    d = src.recv(65536)
                    if not d:
                        return
                    (self.request if src is peer else peer).sendall(d)


with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler) as srv:
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cmd = [s.replace("LOCAL_PORT", str(srv.server_address[1])) for s in sys.argv[1:]]
    sys.exit(subprocess.call(cmd))
