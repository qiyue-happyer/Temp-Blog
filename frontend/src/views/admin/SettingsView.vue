<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'

import { gatesApi, siteApi, tasksApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { GateState, SiteConfig } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import AppCheckbox from '@/components/AppCheckbox.vue'
import AppSwitch from '@/components/AppSwitch.vue'
import MarkdownEditor from '@/components/MarkdownEditor.vue'
import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'

const toast = useToastStore()
const site = useSiteStore()
const auth = useAuthStore()

const SECTIONS = [
  { id: 'general', label: '站点信息' },
  { id: 'hero', label: '首页文案' },
  { id: 'nav', label: '导航与社交' },
  { id: 'about', label: '关于页' },
  { id: 'account', label: '账号安全' },
  { id: 'gate', label: '访问门禁' },
  { id: 'tasks', label: '计划任务' },
] as const

const active = ref<(typeof SECTIONS)[number]['id']>('general')
const loading = ref(true)
const saving = ref(false)
const aboutSaving = ref(false)
const passwordSaving = ref(false)

const form = reactive<SiteConfig>({
  title: '',
  subtitle: '',
  description: '',
  keywords: '',
  footer_text: '',
  copyright: '',
  icp: '',
  author: '',
  avatar: '',
  favicon: '',
  default_og_image: '',
  social_links: [],
  nav_links: [],
  theme: {},
  hero_title: '',
  hero_kicker: '',
  hero_lead: '',
  hero_cta_primary: '',
  hero_cta_secondary: '',
  posts_per_page: 8,
  comments_enabled: true,
  public: false,
  allow_anonymous_read: false,
  allow_anonymous_write: false,
})

const aboutMd = ref('')
const aboutDirty = ref(false)

const password = reactive({ old_password: '', new_password: '', confirm: '' })

const gateState = reactive({
  loading: false,
  toggling: '' as string,
  site_public: false,
  allow_anonymous_read: false,
  allow_anonymous_write: false,
  sources: {} as Record<string, 'env' | 'database'>,
  env_defaults: {} as Record<string, boolean>,
})

const GATE_SWITCHES = [
  {
    key: 'site_public' as const,
    label: '站点公开 (SITE_PUBLIC)',
    description: '关闭时整站私有，访客一律要求登录；这是下面两个开关的总闸门。',
  },
  {
    key: 'allow_anonymous_read' as const,
    label: '允许匿名阅读 (ALLOW_ANONYMOUS_READ)',
    description: '站点公开后开启，访客无需登录即可阅读文章、订阅 RSS。',
  },
  {
    key: 'allow_anonymous_write' as const,
    label: '允许匿名写入 (ALLOW_ANONYMOUS_WRITE)',
    description: '站点公开后开启，访客无需登录即可发表评论（谨慎开启）。',
  },
]

function applyGateState(data: GateState): void {
  gateState.site_public = data.site_public
  gateState.allow_anonymous_read = data.allow_anonymous_read
  gateState.allow_anonymous_write = data.allow_anonymous_write
  gateState.sources = data.sources
  gateState.env_defaults = data.env_defaults
  Object.assign(form, {
    public: data.site_public,
    allow_anonymous_read: data.allow_anonymous_read,
    allow_anonymous_write: data.allow_anonymous_write,
  })
}

async function loadGates(): Promise<void> {
  gateState.loading = true
  try {
    applyGateState(await gatesApi.get())
  } catch (error) {
    toast.error(errorMessage(error, '门禁状态加载失败'))
  } finally {
    gateState.loading = false
  }
}

async function toggleGate(key: 'site_public' | 'allow_anonymous_read' | 'allow_anonymous_write', enabled: boolean): Promise<void> {
  gateState.toggling = key
  try {
    applyGateState(await gatesApi.set(key, enabled))
    toast.success('开关已生效（无需重启）')
  } catch (error) {
    toast.error(errorMessage(error, '切换失败'))
    await loadGates()
  } finally {
    gateState.toggling = ''
  }
}

function gateSourceLabel(key: string): string {
  return gateState.sources[key] === 'database' ? '后台设置' : '环境变量'
}

const taskState = reactive({
  supported: false,
  loading: false,
  toggling: '' as string,
  backup: false,
  diskCheck: false,
})

async function loadTasks(): Promise<void> {
  taskState.loading = true
  try {
    const data = await tasksApi.list()
    taskState.supported = data.supported
    for (const task of data.tasks) {
      if (task.task === 'backup') taskState.backup = task.enabled
      if (task.task === 'disk-check') taskState.diskCheck = task.enabled
    }
  } catch (error) {
    toast.error(errorMessage(error, '计划任务状态加载失败'))
  } finally {
    taskState.loading = false
  }
}

async function toggleTask(task: 'backup' | 'disk-check', enabled: boolean): Promise<void> {
  taskState.toggling = task
  try {
    const data = await tasksApi.toggle(task, enabled)
    for (const item of data.tasks) {
      if (item.task === 'backup') taskState.backup = item.enabled
      if (item.task === 'disk-check') taskState.diskCheck = item.enabled
    }
    toast.success(enabled ? '计划任务已开启' : '计划任务已关闭')
  } catch (error) {
    toast.error(errorMessage(error, '操作失败'))
    await loadTasks()
  } finally {
    taskState.toggling = ''
  }
}

const gateHint = computed(() => {
  if (!form.public) return 'SITE_PUBLIC=false：站点处于私有模式，只有登录后可见。'
  if (!form.allow_anonymous_read) return 'SITE_PUBLIC=true 但 ALLOW_ANONYMOUS_READ=false：访客会被要求登录。'
  return '站点已对外开放，访客可以匿名阅读。'
})

function fill(config: SiteConfig): void {
  Object.assign(form, {
    ...config,
    social_links: config.social_links.map((item) => ({ ...item })),
    nav_links: config.nav_links.map((item) => ({ ...item })),
    theme: { ...config.theme },
  })
}

async function load(): Promise<void> {
  loading.value = true
  try {
    const [config, about] = await Promise.all([siteApi.config(), siteApi.about()])
    fill(config)
    site.applyConfig(config)
    aboutMd.value = about.content_md
    aboutDirty.value = false
  } catch (error) {
    toast.error(errorMessage(error, '设置加载失败'))
  } finally {
    loading.value = false
  }
}

async function save(): Promise<void> {
  saving.value = true
  try {
    const payload: Partial<SiteConfig> = {
      title: form.title,
      subtitle: form.subtitle,
      description: form.description,
      keywords: form.keywords,
      footer_text: form.footer_text,
      copyright: form.copyright,
      icp: form.icp,
      author: form.author,
      avatar: form.avatar,
      favicon: form.favicon,
      default_og_image: form.default_og_image,
      social_links: form.social_links,
      nav_links: form.nav_links,
      theme: form.theme,
      hero_title: form.hero_title,
      hero_kicker: form.hero_kicker,
      hero_lead: form.hero_lead,
      hero_cta_primary: form.hero_cta_primary,
      hero_cta_secondary: form.hero_cta_secondary,
      posts_per_page: Number(form.posts_per_page) || 8,
      comments_enabled: form.comments_enabled,
    }
    const saved = await siteApi.updateConfig(payload)
    fill(saved)
    site.applyConfig(saved)
    toast.success('设置已保存')
  } catch (error) {
    toast.error(errorMessage(error, '保存失败'))
  } finally {
    saving.value = false
  }
}

async function saveAbout(): Promise<void> {
  aboutSaving.value = true
  try {
    await siteApi.updateAbout(aboutMd.value)
    aboutDirty.value = false
    toast.success('关于页已保存')
  } catch (error) {
    toast.error(errorMessage(error, '保存失败'))
  } finally {
    aboutSaving.value = false
  }
}

async function changePassword(): Promise<void> {
  if (password.new_password.length < 10) {
    toast.error('新密码至少 10 位')
    return
  }
  if (password.new_password !== password.confirm) {
    toast.error('两次输入的新密码不一致')
    return
  }
  passwordSaving.value = true
  try {
    await auth.changePassword(password.old_password, password.new_password)
    password.old_password = ''
    password.new_password = ''
    password.confirm = ''
    toast.success('密码已修改，请重新登录')
  } catch (error) {
    toast.error(errorMessage(error, '修改失败'))
  } finally {
    passwordSaving.value = false
  }
}

function addNav(): void {
  form.nav_links.push({ label: '', to: '' })
}

function removeNav(index: number): void {
  form.nav_links.splice(index, 1)
}

function addSocial(): void {
  form.social_links.push({ label: '', url: '' })
}

function removeSocial(index: number): void {
  form.social_links.splice(index, 1)
}

function scrollToSection(id: string): void {
  active.value = id as typeof active.value
  const el = document.getElementById(`settings-${id}`)
  el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

watch(aboutMd, () => {
  aboutDirty.value = true
})

onMounted(() => {
  applyDocumentTitle('设置')
  void load()
  void loadGates()
  void loadTasks()
})
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">设置</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">{{ gateHint }}</p>
      </div>
      <button class="btn btn--sm" type="button" :disabled="saving" @click="save">
        {{ saving ? '保存中…' : '保存设置' }}
      </button>
    </header>

    <AppSkeleton v-if="loading" :rows="6" />

    <div v-else class="settings-grid">
      <nav class="settings-nav" aria-label="设置分区">
        <button
          v-for="section in SECTIONS"
          :key="section.id"
          class="settings-nav__item"
          :class="{ 'is-active': active === section.id }"
          type="button"
          @click="scrollToSection(section.id)"
        >
          {{ section.label }}
        </button>
      </nav>

      <div class="stack-3">
        <section id="settings-general" class="admin-panel">
          <header class="admin-panel__head"><h2>站点信息</h2></header>
          <div class="admin-panel__body form-grid">
            <div class="field">
              <label class="field__label" for="cfg-title">站点名称</label>
              <input id="cfg-title" v-model="form.title" class="input" type="text" maxlength="80" />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-subtitle">副标题</label>
              <input id="cfg-subtitle" v-model="form.subtitle" class="input" type="text" maxlength="120" />
            </div>
            <div class="field form-grid__full">
              <label class="field__label" for="cfg-desc">站点描述</label>
              <textarea id="cfg-desc" v-model="form.description" class="textarea" rows="2" maxlength="300" />
            </div>
            <div class="field form-grid__full">
              <label class="field__label" for="cfg-keywords">关键词（逗号分隔）</label>
              <input id="cfg-keywords" v-model="form.keywords" class="input" type="text" maxlength="300" />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-author">作者</label>
              <input id="cfg-author" v-model="form.author" class="input" type="text" maxlength="80" />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-per-page">每页文章数</label>
              <input id="cfg-per-page" v-model.number="form.posts_per_page" class="input" type="number" min="1" max="100" />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-avatar">头像地址</label>
              <input id="cfg-avatar" v-model="form.avatar" class="input" type="text" placeholder="/media/…" />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-favicon">站点图标</label>
              <input id="cfg-favicon" v-model="form.favicon" class="input" type="text" placeholder="/favicon.svg" />
            </div>
            <div class="field form-grid__full">
              <label class="field__label" for="cfg-og">默认分享图</label>
              <input id="cfg-og" v-model="form.default_og_image" class="input" type="text" />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-copyright">版权信息</label>
              <input id="cfg-copyright" v-model="form.copyright" class="input" type="text" maxlength="120" />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-icp">备案号</label>
              <input id="cfg-icp" v-model="form.icp" class="input" type="text" maxlength="120" />
            </div>
            <div class="field form-grid__full">
              <label class="field__label" for="cfg-footer">页脚文案</label>
              <input id="cfg-footer" v-model="form.footer_text" class="input" type="text" maxlength="200" />
            </div>
            <div class="form-grid__full check-cell">
              <AppCheckbox
                v-model="form.comments_enabled"
                label="开启文章评论"
              />
            </div>
          </div>
        </section>

        <section id="settings-hero" class="admin-panel">
          <header class="admin-panel__head">
            <h2>首页文案</h2>
            <span class="t-caption c-tertiary">首屏的标题、眉题、导语和按钮文字都在这里改</span>
          </header>
          <div class="admin-panel__body form-grid">
            <div class="field form-grid__full">
              <label class="field__label" for="cfg-hero-title">首屏大标题（回车换行，最多三行）</label>
              <textarea
                id="cfg-hero-title"
                v-model="form.hero_title"
                class="textarea"
                rows="2"
                maxlength="200"
                placeholder="写代码，也写点&#10;有意思的东西。"
              />
            </div>
            <div class="field form-grid__full">
              <label class="field__label" for="cfg-hero-kicker">首屏眉题（留空则显示「问候语 · 副标题」）</label>
              <input
                id="cfg-hero-kicker"
                v-model="form.hero_kicker"
                class="input"
                type="text"
                maxlength="80"
                placeholder="晚上好 · 一个安静的角落"
              />
            </div>
            <div class="field form-grid__full">
              <label class="field__label" for="cfg-hero-lead">首屏导语（留空则使用站点描述）</label>
              <textarea
                id="cfg-hero-lead"
                v-model="form.hero_lead"
                class="textarea"
                rows="2"
                maxlength="300"
                placeholder="这里记录关于代码、设计与生活的一些想法。"
              />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-hero-cta-primary">主按钮文字</label>
              <input
                id="cfg-hero-cta-primary"
                v-model="form.hero_cta_primary"
                class="input"
                type="text"
                maxlength="20"
                placeholder="开始阅读"
              />
            </div>
            <div class="field">
              <label class="field__label" for="cfg-hero-cta-secondary">次按钮文字</label>
              <input
                id="cfg-hero-cta-secondary"
                v-model="form.hero_cta_secondary"
                class="input"
                type="text"
                maxlength="20"
                placeholder="关于我"
              />
            </div>
          </div>
        </section>

        <section id="settings-nav" class="admin-panel">
          <header class="admin-panel__head">
            <h2>导航与社交</h2>
            <span class="t-caption c-tertiary">导航最多五项，留空则用默认导航</span>
          </header>
          <div class="admin-panel__body stack-3">
            <div class="stack-2">
              <div class="row row--between">
                <span class="field__label">导航链接</span>
                <button class="link-btn" type="button" @click="addNav">添加一项</button>
              </div>
              <div v-for="(item, index) in form.nav_links" :key="`nav-${index}`" class="row" style="gap: 8px">
                <input v-model="item.label" class="input" type="text" placeholder="名称" aria-label="导航名称" />
                <input v-model="item.to" class="input" type="text" placeholder="/archive" aria-label="路径" />
                <button class="link-btn link-btn--danger" type="button" @click="removeNav(index)">移除</button>
              </div>
              <p v-if="!form.nav_links.length" class="t-caption c-tertiary">当前使用默认导航。</p>
            </div>

            <div class="stack-2">
              <div class="row row--between">
                <span class="field__label">社交链接</span>
                <button class="link-btn" type="button" @click="addSocial">添加一项</button>
              </div>
              <div v-for="(item, index) in form.social_links" :key="`social-${index}`" class="row" style="gap: 8px">
                <input v-model="item.label" class="input" type="text" placeholder="名称" aria-label="社交名称" />
                <input v-model="item.url" class="input" type="url" placeholder="https://" aria-label="社交地址" />
                <button class="link-btn link-btn--danger" type="button" @click="removeSocial(index)">移除</button>
              </div>
              <p v-if="!form.social_links.length" class="t-caption c-tertiary">还没有社交链接。</p>
            </div>
          </div>
        </section>

        <section id="settings-about" class="admin-panel">
          <header class="admin-panel__head">
            <h2>关于页</h2>
            <button class="btn btn--ghost btn--sm" type="button" :disabled="aboutSaving" @click="saveAbout">
              {{ aboutSaving ? '保存中…' : aboutDirty ? '保存关于页' : '已保存' }}
            </button>
          </header>
          <div class="admin-panel__body">
            <MarkdownEditor v-model="aboutMd" @save="saveAbout" />
          </div>
        </section>

        <section id="settings-account" class="admin-panel">
          <header class="admin-panel__head"><h2>账号安全</h2></header>
          <div class="admin-panel__body form-grid">
            <div class="field form-grid__full">
              <label class="field__label" for="pwd-old">当前密码</label>
              <input id="pwd-old" v-model="password.old_password" class="input" type="password" autocomplete="current-password" />
            </div>
            <div class="field">
              <label class="field__label" for="pwd-new">新密码（至少 10 位）</label>
              <input id="pwd-new" v-model="password.new_password" class="input" type="password" autocomplete="new-password" />
            </div>
            <div class="field">
              <label class="field__label" for="pwd-confirm">确认新密码</label>
              <input id="pwd-confirm" v-model="password.confirm" class="input" type="password" autocomplete="new-password" />
            </div>
            <div class="form-grid__full">
              <button class="btn btn--sm" type="button" :disabled="passwordSaving" @click="changePassword">
                {{ passwordSaving ? '提交中…' : '修改密码' }}
              </button>
            </div>
          </div>
        </section>

        <section id="settings-gate" class="admin-panel">
          <header class="admin-panel__head"><h2>访问门禁</h2></header>
          <div class="admin-panel__body stack-3">
            <p class="t-caption c-secondary">{{ gateHint }}</p>
            <div v-for="item in GATE_SWITCHES" :key="item.key" class="stack-1">
              <AppSwitch
                :model-value="gateState[item.key]"
                :label="item.label"
                :description="item.description"
                :disabled="gateState.loading || gateState.toggling === item.key"
                @update:model-value="(v) => toggleGate(item.key, v)"
              />
              <p class="t-caption c-tertiary gate-source">
                当前值来自{{ gateSourceLabel(item.key) }}（环境变量默认 {{
                  gateState.env_defaults[item.key] ? 'true' : 'false'
                }}）；后台切换后立即生效，无需修改 .env 或重启。
              </p>
            </div>
            <p class="t-caption c-tertiary">
              开放顺序：先开 SITE_PUBLIC，再开 ALLOW_ANONYMOUS_READ。仅当站点公开时，匿名读/写开关才实际生效。
            </p>
          </div>
        </section>

        <section id="settings-tasks" class="admin-panel">
          <header class="admin-panel__head"><h2>计划任务</h2></header>
          <div class="admin-panel__body stack-3">
            <p v-if="!taskState.supported" class="t-caption c-tertiary">
              当前环境不支持 Windows 计划任务管理，开关不可用。
            </p>
            <template v-else>
              <AppSwitch
                v-model="taskState.backup"
                label="每日自动备份"
                description="每天 03:00 备份数据库与媒体库（保留 7 份）"
                :disabled="taskState.loading || taskState.toggling === 'backup'"
                @update:model-value="(v) => toggleTask('backup', v)"
              />
              <AppSwitch
                v-model="taskState.diskCheck"
                label="每小时磁盘巡检"
                description="每小时检查磁盘占用与媒体目录增长（超 85% 告警）"
                :disabled="taskState.loading || taskState.toggling === 'disk-check'"
                @update:model-value="(v) => toggleTask('disk-check', v)"
              />
              <p class="t-caption c-tertiary">
                这些任务由 Windows 任务计划程序执行，仅在本机登录时运行；关闭后不再有终端弹窗。
              </p>
            </template>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.settings-nav {
  position: sticky;
  top: 68px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  align-self: start;
}
.settings-nav__item {
  height: 32px;
  padding: 0 12px;
  border-radius: var(--r-sm);
  text-align: left;
  font-size: 13px;
  color: var(--c-ink-secondary);
}
.settings-nav__item:hover {
  color: var(--c-ink);
  background: var(--c-bg-alt);
}
.settings-nav__item.is-active {
  background: var(--c-surface);
  color: var(--c-ink);
  box-shadow: var(--shadow-card);
  font-weight: 400;
}
.gate-source {
  padding-left: 52px;
}
.check-cell {
  display: flex;
  align-items: center;
  height: 36px;
}
</style>
