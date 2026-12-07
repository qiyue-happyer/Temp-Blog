import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'

/**
 * Reading-side routes sit behind the private-mode gate: when the site is not
 * published, anonymous visitors are bounced to /login.  Admin routes always
 * require a session.
 */
const readingRoutes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: '首页' },
  },
  {
    path: '/posts/:slug',
    name: 'post',
    component: () => import('@/views/PostView.vue'),
    meta: { title: '文章' },
  },
  {
    path: '/tags',
    name: 'tags',
    component: () => import('@/views/TagIndexView.vue'),
    meta: { title: '标签' },
  },
  {
    path: '/tags/:slug',
    name: 'tag',
    component: () => import('@/views/TagView.vue'),
    meta: { title: '标签' },
  },
  {
    path: '/archive',
    name: 'archive',
    component: () => import('@/views/ArchiveView.vue'),
    // 归档是站长自己的浏览工具（一眼看完所有文章），对路人隐藏：
    // 导航不显示入口，直接输网址也会被守卫弹到登录页。
    meta: { title: '归档', requiresAuth: true },
  },
  {
    path: '/search',
    name: 'search',
    component: () => import('@/views/SearchView.vue'),
    meta: { title: '搜索' },
  },
  {
    path: '/about',
    name: 'about',
    component: () => import('@/views/AboutView.vue'),
    meta: { title: '关于' },
  },
  {
    path: '/links',
    name: 'links',
    component: () => import('@/views/LinksView.vue'),
    meta: { title: '友链' },
  },
]

const adminRoutes: RouteRecordRaw[] = [
  {
    path: '/admin',
    component: () => import('@/views/admin/AdminLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      {
        path: '',
        name: 'admin-dashboard',
        component: () => import('@/views/admin/DashboardView.vue'),
        meta: { title: '概览', requiresAuth: true },
      },
      {
        path: 'posts',
        name: 'admin-posts',
        component: () => import('@/views/admin/PostListView.vue'),
        meta: { title: '文章', requiresAuth: true },
      },
      {
        path: 'posts/new',
        name: 'admin-post-new',
        component: () => import('@/views/admin/PostEditView.vue'),
        meta: { title: '写文章', requiresAuth: true },
      },
      {
        path: 'posts/trash',
        name: 'admin-posts-trash',
        component: () => import('@/views/admin/TrashView.vue'),
        meta: { title: '回收站', requiresAuth: true },
      },
      {
        path: 'posts/:id/edit',
        name: 'admin-post-edit',
        component: () => import('@/views/admin/PostEditView.vue'),
        meta: { title: '编辑文章', requiresAuth: true },
      },
      {
        path: 'comments',
        name: 'admin-comments',
        component: () => import('@/views/admin/CommentAdminView.vue'),
        meta: { title: '评论', requiresAuth: true },
      },
      {
        path: 'media',
        name: 'admin-media',
        component: () => import('@/views/admin/MediaLibraryView.vue'),
        meta: { title: '媒体库', requiresAuth: true },
      },
      {
        path: 'drive',
        name: 'admin-drive',
        component: () => import('@/views/admin/DriveView.vue'),
        meta: { title: '网盘', requiresAuth: true },
      },
      {
        path: 'tags',
        name: 'admin-tags',
        component: () => import('@/views/admin/TagAdminView.vue'),
        meta: { title: '标签', requiresAuth: true },
      },
      {
        path: 'links',
        name: 'admin-links',
        component: () => import('@/views/admin/LinkAdminView.vue'),
        meta: { title: '友链', requiresAuth: true },
      },
      {
        path: 'analytics',
        name: 'admin-analytics',
        component: () => import('@/views/admin/AnalyticsView.vue'),
        meta: { title: '统计', requiresAuth: true },
      },
      {
        path: 'backup',
        name: 'admin-backup',
        component: () => import('@/views/admin/BackupView.vue'),
        meta: { title: '备份', requiresAuth: true },
      },
      {
        path: 'settings',
        name: 'admin-settings',
        component: () => import('@/views/admin/SettingsView.vue'),
        meta: { title: '设置', requiresAuth: true },
      },
    ],
  },
]

const routes: RouteRecordRaw[] = [
  ...readingRoutes,
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: '登录', public: true },
  },
  ...adminRoutes,
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { title: '页面不存在' },
  },
]

export const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, _from, savedPosition) {
    if (savedPosition) return savedPosition
    // 仅锚点跳转保留平滑滚动；路由切换必须瞬时，否则长页面切换时整页平滑滚
    // 动会与骨架屏→内容的替换叠加，看起来像导航在抖动。
    if (to.hash) return { el: to.hash, behavior: 'smooth' }
    return { top: 0, behavior: 'instant' as ScrollBehavior }
  },
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  const site = useSiteStore()

  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  // Signed-in admins don't need the login screen.
  if (to.name === 'login' && auth.isAuthenticated) {
    return { name: 'admin-dashboard' }
  }
  // Private mode: every reading route needs a session.
  const isReading =
    !to.meta.public && !to.meta.requiresAuth && to.name !== 'not-found'
  if (isReading && auth.ready && !auth.isAuthenticated && !site.isPublicRead) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  return true
})

router.afterEach((to) => {
  const site = useSiteStore()
  const label = (to.meta.title as string | undefined) ?? ''
  document.title = label && site.title ? `${label} · ${site.title}` : site.title
})

export default router
