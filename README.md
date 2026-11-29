# 个人博客（FastAPI + Vue 3）

一个完整可运行的个人博客系统：后端 FastAPI + SQLAlchemy 2.0 async + MySQL 8，前端 Vue 3.5 + TypeScript + Vite 6，Apple 风格的视觉语言（手写 CSS，无任何 UI 框架）。

- **站点名称是占位符**：默认「未命名博客」，在后台「设置 → 站点信息」里改。
- **默认私有**：`SITE_PUBLIC=false`，未登录访客只能看到登录页；所有只读 API 返回 401。
- 产物与数据全部落在本项目目录内（`D:\Code\purin-blog`），不写 C 盘。
- **要部署到线上服务器，先读 [运维注意事项.md](运维注意事项.md)**：里面有十条铁律、标准更新流程、2026-11-29 的线上事故复盘和故障速查表。

---

## 一、技术栈

| 层 | 选型 |
| --- | --- |
| 运行时 | Python 3.12（uv 托管）· Node.js ≥ 20 |
| 后端 | FastAPI 0.165 · SQLAlchemy 2.1 async · asyncmy · Alembic · Pydantic 2 |
| 数据库 | MySQL 8.0（本地）／8.4（生产），`utf8mb4`，FULLTEXT ngram |
| 认证 | Argon2id · PyJWT（access 15 min + refresh 7 天轮换） |
| 内容 | markdown-it-py + bleach 白名单 · Pygments 服务端高亮 · 自写 TOC |
| 图片 | Pillow 转 WebP、去 EXIF、生成 480px 缩略图、SHA-256 秒传 |
| 前端 | Vue 3.5 `<script setup>` · Vue Router 4 · Pinia 2 · axios |
| 交互组件 | Reka UI 2.12（headless：弹窗 / 开关 / Toast / 分页 / 进度条 / 灯箱 / 下拉选择 / 勾选框 / 折叠菜单） |
| 样式 | `tokens.css` 单一真源，手写 CSS，无带样式的 UI 框架 |

---

## 二、目录结构

```
purin-blog/
├── backend/
│   ├── app/
│   │   ├── main.py               # create_app：中间件、异常、静态托管、SPA 回退
│   │   ├── core/                 # config / security / deps / logging / ratelimit
│   │   ├── db/                   # session（含慢查询日志钩子）/ base
│   │   ├── models/               # 九张表
│   │   ├── schemas/              # Pydantic 模型
│   │   ├── api/v1/               # auth posts tags search comments media site feed health
│   │   └── services/             # markdown / media / post_service / site_config / slug
│   ├── alembic/versions/0001_initial.py
│   ├── scripts/                  # seed.py / smoke_test.py / rerender_posts.py
│   ├── pyproject.toml · uv.lock
│   ├── .python-version           # 3.12
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── views/                # 阅读端 10 页 + 后台 10 页
│   │   ├── components/           # 导航/卡片/目录/评论树/编辑器/上传器…
│   │   ├── stores/               # auth / site / theme / toast
│   │   ├── api/                  # axios 实例 + 各资源封装 + DTO 类型
│   │   ├── router/
│   │   ├── utils/                # 格式化 / DOM 与 SEO
│   │   └── styles/               # tokens / base / markdown / motion
│   ├── vite.config.ts · package.json · pnpm-lock.yaml
│   └── index.html
├── scripts/                      # 启停、备份、恢复、磁盘告警、计划任务、截图、Lighthouse
├── data/                         # 媒体、日志、截图（不进仓库）
├── backups/                      # 备份产物（不进仓库）
├── package.json                  # 根：一键脚本入口
├── .gitignore
├── README.md
└── 运维注意事项.md               # 线上部署红线与事故复盘（先读这个）
```

---

## 三、快速开始

### 0. 前置条件

- Python 3.12 由 `uv` 管理（`uv python find 3.12` 能解析到即可）
- Node.js ≥ 20（本项目在 v24.22.1 上验证）
- 本机 MySQL 8.0 已安装，数据目录 `D:\MySQLData`，实例配置 `C:\ProgramData\MySQL\MySQL Server 8.0\my.ini`
- 数据库 `purin_blog` 与账号 `purin` 已创建（见「四、配置」）

### 1. 安装依赖

```powershell
cd D:\Code\purin-blog\backend
uv sync                       # 建立 .venv 并安装全部依赖

cd ..\frontend
corepack pnpm install         # 或 pnpm install（需要 pnpm 10+）
```

> 缓存目录已重定向到 `D:\Code\.cache`，不会写到 C 盘（设置写在**用户级** `.npmrc` / 环境变量里，不进仓库，避免 Linux 部署机生成非法目录）：
> `$env:UV_CACHE_DIR='D:\Code\.cache\uv'`、`.npmrc` 中 `cache=D:\Code\.cache\npm` 与 `store-dir=D:\Code\.cache\pnpm\store`。

### 2. 配置

```powershell
cd D:\Code\purin-blog\backend
copy .env.example .env
# 编辑 .env：填 DATABASE_URL 口令、SECRET_KEY、ADMIN_PASSWORD
```

必填项说明：

| 键 | 含义 |
| --- | --- |
| `DATABASE_URL` | `mysql+asyncmy://用户:口令@127.0.0.1:3306/purin_blog?charset=utf8mb4`（口令里的 `!` `@` 等需 URL 编码，如 `!`→`%21`）。托管面板给的 `mysql://…?ssl-mode=REQUIRED` 可原样粘贴，程序会自动改写驱动与 SSL 参数，见「十三、部署到托管平台」 |
| `SECRET_KEY` | 64 位十六进制；`python -c "import secrets;print(secrets.token_hex(32))"` |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | 首次执行 `seed.py` 时创建的管理员 |
| `SITE_PUBLIC` / `ALLOW_ANONYMOUS_READ` / `ALLOW_ANONYMOUS_WRITE` | 三道门禁开关，见「五」 |
| `SITE_URL` | 对外访问地址，robots / sitemap / RSS / canonical 都基于它 |
| `MEDIA_ROOT` / `FRONTEND_DIST` | 相对 `backend/` 的路径，默认 `../data/media`、`../frontend/dist` |

### 3. 建表与初始化

```powershell
cd D:\Code\purin-blog\backend
uv run alembic upgrade head          # 九张表 + FULLTEXT(ngram) 索引
uv run python -m scripts.seed --demo # 管理员 + 站点配置 + 三篇示例文章（去掉 --demo 只建管理员）
```

### 4. 启动

一条命令拉起 MySQL（若未运行）+ API + Vite：

```powershell
cd D:\Code\purin-blog
npm start                 # 等价于 scripts\start-dev.ps1
```

- API：<http://127.0.0.1:8000>（开发模式 `/docs` 可用）
- 前端 dev：<http://127.0.0.1:5173>（`/api`、`/media`、feed 全部代理到 8000）
- 生产形态：`npm run build` 后由 FastAPI 直接托管 `frontend/dist`，只访问 8000 一个端口

停止：

```powershell
npm stop                  # 等价于 scripts\stop-dev.ps1；加 -StopMySql 连 MySQL 一起停
```

### 5. 验证

```powershell
curl.exe http://127.0.0.1:8000/api/v1/health     # {"status":"ok","database":"ok"}
npm run smoke                                    # 43 端点（+1 后台按 ID 读取）端到端冒烟，应输出 57 passed, 0 failed
```

默认管理员（首次 `seed.py` 生成，**上线前务必改掉**）：

```
用户名：admin
口令：  见 backend/.env 的 ADMIN_PASSWORD（首次 seed 时写入，不在仓库里）
```

`seed.py` 在 `--force` 时会用 `ADMIN_PASSWORD` 重新覆盖口令，所以**如果你要跑 `seed --force` 重置口令，记得先把 `backend/.env` 里的 `ADMIN_PASSWORD` 改成你想要的值**，否则你的新口令会被 `.env` 里的旧值覆盖回去。日常部署走的 `deploy-start.sh` 调用的是**不带** `--force` 的 seed，对已存在的管理员幂等跳过，不会碰你的口令。

> 口令、密钥与线上运维的完整注意事项见 [运维注意事项.md](运维注意事项.md)。

测试脚本同样不写死口令，改成读环境变量（缺省回落到本地开发默认值）：

```powershell
$env:PURIN_PASSWORD = '你的口令'
npm run smoke
npm run probe:home
```

---

## 四、数据库

本地库与账号已就绪：

- 库：`purin_blog`（`utf8mb4` / `utf8mb4_0900_ai_ci`）
- 账号：`purin`@`localhost`，仅授权 `purin_blog.*`
- `lower_case_table_names=1`（Windows 默认），因此**所有表名一律小写**，迁移到 Linux 生产（该值为 0）也不会出问题

十张表：`users` `posts` `tags` `post_tags` `media` `comments` `page_views` `friend_links` `site_settings` `drive_files`（网盘，见「十、网盘模块」）。

`posts` 上有全文索引：

```sql
FULLTEXT KEY ft_post (title, summary, content_md) WITH PARSER ngram
```

中文搜索依赖 MySQL 的 `ngram` 分词插件（`ngram_token_size=2`），建库时需确认插件为 `ACTIVE`：

```sql
SHOW PLUGINS;   -- 找 ngram
```

---

## 五、门禁开关（私有 ↔ 公开）

三个开关共同决定匿名访客能做什么：

```
anonymous_read_allowed  = SITE_PUBLIC AND ALLOW_ANONYMOUS_READ
anonymous_write_allowed = SITE_PUBLIC AND ALLOW_ANONYMOUS_WRITE
```

`SITE_PUBLIC=false` 时**永远**私有，后两个开关无效。

**私有阶段（默认）的表现**

| 请求 | 结果 |
| --- | --- |
| `GET /api/v1/posts` 等全部只读接口 | `401 Unauthorized` |
| `POST /api/v1/comments` | `401` |
| `/rss.xml` `/atom.xml` `/sitemap.xml` | `401` |
| `/robots.txt` | `User-agent: *` + `Disallow: /` |
| 页面 `<head>` | 无 `<link rel="alternate" type="application/rss+xml">` |
| 前端路由 | 未登录一律重定向 `/login`（首屏前完成会话解析，无内容闪屏） |
| 后台 `/admin/*` | 始终要求登录 |

**开放顺序（不可颠倒）**

1. `.env` 里 `SITE_PUBLIC=true` → 重启
2. `ALLOW_ANONYMOUS_READ=true` → 重启
3. 需要匿名评论再加 `ALLOW_ANONYMOUS_WRITE=true`
4. 最后由部署层移除边缘访问控制

回滚按相反顺序即可。后台「设置 → 访问门禁」会只读显示当前三项状态。

**站长专属内容**

归档是站长自己的「一眼看完所有文章」工具，即使在公开站点也对路人关闭：

| 位置 | 行为 |
| --- | --- |
| 导航栏 / 移动菜单 | 匿名访客看不到「归档」这一项（`SiteHeader.vue` 按登录态过滤，DB 里的 `nav_links` 同样过滤） |
| `/archive` 路由 | `meta.requiresAuth`，匿名直连被重定向到 `/login?redirect=/archive` |
| `GET /api/v1/archives` | 匿名一律 `401`，与站点公开开关无关 |
| `sitemap.xml` | 不输出 `/archive` |
| 首页入口 | 「开始阅读」指向 `/tags`；「查看全部 →」仅登录后显示 |

---

## 六、常用命令

| 命令 | 作用 |
| --- | --- |
| `npm start` | 起 MySQL（按需）+ API + Vite |
| `npm stop` | 停 API + Vite（`-StopMySql` 连 MySQL） |
| `npm run dev:api` | 只起 API（`--reload`） |
| `npm run dev:web` | 只起 Vite（默认 5173，可 `-- --port 5180`） |
| `npm run build` | `vue-tsc -b` 类型检查 + `vite build` 产物到 `frontend/dist` |
| `npm run smoke` | 端到端冒烟测试（需 API 已启动） |
| `npm run backup` | 备份库 + 媒体 + `.env` 模板到 `backups/*.zip` |
| `npm run restore` | 从最新备份恢复（`-Backup <zip>`、`-Force`、`-ReplaceMedia`） |
| `npm run check:disk` | 磁盘占用检查（>85% 告警，退出码 1） |
| `npm run e2e` | 浏览器端到端（需 API + 无头 Chrome 9222），验证编辑器保存链路 |
| `npm run probe:nav` | 逐路由比对导航栏 x 坐标，验证切页零横向位移（需 Chrome 9222） |
| `npm run probe:ui` | 验证弹窗/开关/Toast 的行为与可达性（需 Chrome 9222 + 管理员账号） |
| `npm run probe:controls` | 验证下拉选择与勾选框（Reka Select / Checkbox）的键盘与鼠标行为 |
| `npm run probe:header` | 验证移动端菜单（Reka Collapsible）的开合、`aria-expanded` 与路由后自动收起 |
| `npm run probe:pill` | 验证导航当前页胶囊（黑底白字）与跨页滑动动画、标签间距仍为 48px |
| `npm run probe:shell` | 验证导航常驻（登录页/后台不显示）、各页导航几何一致、短页面页脚贴底 |
| `npm run probe:fields` | 验证表单控件描边在明暗两主题下的对比度（WCAG 1.4.11 ≥3.0）与文字对比度（AA ≥4.5） |
| `npm run probe:home` | 验证首页结构：问候语 hero、两块卡片网格、上图下信息、桌面多列 / 手机单列（需 Chrome 9222） |
| `npm run probe:post` | 验证文章页版心：目录靠左窄栏、正文 ≥780px、标题/封面/正文左对齐、手机端目录收起（需 Chrome 9222） |

需要登录的脚本（`e2e`、`probe:ui`、`probe:controls`、`probe:fields`、`probe:home`、`probe:head`、`probe:layout`、`screenshot`、`shot-full`）统一从 `PURIN_USER` / `PURIN_PASSWORD` 取口令，缺省回落到本地开发默认值：

```powershell
$env:PURIN_PASSWORD = '你的口令'   # 在后台改过口令后必须设
npm run probe:home
```

也可以临时用 `--login <用户名> <口令>` 覆盖，例如 `node scripts/probe-home.mjs http://127.0.0.1:8000 --login admin my-pass`。凭据解析集中在 `scripts/credentials.mjs`，仓库里不再出现任何「当前有效口令」。

后端单独调试：

```powershell
cd backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
uv run python -m scripts.rerender_posts     # 改了 Markdown 渲染器后重刷历史文章的 content_html
```

---

## 七、备份与恢复

### 手动

```powershell
npm run backup                 # → backups\purin_blog_YYYYMMDD-HHmmss.zip
npm run restore                # 恢复最新一份（会先 TRUNCATE 九张表）
```

备份包内容：`db.sql`（结构 + 数据）、`media\`（原图与缩略图）、`.env.example`、`manifest.json`（各表行数，恢复后逐表核对）。

### 自动（已注册）

```powershell
powershell -ExecutionPolicy Bypass -File scripts\register-tasks.ps1
```

注册两个当前用户计划任务（无需管理员）：

| 任务名 | 频率 | 作用 |
| --- | --- | --- |
| `PurinBlog-Backup` | 每日 03:00 | 备份 + `-Keep 7` 轮转 |
| `PurinBlog-DiskCheck` | 每小时 | 磁盘 / 媒体目录 / 备份新鲜度告警 |

移除：`scripts\register-tasks.ps1 -Remove`。

> 恢复演练已验证：备份 → `TRUNCATE` 九张表 → 恢复 → 8 张表行数逐项一致。

---

## 八、日志与排错

| 位置 | 内容 |
| --- | --- |
| `data/logs/app.log` | 应用日志（JSON 行，含 `request_id` / `method` / `path` / `status` / `duration_ms` / `client`） |
| `data/logs/slow.log` | 慢查询（>250 ms 的 SQL，含语句与耗时） |
| `data/uvicorn.log` / `data/uvicorn.err.log` | API 进程标准输出/错误 |
| `data/vite.log` / `data/vite.err.log` | Vite dev server 日志 |

单次请求定位：从浏览器响应头拿 `X-Request-ID`，在 `app.log` 里 `Select-String` 该值即可还原整条链路。

常见问题：

| 现象 | 处理 |
| --- | --- |
| `Can't connect to MySQL` | `npm start` 会尝试拉起；也可手动拉起，但**必须指定工作目录**，否则 mysqld 会一直占用项目目录（见下方「目录被占用」一节）：`Start-Process 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe' -ArgumentList '--defaults-file="C:\ProgramData\MySQL\MySQL Server 8.0\my.ini"' -WorkingDirectory 'D:\MySQLData'` |
| 端口被占 | `npm stop` 后重试；API 默认 8000、Vite 5173 |
| `ModuleNotFoundError` | 停掉 uvicorn 后 `uv sync`（运行中的 venv 不能被重建） |
| 中文搜不到 | 确认 `ngram` 插件 ACTIVE、`ngram_token_size=2`；单字查询走 LIKE 兜底 |
| 上传 415 | 只接受 PNG/JPEG/GIF/WebP/BMP，按文件头魔数校验，改扩展名无效 |
| 上传 413 | 默认上限 10 MB（`MAX_UPLOAD_MB`） |

### 目录被占用（无法删除 / 重命名项目文件夹）

Windows 上，只要某个进程把目录设成「当前工作目录」，它就持有该目录句柄，目录在进程存活期间删不掉。
最常见的元凶是 `mysqld.exe`：用 `Start-Process` 拉起它时子进程会继承调用方的 CWD，如果当时 CWD 是项目根目录，MySQL 就会一直锁住它。

- 查是谁占着：`powershell -ExecutionPolicy Bypass -File scripts\release-dir-lock.ps1`
- 解锁（会结束占用进程，确认后再用）：加 `-Stop` 参数；`npm stop -- -StopMySql` 也能停 MySQL 并释放锁
- 根因修复：`scripts/start-dev.ps1` 现在用 `-WorkingDirectory` 把 mysqld 的工作目录设为 MySQL 的 `datadir`（默认 `D:\MySQLData`），不再占用项目目录
 |

---

## 九、安全与可访问性

- 富文本：markdown-it（`html:false`）+ bleach 白名单，`<script>`、`on*=` 属性、`javascript:` 协议全部剥离
- 评论：服务端 `html.escape()` 后把换行转 `<br>`，前端 `v-html` 渲染也安全
- 上传：文件头魔数校验 + Pillow 重编码（顺带去掉 EXIF）
- 认证：Argon2id；连续 5 次失败锁定 15 分钟；refresh token 轮换，登出即吊销
- 限流：登录 10 次/分钟、评论 5 次/分钟（按客户端 IP 滑动窗口，超限 429 + `Retry-After`）
- 生产环境（`APP_ENV=production`）自动关闭 `/docs`、`/redoc`、`/openapi.json`
- 可访问性：全站键盘可达、`:focus-visible` 焦点环、正文对比度 ≥ 4.5:1（`--c-ink-muted` 专为小字号文字准备）
- 排版：全站只用两档字重（400 正文 / 700 强调），代码高亮 CSS 由后端生成并`<link>`引入
- Lighthouse（本地，公开模式实测）：

  | 页面 | Performance | Accessibility | Best Practices | SEO | FCP | LCP | CLS |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 首页 `/` | 100 | 100 | 100 | 100 | 0.9s | 0.9s | 0 |
  | 文章页 `/posts/:slug` | 98 | 100 | 100 | 100 | 0.9s | 2.5s | 0 |

  私有模式下 SEO 固定 63，原因是 `robots.txt` 按要求 `Disallow: /`；`bf-cache` 为 Chrome 内部错误，无法从应用侧修复。

---

## 十、验收记录

| 项目 | 结果 |
| --- | --- |
| 端到端冒烟（44 端点） | 59 passed / 0 failed |
| 前端类型检查 + 构建 | `vue-tsc -b` 通过；`vite build` ✓ |
| 私有门禁 | 只读接口 401、feed 401、`robots.txt` Disallow、head 无 RSS alternate |
| 公开模式（演练后已回滚） | 匿名只读 200、匿名写仍 401、robots 带 Sitemap |
| 阅读数去重 | 同 IP 1 小时内 10 次刷新，`view_count` 只 +1，`page_views` 仅存 sha256 |
| 备份恢复 | 删库后完整恢复，行数逐表一致 |
| 磁盘告警 | >85% 退出码 1（实测 E: 87.7% 触发） |
| 计划任务 | `PurinBlog-Backup` / `PurinBlog-DiskCheck` 均 Ready |
| 视觉 | tokens 唯一真源（零硬编码色值）、390px 无溢出、深色无白底残留、减弱动效全关、首屏渐变与导航无缝衔接 |
| 字重 | 阅读端 7 页 + 后台 8 页逐页探针，全部只用 400 / 700 两档 |
| Lighthouse | 首页 100/100/100/100、文章页 98/100/100/100，CLS 0，首屏 LCP ≤ 2.5s（唯一未满分为 Chrome 内部 `bf-cache`） |
| 浏览器 e2e | 登录 → 新建文章 → 实时预览 → Ctrl+S → 路由跳转 → 刷新持久化 → 清理，9 项全过 |
| 网盘模块 | 后端冒烟 34 passed（上传/可见性/匿名门禁/下载计数/中文名）；后台页浅色/深色/390px 截图目检通过；私有模式匿名 `/api/v1/drive` 401 |
| 交互组件（Reka UI） | `scripts/probe-reka-ui.mjs` 30 项全过：弹窗居中 dx/dy=0、锁滚零横向位移、ESC 关闭、`role=dialog`+`aria-labelledby`、开关 `role=switch`/`aria-checked`/`label[for]` 对齐、Toast 在 `ol.toast-host > li` 内且 3.8s 自动消失、确认框标题正确 |
| 切页位移 | `scripts/probe-nav-shift.mjs`：6 个路由 `.site-nav__links` 的 x 全部 605.61，跨页 spread=0px |
| 表单控件（Reka Select / Checkbox） | `scripts/probe-controls.mjs` 26 项全过：状态下拉是 `role=combobox` 的按钮、ArrowDown 开合与 Esc 关闭、`aria-controls` 指向 listbox、选中回填「已发布」、页面零原生 `<select>`；置顶勾选框 `role=checkbox` 可点方框与文字切换；表格全选 4 个勾选框联动且批量栏显示「已选 3 篇」 |
| 移动端菜单（Reka Collapsible） | `scripts/probe-header.mjs` 21 项全过：390px 下触发按钮 `aria-expanded`/`aria-controls` 指向面板、面板收起时 `hidden`、展开列出全部公开项、点内链跳转后自动收起；1440px 下按钮隐藏、横向链接完整；匿名访问 `/archive` 被重定向到登录页 |
| 归档权限 | 归档只给站长看：导航里不出现「归档」、`/archive` 路由带 `requiresAuth`（匿名直连跳登录）、`GET /api/v1/archives` 匿名 401、`sitemap.xml` 不再输出 `/archive`、首页「开始阅读」改指 `/tags` |
| 导航间距 | 每个链接带 `padding: 7px 12px`（胶囊底色需要留白），`.site-nav__links` 的 `gap` 相应收为 `--s-3`(24px)，**文字与文字之间仍是 48px**；1440px 实测标签间距精确 `[48,48,48]` |
| 当前页胶囊 | `scripts/probe-nav-pill.mjs` 19 项全过：胶囊与激活项几何完全吻合（dx=0）、底色 `rgb(29,29,31)`、激活文字白、胶囊圆角 980px、未激活项透明次级灰、`transition` 只跑 `transform`/`width`（0.32s）；点「关于」后 90ms 采样 `translateX` 为 123.01（中途），最终停住——确认是「滑过去」而不是重新渲染。深色主题下胶囊自动反白 `rgb(245,245,247)`。文章页/搜索页没有激活项时胶囊留在原处并隐藏，**重新出现时靠 `:key` 换新节点重播 `pill-enter` 入场动画**——否则停在原 tab 上时位移为零，看起来就是「直接出现」 |
| 导航常驻 | `scripts/probe-shell.mjs` 11 项全过：5 个阅读页都有且只有一个 header、登录页与后台不渲染阅读端 header、各页 `navX`/`brandX` 完全一致、`.page-shell` 顶边紧贴 48px 导航、404 短页面文档高度恰为视口高且页脚贴底 |
| 首页版式 | 三段式：①`hero` 只放按时段变化的问候语（`<5 夜深了`、`<11 早上好`、`<13 中午好`、`<18 下午好`、其余 `晚上好`，有作者名时落款「，我是 X」），`min-height: 40vh`；②「最近文章」；③「公开资源」= 网盘里 `is_public` 的文件，图片类直接取内联预览当封面、其余用 `DriveFileIcon fill` 铺满 16:9 色块并按 `cqw` 缩放扩展名。两块都用「上图下信息」竖卡（`PostCard` / `.file-card`），`.card-grid` 为 `repeat(auto-fill, minmax(240px, 1fr))`：1440px 排 4 列各 255px、768px 排 2 列各 333px、390px 单列 342px，文档高 1703 / 2501 / 3060。资源区即使为空也保留版位，路人只看到「还没有公开的资源」，站长额外看到「去网盘开放几个 →」 |
| 首页公开资源 | 数据来自 `GET /api/v1/drive`（`ReadAccess` 门禁），首页取 8 条。私有模式下路人请求 401 时静默降级为空列表，不弹错条打断阅读。`npm run probe:home` 17 项覆盖：问候语存在且只有一行、hero 高度 360px（40vh，不再占满一屏）、两个区块顺序与网格数、每张卡「图片在上、标题在其下」、媒体位保持 16:9、桌面 4 列 255px、手机单列 342px 且无横向溢出、空态文案与「去网盘开放几个 →」仅站长可见 |
| 文章页版心 | 两栏 `grid-template-columns: 208px minmax(0, 1fr)`、`gap: 48px`、`width: 100%`。1440px 下目录 208px（x=174）、正文 836px（x=430）、标题与封面同为 1092px 并左对齐到 x=174；1100px 以下目录收起、正文回到 700px 窄栏；390px 正文 342px。**`width: 100%` 不能省**：父级 `.post-view` 是纵向 flex，`margin: 0 auto` 的优先级高于 stretch，只写 `max-width` 会让 grid 按 max-content 收缩成 611px、正文只剩 326px（改前就是这个状态）。`npm run probe:post` 覆盖以上全部几何 |
| 输入框可见性 | 表单控件统一白底 + `1px` 深描边（`--c-field` / `--c-field-border`，浅色 55% 黑、深色 55% 白，悬停 75%）。旧方案用 `--c-hairline`(8% 黑) 时描边与白色面板对比度仅 1.0x，肉眼分不出输入框边界；现实测浅色描边/面板 **4.742**、深色 **5.913**（WCAG 1.4.11 门槛 3.0），文字/底色 16.83 / 15.457（AA 门槛 4.5）。`npm run probe:fields` 覆盖登录页、搜索页、写文章、设置四页 × 明暗两主题 |
| 托管平台 DATABASE_URL | 面板给的 `mysql://…?ssl-mode=REQUIRED` 可原样粘贴，`config.py` 自动改写为 `mysql+asyncmy://…?ssl_check_hostname=false`。7 组输入实测（面板原样 / 已正确 / 本地 / `ssl=true` / `ssl_ca` / postgres / 带空格）解析出的连接参数 `unsupported kwargs` 全为空、口令原样还原；`MYSQL_URL` 与 `MYSQL_*` 两种注入方式也能自动拼出连接串 |
| 托管平台依赖 | `pillow` 固定 `12.2.0`（不是 `uv.lock` 的 13.x）：Pillow 13 不再发布 manylinux2014 轮子，旧镜像只能回退编译 sdist 并在 `RequiredDependencyException: zlib` 处失败——这正是 Altare「Python app 未能安装」的成因。`--only-binary :all:` 在 manylinux2014/manylinux_2_28 × x86_64/aarch64 × py3.12/3.13 六种组合下均解析出全部 46 包、零编译；Linux 上实跑 `app.services.media` 的 PNG→WebP 与魔数校验通过 |

---

## 十一、网盘模块

后台新增「网盘」（`/admin/drive`）：只有登录的管理员能上传与管理；每个文件可单独设置「是否对外开放」，开放的文件路人可下载。

- **上传**：单文件 ≤ `DRIVE_MAX_UPLOAD_MB`（默认 512MB），后端按 8MB 分块流式写盘并同步计算 sha256，不整文件读入内存。
- **可见性**：表格里的 AppSwitch 直接切换公开/私有（乐观更新，失败回滚）；公开文件出现在 `GET /api/v1/drive` 公开列表并计入统计。
- **下载**：`GET /api/v1/drive/{id}/{filename}`，`Content-Disposition` 按 RFC 6266 双段编码，中文文件名可正常另存；`?download=true` 时计数 +1。
- **安全**：站点级门禁永远优先于文件级开关 —— 下载端权限判断为 `user is None → 要求 is_public 且 anonymous_read_allowed`，因此**私有站点里路人无法通过枚举 id 拿到任何文件**；文件存放在 `data/drive/`（不进静态目录），下载必须过 FastAPI 权限检查。
- **存储配置**：`DRIVE_ROOT`（默认 `../data/drive`）、`DRIVE_URL`（默认 `/api/v1/drive`）、`DRIVE_MAX_UPLOAD_MB`（默认 512），见 `.env.example`。

---

## 十二、说明

- 本项目按计划书实现到 **M7（本机完整运行）**；第 8 章的 U 盘便携运行（M8）不在本次范围（需要真实 U 盘与换机实测）。
- 示例文章、示例封面、示例友链仅用于演示，后台可随时删除或替换。
- 文章没有设置封面时，列表与详情页会自动用一张渐变占位图（`frontend/src/components/CoverPlaceholder.vue`）：纯 CSS、无额外请求、不产生 CLS，配色由 slug 稳定派生，同一篇永远是同一张；深色模式单独一套更暗的色值。
- 站点名称、副标题、页脚、ICP、社交链接等全部在后台「设置」里改，**代码中没有任何域名或站点名硬编码**。

---

## 十三、部署到托管平台（Altare / 任意 PaaS）

本项目的本地工作流是 Windows 专用的（`scripts/*.ps1`、`.venv/Scripts`、`.npmrc` 把缓存钉在 `D:`）。托管平台跑的是 Linux，所以**不要**指望 `npm start` 那个脚本，而是显式给出三条命令。

### 1. 三条命令

以 Altare App Hosting 为例（任何支持自定义 install/build/start 的平台同理）。仓库里已经放好了 Linux 版脚本，面板上直接填这三行：

| 阶段 | 命令 |
| --- | --- |
| 安装 | `pip install -r backend/requirements.txt` |
| 构建 | `bash scripts/deploy-build.sh` |
| 启动 | `bash scripts/deploy-start.sh` |

- `requirements.txt` 是给 pip 类平台的固定版本清单；`backend/pyproject.toml` 仍是本地 uv 工作流的真源。
- **Python 版本必须显式选 3.12**：`asyncmy` 只有 cp312 的预编译 wheel，且 `pyproject.toml` 锁的是 `>=3.12,<3.13`。平台默认的 3.13 会去编译 C 扩展而失败。
- **`pillow` 在 `requirements.txt` 里固定为 `12.2.0`，不是 `uv.lock` 里的 13.x**，见下节。
- **启动脚本里已经包含 `alembic upgrade head` 与 `seed`**（都幂等），空库直接起服务会全 500，所以这三步不能省。脚本的取舍是：迁移失败重试 3 次后**仍然启动服务**，让 `/api/v1/health` 把 `database: error` 报出来——比进程秒退、平台只显示「The app stopped」要好排查得多。
- **端口同时兼容 `PORT` 与 `SERVER_PORT`**：Altare 两份文档说法不一致（`docs.altare.gg/apps` 说读 `PORT`，`docs.altare.gg/platform/connecting` 说读 `SERVER_PORT`），脚本取 `PORT` 优先、`SERVER_PORT` 兜底、最后 8000。硬编码 `$PORT` 在只注入 `SERVER_PORT` 的环境里会变成空串，uvicorn 直接 `Invalid value for '--port'` 退出。
- 仓库根的 `Procfile`（`web: bash scripts/deploy-start.sh`）让支持 Procfile 的平台免去手填启动命令。
- `deploy-build.sh` 里显式 `export NPM_CONFIG_CACHE=/tmp/npm-cache`：仓库根 `.npmrc` 把 npm 缓存钉在 `D:\Code\.cache\npm`，那个路径在 Linux 构建机上不存在。它还会在 `vue-tsc` 报错时只警告不中断——类型错误不该阻断一次能跑起来的部署。
- `.gitattributes` 把 `*.sh` 钉成 LF。CRLF 的 shebang 会让 Linux 报 `bad interpreter: /usr/bin/env bash^M`。
- 前端必须先 `npm run build`：`backend/app/main.py` 只在 `frontend/dist/index.html` 存在时才挂载静态资源并做 SPA 兜底。

### 2. 为什么 pillow 固定为 12.2.0

托管构建机的镜像通常比本机旧（glibc 2.17 / manylinux2014 基线）。Pillow 13 起**不再发布 manylinux2014 轮子**，只有 `manylinux_2_28`：

| Pillow | manylinux2014 轮子 | manylinux_2_28 轮子 |
| --- | --- | --- |
| `13.0.0` | 0 | 18 |
| `12.2.0` | 16 | 16 |

在旧镜像上拿不到轮子，pip 会回退去编译 sdist，然后因为镜像里没有 zlib / libjpeg 头文件而失败：

```
The headers or library files could not be found for zlib,
RequiredDependencyException: zlib
ERROR: Failed building wheel for pillow
```

这就是 Altare 上「Python app 未能安装」的真正原因（安装步骤的日志框是空的，看不出这条）。`12.2.0` 是**仍然发布 manylinux2014 轮子的最新版本**，所以整份清单回到了「纯下载轮子、零编译」。

已验证：`--only-binary :all:` 在 `manylinux2014` 与 `manylinux_2_28`、`x86_64` 与 `aarch64`、Python 3.12 与 3.13 六种组合下都能解析出全部包且不需要任何编译器；在 Linux 上装完后实跑了 `app.services.media` 的 PNG → WebP 转换与魔数校验。

### 3. 为什么 requirements.txt 里会有 cryptography

本项目自己一行 `cryptography` 代码都没写，但 `asyncmy`（MySQL 异步驱动）在 MySQL 8 默认的 `caching_sha2_password` 认证走「完整认证」分支时需要它来 RSA 加密口令。缺了它，连接会在驱动内部直接抛：

```
RuntimeError: 'cryptography' package is required for sha256_password
or caching_sha2_password auth methods
```

症状很有迷惑性：**进程不崩**，但 `alembic upgrade head` 三次全失败、表一张都没建，然后 `uvicorn` 起来了、`/` 返回 200，可所有查库的接口（文章、标签、登录）都是 500，平台的健康检查按 `/api/v1/health` 报 `database: error`。这正是 Altare 上「The app stopped」之外的第二种失败形态。

本地 `.venv` 因为装了别的工具链曾经「碰巧」有它，所以在 Windows 上从来没暴露过。现在它被写进 `pyproject.toml` 与 `requirements.txt` 两处，Linux 上一装即通。

### 4. 健康检查

填 **`/api/v1/health`**，不是 `/health`。`/health` 会命中 SPA 兜底返回 `index.html`（HTTP 200，但内容是前端页面），拿它当探针等于永远健康。真实探针返回 `{"status":"ok","database":"ok"}`。

### 5. DATABASE_URL：面板给什么就粘什么

托管面板通常给出这种**给 `mysql` 命令行用**的连接串：

```
mysql://user:pass@host:port/db?ssl-mode=REQUIRED
```

直接粘进 `DATABASE_URL` 即可，`backend/app/core/config.py` 的两个校验器会自动处理：

| 面板原样 | 程序改写为 | 原因 |
| --- | --- | --- |
| `mysql://` | `mysql+asyncmy://` | 本项目用的是 asyncmy 异步驱动 |
| `?ssl-mode=REQUIRED` | `?ssl_check_hostname=false` | `asyncmy.connect()` 没有 `ssl-mode` 参数，直接传会 `TypeError`；改写后仍走 TLS，只是不校验主机名 |
| `?ssl=true` | `?ssl_check_hostname=false` | SQLAlchemy 会把它解析成字符串 `'true'`，asyncmy 只接受 `True` / dict / `SSLContext` |
| `?ssl_ca=/path/ca.pem` | 原样保留 | 已有合法 SSL 参数时不再追加 |
| 非 `mysql://` | 原样返回 | 不动其他数据库的 URL |

如果面板是用「连接数据库到应用」的方式注入的 `MYSQL_URL` / `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE`，而没有设 `DATABASE_URL`，程序会用这些变量自动拼出连接串（密码里的 `@` `:` 等会被正确转义）。

> 口令里出现 `@` `: / ? # % &` 空格时仍需 URL 编码（`@`→`%40`、`:`→`%3A`、`/`→`%2F`、`#`→`%23`、`%`→`%25`、`?`→`%3F`、`&`→`%26`、空格→`%20`）。PowerShell 用 `[uri]::EscapeDataString('口令')`，Python 用 `from urllib.parse import quote; quote('口令', safe='')`。

### 6. 必须设置的环境变量

| 键 | 说明 |
| --- | --- |
| `DATABASE_URL` | 见上（或让 `MYSQL_*` 自动拼） |
| `SECRET_KEY` | 64 位十六进制，**每个部署环境都要单独生成** |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | 首次 `seed` 创建的管理员，口令 ≥ 10 位 |
| `SITE_URL` | 对外地址，robots / sitemap / RSS / canonical 都基于它 |
| `APP_ENV=production` | 会关掉 `/docs`、`/redoc`、`/openapi.json` |
| `SITE_PUBLIC` / `ALLOW_ANONYMOUS_READ` / `ALLOW_ANONYMOUS_WRITE` | 门禁三开关，见「五」 |
| `COOKIE_SECURE=true` | 走 HTTPS 时必开 |

### 7. 两个必须知道的限制

- **磁盘是临时的**：App Hosting 类平台每次 redeploy 都会替换文件系统，`data/media`（上传的图片）和 `data/drive`（网盘文件）会丢。要长期保存得接对象存储。
- **托管数据库可能只在平台内网可达**：某些平台给出的 `*.db.<平台域名>` 主机名在公共 DNS 里查不到（NXDOMAIN），只能从同平台的 app 内部访问。在本机拿那条 URL 连不上是正常现象，不代表配置错。
