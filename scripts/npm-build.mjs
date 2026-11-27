/** npm run build —— 类型检查 + 生产构建（产物 frontend/dist，由 FastAPI 直接托管） */
import { join } from 'node:path'

import { localCli, root, runOnce } from './runner.mjs'

const cwd = join(root, 'frontend')

const tsc = localCli('vue-tsc')
const tscCode = await runOnce(tsc.command, [...tsc.prefixArgs, '-b'], { cwd, shell: tsc.shell })
if (tscCode !== 0) {
  console.error('[build] 类型检查失败，已中止构建')
  process.exit(tscCode)
}

const vite = localCli('vite')
const viteCode = await runOnce(vite.command, [...vite.prefixArgs, 'build'], { cwd, shell: vite.shell })
process.exit(viteCode)
