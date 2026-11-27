"""Seed the database: admin account, default site settings, demo content.

Usage (from backend/):
    .venv\\Scripts\\python.exe -m scripts.seed            # admin + settings only
    .venv\\Scripts\\python.exe -m scripts.seed --demo     # also 3 sample posts
    .venv\\Scripts\\python.exe -m scripts.seed --force    # reset admin password
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import Post, User  # noqa: E402
from app.services import post_service as svc  # noqa: E402
from app.services.site_config import SiteConfigService  # noqa: E402

DEMO = [
    {
        "title": "写在开始之前",
        "summary": "这是一个新博客的第一篇文章，用来占位，也用来测试排版。",
        "tags": ["随笔"],
        "pinned": True,
        "body": """## 为什么写博客

把想法写下来，比留在脑子里可靠。

### 一些约定

- 正文 17px，行高 1.7
- 一屏之内只用两个字重
- 卡片没有边框，只有阴影

> 慢一点，写清楚一点。

```python
def hello(name: str) -> str:
    return f"你好，{name}"
```

最后，一切从简。
""",
    },
    {
        "title": "Markdown 元素陈列室",
        "summary": "标题、列表、表格、引用、代码块、图片——一次看完。",
        "tags": ["写作", "Markdown"],
        "pinned": False,
        "body": """## 标题

### 三级标题

正文里可以放 **加粗**、*斜体*、~~删除线~~、`行内代码` 和一个[链接](https://example.com)。

## 列表

1. 第一项
2. 第二项
   - 嵌套项
   - 另一个嵌套项

- [x] 已完成
- [ ] 未完成

## 表格

| 元素 | 用途 | 备注 |
| --- | --- | --- |
| 标题 | 分节 | h2 / h3 |
| 代码 | 示例 | Pygments |

## 引用

> 引用是别人的话，但排版是自己的事。

## 代码块

```javascript
const greet = (name) => `Hello, ${name}`;
console.log(greet("world"));
```

## 分隔线

---
""",
    },
    {
        "title": "关于排版的一点执念",
        "summary": "字距、行高、留白——看不见的细节决定了阅读的舒适度。",
        "tags": ["设计", "随笔"],
        "pinned": False,
        "body": """## 负字距

大标题需要负字距，否则字与字之间会显得松散。

## 留白

留白不是空，是呼吸。

### 间距阶梯

8 / 16 / 24 / 32 / 48 / 64 / 80 / 100，够用了。

## 克制

一屏之内不超过两个字重，一行之内不超过三种颜色。
""",
    },
]


async def _seed_admin(force: bool) -> None:
    async with SessionLocal() as db:
        user = (await db.execute(select(User).where(User.username == settings.admin_username))).scalar_one_or_none()
        if user is None:
            user = User(
                username=settings.admin_username,
                password_hash=hash_password(settings.admin_password),
                email=None,
                is_active=True,
            )
            db.add(user)
            await db.commit()
            print(f"[seed] 管理员已创建：{settings.admin_username}")
        elif force:
            user.password_hash = hash_password(settings.admin_password)
            await db.commit()
            print(f"[seed] 管理员密码已重置：{settings.admin_username}")
        else:
            print(f"[seed] 管理员已存在，跳过：{settings.admin_username}")


async def _seed_settings() -> None:
    async with SessionLocal() as db:
        service = SiteConfigService(db)
        existing = await service.get_all()
        rows = await service._rows()  # noqa: SLF001 - internal read is intentional here
        if rows:
            print(f"[seed] 站点配置已有 {len(rows)} 项，跳过")
            return
        await service.set_many(dict(existing))
        print("[seed] 站点配置已写入默认值")


async def _seed_demo() -> None:
    async with SessionLocal() as db:
        admin = (await db.execute(select(User).where(User.username == settings.admin_username))).scalar_one()
        existing = (await db.execute(select(Post.id).limit(1))).scalars().first()
        if existing:
            print("[seed] 已有文章，跳过示例内容")
            return
        now = datetime.now()
        for index, item in enumerate(DEMO):
            post = Post(
                title=item["title"],
                summary=item["summary"],
                slug=await svc.allocate_slug(db, item["title"], None),
                status="published",
                is_pinned=item["pinned"],
                sort_weight=0,
                author_id=admin.id,
                published_at=now - timedelta(days=index * 3),
                content_md="",
                content_html="",
            )
            svc.apply_content(post, item["body"], item["summary"])
            post.tags = await svc.ensure_tags(db, item["tags"])
            db.add(post)
        await db.commit()
        print(f"[seed] 已写入 {len(DEMO)} 篇示例文章")


async def main() -> None:
    parser = argparse.ArgumentParser(description="purin-blog seed")
    parser.add_argument("--demo", action="store_true", help="同时写入示例文章")
    parser.add_argument("--force", action="store_true", help="重置管理员密码")
    args = parser.parse_args()

    await _seed_admin(args.force)
    await _seed_settings()
    if args.demo:
        await _seed_demo()


if __name__ == "__main__":
    asyncio.run(main())
