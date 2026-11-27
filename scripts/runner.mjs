/**
 * 统一的子进程启动器：npm 脚本在 Windows 上跨 shell 引号很麻烦，
 * 这里用 Node 直接 spawn，stdio 继承，Ctrl+C 能正常传到子进程。
 */
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')

export function backendPython() {
  const venv = join(root, 'backend', '.venv', 'Scripts', 'python.exe')
  return existsSync(venv) ? venv : 'python'
}

/**
 * 用 node 直接执行本地依赖里的 CLI 脚本，避免依赖全局 pnpm / .cmd 包装器。
 * （Windows 上用 shell 执行 .cmd 会弹出控制台窗口，且参数转义容易出错。）
 * 返回 { command, prefixArgs }，调用方把业务参数接在 prefixArgs 之后。
 */
export function localCli(name) {
  const binDir = join(root, 'frontend', 'node_modules', '.bin')
  const scriptDir = join(root, 'frontend', 'node_modules', name, 'bin')
  const directScripts = {
    vite: join(scriptDir, 'vite.js'),
    'vue-tsc': join(scriptDir, 'vue-tsc.js'),
  }
  const script = directScripts[name]
  if (script && existsSync(script)) {
    return { command: process.execPath, prefixArgs: [script] }
  }
  const fallback = join(binDir, process.platform === 'win32' ? `${name}.cmd` : name)
  if (existsSync(fallback)) {
    return { command: fallback, prefixArgs: [], shell: true }
  }
  return { command: name, prefixArgs: [], shell: true }
}

/** corepack 提供的 pnpm（仅用于 install / approve 这类需要包管理器的操作）。 */
export function pnpmCommand() {
  return process.platform === 'win32' ? 'corepack pnpm' : 'corepack pnpm'
}

export function pnpmShell() {
  return true
}

export function run(command, args, options = {}) {
  const child = spawn(command, args, {
    cwd: options.cwd ?? root,
    stdio: 'inherit',
    shell: options.shell ?? false,
    env: { ...process.env, ...(options.env ?? {}) },
  })
  child.on('exit', (code, signal) => {
    if (signal) process.kill(process.pid, signal)
    else process.exit(code ?? 0)
  })
  for (const sig of ['SIGINT', 'SIGTERM']) {
    process.on(sig, () => child.kill(sig))
  }
  return child
}

/** 跑一个子进程并等待结束，返回退出码（供需要串联多步的脚本使用）。 */
export function runOnce(command, args, options = {}) {
  return new Promise((resolvePromise) => {
    const child = spawn(command, args, {
      cwd: options.cwd ?? root,
      stdio: 'inherit',
      shell: options.shell ?? false,
      env: { ...process.env, ...(options.env ?? {}) },
    })
    child.on('exit', (code, signal) => resolvePromise(signal ? 1 : (code ?? 0)))
    child.on('error', (error) => {
      console.error(`[runner] 无法启动 ${command}: ${error.message}`)
      resolvePromise(1)
    })
  })
}

export { root }
