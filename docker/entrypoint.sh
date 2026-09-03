#!/usr/bin/env bash
set -euo pipefail

ZAPRET_DIR="${ZAPRET_DIR:-/opt/zapret-linux}"
ZAPRET_ENABLE="${ZAPRET_ENABLE:-1}"
ZAPRET_STRATEGY="${ZAPRET_STRATEGY:-alt11}"
ZAPRET_INTERFACE="${ZAPRET_INTERFACE:-any}"
ZAPRET_FIREWALL="${ZAPRET_FIREWALL:-nftables}"

ZAPRET_PID=""
BOT_PID=""

zapret_wanted() {
    case "${ZAPRET_ENABLE,,}" in
        1|true|yes|on) return 0 ;;
        *) return 1 ;;
    esac
}

cleanup() {
    trap - EXIT INT TERM
    if [[ -n "${BOT_PID}" ]] && kill -0 "${BOT_PID}" 2>/dev/null; then
        kill "${BOT_PID}" 2>/dev/null || true
        wait "${BOT_PID}" 2>/dev/null || true
    fi
    if [[ -n "${ZAPRET_PID}" ]] && kill -0 "${ZAPRET_PID}" 2>/dev/null; then
        kill "${ZAPRET_PID}" 2>/dev/null || true
        wait "${ZAPRET_PID}" 2>/dev/null || true
    fi
    if zapret_wanted && [[ -x "${ZAPRET_DIR}/service.sh" ]]; then
        "${ZAPRET_DIR}/service.sh" kill >/dev/null 2>&1 || true
    fi
}

trap cleanup EXIT INT TERM

start_zapret() {
    if [[ ! -x "${ZAPRET_DIR}/service.sh" ]]; then
        echo "zapret: не найден ${ZAPRET_DIR}/service.sh" >&2
        exit 1
    fi
    if [[ ! -x "${ZAPRET_DIR}/nfqws" ]]; then
        echo "zapret: бинарник nfqws не собран. Пересоберите образ." >&2
        exit 1
    fi
    if ! command -v nft >/dev/null 2>&1; then
        echo "zapret: в образе нет nftables" >&2
        exit 1
    fi
    if ! nft list tables >/dev/null 2>&1; then
        echo "zapret: нет доступа к nftables. Контейнеру нужны NET_ADMIN/NET_RAW" >&2
        echo "zapret: если не поможет — в docker-compose включите privileged: true" >&2
        exit 1
    fi

    echo "zapret: стратегия=${ZAPRET_STRATEGY} interface=${ZAPRET_INTERFACE} firewall=${ZAPRET_FIREWALL}"
    # rename_bat.sh ищет zapret-latest относительно cwd, не относительно своего пути
    (cd "${ZAPRET_DIR}" && ./src/rename_bat.sh)

    timeout 30 "${ZAPRET_DIR}/service.sh" config set \
        "${ZAPRET_STRATEGY}" \
        "${ZAPRET_INTERFACE}" \
        -n \
        --firewall-backend "${ZAPRET_FIREWALL}"

    "${ZAPRET_DIR}/service.sh" run --config "${ZAPRET_DIR}/conf.env" &
    ZAPRET_PID=$!

    local i
    for i in $(seq 1 40); do
        if pgrep -f nfqws >/dev/null 2>&1; then
            echo "zapret: nfqws запущен"
            return 0
        fi
        if ! kill -0 "${ZAPRET_PID}" 2>/dev/null; then
            break
        fi
        sleep 0.25
    done

    echo "zapret: nfqws не поднялся. На хосте нужен модуль ядра nfnetlink_queue:" >&2
    echo "  sudo modprobe nfnetlink_queue" >&2
    echo "И контейнер с cap_add NET_ADMIN/NET_RAW (или privileged: true)." >&2
    exit 1
}

if zapret_wanted; then
    start_zapret
else
    echo "zapret: выключен (ZAPRET_ENABLE=${ZAPRET_ENABLE})"
fi

cd /app
runuser -u bot -- "$@" &
BOT_PID=$!
wait "${BOT_PID}"
exit $?
