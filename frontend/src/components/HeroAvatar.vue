<script setup lang="ts">
/** 原型 K 的浮动头像插画：纯 SVG，无位图。 */
</script>

<template>
  <svg class="cs-avatar" viewBox="0 0 200 200" role="img" aria-label="站点头像插画">
    <defs>
      <linearGradient id="cs-avG" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#ffd9a8" />
        <stop offset=".55" stop-color="#f7bd8e" />
        <stop offset="1" stop-color="#eb9a72" />
      </linearGradient>
      <radialGradient id="cs-avHi" cx=".32" cy=".24" r=".62">
        <stop offset="0" stop-color="#ffffff" stop-opacity=".62" />
        <stop offset="1" stop-color="#ffffff" stop-opacity="0" />
      </radialGradient>
    </defs>
    <circle cx="100" cy="100" r="94" fill="url(#cs-avG)" />
    <circle cx="100" cy="100" r="94" fill="url(#cs-avHi)" />
    <!-- 云朵帽子 -->
    <g fill="#ffffff" opacity=".92">
      <ellipse cx="72" cy="72" rx="30" ry="20" />
      <ellipse cx="106" cy="60" rx="36" ry="24" />
      <ellipse cx="140" cy="76" rx="28" ry="18" />
      <rect x="60" y="70" width="88" height="22" rx="11" />
    </g>
    <!-- 眼睛与微笑 -->
    <circle cx="82" cy="112" r="5" fill="#2b2b3d" />
    <circle cx="122" cy="112" r="5" fill="#2b2b3d" />
    <path d="M84 134c8 10 26 10 34 0" fill="none" stroke="#2b2b3d" stroke-width="4" stroke-linecap="round" />
    <!-- 腮红 -->
    <ellipse cx="64" cy="126" rx="10" ry="6" fill="#ef7f7f" opacity=".5" />
    <ellipse cx="140" cy="126" rx="10" ry="6" fill="#ef7f7f" opacity=".5" />
  </svg>
</template>

<style scoped>
.cs-avatar {
  width: 190px;
  height: 190px;
  justify-self: center;
  animation: cs-float 7s ease-in-out infinite;
  filter: drop-shadow(0 16px 26px rgba(30, 80, 130, 0.22));
}
@keyframes cs-float {
  0%,
  100% {
    transform: translateY(0) rotate(-4deg);
  }
  50% {
    transform: translateY(-10px) rotate(-1deg);
  }
}
@media (max-width: 760px) {
  .cs-avatar {
    display: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .cs-avatar {
    animation: none;
  }
}
</style>
