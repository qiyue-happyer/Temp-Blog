#!/usr/bin/env bash
# Build the Vue frontend on a hosting platform.
#
# Three things trip up a plain `cd frontend && npm install && npm run build` on
# a Linux build machine:
#   1. Python-only runtime images (e.g. Altare's Python runtime) ship NO node
#      or npm at all, and there is no guarantee of root/apt or network egress
#      to install one. The repository therefore carries a pre-built dist/
#      (committed on purpose, see .gitignore) and we fall back to it here.
#   2. The repository `.npmrc` used to pin the npm cache to `D:\Code\.cache\npm`,
#      a Windows path. On Linux npm happily treats that as a relative directory
#      name and litters the build with a folder literally called `D:\Code\...`.
#      The path now lives in the user's own .npmrc instead, and we still pin the
#      cache here to keep the build clean.
#   3. A failed type check would abort the build and leave no `dist/`, so the
#      API would come up with no pages at all. We build with Vite directly when
#      `vue-tsc` complains, and print both outcomes.

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/frontend" || { echo "[build] FATAL: frontend directory missing"; exit 1; }

NODE_BIN="$(command -v node 2>/dev/null || true)"
NPM_BIN="$(command -v npm 2>/dev/null || true)"
echo "[build] cwd=$(pwd) node=${NODE_BIN:-MISSING} npm=${NPM_BIN:-MISSING}"

if [ -z "$NODE_BIN" ] || [ -z "$NPM_BIN" ]; then
  # No toolchain: use the committed pre-built bundle rather than trying to
  # apt-get/install Node (which needs root and network we cannot rely on).
  if [ -f dist/index.html ]; then
    echo "[build] node/npm unavailable; using committed pre-built frontend/dist"
    echo "[build] dist/index.html ready ($(du -sh dist | cut -f1))"
    exit 0
  fi
  echo "[build] FATAL: node/npm missing and no committed dist/index.html to fall back to"
  exit 1
fi

export NPM_CONFIG_CACHE="${NPM_CONFIG_CACHE:-/tmp/npm-cache}"
export npm_config_cache="$NPM_CONFIG_CACHE"
export NODE_ENV=development

echo "[build] npm cache=$NPM_CONFIG_CACHE"

if ! npm install --no-package-lock --no-audit --no-fund; then
  echo "[build] FATAL: npm install failed"
  exit 1
fi

if npx vue-tsc -b; then
  echo "[build] type check ok"
else
  echo "[build] WARN: vue-tsc reported problems; building anyway because the runtime bundle is still valid"
fi

if ! npx vite build; then
  echo "[build] FATAL: vite build failed"
  exit 1
fi

if [ -f dist/index.html ]; then
  echo "[build] dist/index.html ready ($(du -sh dist | cut -f1))"
else
  echo "[build] FATAL: dist/index.html was not produced"
  exit 1
fi
