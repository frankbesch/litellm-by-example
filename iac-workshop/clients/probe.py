"""Try to reach a server directly from a team machine, bypassing the gateway. Usage: python probe.py HOST PORT"""
import socket
import sys

host, port = sys.argv[1], int(sys.argv[2])
try:
    socket.create_connection((host, port), timeout=4).close()
    print(f"team machine -> {host}:{port}  CONNECTED (the gateway can be bypassed)")
except socket.gaierror:
    print(f"team machine -> {host}:{port}  UNREACHABLE (name not resolvable on the team network)")
except OSError as e:
    print(f"team machine -> {host}:{port}  UNREACHABLE ({type(e).__name__})")
