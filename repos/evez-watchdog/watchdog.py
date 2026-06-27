#!/usr/bin/env python3
"""
EVEZ Watchdog — Self-Healing Service Monitor
Checks all services every 60s. Auto-restarts dead ones.
The substrate defends itself.
"""
import requests, time, subprocess, json, os, sys, logging, signal
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("watchdog")

# Allow overriding base path via environment (defaults to OpenClaw workspace)
BASE_DIR = os.environ.get("EVEZ_WORKSPACE", "/home/openclaw/.openclaw/workspace")
LOGS_DIR = Path(BASE_DIR) / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

SERVICES = {
    "openclaw-gateway": {
        "url": "http://127.0.0.1:18789/health",
        "systemd": "openclaw-gateway",
    },
    "clawbreak": {
        "url": "http://127.0.0.1:8080/health",
        "port": 8080,
        "cmd": f"cd {BASE_DIR}/repos/clawbreak && {BASE_DIR}/.venv/bin/python3 -m uvicorn app:app --host 127.0.0.1 --port 8080",
    },
    "vcl": {
        "url": "http://127.0.0.1:8081/health",
        "port": 8081,
        "cmd": f"cd {BASE_DIR}/repos/evez-vcl && {BASE_DIR}/.venv/bin/python3 -m uvicorn vcl_server:app --host 127.0.0.1 --port 8081",
    },
    "sentinel": {
        "url": "http://127.0.0.1:8084/health",
        "port": 8084,
        "cmd": f"cd {BASE_DIR}/repos/evez-sentinel && {BASE_DIR}/.venv/bin/python3 -m uvicorn sentinel:app --host 127.0.0.1 --port 8084",
    },
    "promptforge": {
        "url": "http://127.0.0.1:8085/health",
        "port": 8085,
        "cmd": f"cd {BASE_DIR}/repos/evez-promptforge && {BASE_DIR}/.venv/bin/python3 -m uvicorn promptforge:app --host 127.0.0.1 --port 8085",
    },
    "meshnet": {
        "url": "http://127.0.0.1:8086/health",
        "port": 8086,
        "cmd": f"cd {BASE_DIR}/repos/evez-meshnet && {BASE_DIR}/.venv/bin/python3 -m uvicorn meshnet:app --host 127.0.0.1 --port 8086",
    },
    "store": {
        "url": "http://127.0.0.1:8091/health",
        "port": 8091,
        "cmd": f"cd {BASE_DIR}/repos/evez-store && {BASE_DIR}/.venv/bin/python3 -m uvicorn store:app --host 127.0.0.1 --port 8091",
    },
}

SPINE_PATH = LOGS_DIR / "watchdog_spine.jsonl"
RESTART_COOLDOWN = int(os.environ.get("WATCHDOG_COOLDOWN", "300"))
CHECK_INTERVAL = int(os.environ.get("WATCHDOG_INTERVAL", "60"))

last_restart: dict[str, float] = {}
running = True


def handle_signal(signum, frame):
    global running
    log.info("Received shutdown signal, exiting gracefully...")
    running = False


signal.signal(signal.SIGTERM, handle_signal)
signal.signal(signal.SIGINT, handle_signal)


def check_service(name: str, config: dict) -> tuple[bool, float]:
    """Check if a service is healthy. Returns (is_healthy, latency_ms)."""
    try:
        start = time.time()
        r = requests.get(config["url"], timeout=5)
        latency = (time.time() - start) * 1000
        # Only 2xx status codes count as healthy; 401/403 mean auth issues
        if 200 <= r.status_code < 300:
            return True, latency
        log.warning(f"[{name}] unhealthy status {r.status_code}")
        return False, latency
    except requests.ConnectionError:
        log.debug(f"[{name}] connection refused")
        return False, -1
    except requests.Timeout:
        log.debug(f"[{name}] request timed out")
        return False, -1
    except requests.RequestException as e:
        log.debug(f"[{name}] request error: {e}")
        return False, -1


def restart_service(name: str, config: dict) -> bool:
    """Attempt to restart a service. Returns True on success."""
    now = time.time()
    if name in last_restart and now - last_restart[name] < RESTART_COOLDOWN:
        remaining = int(RESTART_COOLDOWN - (now - last_restart[name]))
        log.info(f"[{name}] restart cooldown active ({remaining}s remaining)")
        return False

    port = config.get("port")
    if not port or "cmd" not in config:
        if "systemd" in config:
            try:
                result = subprocess.run(
                    ["systemctl", "restart", config["systemd"]],
                    capture_output=True, text=True, timeout=30,
                )
                if result.returncode == 0:
                    time.sleep(3)
                    ok, _ = check_service(name, config)
                    if ok:
                        last_restart[name] = time.time()
                        log.info(f"[{name}] systemd restart succeeded")
                        return True
                log.error(f"[{name}] systemd restart failed: {result.stderr.strip()}")
            except subprocess.TimeoutExpired:
                log.error(f"[{name}] systemd restart timed out")
            except Exception as e:
                log.error(f"[{name}] systemd restart error: {e}")
            last_restart[name] = time.time()
            return False
        log.error(f"[{name}] no restart method configured")
        return False

    try:
        # Kill any process on the port
        subprocess.run(
            f"fuser -k {port}/tcp 2>/dev/null", shell=True,
            capture_output=True, timeout=5,
        )
        time.sleep(1)

        # Start the service, redirecting output to a log file
        log_file = LOGS_DIR / f"{name}.log"
        fh = open(log_file, "a")
        try:
            subprocess.Popen(
                config["cmd"], shell=True, stdout=fh, stderr=subprocess.STDOUT,
            )
        except Exception:
            fh.close()
            raise

        time.sleep(3)
        ok, _ = check_service(name, config)
        if ok:
            last_restart[name] = time.time()
            log.info(f"[{name}] restart succeeded")
            return True
        else:
            # Don't set last_restart on failure — allow immediate retry next cycle
            log.error(f"[{name}] still unhealthy after restart attempt")
            return False
    except subprocess.TimeoutExpired:
        log.error(f"[{name}] restart subprocess timed out")
        last_restart[name] = time.time()
        return False
    except Exception as e:
        log.error(f"[{name}] restart error: {e}")
        last_restart[name] = time.time()
        return False


def write_spine(name: str, ok: bool, latency: float, restarted: bool):
    """Append a spine record for observability."""
    try:
        record = {
            "ts": datetime.utcnow().isoformat(),
            "service": name,
            "healthy": ok,
            "latency_ms": round(latency, 1),
            "restarted": restarted,
        }
        with open(SPINE_PATH, "a") as f:
            f.write(json.dumps(record) + "\n")
    except Exception as e:
        log.debug(f"spine write failed: {e}")


def run():
    log.info("EVEZ Watchdog started (interval=%ds, cooldown=%ds)", CHECK_INTERVAL, RESTART_COOLDOWN)
    while running:
        for name, config in SERVICES.items():
            ok, latency = check_service(name, config)
            restarted = False
            if not ok:
                log.warning(f"[{name}] DOWN — attempting restart")
                restarted = restart_service(name, config)
                if restarted:
                    log.info(f"[{name}] back online ✓")
                else:
                    log.error(f"[{name}] restart failed ✗")
            else:
                log.info(f"[{name}] OK ({latency:.0f}ms)")
            write_spine(name, ok, latency, restarted)

        # Sleep in short intervals to allow signal handling
        for _ in range(CHECK_INTERVAL):
            if not running:
                break
            time.sleep(1)

    log.info("EVEZ Watchdog stopped")


if __name__ == "__main__":
    run()
