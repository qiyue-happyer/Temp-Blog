"""Pydantic DTOs shared across routers."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageMeta(BaseModel):
    page: int
    size: int
    total: int
    pages: int


class Page(BaseModel, Generic[T]):
    items: list[T]
    meta: PageMeta


# --- auth ------------------------------------------------------------------


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class UserOut(ORMModel):
    id: int
    username: str
    email: str | None = None
    last_login_at: datetime | None = None


class PasswordChange(BaseModel):
    old_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


# --- tags ------------------------------------------------------------------


class TagOut(ORMModel):
    id: int
    name: str
    slug: str
    post_count: int = 0


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    slug: str | None = Field(default=None, max_length=50)


class TagUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    slug: str | None = Field(default=None, max_length=50)


class TagMerge(BaseModel):
    """Matches the documented contract ``{from, to}``."""

    model_config = ConfigDict(populate_by_name=True)

    from_id: int = Field(alias="from")
    to_id: int = Field(alias="to")


# --- posts -----------------------------------------------------------------


class PostBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    slug: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=500)
    content_md: str = ""
    cover_url: str | None = Field(default=None, max_length=500)
    status: Literal["draft", "scheduled", "published"] = "draft"
    is_pinned: bool = False
    sort_weight: int = 0
    tags: list[str] = Field(default_factory=list)
    published_at: datetime | None = None


class PostCreate(PostBase):
    pass


class PostUpdate(PostBase):
    # None = this request did not mention tags; keep the existing associations.
    # An explicit empty list still means "clear all tags".
    # Inheriting PostBase's default_factory=list made *any* PUT that omitted
    # tags wipe every post_tag association (sync_tags deletes before insert).
    tags: list[str] | None = None


class PostListItem(ORMModel):
    id: int
    slug: str
    title: str
    summary: str | None
    cover_url: str | None
    status: str
    is_pinned: bool
    sort_weight: int
    view_count: int
    like_count: int = 0
    word_count: int
    reading_min: int
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    tags: list[TagOut] = Field(default_factory=list)
    comment_count: int = 0


class PostDetail(PostListItem):
    content_html: str = ""
    content_md: str | None = None
    toc: list[dict[str, Any]] = Field(default_factory=list)


class PostAdminDetail(PostDetail):
    pass


class AdjacentPosts(BaseModel):
    prev: PostListItem | None = None
    next: PostListItem | None = None


class LikeOut(BaseModel):
    liked: bool
    like_count: int


class TagCountOut(BaseModel):
    id: int
    name: str
    slug: str
    post_count: int


class MonthCountOut(BaseModel):
    year: int
    month: int
    count: int


class SiteOverviewOut(BaseModel):
    """首页信息条 + 侧栏用的公开汇总，只统计路人看得到的文章。"""

    post_count: int
    tag_count: int
    total_views: int
    total_likes: int
    total_words: int
    first_published: date | None
    latest_published: date | None
    tags: list[TagCountOut]
    months: list[MonthCountOut]


class ScheduleRequest(BaseModel):
    published_at: datetime


# --- comments --------------------------------------------------------------


class CommentCreate(BaseModel):
    post_id: int
    parent_id: int | None = None
    author_name: str = Field(min_length=1, max_length=80)
    email: str | None = Field(default=None, max_length=255)
    website: str | None = Field(default=None, max_length=500)
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("email")
    @classmethod
    def _email_shape(cls, value: str | None) -> str | None:
        if value and ("@" not in value or "." not in value.split("@")[-1]):
            raise ValueError("邮箱格式不正确")
        return value

    @field_validator("website")
    @classmethod
    def _website_shape(cls, value: str | None) -> str | None:
        if value and not value.startswith(("http://", "https://")):
            return f"https://{value}"
        return value


class CommentOut(ORMModel):
    id: int
    post_id: int
    parent_id: int | None
    author_name: str
    website: str | None
    content: str
    status: str
    created_at: datetime
    replies: list[CommentOut] = Field(default_factory=list)


class CommentAdminOut(CommentOut):
    email: str | None = None
    ip: str | None = None
    user_agent: str | None = None
    post_title: str | None = None
    post_slug: str | None = None


class CommentStatusUpdate(BaseModel):
    status: Literal["pending", "approved", "spam"]


class CommentBulk(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)
    action: Literal["approve", "pending", "spam", "delete"]


# --- media -----------------------------------------------------------------


class MediaOut(ORMModel):
    id: int
    filename: str
    url: str
    thumb_url: str | None = None
    mime_type: str
    size_bytes: int
    width: int | None
    height: int | None
    ref_count: int
    uploaded_at: datetime


# --- netdisk ---------------------------------------------------------------


class DriveFileOut(ORMModel):
    id: int
    filename: str
    url: str
    mime_type: str
    ext: str
    size_bytes: int
    sha256: str
    is_public: bool
    is_image: bool
    download_count: int
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class DriveUpdate(BaseModel):
    """Only the display name and the note are editable - the bytes never change."""

    model_config = ConfigDict(extra="forbid")

    filename: str | None = Field(default=None, min_length=1, max_length=200)
    remark: str | None = Field(default=None, max_length=255)


class DriveShareUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_public: bool


# --- site ------------------------------------------------------------------


class FriendLinkOut(ORMModel):
    id: int
    name: str
    url: str
    avatar: str | None
    description: str | None
    sort_weight: int
    is_visible: bool


class FriendLinkIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=1, max_length=500)
    avatar: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=255)
    sort_weight: int = 0
    is_visible: bool = True

    @field_validator("url")
    @classmethod
    def _url_scheme(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.lower().startswith(("http://", "https://")):
            raise ValueError("链接必须以 http:// 或 https:// 开头")
        return cleaned

    @field_validator("avatar")
    @classmethod
    def _avatar_shape(cls, value: str | None) -> str | None:
        if not value:
            return value
        cleaned = value.strip()
        if cleaned.startswith("/") or cleaned.lower().startswith(("http://", "https://")):
            return cleaned
        raise ValueError("头像地址必须是站内路径或 http(s) 链接")


class SiteConfigOut(BaseModel):
    title: str
    subtitle: str
    description: str
    keywords: str
    footer_text: str
    copyright: str
    icp: str
    author: str
    avatar: str
    favicon: str
    default_og_image: str
    social_links: list[dict[str, Any]]
    nav_links: list[dict[str, Any]]
    theme: dict[str, Any]
    hero_title: str
    hero_kicker: str
    hero_lead: str
    hero_cta_primary: str
    hero_cta_secondary: str
    posts_per_page: int
    comments_enabled: bool
    public: bool
    allow_anonymous_read: bool
    allow_anonymous_write: bool


class SiteConfigUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    subtitle: str | None = None
    description: str | None = None
    keywords: str | None = None
    footer_text: str | None = None
    copyright: str | None = None
    icp: str | None = None
    author: str | None = None
    avatar: str | None = None
    favicon: str | None = None
    default_og_image: str | None = None
    social_links: list[dict[str, Any]] | None = None
    nav_links: list[dict[str, Any]] | None = None
    theme: dict[str, Any] | None = None
    hero_title: str | None = Field(default=None, max_length=200)
    hero_kicker: str | None = Field(default=None, max_length=80)
    hero_lead: str | None = Field(default=None, max_length=300)
    hero_cta_primary: str | None = Field(default=None, max_length=20)
    hero_cta_secondary: str | None = Field(default=None, max_length=20)
    posts_per_page: int | None = Field(default=None, ge=1, le=100)
    comments_enabled: bool | None = None


class AboutOut(BaseModel):
    content_md: str
    content_html: str
    updated_at: datetime | None = None


class AboutUpdate(BaseModel):
    """Accepts ``content_md`` (canonical) or ``about_md`` (legacy alias)."""

    model_config = ConfigDict(populate_by_name=True)

    content_md: str = Field(default="", alias="about_md")


# --- search / archive ------------------------------------------------------


class SearchHit(BaseModel):
    id: int
    slug: str
    title: str
    snippet: str
    published_at: datetime | None
    tags: list[TagOut] = Field(default_factory=list)
    score: float = 0


class SearchResponse(BaseModel):
    q: str
    total: int
    items: list[SearchHit]
    took_ms: int


class ArchiveGroup(BaseModel):
    year: int
    months: list[dict[str, Any]]


class HealthOut(BaseModel):
    status: str
    time: datetime
    database: str


# --- scheduled tasks (Windows only) ---------------------------------------


class ScheduledTaskOut(BaseModel):
    task: str
    name: str
    enabled: bool
    state: str


class ScheduledTasksOut(BaseModel):
    supported: bool
    tasks: list[ScheduledTaskOut]


# --- access gates (env defaults + DB overrides) -----------------------------


class GateOut(BaseModel):
    site_public: bool
    allow_anonymous_read: bool
    allow_anonymous_write: bool
    sources: dict[str, str]
    env_defaults: dict[str, bool]


class GateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


# --- backups (one-click pack) ----------------------------------------------


class BackupEntryOut(BaseModel):
    filename: str
    size_bytes: int
    created_at: datetime
    includes: list[str] = Field(default_factory=list)


class BackupListOut(BaseModel):
    supported: bool
    root: str
    keep: int
    database: str
    mysqldump: bool
    media_bytes: int = 0
    drive_bytes: int = 0
    items: list[BackupEntryOut] = Field(default_factory=list)


class BackupCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include_media: bool = True
    include_drive: bool = True


class BackupCreatedOut(BaseModel):
    filename: str
    size_bytes: int
    created_at: datetime
    duration_ms: int
    includes: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


# --- analytics -------------------------------------------------------------


class DailyViewsOut(BaseModel):
    day: date
    views: int


class TopPostOut(BaseModel):
    id: int
    title: str
    slug: str
    views: int


class AnalyticsOverviewOut(BaseModel):
    """阅读统计。``total_reads`` 是 posts.view_count 的合计（累计），
    ``recent_views`` 只算最近 ``window_days`` 天，``series`` 已按天补零。"""

    total_reads: int
    total_views: int
    recent_views: int
    published_posts: int
    window_days: int
    series: list[DailyViewsOut] = Field(default_factory=list)
    top_posts: list[TopPostOut] = Field(default_factory=list)


TokenResponse.model_rebuild()
CommentOut.model_rebuild()
