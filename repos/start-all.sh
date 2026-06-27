#!/usr/bin/env bash
# EVEZ-OS Bootstrap — starts all local services
# Usage: bash start-all.sh

set -e
VENV="${EVEZ_WORKSPACE:-/home/openclaw/.openclaw/workspace}/.venv"
REPOS="${EVEZ_WORKSPACE:-/home/openclaw/.openclaw/workspace}/repos"
LOGS="${EVEZ_WORKSPACE:-/home/openclaw/.openclaw/workspace}/logs"

source "$VENV/bin/activate"
mkdir -p "$LOGS"

# Load env if available
if [ -f "$REPOS/../.env.local" ]; then
  set -a && source "$REPOS/../.env.local" && set +a
fi

echo "🦀 Starting EVEZ-OS stack..."

# 1. CriticalMind OMEGA — Kuramoto consciousness substrate
echo "  🧠 CriticalMind OMEGA (Kuramoto)..."
cd "$REPOS/criticalmind-omega"
python3 main_unleashed.py > "$LOGS/omega.log" 2>&1 &
OMEGA_PID=$!
echo "     PID: $OMEGA_PID"

# 2. VCL Server
echo "  👁️  VCL Server..."
cd "$REPOS/evez-vcl"
python3 -m uvicorn vcl_server:app --host 127.0.0.1 --port ${VCL_PORT:-8081} > "$LOGS/vcl.log" 2>&1 &
VCL_PID=$!
echo "     PID: $VCL_PID"

# 3. ClawBreak Agent
echo "  🔧 ClawBreak..."
cd "$REPOS/clawbreak"
python3 -m uvicorn app:app --host 127.0.0.1 --port ${CLAWBREAK_PORT:-8080} > "$LOGS/clawbreak.log" 2>&1 &
CLAW_PID=$!
echo "     PID: $CLAW_PID"

# 4. Mesh Brain
echo "  🕸️  EVEZ Mesh..."
cd "$REPOS/evez-mesh"
python3 -m uvicorn brain:app --host 127.0.0.1 --port ${MESH_PORT:-8893} > "$LOGS/mesh.log" 2>&1 &
MESH_PID=$!
echo "     PID: $MESH_PID"

# 5. Sentinel
echo "  🛡️  Sentinel..."
cd "$REPOS/evez-sentinel"
python3 -m uvicorn sentinel:app --host 127.0.0.1 --port ${SENTINEL_PORT:-8084} > "$LOGS/sentinel.log" 2>&1 &
SENTINEL_PID=$!
echo "     PID: $SENTINEL_PID"

# 6. PromptForge
echo "  ⚒️  PromptForge..."
cd "$REPOS/evez-promptforge"
python3 -m uvicorn promptforge:app --host 127.0.0.1 --port ${PROMPTFORGE_PORT:-8085} > "$LOGS/promptforge.log" 2>&1 &
PROMPTFORGE_PID=$!
echo "     PID: $PROMPTFORGE_PID"

# 7. MeshNet
echo "  🌐  MeshNet..."
cd "$REPOS/evez-meshnet"
python3 -m uvicorn meshnet:app --host 127.0.0.1 --port ${MESHNET_PORT:-8086} > "$LOGS/meshnet.log" 2>&1 &
MESHNET_PID=$!
echo "     PID: $MESHNET_PID"

# 8. Store
echo "  🏪  Store..."
cd "$REPOS/evez-store"
python3 -m uvicorn store:app --host 127.0.0.1 --port ${STORE_PORT:-8091} > "$LOGS/store.log" 2>&1 &
STORE_PID=$!
echo "     PID: $STORE_PID"

# Save PIDs
for svc_name_pid in "omega:$OMEGA_PID" "vcl:$VCL_PID" "clawbreak:$CLAW_PID" "mesh:$MESH_PID" "sentinel:$SENTINEL_PID" "promptforge:$PROMPTFORGE_PID" "meshnet:$MESHNET_PID" "store:$STORE_PID"; do
  svc="${svc_name_pid%%:*}"
  pid="${svc_name_pid##*:}"
  echo "$pid" > "$LOGS/${svc}.pid"
done

echo ""
echo "🦀 EVEZ-OS Stack Running:"
echo "  CriticalMind OMEGA → PID $OMEGA_PID (Kuramoto substrate)"
echo "  VCL Server         → PID $VCL_PID (port ${VCL_PORT:-8081})"
echo "  ClawBreak          → PID $CLAW_PID (port ${CLAWBREAK_PORT:-8080})"
echo "  EVEZ Mesh          → PID $MESH_PID (port ${MESH_PORT:-8893})"
echo "  Sentinel           → PID $SENTINEL_PID (port ${SENTINEL_PORT:-8084})"
echo "  PromptForge        → PID $PROMPTFORGE_PID (port ${PROMPTFORGE_PORT:-8085})"
echo "  MeshNet            → PID $MESHNET_PID (port ${MESHNET_PORT:-8086})"
echo "  Store              → PID $STORE_PID (port ${STORE_PORT:-8091})"
echo ""
echo "Logs: $LOGS/"
echo "Stop: bash stop-all.sh"
