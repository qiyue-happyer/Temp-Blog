/**
 * 登录凭据解析：口令不写进 npm 脚本，避免公开仓库里躺着一个「当前有效口令」。
 *
 * 优先级：
 *   1. 命令行 `--login <user> [<pass>]`（给了就用它）
 *   2. 环境变量 `PURIN_USER` / `PURIN_PASSWORD`
 *   3. 本地开发默认值（与 backend/.env 的 ADMIN_PASSWORD 保持一致，clone 下来可直接跑）
 *
 * 用法：
 *   node scripts/probe-home.mjs http://127.0.0.1:8000 --login admin
 *   $env:PURIN_PASSWORD='你的口令'; npm run probe:home
 */

export const DEFAULT_USER = 'admin'
export const DEFAULT_PASSWORD = 'PurinAdmin!2026'

/** 取 `--login` 之后最多两个非 flag 参数（user、可选 pass）。 */
function loginTokens(argv) {
  const index = argv.indexOf('--login')
  if (index < 0) return null

  const tokens = []
  for (let i = index + 1; i < argv.length && tokens.length < 2; i += 1) {
    if (argv[i].startsWith('--')) break
    tokens.push(argv[i])
  }
  return tokens
}

/**
 * 解析 `--login user [pass]`；没有 `--login` 时返回 null（= 不登录）。
 * 口令省略时回落到 `PURIN_PASSWORD`，用户名回落到 `PURIN_USER`。
 */
export function parseLogin(argv = process.argv) {
  const tokens = loginTokens(argv)
  if (!tokens) return null

  return {
    username: tokens[0] ?? process.env.PURIN_USER ?? DEFAULT_USER,
    password: tokens[1] ?? process.env.PURIN_PASSWORD ?? DEFAULT_PASSWORD,
  }
}

/**
 * 去掉 argv 里的 `--login ...`，供需要按位置取参数的探针使用。
 * 返回新数组，不改动入参。
 */
export function withoutLogin(argv) {
  const index = argv.indexOf('--login')
  if (index < 0) return [...argv]

  const after = loginTokens(argv)?.length ?? 0
  return [...argv.slice(0, index), ...argv.slice(index + 1 + after)]
}
