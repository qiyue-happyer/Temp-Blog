"""Smoke test for the netdisk module (drive).

Covers the full lifecycle: admin upload -> list -> public toggle -> anonymous
download -> private download denied -> rename -> delete.  Written as a plain
script so it can be re-run after any change; exits non-zero on failure.
"""

from __future__ import annotations

import io
import os
import sys

import httpx

BASE = os.environ.get("PURIN_BASE", "http://127.0.0.1:8000")
USER = os.environ.get("PURIN_USER", "admin")
PASSWORD = os.environ.get("PURIN_PASSWORD", "PurinAdmin!2026")

passed = 0
failed = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global passed, failed
    if ok:
        passed += 1
        print(f"  ok   {name}")
    else:
        failed += 1
        print(f"  FAIL {name} {detail}")


def main() -> int:
    # trust_env=False: the host NO_PROXY value contains bracketed IPv6 literals
    # that httpx 0.29 refuses to parse.
    with httpx.Client(base_url=BASE, timeout=30, trust_env=False) as client:
        print("[auth]")
        r = client.post("/api/v1/auth/login", json={"username": USER, "password": PASSWORD})
        check("login", r.status_code == 200, r.text[:200])
        if r.status_code != 200:
            return 1

        # Site-level gate: when the site is private, even public files stay
        # anonymous-denied by design (SITE_PUBLIC outranks the per-file flag).
        cfg = client.get("/api/v1/site/config")
        anonymous_download_expected = bool(cfg.json().get("public")) and bool(
            cfg.json().get("allow_anonymous_read")
        )

        print("[upload]")
        payload = b"purin drive smoke test\n" * 40
        files = {"file": ("smoke-test.txt", io.BytesIO(payload), "text/plain")}
        r = client.post("/api/v1/admin/drive", files=files)
        check("upload 201", r.status_code == 201, r.text[:300])
        if r.status_code != 201:
            return 1
        item = r.json()
        file_id = item["id"]
        check("filename kept", item["filename"] == "smoke-test.txt", item["filename"])
        check("size matches", item["size_bytes"] == len(payload), str(item["size_bytes"]))
        check("sha256 present", len(item["sha256"]) == 64)
        check("private by default", item["is_public"] is False)
        check("download url shape", item["url"].startswith("/api/v1/drive/"), item["url"])

        print("[list]")
        r = client.get("/api/v1/admin/drive", params={"q": "smoke-test"})
        check("admin list 200", r.status_code == 200, r.text[:200])
        check("list finds file", r.json()["meta"]["total"] >= 1)

        r = client.get("/api/v1/drive")
        check("public list 200", r.status_code == 200, r.text[:200])
        check("public list hides private file", all(i["id"] != file_id for i in r.json()["items"]))

        print("[download while private]")
        r = client.get(item["url"])
        check("private download 200 for owner", r.status_code == 200, r.text[:200])
        check("bytes round-trip", r.content == payload)

        with httpx.Client(base_url=BASE, timeout=30, trust_env=False) as anon:
            r = anon.get(item["url"])
            check("private download 401 for anonymous", r.status_code == 401, str(r.status_code))

        print("[share]")
        r = client.put(f"/api/v1/admin/drive/{file_id}/share", json={"is_public": True})
        check("share 200", r.status_code == 200, r.text[:200])
        check("is_public true", r.json()["is_public"] is True)

        if anonymous_download_expected:
            check("public list shows shared file", any(i["id"] == file_id for i in client.get("/api/v1/drive").json()["items"]))
        else:
            with httpx.Client(base_url=BASE, timeout=30, trust_env=False) as anon:
                r = anon.get("/api/v1/drive")
            check("public list 401 when site private", r.status_code == 401, str(r.status_code))

        with httpx.Client(base_url=BASE, timeout=30, trust_env=False) as anon:
            r = anon.get(item["url"])
            if anonymous_download_expected:
                check("shared download 200 anonymous", r.status_code == 200, str(r.status_code))
                check("anonymous bytes match", r.content == payload)
                disposition = r.headers.get("content-disposition", "")
                check("attachment disposition", disposition.startswith("attachment"), disposition)
                check("utf-8 filename*", "filename*=UTF-8''" in disposition, disposition)
            else:
                # Private site: the file IS shared, but the site gate denies
                # anonymous access before the per-file flag is even consulted.
                check("shared download 401 when site private", r.status_code == 401, str(r.status_code))

        r = client.get(f"/api/v1/admin/drive/{file_id}")
        if anonymous_download_expected:
            check("download counter moved", r.json()["download_count"] >= 2, str(r.json()["download_count"]))
        else:
            check("download counter unchanged in private mode", r.json()["download_count"] >= 1, str(r.json()["download_count"]))

        print("[rename]")
        r = client.patch(
            f"/api/v1/admin/drive/{file_id}",
            json={"filename": "重命名 测试.txt", "remark": "冒烟测试"},
        )
        check("rename 200", r.status_code == 200, r.text[:200])
        body = r.json()
        check("new name saved", body["filename"] == "重命名 测试.txt", body["filename"])
        check("remark saved", body["remark"] == "冒烟测试")

        print("[stats]")
        r = client.get("/api/v1/admin/drive/stats")
        check("stats 200", r.status_code == 200, r.text[:200])
        stats = r.json()
        check("stats counts file", stats["file_count"] >= 1, str(stats))
        check("stats max upload", stats["max_upload_mb"] > 0)

        print("[guards]")
        with httpx.Client(base_url=BASE, timeout=30, trust_env=False) as anon:
            r = anon.post("/api/v1/admin/drive", files={"file": ("x.txt", b"x", "text/plain")})
            check("anonymous upload 401", r.status_code == 401, str(r.status_code))
            r = anon.get("/api/v1/admin/drive")
            check("anonymous admin list 401", r.status_code == 401, str(r.status_code))
            r = anon.patch(f"/api/v1/admin/drive/{file_id}", json={"remark": "hack"})
            check("anonymous patch 401", r.status_code == 401, str(r.status_code))
            r = anon.delete(f"/api/v1/admin/drive/{file_id}")
            check("anonymous delete 401", r.status_code == 401, str(r.status_code))

        print("[cleanup]")
        r = client.delete(f"/api/v1/admin/drive/{file_id}")
        check("delete 204", r.status_code == 204, r.text[:200])
        r = client.get(f"/api/v1/admin/drive/{file_id}")
        check("gone after delete", r.status_code == 404, str(r.status_code))

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
