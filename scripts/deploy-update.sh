#!/usr/bin/env bash
# 一键更新线上部署（Linux / pm2 场景）
#
#   bash scripts/deploy-update.sh
#   bash scripts/deploy-update.sh --skip-deps     # 不重建 venv
#   bash scripts/deploy-update.sh --no-restart    # 只更新代码，不重启服务
#
# 这个脚本存在的唯一原因：避免再有人执行
#
#   git clean -fdX
#
# 那条命令会删掉所有被 .gitignore 忽略的文件，在本项目里包括
#   backend/.env      （数据库连接串、SECRET_KEY、管理员口令 —— 删了就全丢）
#   backend/.venv/    （虚拟环境，删了要重装几十个包）
#   data/             （媒体文件、网盘文件、日志）
# 2026-11-29 的线上事故就是这么来的：一条 git clean -fdX 之后，
# .env 和 .venv 同时消失，服务表面还活着（进程把包都加载在内存里），
# 直到下一次重启才暴露。
#
# 所以这里的规矩是：
#   1. 只用 `git reset --hard` 同步代码，不碰被忽略的文件；
#   2. 清理未跟踪文件时，必须显式列出路径，绝不用 -x / -X；
#   3. 依赖、迁移、种子、重启、验证按顺序做，每一步都有日志；
#   4. 重建 venv 之前先停服务（铁律 10），装完再起；
#   5. 任何一步失败都立刻停下，不带着半成品继续往下走。

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || { echo "[update] FATAL: cannot enter $ROOT"; exit 1; }

SKIP_DEPS=0
DO_RESTART=1
for arg in "$@"; do
  case "$arg" in
    --skip-deps) SKIP_DEPS=1 ;;
    --no-restart) DO_RESTART=0 ;;
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
    *) echo "[update] unknown option: $arg"; exit 2 ;;
  esac
done

# 线上拉 PyPI 很慢，默认走阿里云镜像；想用官方源就设 UV_DEFAULT_INDEX。
export UV_DEFAULT_INDEX="${UV_DEFAULT_INDEX:-https://mirrors.aliyun.com/pypi/simple/}"
export UV_INDEX_URL="${UV_INDEX_URL:-$UV_DEFAULT_INDEX}"
export UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-60}"

PM2_NAME="${PM2_NAME:-temp-blog}"
PYTHON="$ROOT/backend/.venv/bin/python"
LOCKFILE="$ROOT/backend/uv.lock"

echo "[update] root=$ROOT"
echo "[update] index=$UV_DEFAULT_INDEX"

# --- 1. 同步代码 ----------------------------------------------------------
echo "[update] fetching origin/main"
git fetch origin main || { echo "[update] FATAL: git fetch failed"; exit 1; }

LOCAL="$(git rev-parse --short HEAD)"
TARGET="$(git rev-parse --short origin/main)"
echo "[update] local=$LOCAL origin/main=$TARGET"

if [ "$LOCAL" = "$TARGET" ]; then
  echo "[update] already up to date"
else
  echo "[update] resetting to origin/main (keeps .env / .venv / data untouched)"
  git reset --hard origin/main || { echo "[update] FATAL: git reset failed"; exit 1; }
fi
git --no-pager log -1 --oneline

# 未跟踪文件只做提示，不自动删除。要删就自己写清楚路径。
UNTRACKED="$(git status --porcelain --untracked-files=normal | grep '^??' | head -20 || true)"
if [ -n "$UNTRACKED" ]; then
  echo "[update] note: untracked files present (left alone on purpose):"
  echo "$UNTRACKED" | sed 's/^/[update]   /'
fi

# --- 2. 停服务（重建 venv 之前必须停） -------------------------------------
# 铁律 10：uv sync 会重装 site-packages，正在跑的 uvicorn 下次 import 就炸。
# 所以顺序是「先停 → 再装 → 再迁 → 再起」，不是「装着再重启」。
STOPPED=0
if [ "$DO_RESTART" -eq 1 ] && command -v pm2 >/dev/null 2>&1; then
  echo "[update] pm2 stop $PM2_NAME (before touching the venv)"
  pm2 stop "$PM2_NAME" || echo "[update] WARN: pm2 stop failed, continuing"
  STOPPED=1
fi

# --- 3. 依赖 ---------------------------------------------------------------
if [ "$SKIP_DEPS" -eq 1 ]; then
  echo "[update] skip deps (--skip-deps)"
else
  if [ -x "$PYTHON" ]; then
    echo "[update] rebuilding venv with uv sync"
    # uv 常常只装在 ~/.local/bin（非登录 shell 的 PATH 里没有），
    # 所以这里不只依赖 `command -v`，也去几个常见位置找。
    UV_BIN=""
    if command -v uv >/dev/null 2>&1; then
      UV_BIN="$(command -v uv)"
    else
      for candidate in "$HOME/.local/bin/uv" /usr/local/bin/uv /usr/bin/uv; do
        if [ -x "$candidate" ]; then UV_BIN="$candidate"; break; fi
      done
    fi
    if [ -n "$UV_BIN" ]; then
      echo "[update] uv=$UV_BIN"
      ( cd "$ROOT/backend" && "$UV_BIN" sync --frozen ) || {
        echo "[update] FATAL: uv sync failed"
        exit 1
      }
      # uv 用镜像源时会把 uv.lock 里的地址改成镜像地址 —— 那只是索引地址，
      # 不该进仓库，所以恢复成仓库里的版本。
      if ! git diff --quiet -- backend/uv.lock; then
        echo "[update] restoring backend/uv.lock (mirror rewrote the index URLs)"
        git checkout -- backend/uv.lock
      fi
    else
      echo "[update] WARN: uv not found, keeping the existing venv"
    fi
  else
    echo "[update] FATAL: $PYTHON missing; the venv was deleted — restore it before continuing"
    exit 1
  fi
fi

# --- 4. 迁移 ---------------------------------------------------------------
if [ -x "$PYTHON" ]; then
  echo "[update] alembic upgrade head"
  ( cd "$ROOT/backend" && "$PYTHON" -m alembic upgrade head ) || {
    echo "[update] FATAL: migrations failed"
    exit 1
  }

  # 不加 --force：已有管理员不会被重置口令。
  echo "[update] seed (without --force, existing admin is left alone)"
  ( cd "$ROOT/backend" && "$PYTHON" -m scripts.seed ) || {
    echo "[update] WARN: seed failed (harmless once the admin exists)"
  }
else
  echo "[update] skip migrations/seed: no interpreter"
fi

# --- 5. 启动 ---------------------------------------------------------------
if [ "$STOPPED" -eq 1 ]; then
  echo "[update] pm2 start $PM2_NAME"
  pm2 start "$PM2_NAME" || { echo "[update] FATAL: pm2 start failed"; exit 1; }
  pm2 save || true
elif [ "$DO_RESTART" -eq 1 ] && command -v pm2 >/dev/null 2>&1; then
  echo "[update] pm2 restart $PM2_NAME"
  pm2 restart "$PM2_NAME" --update-env || { echo "[update] FATAL: pm2 restart failed"; exit 1; }
  pm2 save || true
else
  echo "[update] skip restart (no pm2 or --no-restart)"
fi

# --- 5. 验证 ---------------------------------------------------------------
if [ -x "$PYTHON" ]; then
  PORT_VALUE="${PORT:-${SERVER_PORT:-8000}}"
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    if curl -fsS "http://127.0.0.1:${PORT_VALUE}/api/v1/health" >/dev/null 2>&1; then
      break
    fi
    sleep 2
  done
  echo "[update] health: $(curl -fsS "http://127.0.0.1:${PORT_VALUE}/api/v1/health" 2>/dev/null || echo 'FAILED')"
  echo "[update] root:   $(curl -fsS -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT_VALUE}/" 2>/dev/null || echo 'FAILED')"
fi

echo "[update] done"
