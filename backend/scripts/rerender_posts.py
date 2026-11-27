"""Re-render every post's content_html/toc_json from its Markdown source.

Needed after a renderer fix (e.g. the code-fence nesting change): the HTML is
cached in the database, so historical rows keep the old markup until re-rendered.

Usage (from backend/):
    .venv\\Scripts\\python.exe -m scripts.rerender_posts
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import Post  # noqa: E402
from app.services import post_service as svc  # noqa: E402


async def main() -> None:
    async with SessionLocal() as db:
        posts = list((await db.execute(select(Post))).scalars())
        for post in posts:
            if not post.content_md:
                continue
            svc.apply_content(post, post.content_md, post.summary)
        await db.commit()
        print(f"[rerender] 已重渲染 {len(posts)} 篇文章")


if __name__ == "__main__":
    asyncio.run(main())
