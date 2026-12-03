#!/bin/sh
# launchd 入口：注入本机环境后 exec 常驻进程。
#
# Secret 只从 deploy/coordinator-bot.env 读（已 gitignore、chmod 600），
# 所以 plist 里不出现任何凭证。
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
ENV_FILE="$ROOT/deploy/coordinator-bot.env"

if [ -f "$ENV_FILE" ]; then
    set -a
    # shellcheck disable=SC1090
    . "$ENV_FILE"
    set +a
fi

# 包在 src/ 下，-m coordinator.bot 需要它在 sys.path
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
# macOS 上 framework Python 自带的 CA 包可能缺根证书（企业代理场景）
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/ssl/cert.pem}"
export PYTHONUNBUFFERED=1

cd "$ROOT"
exec "$ROOT/.venv/bin/python" -m coordinator.bot --config "${COORDINATOR_CONFIG:-config.yaml}"
