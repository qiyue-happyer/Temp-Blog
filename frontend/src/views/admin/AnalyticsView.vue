<script setup lang="ts">
/**
 * 阅读统计。数据来自 /admin/analytics/overview：
 * 累计阅读（posts.view_count 之和）+ 最近 30 天逐日曲线 + 最常被读。
 *
 * 图表用内联 SVG 手画，不引第三方图表库——一共就一条折线，
 * 为它加 80KB 的依赖不划算。
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { analyticsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { AnalyticsOverview } from '@/api/types'
import { useToastStore } from '@/stores/toast'

const toast = useToastStore()
const loading = ref(true)
const stats = ref<AnalyticsOverview | null>(null)

const CHART_W = 100
const CHART_H = 32

/** 把 series 归一化成 viewBox 坐标；全零时给一条贴底直线。 */
const chart = computed(() => {
  const series = stats.value?.series ?? []
  if (!series.length) return { path: '', area: '', max: 0, peakDay: '' }
  const max = Math.max(...series.map((d) => d.views), 1)
  const peak = series.reduce((best, d) => (d.views > best.views ? d : best), series[0]!)
  const step = series.length > 1 ? CHART_W / (series.length - 1) : CHART_W
  const pts = series.map((d, i) => {
    const x = i * step
    // y 轴翻转：0 在顶部，所以用 1 - v/max。
    const y = CHART_H - (d.views / max) * CHART_H
    return [Number(x.toFixed(2)), Number(y.toFixed(2))] as const
  })
  const line = pts.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x} ${y}`).join(' ')
  const area = `${line} L${CHART_W} ${CHART_H} L0 ${CHART_H} Z`
  return { path: line, area, max, peakDay: `${peak.day}（${peak.views} 次）` }
})

const avgPerDay = computed(() => {
  const days = stats.value?.window_days ?? 0
  if (!days) return 0
  return Math.round((stats.value?.recent_views ?? 0) / days)
})

const cards = computed(() => {
  const s = stats.value
  return [
    { label: '累计阅读', value: s?.total_reads ?? '—', hint: '所有文章阅读数之和' },
    { label: '近 30 天', value: s?.recent_views ?? '—', hint: '去重到「每人每小时」' },
    { label: '日均', value: stats.value ? avgPerDay.value : '—', hint: '最近 30 天平均' },
    { label: '已发布', value: s?.published_posts ?? '—', hint: '在线文章数' },
  ]
})

async function load(): Promise<void> {
  loading.value = true
  try {
    stats.value = await analyticsApi.overview()
  } catch (error) {
    toast.error(errorMessage(error, '统计加载失败'))
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">阅读统计</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">
          文章被打开的次数。同一访客对同一篇文每小时只计一次，所以它衡量的是「有多少人读了」，不是刷了多少次。
        </p>
      </div>
      <button class="btn btn--ghost btn--sm" type="button" :disabled="loading" @click="load">
        刷新
      </button>
    </header>

    <div class="stat-grid">
      <div v-for="card in cards" :key="card.label" class="stat-card">
        <span class="stat-card__label">{{ card.label }}</span>
        <strong class="stat-card__value">{{ card.value }}</strong>
        <span class="t-caption c-tertiary">{{ card.hint }}</span>
      </div>
    </div>

    <section class="admin-panel">
      <header class="admin-panel__head">
        <h2>最近 30 天</h2>
        <span class="t-caption c-tertiary">
          <template v-if="stats">单日最高 {{ chart.max }} · 峰值 {{ chart.peakDay }}</template>
        </span>
      </header>
      <div class="admin-panel__body">
        <div v-if="loading" class="skeleton" style="height: 160px" />
        <template v-else-if="stats">
          <svg
            class="chart"
            :viewBox="`0 0 ${CHART_W} ${CHART_H}`"
            preserveAspectRatio="none"
            role="img"
            aria-label="最近 30 天每天的阅读量折线图"
          >
            <path :d="chart.area" class="chart__area" />
            <path :d="chart.path" class="chart__line" />
          </svg>
          <div class="chart__axis t-caption c-tertiary">
            <span>{{ stats.series[0]?.day }}</span>
            <span>今天</span>
          </div>
          <p v-if="!stats.total_reads" class="t-caption c-tertiary" style="margin-top: 12px">
            还没有任何阅读记录。发布文章、把它分享出去，这里就会有曲线了。
          </p>
        </template>
      </div>
    </section>

    <section class="admin-panel">
      <header class="admin-panel__head">
        <h2>最常被读</h2>
        <span class="t-caption c-tertiary">累计前 5</span>
      </header>
      <div class="admin-panel__body">
        <p v-if="loading" class="t-caption c-tertiary">加载中…</p>
        <p v-else-if="!stats?.top_posts.length" class="t-caption c-tertiary">
          还没有阅读记录。
        </p>
        <ol v-else class="rank">
          <li v-for="(item, index) in stats.top_posts" :key="item.id" class="rank__item">
            <span class="rank__no">{{ index + 1 }}</span>
            <RouterLink :to="`/posts/${item.slug}`" class="rank__title">{{ item.title }}</RouterLink>
            <span class="rank__bar">
              <i :style="{ width: `${(item.views / (stats.top_posts[0]?.views || 1)) * 100}%` }" />
            </span>
            <span class="rank__num t-caption c-tertiary">{{ item.views }}</span>
          </li>
        </ol>
      </div>
    </section>
  </div>
</template>

<style scoped>
.admin-page {
  display: flex;
  flex-direction: column;
  gap: var(--s-3);
}
.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
}
.stat-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px;
  border-radius: var(--r-md);
  background: var(--c-surface);
  box-shadow: var(--shadow-card);
  color: var(--c-ink);
}
.stat-card__label {
  font-size: 13px;
  color: var(--c-ink-muted);
}
.stat-card__value {
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.01em;
}
.chart {
  display: block;
  width: 100%;
  height: 160px;
  overflow: visible;
}
.chart__area {
  fill: color-mix(in srgb, var(--c-accent) 12%, transparent);
  stroke: none;
}
.chart__line {
  fill: none;
  stroke: var(--c-accent);
  stroke-width: 0.7;
  stroke-linejoin: round;
  stroke-linecap: round;
  vector-effect: non-scaling-stroke;
}
.chart__axis {
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
}

.rank {
  display: flex;
  flex-direction: column;
  gap: 14px;
  list-style: none;
  margin: 0;
  padding: 0;
}
.rank__item {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr) 96px 44px;
  align-items: center;
  gap: 12px;
}
.rank__no {
  font-variant-numeric: tabular-nums;
  color: var(--c-tertiary);
  font-size: 13px;
}
.rank__title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rank__bar {
  height: 6px;
  border-radius: 999px;
  background: var(--c-fill-2, color-mix(in srgb, currentColor 8%, transparent));
  overflow: hidden;
}
.rank__bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--c-accent);
}
.rank__num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
</style>
