/** npm run dev:web —— 起前端 Vite dev server（/api 已代理到 8000） */
import { join } from 'node:path'

import { localCli, root, run } from './runner.mjs'

const vite = localCli('vite')

// 透传 --port / --host（npm run dev:web -- --port 5180 也能用）
const passthrough = process.argv.slice(2)
const options = { host: '127.0.0.1', port: '5173' }
for (let i = 0; i < passthrough.length; i += 1) {
  const arg = passthrough[i]
  if (arg === '--host' && passthrough[i + 1]) options.host = passthrough[(i += 1)]
  else if (arg.startsWith('--host=')) options.host = arg.slice('--host='.length)
  else if (arg === '--port' && passthrough[i + 1]) options.port = passthrough[(i += 1)]
  else if (arg.startsWith('--port=')) options.port = arg.slice('--port='.length)
}

run(
  vite.command,
  [...vite.prefixArgs, '--host', options.host, '--port', options.port],
  { cwd: join(root, 'frontend'), shell: vite.shell },
)
