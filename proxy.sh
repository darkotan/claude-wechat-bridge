#!/bin/bash
# Claude ↔ WeChat Memory Proxy — management script
# Usage: ./proxy.sh {start|stop|restart|status|logs|test}

set -euo pipefail

PROXY_SCRIPT="$(cd "$(dirname "$0")" && pwd)/proxy.py"
PROXY_LOG="/tmp/claude-wechat-proxy.log"
PROXY_PORT=${PROXY_PORT:-18100}
PYTHON=${PYTHON:-python3}

cmd="${1:-help}"
case "$cmd" in
  start)
    if lsof -i ":$PROXY_PORT" 2>/dev/null | grep -q LISTEN; then
      echo "✅ Proxy already running on :$PROXY_PORT"
    else
      nohup "$PYTHON" "$PROXY_SCRIPT" --port "$PROXY_PORT" > "$PROXY_LOG" 2>&1 &
      echo "✅ Proxy started (PID $!) on :$PROXY_PORT"
      sleep 1
    fi
    ;;
  stop)
    pkill -f "proxy.py --port $PROXY_PORT" 2>/dev/null && echo "⛔ Stopped" || echo "ℹ️  Not running"
    ;;
  restart)
    pkill -f "proxy.py --port $PROXY_PORT" 2>/dev/null || true
    sleep 1
    nohup "$PYTHON" "$PROXY_SCRIPT" --port "$PROXY_PORT" > "$PROXY_LOG" 2>&1 &
    echo "✅ Restarted (PID $!) on :$PROXY_PORT"
    sleep 1
    ;;
  status)
    if lsof -i ":$PROXY_PORT" 2>/dev/null | grep -q LISTEN; then
      echo "✅ Proxy is running on :$PROXY_PORT"
      lsof -i ":$PROXY_PORT" 2>/dev/null | grep LISTEN
    else
      echo "❌ Proxy is NOT running"
    fi
    ;;
  logs)
    tail -30 "$PROXY_LOG"
    ;;
  test)
    echo "Testing proxy on :$PROXY_PORT …"
    response=$(curl -s -X POST "http://127.0.0.1:$PROXY_PORT" \
      -H "Content-Type: application/json" \
      -H "Authorization: Bearer test-key" \
      -d '{"model":"dummy","messages":[{"role":"user","content":"ping"}],"max_tokens":1}')
    if echo "$response" | python3 -c "import json,sys; d=json.load(sys.stdin); print('OK:', d.get('error','connected'))" 2>/dev/null; then
      :  # proxy responded
    else
      echo "❌ No response — is the proxy running?"
      exit 1
    fi
    ;;
  *)
    echo "Claude ↔ WeChat Memory Proxy Manager"
    echo ""
    echo "Usage: $0 {start|stop|restart|status|logs|test}"
    echo ""
    echo "Environment variables:"
    echo "  PROXY_PORT   Listen port (default 18100)"
    echo "  PYTHON       Python interpreter (default python3)"
    exit 0
    ;;
esac
