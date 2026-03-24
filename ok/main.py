"""Start both backend and frontend development servers."""

import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT, "backend")
FRONTEND_DIR = os.path.join(ROOT, "frontend")

PORTS = [8000, 3000]


def free_ports():
    """Kill any processes occupying the required ports."""
    for port in PORTS:
        try:
            result = subprocess.run(
                ["lsof", "-ti", f":{port}"],
                capture_output=True, text=True,
            )
            pids = result.stdout.strip()
            if pids:
                for pid in pids.splitlines():
                    os.kill(int(pid), signal.SIGKILL)
                print(f"Freed port {port} (killed PID {pids.replace(chr(10), ', ')})")
        except Exception:
            pass


def main():
    free_ports()

    procs: list[subprocess.Popen] = []

    try:
        print("Starting backend on http://localhost:8000 ...")
        backend = subprocess.Popen(
            ["uv", "run", "fastapi", "dev", "src/main.py", "--port", "8000"],
            cwd=BACKEND_DIR,
        )
        procs.append(backend)

        print("Starting ARQ worker ...")
        worker = subprocess.Popen(
            ["uv", "run", "arq", "worker.WorkerSettings"],
            cwd=BACKEND_DIR,
        )
        procs.append(worker)

        print("Starting frontend on http://localhost:3000 ...")
        frontend = subprocess.Popen(
            ["pnpm", "dev"],
            cwd=FRONTEND_DIR,
        )
        procs.append(frontend)

        print("\nAll services running. Press Ctrl+C to stop.\n")

        # Wait for either process to exit
        while all(p.poll() is None for p in procs):
            try:
                procs[0].wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass

    except KeyboardInterrupt:
        print("\nShutting down...")

    finally:
        for p in procs:
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
        for p in procs:
            p.wait(timeout=5)

    sys.exit(0)


if __name__ == "__main__":
    main()
