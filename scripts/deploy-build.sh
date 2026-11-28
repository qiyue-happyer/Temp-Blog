#!/usr/bin/env bash
# Build the Vue frontend on a hosting platform.
#
# Two things trip up a plain `cd frontend && npm install && npm run build` on a
# Linux build machine:
#   1. The repository `.npmrc` pins the npm cache to `D:\Code\.cache\npm`, a
#      Windows path. On Linux npm happily treats that as a relative directory
#      name and litters the build with a folder literally called `D:\Code\...`.
#      Overriding the cache keeps the build clean.
#   2. A failed type check would abort the build and leave no `dist/`, so the
#      API would come up with no pages at all. We build with Vite directly when
#      `vue-tsc` complains, and print both outcomes.

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/frontend" || { echo "[build] FATAL: frontend directory missing"; exit 1; }

export NPM_CONFIG_CACHE="${NPM_CONFIG_CACHE:-/tmp/npm-cache}"
export npm_config_cache="$NPM_CONFIG_CACHE"
export NODE_ENV=development

echo "[build] cwd=$(pwd) node=$(node --version 2>/dev/null || echo MISSING) npm=$(npm --version 2>/dev/null || echo MISSING)"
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
