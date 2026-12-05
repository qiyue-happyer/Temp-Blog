<script setup lang="ts">
/**
 * 原型 K 的图形统一来源：全部是内联 SVG symbol，零 emoji、零图标字体。
 * 用 <use href="#cs-i-..."/> 引用；与主题无关的颜色一律 currentColor。
 */
</script>

<template>
  <svg width="0" height="0" style="position: absolute; overflow: hidden" aria-hidden="true" focusable="false">
    <defs>
      <symbol id="cs-i-cloud" viewBox="0 0 24 24">
        <path
          d="M7.2 18.5h9.3a3.6 3.6 0 0 0 .5-7.16A5 5 0 0 0 7.3 10.9a3.8 3.8 0 0 0-.1 7.6Z"
          fill="none"
          stroke="currentColor"
          stroke-width="1.7"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </symbol>
      <symbol id="cs-i-sun" viewBox="0 0 24 24">
        <g fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">
          <circle cx="12" cy="12" r="4.2" />
          <path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4 17 7M7 17l-1.6 1.6" />
        </g>
      </symbol>
      <symbol id="cs-i-moon" viewBox="0 0 24 24">
        <path
          d="M20.5 14.6A8.4 8.4 0 0 1 9.4 3.5 8.6 8.6 0 1 0 20.5 14.6Z"
          fill="none"
          stroke="currentColor"
          stroke-width="1.7"
          stroke-linejoin="round"
        />
      </symbol>
      <symbol id="cs-i-arrow" viewBox="0 0 24 24">
        <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 12h15.5" />
          <path d="m14 6 6 6-6 6" />
        </g>
      </symbol>
      <symbol id="cs-i-shuffle" viewBox="0 0 24 24">
        <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M3.5 6.5h3.2c1.7 0 2.7 1 3.6 2.2l3.4 4.6c.9 1.2 1.9 2.2 3.6 2.2h3.2" />
          <path d="M3.5 17.5h3.2c1.7 0 2.7-1 3.6-2.2" />
          <path d="m17.5 3.5 3 3-3 3" />
          <path d="m17.5 12.5 3 3-3 3" />
        </g>
      </symbol>
      <symbol id="cs-i-heart" viewBox="0 0 24 24">
        <path
          d="M12 20.3s-7.5-4.6-7.5-9.6A4.2 4.2 0 0 1 12 8.1a4.2 4.2 0 0 1 7.5 2.6c0 5-7.5 9.6-7.5 9.6Z"
          fill="none"
          stroke="currentColor"
          stroke-width="1.7"
          stroke-linejoin="round"
        />
      </symbol>
      <symbol id="cs-i-heart-fill" viewBox="0 0 24 24">
        <path
          d="M12 20.3s-7.5-4.6-7.5-9.6A4.2 4.2 0 0 1 12 8.1a4.2 4.2 0 0 1 7.5 2.6c0 5-7.5 9.6-7.5 9.6Z"
          fill="currentColor"
        />
      </symbol>
      <symbol id="cs-i-close" viewBox="0 0 24 24">
        <path d="m6 6 12 12M18 6 6 18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
      </symbol>
      <symbol id="cs-i-copy" viewBox="0 0 24 24">
        <g fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
          <rect x="8.5" y="8.5" width="11" height="11" rx="2.2" />
          <path d="M15.5 8.5V6.2A2.2 2.2 0 0 0 13.3 4H6.2A2.2 2.2 0 0 0 4 6.2v7.1a2.2 2.2 0 0 0 2.2 2.2h2.3" />
        </g>
      </symbol>
      <symbol id="cs-i-check" viewBox="0 0 24 24">
        <path d="m4.5 12.8 5 5L19.5 6.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
      </symbol>
      <symbol id="cs-i-trend" viewBox="0 0 24 24">
        <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M3.5 16.5 9.5 10.5l4 4 7-7.5" />
          <path d="M15 7h5.5v5.5" />
        </g>
      </symbol>
      <symbol id="cs-i-pen" viewBox="0 0 24 24">
        <g fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
          <path d="m14.5 4.5 5 5" />
          <path d="M4 20l1.2-5 9.3-9.3a1.8 1.8 0 0 1 2.6 0l2.2 2.2a1.8 1.8 0 0 1 0 2.6L10 20Z" />
          <path d="M4 20h5" />
        </g>
      </symbol>
    </defs>
  </svg>
</template>
