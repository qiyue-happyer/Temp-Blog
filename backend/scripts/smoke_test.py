"""End-to-end API smoke test against a running server.

    .venv\\Scripts\\python.exe -m scripts.smoke_test [--base http://127.0.0.1:8000]

The admin password is read from ``PURIN_PASSWORD`` (falls back to the local
development default). Set it after changing the password in the admin UI:

    $env:PURIN_PASSWORD = 'your-password'; .venv\\Scripts\\python.exe -m scripts.smoke_test

Covers every endpoint group: auth, posts, tags, comments, media, site, search,
archives, feeds and the private/public gate. Exits non-zero on the first hard
failure so it can be used as a pre-deploy check.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
from datetime import datetime, timedelta

import httpx

PASS = 0
FAIL = 0

# 口令不写死在源码里：默认值与本地 backend/.env 的 ADMIN_PASSWORD 一致，
# 改过口令后设 PURIN_USER / PURIN_PASSWORD 再跑。
ADMIN_USER = os.environ.get("PURIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("PURIN_PASSWORD", "PurinAdmin!2026")


def check(label: str, condition: bool, detail: str = "") -> None:
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  ok   {label}")
    else:
        FAIL += 1
        print(f"  FAIL {label} {detail}")


def png_bytes() -> bytes:
    """A 2x2 red PNG, hand-assembled so Pillow is not required here."""
    import struct
    import zlib

    raw = b"".join(b"\x00" + b"\xff\x00\x00" * 2 for _ in range(2))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def run(base: str) -> None:
    # trust_env=False: the host's NO_PROXY contains a bracketed IPv6 literal
    # ("[::1]") that httpx 0.29 fails to parse as a URL pattern.
    client = httpx.Client(base_url=base, timeout=30.0, follow_redirects=False, trust_env=False)
    admin = ADMIN_USER
    password = ADMIN_PASSWORD

    print("\n[auth]")
    # A deliberately wrong password: the assertion is that login is refused.
    wrong_password = "wrong-password"  # nosec B105
    r = client.post("/api/v1/auth/login", json={"username": admin, "password": wrong_password})
    check("wrong password rejected", r.status_code == 401, str(r.status_code))
    r = client.post("/api/v1/auth/login", json={"username": admin, "password": password})
    check("login ok", r.status_code == 200, r.text[:200])
    token = r.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    check("refresh cookie set", "refresh_token" in client.cookies, str(client.cookies))
    r = client.get("/api/v1/auth/me")
    check("me", r.status_code == 200 and r.json()["username"] == admin, r.text[:200])

    r = client.post("/api/v1/auth/refresh")
    check("refresh rotates", r.status_code == 200, r.text[:200])
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

    print("\n[posts]")
    stamp = datetime.now().strftime("%H%M%S")
    r = client.post(
        "/api/v1/posts",
        json={
            "title": f"冒烟测试 {stamp}",
            "content_md": "## 小节\n\n正文 **加粗**\n\n```python\nprint(1)\n```",
            "status": "draft",
            "tags": ["冒烟", "测试"],
        },
    )
    check("create draft", r.status_code == 201, r.text[:300])
    post = r.json()
    post_id = post["id"]
    check("slug allocated", bool(post["slug"]), str(post))
    check("toc built", len(post.get("toc") or []) == 1, str(post.get("toc")))
    check("html sanitised", "<script" not in post["content_html"])

    r = client.put(
        f"/api/v1/posts/{post_id}",
        json={"title": f"冒烟测试 {stamp} 已发布", "content_md": post["content_md"], "status": "published"},
    )
    check("publish", r.status_code == 200 and r.json()["status"] == "published", r.text[:300])
    slug = r.json()["slug"]

    r = client.get(f"/api/v1/posts/{slug}")
    check("detail by slug", r.status_code == 200 and r.json()["id"] == post_id, r.text[:200])
    r = client.get(f"/api/v1/posts/{slug}/adjacent")
    check("adjacent", r.status_code == 200, r.text[:200])
    r = client.get(f"/api/v1/posts/{slug}/related")
    check("related", r.status_code == 200, r.text[:200])

    r = client.get("/api/v1/posts", params={"size": 50})
    check("list contains new post", r.status_code == 200 and any(i["id"] == post_id for i in r.json()["items"]))

    # scheduled post must not leak into the public list
    future = (datetime.now() + timedelta(days=2)).isoformat()
    r = client.post(
        "/api/v1/posts",
        json={"title": f"未来文章 {stamp}", "content_md": "还没到时间", "status": "scheduled", "published_at": future},
    )
    check("schedule create", r.status_code == 201, r.text[:300])
    sched_id = r.json()["id"]
    r = client.get("/api/v1/posts", params={"size": 50})
    check("scheduled hidden from list", all(i["id"] != sched_id for i in r.json()["items"]))
    r = client.delete(f"/api/v1/posts/{sched_id}", params={"permanent": True})
    check("hard delete", r.status_code == 204, str(r.status_code))

    r = client.delete(f"/api/v1/posts/{post_id}")
    check("soft delete", r.status_code == 204)
    r = client.get("/api/v1/posts/trash")
    check("trash lists it", any(i["id"] == post_id for i in r.json()["items"]), r.text[:300])

    # 回收站里的文章不能出现在文章列表里，而且列表的 total 必须和
    # 实际返回的行数一致（曾经出现过「表格 2 行、标题写共 1 篇」）。
    r = client.get("/api/v1/posts", params={"status": "all", "size": 50})
    listing = r.json()
    check(
        "trashed post hidden from admin list",
        all(i["id"] != post_id for i in listing["items"]),
        str(listing["items"]),
    )
    check(
        "list total matches returned rows",
        listing["meta"]["total"] == len(listing["items"]),
        f"total={listing['meta']['total']} rows={len(listing['items'])}",
    )

    r = client.post(f"/api/v1/posts/{post_id}/restore")
    check("restore", r.status_code == 200, r.text[:200])

    print("\n[post validation]")
    r = client.post("/api/v1/posts", json={"title": "", "content_md": ""})
    check("empty title rejected", r.status_code == 422, str(r.status_code))
    r = client.get("/api/v1/posts/does-not-exist-xyz")
    check("missing slug 404", r.status_code == 404, str(r.status_code))

    print("\n[tags]")
    r = client.post("/api/v1/tags", json={"name": f"临时标签{stamp}"})
    check("create tag", r.status_code in (200, 201), r.text[:200])
    tag_id = r.json()["id"] if r.status_code in (200, 201) else None
    r = client.get("/api/v1/tags")
    check("tag list", r.status_code == 200 and isinstance(r.json(), list), r.text[:200])
    if tag_id:
        r = client.put(f"/api/v1/tags/{tag_id}", json={"name": f"改名标签{stamp}"})
        check("rename tag", r.status_code == 200, r.text[:200])
        r = client.post("/api/v1/tags", json={"name": f"待合并{stamp}"})
        merge_id = r.json()["id"]
        r = client.post("/api/v1/tags/merge", json={"from": merge_id, "to": tag_id})
        check("merge tag", r.status_code == 200, r.text[:200])
        r = client.delete(f"/api/v1/tags/{tag_id}")
        check("delete tag", r.status_code in (200, 204), r.text[:200])

    print("\n[comments]")
    r = client.post(
        "/api/v1/comments",
        json={"post_id": post_id, "author_name": "访客甲", "email": "a@example.com", "content": "第一条 <b>评论</b>"},
    )
    check("comment created", r.status_code == 201, r.text[:200])
    comment_id = r.json()["id"]
    check("comment escaped", "&lt;b&gt;" in (r.json().get("content") or ""), r.text[:200])
    r = client.get("/api/v1/comments", params={"post_id": post_id})
    # In private mode an anonymous visitor is blocked outright by the read gate
    # (401); in public mode the pending comment must not appear in the tree.
    anon = httpx.Client(base_url=base, timeout=30.0, trust_env=False)
    r_anon = anon.get("/api/v1/comments", params={"post_id": post_id})
    anon.close()
    if r_anon.status_code == 401:
        check("pending hidden from anonymous", True, "private mode gate 401")
    else:
        body = r_anon.json()
        ids = [c["id"] for c in body] if isinstance(body, list) else []
        check("pending hidden from anonymous", comment_id not in ids, r_anon.text[:200])

    r = client.get("/api/v1/admin/comments", params={"status": "pending"})
    check("admin list", r.status_code == 200, r.text[:200])
    r = client.patch(f"/api/v1/admin/comments/{comment_id}", json={"status": "approved"})
    check("approve", r.status_code == 200, r.text[:200])
    r = client.get("/api/v1/comments", params={"post_id": post_id})
    check("approved visible", any(c["id"] == comment_id for c in r.json()), r.text[:200])
    r = client.post(
        "/api/v1/comments",
        json={"post_id": post_id, "author_name": "访客乙", "content": "回复", "parent_id": comment_id},
    )
    check("reply", r.status_code == 201, r.text[:200])
    reply_id = r.json()["id"]
    r = client.post("/api/v1/admin/comments/bulk", json={"ids": [comment_id, reply_id], "action": "spam"})
    check("bulk spam", r.status_code == 200, r.text[:200])
    r = client.delete(f"/api/v1/admin/comments/{comment_id}")
    check("delete comment", r.status_code in (200, 204), r.text[:200])

    print("\n[media]")
    files = {"file": ("pixel.png", io.BytesIO(png_bytes()), "image/png")}
    r = client.post("/api/v1/media", files=files)
    check("upload png", r.status_code in (200, 201), r.text[:300])
    media = r.json() if r.status_code in (200, 201) else {}
    if media:
        check("webp stored", media["url"].endswith(".webp"), str(media))
        r2 = client.post("/api/v1/media", files={"file": ("pixel2.png", io.BytesIO(png_bytes()), "image/png")})
        check("second identical upload deduped", r2.status_code in (200, 201) and r2.json()["id"] == media["id"])
        r = client.get("/api/v1/media")
        check("media list", r.status_code == 200, r.text[:200])
        r = client.delete(f"/api/v1/media/{media['id']}", params={"force": True})
        check("media delete", r.status_code in (200, 204), r.text[:200])

    r = client.post("/api/v1/media", files={"file": ("evil.png", io.BytesIO(b"not an image"), "image/png")})
    check("magic sniff rejects", r.status_code == 415, str(r.status_code))

    print("\n[site]")
    r = client.get("/api/v1/site/config")
    check("public config", r.status_code == 200 and "title" in r.json(), r.text[:200])
    config = r.json()
    r = client.put(
        "/api/v1/site/config",
        json={"title": config["title"], "subtitle": config["subtitle"], "description": config["description"]},
    )
    check("update config", r.status_code == 200, r.text[:300])
    # Remember the real about page so the test can put it back afterwards.
    about_backup = client.get("/api/v1/site/about").json().get("content_md", "")
    r = client.put("/api/v1/site/about", json={"about_md": "## 关于\n\n这是一个测试简介。"})
    check("update about", r.status_code == 200, r.text[:200])
    r = client.get("/api/v1/site/about")
    check("read about", r.status_code == 200 and "关于" in r.json()["content_html"], r.text[:200])

    r = client.post(
        "/api/v1/site/links",
        json={"name": "示例站", "url": "https://example.com", "description": "友链测试"},
    )
    check("create link", r.status_code in (200, 201), r.text[:200])
    link_id = r.json().get("id") if r.status_code in (200, 201) else None
    if link_id:
        r = client.put(f"/api/v1/site/links/{link_id}", json={"name": "示例站", "url": "https://example.org"})
        check("update link", r.status_code == 200, r.text[:200])
        r = client.delete(f"/api/v1/site/links/{link_id}")
        check("delete link", r.status_code in (200, 204), r.text[:200])

    print("\n[search / archives / feeds]")
    r = client.get("/api/v1/search", params={"q": "冒烟"})
    check("search", r.status_code == 200, r.text[:200])
    r = client.get("/api/v1/search", params={"q": "a"})
    check("short query falls back", r.status_code == 200, r.text[:200])
    r = client.get("/api/v1/archives")
    check("archives", r.status_code == 200 and isinstance(r.json(), list), r.text[:200])
    # 归档只给站长看：即使是公开站点，匿名请求也必须 401。
    anon = httpx.Client(base_url=base, timeout=30.0, trust_env=False)
    r_anon = anon.get("/api/v1/archives")
    anon.close()
    check("archives require login", r_anon.status_code == 401, str(r_anon.status_code))
    for path, marker in (("/rss.xml", "<rss"), ("/atom.xml", "<feed"), ("/sitemap.xml", "<urlset")):
        r = client.get(path)
        check(f"{path} 200", r.status_code == 200 and marker in r.text, str(r.status_code))
    r = client.get("/sitemap.xml")
    check("sitemap omits owner-only archive", "/archive" not in r.text, r.text[:200])

    print("\n[cleanup]")
    r = client.delete(f"/api/v1/posts/{post_id}", params={"permanent": True})
    check("cleanup post", r.status_code == 204, str(r.status_code))
    if about_backup:
        r = client.put("/api/v1/site/about", json={"about_md": about_backup})
        check("restore about page", r.status_code == 200, r.text[:200])
    # The test's own tags ("冒烟" / "测试") were created on the fly; drop them so
    # repeated runs do not pile up empty tags in the real database.
    for tag in client.get("/api/v1/tags").json():
        if tag["name"] in {"冒烟", "测试"} and tag.get("post_count", 0) == 0:
            client.delete(f"/api/v1/tags/{tag['id']}")

    print(f"\n{PASS} passed, {FAIL} failed")
    if FAIL:
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    run(args.base)


if __name__ == "__main__":
    main()
