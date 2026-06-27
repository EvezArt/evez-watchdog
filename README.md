# 🦀 EVEZ Watchdog

Self-healing service monitor for the EVEZ-OS ecosystem. Continuously checks all services and auto-restarts dead ones. **The substrate defends itself.**

## How It Works

- Every **60 seconds** (configurable), the watchdog HTTP-pings each service's `/health` endpoint
- If a service is down, it kills the old process and restarts it
- A **cooldown timer** (default 5 min) prevents restart flapping
- All health telemetry is logged to `logs/watchdog_spine.jsonl` for observability

## Monitored Services

| Service | Port | Type |
|---|---|---|
| openclaw-gateway | 18789 | systemd |
| clawbreak | 8080 | uvicorn |
| vcl | 8081 | uvicorn |
| sentinel | 8084 | uvicorn |
| promptforge | 8085 | uvicorn |
| meshnet | 8086 | uvicorn |
| store | 8091 | uvicorn |

## Quick Start

```bash
# Start all services
bash repos/start-all.sh

# Stop all services
bash repos/stop-all.sh

# Run the watchdog
python3 repos/evez-watchdog/watchdog.py
```

## Configuration

Environment variables:

| Variable | Default | Description |
|---|---|---|
| `EVEZ_WORKSPACE` | `/home/openclaw/.openclaw/workspace` | Base directory for repos, logs, venv |
| `WATCHDOG_INTERVAL` | `60` | Seconds between health checks |
| `WATCHDOG_COOLDOWN` | `300` | Seconds between restart attempts per service |

## Health Check Behavior

- Only **2xx HTTP status** codes are considered healthy
- 401/403 (auth errors) are treated as **unhealthy** — the service may be misconfigured
- Connection refused and timeouts are treated as **down**

## Files

```
repos/evez-watchdog/watchdog.py   # Main watchdog process
repos/start-all.sh                # Bootstrap all services
repos/stop-all.sh                 # Graceful stop all services
logs/watchdog_spine.jsonl         # Structured health telemetry
logs/<service>.log                # Per-service stdout/stderr
```

## License

MIT
