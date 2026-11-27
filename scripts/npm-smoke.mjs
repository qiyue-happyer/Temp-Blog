/** npm run smoke —— 43 端点端到端冒烟测试（需 API 已在 8000 运行） */
import { join } from 'node:path'

import { backendPython, root, run } from './runner.mjs'

run(backendPython(), ['-m', 'scripts.smoke_test'], { cwd: join(root, 'backend') })
