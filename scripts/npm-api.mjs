/** npm run dev:api —— 起后端 uvicorn（开发热重载） */
import { join } from 'node:path'

import { backendPython, root, run } from './runner.mjs'

run(
  backendPython(),
  ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000', '--reload'],
  { cwd: join(root, 'backend') },
)
