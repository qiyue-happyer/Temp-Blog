#!/usr/bin/env bash
# 恢复脚本（Linux）—— 还原后台「一键打包」产出的 zip
#
#   ./scripts/restore.sh data/backups/purin_blog_20261207-230145.zip
#   ./scripts/restore.sh --latest
#   ./scripts/restore.sh --latest --db-only          # 只导数据库，不碰文件
#   ./scripts/restore.sh --latest --into purin_new   # 导进另一个库（演练/换机）
#   ./scripts/restore.sh --latest --into purin_new --user root --password xxx
#   ./scripts/restore.sh --latest --files-to /srv/media.restored
#
# 安全策略：
#   * 默认导入 .env 里 DATABASE_URL 指向的库，不 DROP DATABASE。
#   * 包里的 database.sql 带 CREATE DATABASE / USE，导入前会被剥掉，
#     所以 --into 可以指向任意库名。
#   * 文件默认解到 <项目>/data/media.restored 与 data/drive.restored，
#     绝不覆盖线上目录；确认无误后自己 mv 过去。
#   * 导入后按 manifest.json 的 tables 逐个核对行数。
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$PROJECT_ROOT/backend/.env"
BACKUP_DIR="$PROJECT_ROOT/data/backups"
ARCHIVE=""
INTO=""
DB_ONLY=0
FILES_TO=""

usage() {
    sed -n '2,17p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit "${1:-0}"
}

# 必须先于参数解析初始化：否则下面的 while 解析到的 --user/--password
# 会在解析结束后被清空（这个顺序 bug 曾让 --user root 静默失效）。
FORCE_USER=""
FORCE_PASS=""
FORCE_PASS_SET=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --latest)
            ARCHIVE="$(find "$BACKUP_DIR" -maxdepth 1 -name 'purin_blog_*.zip' -printf '%T@ %p\n' 2>/dev/null \
                | sort -rn | head -1 | cut -d' ' -f2-)"
            [[ -n "$ARCHIVE" ]] || { echo "找不到任何备份：$BACKUP_DIR" >&2; exit 1; }
            shift ;;
        --into)      INTO="$2"; shift 2 ;;
        --db-only)   DB_ONLY=1; shift ;;
        --files-to)  FILES_TO="$2"; shift 2 ;;
        --env)       ENV_FILE="$2"; shift 2 ;;
        --user)      FORCE_USER="$2"; shift 2 ;;
        --password)  FORCE_PASS="$2"; FORCE_PASS_SET=1; shift 2 ;;
        -h|--help)   usage 0 ;;
        -*)          echo "未知参数：$1" >&2; usage 1 ;;
        *)           ARCHIVE="$1"; shift ;;
    esac
done

[[ -n "$ARCHIVE" ]] || usage 1
[[ -f "$ARCHIVE" ]] || { echo "找不到备份文件：$ARCHIVE" >&2; exit 1; }

step() { printf '\033[36m[restore]\033[0m %s\n' "$*"; }
warn() { printf '\033[33m[restore]\033[0m %s\n' "$*" >&2; }

# --- 连接信息 -------------------------------------------------------------
[[ -f "$ENV_FILE" ]] || { echo "找不到 $ENV_FILE" >&2; exit 1; }
DB_URL="$(grep -E '^[[:space:]]*DATABASE_URL[[:space:]]*=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"'"'"'')"
[[ -n "$DB_URL" ]] || { echo "$ENV_FILE 里没有 DATABASE_URL" >&2; exit 1; }

# mysql+asyncmy://user:pass@host:port/db?charset=utf8mb4
parse_url() {
    local url="${DB_URL#*://}"
    local creds="${url%%@*}" rest="${url#*@}"
    DB_USER="$(printf '%s' "${creds%%:*}" | python3 -c 'import sys,urllib.parse;print(urllib.parse.unquote(sys.stdin.read()))')"
    DB_PASS="$(printf '%s' "${creds#*:}" | python3 -c 'import sys,urllib.parse;print(urllib.parse.unquote(sys.stdin.read()))')"
    DB_HOST="$(printf '%s' "${rest%%/*}" | cut -d: -f1)"
    DB_PORT="$(printf '%s' "${rest%%/*}" | cut -d: -f2)"
    [[ "$DB_PORT" =~ ^[0-9]+$ ]] || DB_PORT=3306
    DB_NAME="$(printf '%s' "${rest#*/}" | cut -d'?' -f1)"
}
parse_url
TARGET_DB="${INTO:-$DB_NAME}"
# --user/--password 覆盖 .env 里的账号（换库恢复、或 .env 口令过期时用）
# 用 FORCE_PASS_SET 判断，这样 --password '' 也能显式表示「空口令」
if [[ -n "$FORCE_USER" ]]; then DB_USER="$FORCE_USER"; fi
if [[ "$FORCE_PASS_SET" -eq 1 ]]; then DB_PASS="$FORCE_PASS"; fi

MYSQL=(mysql -h"$DB_HOST" -P"$DB_PORT" -u"$DB_USER" --default-character-set=utf8mb4)
export MYSQL_PWD="$DB_PASS"
trap 'unset MYSQL_PWD' EXIT

step "备份包：$ARCHIVE"
step "目标库：$TARGET_DB（来源 $DB_HOST:$DB_PORT）"

WORKDIR="$(mktemp -d "${TMPDIR:-/tmp}/purin-restore-XXXXXXXX")"
trap 'unset MYSQL_PWD; rm -rf "$WORKDIR"' EXIT

step '解压…'
if command -v unzip >/dev/null 2>&1; then
    unzip -q "$ARCHIVE" -d "$WORKDIR"
else
    python3 -c 'import sys,zipfile;zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$ARCHIVE" "$WORKDIR"
fi

# --- 数据库 ---------------------------------------------------------------
SQL_FILE="$WORKDIR/database.sql"
[[ -f "$SQL_FILE" ]] || SQL_FILE="$WORKDIR/db.sql"   # 兼容旧版 scripts/backup.ps1 的包
[[ -f "$SQL_FILE" ]] || { echo '包里没有 database.sql / db.sql' >&2; exit 1; }

# 剥掉 CREATE DATABASE / USE，让 --into 生效
CLEAN="$WORKDIR/database.clean.sql"
grep -vE '^(CREATE DATABASE|USE `)' "$SQL_FILE" > "$CLEAN" || true

step "导入 $TARGET_DB …"
"${MYSQL[@]}" -e "CREATE DATABASE IF NOT EXISTS \`$TARGET_DB\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci" \
    || { warn "无法创建/访问 $TARGET_DB —— 数据库用户 $DB_USER 可能只有 $DB_NAME 的权限。"; \
         warn "换库恢复请用有权限的账号，或先在 MySQL 里授权："; \
         warn "  GRANT ALL ON \`$TARGET_DB\`.* TO '$DB_USER'@'$DB_HOST';"; exit 1; }
"${MYSQL[@]}" "$TARGET_DB" < "$CLEAN"
step '数据库导入完成'

# --- 行数核对 -------------------------------------------------------------
MANIFEST="$WORKDIR/manifest.json"
if [[ -f "$MANIFEST" ]] && command -v python3 >/dev/null 2>&1; then
    step '核对行数…'
    python3 - "$MANIFEST" "$TARGET_DB" "$DB_HOST" "$DB_PORT" "$DB_USER" <<'PY'
import json, subprocess, sys
manifest, db, host, port, user = sys.argv[1:6]
data = json.load(open(manifest, encoding="utf-8"))
expected = data.get("tables") or data.get("rows") or {}
if not expected:
    print("  manifest 里没有行数快照，跳过")
    raise SystemExit(0)
bad = 0
for table, want in sorted(expected.items()):
    if isinstance(want, int) and want < 0:
        continue
    r = subprocess.run(
        ["mysql", f"-h{host}", f"-P{port}", f"-u{user}", "--batch", "--skip-column-names",
         "-e", f"SELECT COUNT(*) FROM `{table}`", db],
        capture_output=True, text=True,
    )
    got = r.stdout.strip()
    if r.returncode:
        print(f"  {table:<16} 读取失败")
        bad += 1
        continue
    ok = got == str(want)
    bad += 0 if ok else 1
    print(f"  {table:<16} expected={want:<6} actual={got:<6} {'ok' if ok else 'MISMATCH'}")
print("行数一致 ✓" if bad == 0 else f"⚠ {bad} 张表行数不一致")
PY
fi

# --- 文件 -----------------------------------------------------------------
if [[ "$DB_ONLY" -eq 0 ]]; then
    restore_tree() {
        local src="$1" default_dst="$2" label="$3"
        [[ -d "$src" ]] || return 0
        local dst="${FILES_TO:+$FILES_TO/$(basename "$default_dst")}"
        dst="${dst:-$default_dst}"
        step "还原$label → $dst"
        mkdir -p "$dst"
        cp -a "$src/." "$dst/"
        local n
        n="$(find "$dst" -type f | wc -l)"
        step "$label 共 $n 个文件"
    }
    # 新版后台备份：files/media、files/drive；旧版脚本：media/
    restore_tree "$WORKDIR/files/media" "$PROJECT_ROOT/data/media.restored" '媒体库'
    restore_tree "$WORKDIR/files/drive" "$PROJECT_ROOT/data/drive.restored" '网盘'
    restore_tree "$WORKDIR/media"       "$PROJECT_ROOT/data/media.restored" '媒体库'
fi

step '完成'
if [[ "$DB_ONLY" -eq 0 && -d "$WORKDIR/files" ]]; then
    warn '文件已解到 *.restored 目录，确认无误后再覆盖线上目录'
fi
