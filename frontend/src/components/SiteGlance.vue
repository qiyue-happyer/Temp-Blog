<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import type { SiteOverview } from '@/api/types'
import { formatNumber } from '@/utils/format'

/**
 * 首页「信息条 + 侧栏」。
 *
 * 两个作用：一是让读者在点开任何一篇文章之前就知道这个站写了多少、写了多久、
 * 别人在读什么（原先首页只有两块卡片，信息量近乎为零）；二是给老文章一条
 * 从首页能走到的路——没有这个侧栏，第二篇之后的文章只能靠翻页找到。
 */
const props = defineProps<{ overview: SiteOverview | null }>()

const stats = computed(() => {
  const data = props.overview
  if (!data) return []
  const span = spanLabel(data)
  const items = [
    { label: '篇文章', value: formatNumber(data.post_count) },
    { label: '个标签', value: formatNumber(data.tag_count) },
    { label: '次阅读', value: formatNumber(data.total_views) },
    { label: '次喜欢', value: formatNumber(data.total_likes) },
    { label: span.unit, value: span.value },
  ]
  // 「0 个标签」在首页是噪音而不是信息：还没打过标签的站不该先展示一个 0。
  return items.filter((_, index) => index !== 1 || data.tag_count > 0)
})

/** 「写了 1 天 / 写了 8 个月」比一个日期更能说明这是个什么样的站。 */
function spanLabel(data: SiteOverview): { value: string; unit: string } {
  if (!data.first_published || !data.latest_published) return { value: '0', unit: '天记录' }
  const first = new Date(data.first_published)
  const last = new Date(data.latest_published)
  const days = Math.max(
    1,
    Math.round((last.getTime() - first.getTime()) / 86_400_000) + 1,
  )
  if (days < 60) return { value: String(days), unit: '天记录' }
  const months = Math.round(days / 30)
  if (months < 24) return { value: String(months), unit: '个月记录' }
  return { value: String(Math.round(months / 12)), unit: '年记录' }
}

/** 标签云：前 12 个按文章数排序，字号随数量轻微缩放。 */
const topTags = computed(() => (props.overview?.tags ?? []).slice(0, 12))
const maxTagCount = computed(() => Math.max(1, ...topTags.value.map((t) => t.post_count ?? 0)))

function tagSize(count: number | undefined): string {
  const ratio = (count ?? 0) / maxTagCount.value
  // 12px 起步，最多到 15px：标签云只是导航，不该抢正文的视觉权重。
  return `${(12 + ratio * 3).toFixed(1)}px`
}

/** 时间线：最近 8 个月，从新到旧。只有一个月时不算时间线，先不占位。 */
const recentMonths = computed(() => {
  const months = props.overview?.months ?? []
  return months.length >= 2 ? months.slice(0, 8) : []
})

const hasRail = computed(() => topTags.value.length > 0 || recentMonths.value.length > 0)
</script>

<template>
  <section v-if="overview" class="site-glance">
    <div class="shell shell--content">
      <ul class="glance-bar">
        <li v-for="item in stats" :key="item.label" class="glance-bar__item">
          <strong>{{ item.value }}</strong>
          <span>{{ item.label }}</span>
        </li>
      </ul>

      <div v-if="hasRail" class="glance-rail">
        <section v-if="topTags.length" class="glance-card">
          <header class="glance-card__head">
            <h2 class="t-callout">标签</h2>
            <RouterLink to="/tags" class="glance-card__more">全部</RouterLink>
          </header>
          <div class="glance-tags">
            <RouterLink
              v-for="tag in topTags"
              :key="tag.id"
              :to="`/tags/${tag.slug}`"
              class="glance-tag"
              :style="{ fontSize: tagSize(tag.post_count) }"
            >
              {{ tag.name }}<span class="glance-tag__n">{{ tag.post_count ?? 0 }}</span>
            </RouterLink>
          </div>
        </section>

        <section v-if="recentMonths.length" class="glance-card">
          <header class="glance-card__head">
            <h2 class="t-callout">时间线</h2>
            <RouterLink to="/archive" class="glance-card__more">归档</RouterLink>
          </header>
          <ul class="glance-timeline">
            <li v-for="item in recentMonths" :key="`${item.year}-${item.month}`">
              <RouterLink to="/archive" class="glance-timeline__row">
                <span class="glance-timeline__label">
                  {{ item.year }} 年 {{ item.month }} 月
                </span>
                <span class="glance-timeline__count">{{ item.count }} 篇</span>
              </RouterLink>
            </li>
          </ul>
        </section>
      </div>
    </div>
  </section>
</template>

<style scoped>
.site-glance {
  padding: var(--s-6) 0 0;
}

/* 信息条：一条横贯版心的统计带，数字大、标签小。
   下边距只在有侧栏时生效，否则会和「最近文章」的 section 顶部内边距叠成一堵空白墙。 */
.glance-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 0;
  margin: 0 0 var(--s-3);
  padding: 14px 4px;
  list-style: none;
  border-top: 1px solid var(--cs-line);
  border-bottom: 1px solid var(--cs-line);
}

.site-glance:has(.glance-rail) .glance-bar {
  margin-bottom: var(--s-4);
}

.glance-bar__item {
  display: flex;
  align-items: baseline;
  gap: 6px;
  padding: 0 22px;
  border-right: 1px solid var(--cs-line);
}

.glance-bar__item:last-child {
  border-right: 0;
}

.glance-bar__item strong {
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--cs-ink);
}

.glance-bar__item span {
  font-size: 13px;
  color: var(--cs-ink3);
}

/* 侧栏两块卡：标签云 + 时间线，桌面并排，窄屏叠起来。 */
.glance-rail {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: var(--s-3);
}

.glance-card {
  padding: var(--s-3) var(--s-4);
  border: 1px solid var(--cs-line);
  border-radius: var(--r-md);
  background: var(--cs-card);
}

.glance-card__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: var(--s-2);
}

.glance-card__head h2 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--cs-ink);
}

.glance-card__more {
  font-size: 12px;
  color: var(--cs-blurple);
  text-decoration: none;
}

.glance-card__more:hover {
  text-decoration: underline;
}

.glance-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.glance-tag {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  padding: 4px 12px;
  border-radius: 999px;
  background: var(--cs-soft);
  color: var(--cs-ink2);
  text-decoration: none;
  line-height: 1.5;
  transition: background 0.16s, color 0.16s;
}

.glance-tag:hover {
  background: var(--cs-blurple);
  color: #fff;
}

.glance-tag__n {
  font-size: 11px;
  opacity: 0.65;
  font-variant-numeric: tabular-nums;
}

.glance-timeline {
  margin: 0;
  padding: 0;
  list-style: none;
}

.glance-timeline__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 0;
  border-bottom: 1px dashed var(--cs-line);
  color: var(--cs-ink2);
  font-size: 13px;
  text-decoration: none;
}

.glance-timeline li:last-child .glance-timeline__row {
  border-bottom: 0;
}

.glance-timeline__row:hover .glance-timeline__label {
  color: var(--cs-blurple);
}

.glance-timeline__count {
  font-variant-numeric: tabular-nums;
  color: var(--cs-ink3);
  font-size: 12px;
}

@media (max-width: 720px) {
  /* 窄屏改成两列网格：flex 换行会把第 5 项甩成孤立的一行，
     网格至少让「落单」这件事看起来是有意为之。 */
  .glance-bar {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px 0;
    padding: 12px 0;
  }
  .glance-bar__item {
    padding: 0 12px;
    border-right: 0;
  }
  .glance-bar__item:nth-child(odd) {
    padding-left: 0;
    border-right: 1px solid var(--cs-line);
  }
  .glance-bar__item:last-child:nth-child(odd) {
    grid-column: 1 / -1;
    border-right: 0;
  }
  .glance-bar__item strong {
    font-size: 17px;
  }
}
</style>
