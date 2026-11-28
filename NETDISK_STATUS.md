# 网盘模块集成 — 施工状态总结

> ⚠️ **历史文档（已完工）**：本篇记录的是 2026-11-27 深夜的**停工现场**。其后所有"未完成"事项均已完成并提交：路由与侧栏接线、`npm run build`、截图目检、冒烟回归、`.env` 回滚、README/.env.example 增补、git 提交（commits `ea178fd` / `4eccb4d` / `2cda61b`）。网盘模块现已完整可用；当前站点按用户要求运行在公开模式。以下正文仅作历史留档，**不是当前状态**。

> 记录时间：2026-11-27 23:41（Asia/Shanghai）
> 记述人：本次会话。用户 m04368 要求"别施工了，写总结文档"，本篇是**停工交接文档**，不是完工报告。
> 项目根目录：`D:\Code\purin-blog`（git：`E:\111\Git\cmd\git.exe`）

---

## 0. 一句话状态

**后端网盘模块已完整落盘并通过 34 项冒烟；前端基础件（类型 / API 封装 / 两个组件 / 后台视图）已落盘，但路由与侧栏尚未接线、未编译验证、未截图目检。当前 `.env` 停留在"公开模式"，是为验证匿名下载临时改的，必须回滚。**

---

## 1. 用户需求与硬约束

用户原话（m03934）：

> "E:\全栈应用集合\个人网盘"这里有个网盘项目，不要修改原项目，后台新增"网盘"模块，只有我可以上传文件，我也可以设置文件是否对外开放。如果是对外开放的，那么路人可以下载。保持前端风格是苹果风格

拆成验收条件：

1. 源项目 `E:\全栈应用集合\个人网盘` **只读参考，绝不修改**。
2. 集成进 `D:\Code\purin-blog` 的**后台**（侧栏新增"网盘"一项）。
3. 只有管理员（登录用户）能上传 / 管理。
4. 每个文件有"是否对外开放"开关；开放的，路人可下载。
5. 前端沿用苹果风格：`tokens.css` 单一颜色来源、只用 400/700 两档字重、手写 CSS、禁止 UI 框架。

---

## 2. 已完成

### 2.1 源项目勘察（只读，未改动一个字节）

技术栈：FastAPI + SQLite + Vue 3 纯 JS + Vite 6；单文件 `frontend/src/App.vue` 约 75 KB。
关键参考点（移植时避坑）：

- `backend/app/config.py`：内容寻址存储 `objects/<k0>/<k1>/<key>`，随机 hex 不去重；8MB 分片；`REQUIRE_AUTH=False` 默认打开即用。
- `backend/app/storage.py`：分片写 `.tmp` 再 `os.replace`；源码注释记录过"每读满 1MB 就 wb 重开导致大文件静默截断"的历史 bug。
- `backend/app/main.py`：SPA 兜底**显式排除 `api/` 前缀**，否则抢走 API GET 导致鉴权绕过。
- `frontend/src/api.js`：`uploadFile()` ≤8MB 走 `/upload/quick`，否则 init → 逐片 PUT → complete。
- 注意：源项目认证是 PBKDF2 + 独立 token，**没有移植**；本模块直接复用博客的 Argon2id + JWT 会话。

### 2.2 后端（全部完成，实测 `34 passed, 0 failed`）

| 文件 | 内容 |
| --- | --- |
| `backend/app/models/drive.py` | `DriveFile` → 表 `drive_files`（小写复数，与既有九表一致）；id/filename/stored_path/mime_type/ext/size_bytes/sha256/is_public/download_count/remark/created_at/updated_at；三个索引 `idx_drive_public` / `idx_drive_created` / `idx_drive_sha`。 |
| `backend/app/services/drive.py` | 8MB 分块流式写盘 + 边写边算 sha256（**不整文件读入内存**，512MB 上限下必须如此）；`clean_filename()` 清洗非法字符与路径；`guess_mime()`；`store_drive_file()` 按 `YYYY/MM/<16hex>.<ext>` 落盘；`delete_drive_file()` 带 `relative_to(drive_root)` 穿越保护；`is_image()`。 |
| `backend/app/api/v1/drive.py` | `admin_router = /admin/drive`（全部 `CurrentUser`）：上传 `POST ""`（`is_public` 查询参数，201）、列表 `GET ""`（分页 / q / visibility）、统计 `GET /stats`、详情 `GET /{id}`、`PATCH /{id}`（改名+备注）、`PUT /{id}/share`、`DELETE /{id}`（204）。`router = /drive`：`GET ""`（ReadAccess，只列 `is_public`）、`GET /{id}/{filename:path}`（FileResponse，RFC 6266 双段 Content-Disposition，中文名另存为正常；`download=true` 时计数 +1）。 |
| `backend/app/schemas/__init__.py` | 新增 `DriveFileOut` / `DriveUpdate` / `DriveShareUpdate`（extra=forbid）。 |
| `backend/app/core/config.py` | 新增 `drive_root`（默认 `../data/drive`，已加入 `_absolutize`）、`drive_url`（`/api/v1/drive`）、`drive_max_upload_mb`（512）与 `drive_max_upload_bytes`。 |
| `backend/app/main.py` | import `drive`、注册 `drive.admin_router`、lifespan 里 `settings.drive_root.mkdir(...)`。 |
| `backend/alembic/versions/0002_drive.py` | `0001_initial → 0002_drive`；**已执行 `alembic upgrade head` 成功**。 |
| `backend/scripts/smoke_drive.py` | 34 条端到端断言：上传 → 私有/公开可见性 → 所有者下载 → 匿名 401 → 分享后匿名 200（含 `filename*=UTF-8''`）→ 计数 → 改名/备注 → stats → 匿名写操作全 401 → 删除 → 404。 |

关键安全决策：**per-file 开关只决定"匿名能不能拿"，站点级 `SITE_PUBLIC` 仍然优先**。下载端权限判断为
`if user is None and not (item.is_public and settings.anonymous_read_allowed): raise 401`。
否则私有部署里按 id 枚举就能下载文件。`GET /drive` 列表挂 `ReadAccess`，同理。

`GET /api/v1/openapi` 现为 **39 paths**（新增 6 个网盘路径）/ API v1 共 46 operation。

### 2.3 前端基础设施（已落盘）

- `frontend/src/api/types.ts`：`DriveFile`、`DriveStats`。
- `frontend/src/api/index.ts`：`DriveQuery`、`driveApi`（`upload` / `adminList` / `stats` / `update` / `setShared` / `remove` / `publicList`）。**上传 `timeout: 0`** —— 512MB 在慢网下要几分钟，全局 20s 超时会误杀。
- `frontend/src/components/DriveFileIcon.vue`：按扩展名分十类色块 + mono 大写后缀，配色全走 `--c-*-tint` token，深浅色自动适配。
- `frontend/src/components/AppSwitch.vue`：真 `<input type="checkbox" role="switch">`（键盘可达），42×25 轨道 / 21px 圆点 / 选中 `--c-success` / `:focus-visible` 有 accent 焦点环。滑块投影原为硬编码 `rgba(...)`，已提成 token `--shadow-knob`（见下）。

### 2.4 后台网盘视图（已落盘，**未编译验证**）

`frontend/src/views/admin/DriveView.vue`（14,952 bytes）已写完，包含：

- 顶部统计三卡（占用 / 开放数 / 开放占用）+ 全部/已公开/私有筛选 chips + 文件名与备注搜索。
- 文件表格：类型图标 / 文件名（带备注副行）/ 大小 / **公开开关 AppSwitch（乐观更新 + 失败回滚）** / 下载次数 / 上传时间 / 操作（复制链接、编辑、删除）。
- 上传弹窗：拖拽/点击多文件、单文件 512MB 前端预检、进度条、"上传后即对外开放"开关。
- 编辑弹窗（改名 + 备注）、`ConfirmDialog` 删除、分页。

### 2.5 tokens.css 整理

四个主题块（`:root` / `prefers-color-scheme: dark` / `html[data-theme="light"]` / `html[data-theme="dark"]`）各加 `--shadow-knob`：浅色 `0 2px 6px rgba(0,0,0,.16)`、深色 `0 2px 6px rgba(0,0,0,.60)`。
`AppSwitch.vue` 已改为 `box-shadow: var(--shadow-knob)`，保持"tokens.css 之外零硬编码色值"。

> 施工插曲：曾用 PowerShell `(Get-Content) -replace ... | Set-Content -NoNewline` 改 tokens.css，把整个文件压成一行；已用 `git checkout -- frontend/src/styles/tokens.css` 恢复，再用 edit 精确重加 4 处 token。当前文件 267 行、`shadow-knob` 出现 4 次，结构正常。**不要再对 CSS 用 `Get-Content -Raw | -replace | Set-Content` 这套写法。**

---

## 3. 未完成 / 待继续（按优先级）

| # | 事项 | 说明 |
| --- | --- | --- |
| 1 | **路由接线** | `frontend/src/router/index.ts:68-129` 的 `/admin` children 加 `{path:'drive', name:'admin-drive', component: () => import('@/views/admin/DriveView.vue'), meta:{title:'网盘', requiresAuth:true}}`。 |
| 2 | **侧栏接线** | `frontend/src/components/AdminSidebar.vue:15-27` 的 NAV 加一项"网盘"（建议新建"工具"组或放"内容"组末尾），icon 用现成 inline SVG path 字符串风格。 |
| 3 | **阅读端公开页** | 新建 `frontend/src/views/DriveView.vue`（`/drive`，卡片网格，图片可预览、其他下载），并在 `router/index.ts` readingRoutes 与 site 导航里加入口。私有模式下路由守卫会自动跳 `/login`，后端 `ReadAccess` 兜底。 |
| 4 | **编译验证** | `npm run build`（= `vue-tsc -b` + `vite build`）。DriveView 尚未编译过，可能有 TS 细节要修。 |
| 5 | **硬编码色值审计** | `Select-String -Pattern '#[0-9a-fA-F]{3,8}\b\|rgba\('`，排除 tokens.css 后应零命中。 |
| 6 | **字重审计** | `node scripts/probe-weights.mjs ... /admin/drive /drive --login admin 'PurinAdmin!2026'`，必须只有 400/700。 |
| 7 | **截图目检** | 浅色 / 深色 / 390px 移动端三套；后台表格在 900px 以下靠既有 `.admin-panel:has(> .data-table){overflow-x:auto}` 横向滚动。 |
| 8 | **回归** | `backend/scripts/smoke_drive.py` 再跑一次（34 项）；`npm run smoke`（57 项）确认没破坏博客原有功能。 |
| 9 | **env 回滚（重要）** | `backend/.env` 当前为 `SITE_PUBLIC=true / ALLOW_ANONYMOUS_READ=true`（为验证匿名下载临时改的）→ 改回三个 `false`，重启 API，确认匿名 `/api/v1/drive` 401。备份在 `backend/.env.bak`。 |
| 10 | **文档与提交** | README 增补网盘章节；`.env.example` 加 `DRIVE_ROOT` / `DRIVE_URL` / `DRIVE_MAX_UPLOAD_MB`；删 `.env.bak`；git 提交。 |
| 11 | 可选清理 | `DriveView.vue` 里 `onBeforeUnmount(() => {})` 是空壳（仅为占位），可直接删掉 import 与该调用。 |

---

## 4. 当前落盘状态（停工现场）

### 4.1 `git status --short`

```
 M backend/app/core/config.py
 M backend/app/main.py
 M backend/app/models/__init__.py
 M backend/app/schemas/__init__.py
 M frontend/src/api/index.ts
 M frontend/src/api/types.ts
 M frontend/src/styles/tokens.css
?? backend/.env.bak
?? backend/alembic/versions/0002_drive.py
?? backend/app/api/v1/drive.py
?? backend/app/models/drive.py
?? backend/app/services/drive.py
?? backend/scripts/smoke_drive.py
?? frontend/src/components/AppSwitch.vue
?? frontend/src/components/DriveFileIcon.vue
?? frontend/src/views/admin/DriveView.vue
```

**尚未 git commit。** 博客本体已有 11 次历史提交，最新 `c5de96c docs: correct the endpoint count in the acceptance table`，当时工作树是干净的。

### 4.2 环境开关

```
SITE_PUBLIC=true
ALLOW_ANONYMOUS_READ=true
ALLOW_ANONYMOUS_WRITE=false
SITE_URL=http://127.0.0.1:8000
APP_ENV=development
```

这是**公开模式**，仅供网盘匿名下载验证，属临时状态，必须回滚。

### 4.3 运行态

- MySQL 3306 常驻。
- API 8000 由手工 `Start-Process ... uvicorn` 拉起（公开模式配置），health ok。
- headless Chrome 9222 常驻（CDP 截图用）。
- Vite 5173 未运行（用生产构建静态托管）。

> 重启 API 的坑（历史记录）：`uvicorn --reload` 会留下 `-c "from multiprocessing.spawn import spawn_main..." --multiprocessing-fork` 孤儿子进程占 8000，旧进程句柄被继承时 `Get-NetTCPConnection` 的 OwningProcess 会显示空。重启后不要只看 health 200，要检查 `data/uvicorn.err.log` 有无 `[Errno 10048]`。

---

## 5. 关键决策与理由（别重复踩）

1. **不复制源项目代码，重写轻量版**。源项目有目录树、版本链、分片续传、传输限速、局域网门禁等，与博客"单表文件 + 开放开关"的需求不匹配；只借鉴其流式写盘、文件名清洗、RFC 6266 下载头三个做法。
2. **文件放 `data/drive/` 而非静态目录**，下载必须过 FastAPI 权限判断，避免 `StaticFiles` 直通导致私有文件可绕过鉴权。
3. **站点级门禁优先于文件级开关**（见 2.2），避免顺序 id 枚举。
4. **上传不限时**（`timeout: 0`），但前端按 `max_upload_mb` 预检，后端仍强制流式 8MB 分块 + sha256。
5. **共享博客会话**，不引入第二套账号体系：网盘 admin 端点一律 `CurrentUser`，路人下载走 `OptionalUser` + `is_public && anonymous_read_allowed`。
6. **UI 全部复用既有组件与样式**（AppModal / ConfirmDialog / Pagination / AppSkeleton / EmptyState / `.data-table` / `.btn` / `.filter-chip`），保证苹果风格一致。

---

## 6. 整体项目交付状态（网盘之外的回顾）

博客本体（M7 本机完整运行）已完成并验收：

- 44 个 API 端点（API v1 40 operation + feed 4）+ 18 前端路由；九张业务表（网络盘为第十张 `drive_files`）。
- `npm run smoke` 57 passed；`node scripts/e2e-editor.mjs` 9 项 ALL OK。
- Lighthouse 公开模式：首页 `100/100/100/100`、文章页 `98/100/100/100`（LCP 2.47s、CLS 0）；私有模式 `/login` `100/100/100/63`（SEO 63 因 `Disallow: /`，bf-cache 为 Chrome 内部错误）。
- 字重探针 15 页全 ok（仅 400/700）；tokens.css 之外零硬编码色值。
- 备份/恢复实弹演练通过；每日 03:00 计划任务 `PurinBlog-Backup` / `PurinBlog-DiskCheck` Ready；磁盘告警 >85% 生效（E: 87.7% 告警）。
- 站点名占位符「未命名博客」；代码中无 `purin.de5.net` 硬编码。
- M8（U 盘便携）与 M9（对外开放）不在本次范围。

---

## 7. 恢复施工的最短路径

从项目根目录执行（PowerShell）：

```powershell
# 1) 回滚门禁
(Get-Content backend\.env) -replace '^SITE_PUBLIC=true$','SITE_PUBLIC=false' -replace '^ALLOW_ANONYMOUS_READ=true$','ALLOW_ANONYMOUS_READ=false' | Set-Content backend\.env -Encoding utf8

# 2) 接线：编辑 router/index.ts 与 AdminSidebar.vue（见第 3 节 #1 #2）

# 3) 编译 + 审计
npm run build
node scripts/probe-weights.mjs http://127.0.0.1:8000 /admin/drive --login admin 'PurinAdmin!2026'

# 4) 回归
cd backend; .\.venv\Scripts\python.exe -m scripts.smoke_drive; .\.venv\Scripts\python.exe -m scripts.smoke_test
```

注意：改后端 Python 后必须重启 uvicorn；改依赖前必须先杀 uvicorn（uv 会删正在使用的 `.venv`）。
