/** Inline SVG icon set. Hand-drawn paths, no icon library. */

import type { Component, VNodeChild } from 'vue'
import { h } from 'vue'

interface IconProps {
  size?: number
  stroke?: number
}

function svg(children: () => VNodeChild[], defaultSize = 18, defaultStroke = 1.6): Component {
  return {
    name: 'AppIcon',
    props: {
      size: { type: Number, default: defaultSize },
      stroke: { type: Number, default: defaultStroke },
    },
    setup(props: IconProps) {
      return () =>
        h(
          'svg',
          {
            width: props.size,
            height: props.size,
            viewBox: '0 0 24 24',
            fill: 'none',
            stroke: 'currentColor',
            'stroke-width': props.stroke,
            'stroke-linecap': 'round',
            'stroke-linejoin': 'round',
            'aria-hidden': 'true',
            focusable: 'false',
          },
          children(),
        )
    },
  }
}

export const IconSearch = svg(() => [
  h('circle', { cx: 11, cy: 11, r: 7 }),
  h('path', { d: 'M20 20l-3.6-3.6' }),
])

export const IconMenu = svg(() => [
  h('path', { d: 'M4 7h16' }),
  h('path', { d: 'M4 12h16' }),
  h('path', { d: 'M4 17h16' }),
])

export const IconClose = svg(() => [
  h('path', { d: 'M6 6l12 12' }),
  h('path', { d: 'M18 6L6 18' }),
])

export const IconSun = svg(() => [
  h('circle', { cx: 12, cy: 12, r: 4.2 }),
  h('path', { d: 'M12 2.6v2.2M12 19.2v2.2M4.2 12H2M22 12h-2.2M5.9 5.9L4.4 4.4M19.6 19.6l-1.5-1.5M18.1 5.9l1.5-1.5M4.4 19.6l1.5-1.5' }),
])

export const IconMoon = svg(() => [h('path', { d: 'M20 14.4A8.4 8.4 0 019.6 4a8.4 8.4 0 1010.4 10.4z' })])

export const IconArrowLeft = svg(() => [h('path', { d: 'M19 12H5M11 6l-6 6 6 6' })])

export const IconArrowRight = svg(() => [h('path', { d: 'M5 12h14M13 6l6 6-6 6' })])

export const IconArrowUpRight = svg(() => [
  h('path', { d: 'M7 17L17 7' }),
  h('path', { d: 'M8 7h9v9' }),
])

export const IconPin = svg(() => [
  h('path', { d: 'M9 4h6l-1 6 3.5 3.5H6.5L10 10 9 4z' }),
  h('path', { d: 'M12 13.5V20' }),
])

export const IconEye = svg(() => [
  h('path', { d: 'M2.4 12S5.6 5.6 12 5.6 21.6 12 21.6 12 18.4 18.4 12 18.4 2.4 12 2.4 12z' }),
  h('circle', { cx: 12, cy: 12, r: 3 }),
])

export const IconHeart = svg(() => [
  h('path', {
    d: 'M12 20.4l-1.5-1.36C5.4 14.5 2.4 11.8 2.4 8.5A5.1 5.1 0 0 1 7.5 3.4c1.7 0 3.3.8 4.5 2.1 1.2-1.3 2.8-2.1 4.5-2.1a5.1 5.1 0 0 1 5.1 5.1c0 3.3-3 6-8.1 10.54z',
  }),
])

export const IconClock = svg(() => [
  h('circle', { cx: 12, cy: 12, r: 8.4 }),
  h('path', { d: 'M12 7.4V12l3.2 2' }),
])

export const IconChat = svg(() => [
  h('path', { d: 'M20.4 12.6a7.6 7.6 0 01-8.2 7.6 8.6 8.6 0 01-3.2-.7L4 20.8l1.3-4.4a7.6 7.6 0 1115.1-3.8z' }),
])

export const IconCopy = svg(() => [
  h('rect', { x: 9, y: 9, width: 11, height: 11, rx: 2.4 }),
  h('path', { d: 'M15 6.6A2.4 2.4 0 0012.6 4.2H5.4A2.4 2.4 0 003 6.6v7.2a2.4 2.4 0 002.4 2.4' }),
])

export const IconCheck = svg(() => [h('path', { d: 'M4.5 12.6l5 5L19.8 7' })])

export const IconTrash = svg(() => [
  h('path', { d: 'M4 6.6h16' }),
  h('path', { d: 'M9.4 6.6V4.4h5.2v2.2' }),
  h('path', { d: 'M6.4 6.6l.9 12.2a1.8 1.8 0 001.8 1.7h5.8a1.8 1.8 0 001.8-1.7l.9-12.2' }),
])

export const IconEdit = svg(() => [
  h('path', { d: 'M16.4 3.9a2.1 2.1 0 013 3L8.6 17.7l-4 1 1-4z' }),
])

export const IconPlus = svg(() => [h('path', { d: 'M12 5v14M5 12h14' })])

export const IconUpload = svg(() => [
  h('path', { d: 'M12 16V4.6' }),
  h('path', { d: 'M7.4 9.2L12 4.6l4.6 4.6' }),
  h('path', { d: 'M4.6 15v3.2a2 2 0 002 2h10.8a2 2 0 002-2V15' }),
])

export const IconImage = svg(() => [
  h('rect', { x: 3.4, y: 5, width: 17.2, height: 14, rx: 2.4 }),
  h('circle', { cx: 9, cy: 10.4, r: 1.6 }),
  h('path', { d: 'M4.6 17l4.6-4.4 3.2 3 2.6-2.4 4.4 4.2' }),
])

export const IconSettings = svg(() => [
  h('circle', { cx: 12, cy: 12, r: 3.1 }),
  h('path', {
    d: 'M19.4 14.2a1.6 1.6 0 00.3 1.8l.1.1a1.9 1.9 0 11-2.7 2.7l-.1-.1a1.6 1.6 0 00-1.8-.3 1.6 1.6 0 00-1 1.5v.2a1.9 1.9 0 11-3.8 0v-.1a1.6 1.6 0 00-1-1.5 1.6 1.6 0 00-1.8.3l-.1.1a1.9 1.9 0 11-2.7-2.7l.1-.1a1.6 1.6 0 00.3-1.8 1.6 1.6 0 00-1.5-1H3.4a1.9 1.9 0 110-3.8h.1a1.6 1.6 0 001.5-1 1.6 1.6 0 00-.3-1.8l-.1-.1a1.9 1.9 0 112.7-2.7l.1.1a1.6 1.6 0 001.8.3h.1a1.6 1.6 0 001-1.5V3.4a1.9 1.9 0 113.8 0v.1a1.6 1.6 0 001 1.5 1.6 1.6 0 001.8-.3l.1-.1a1.9 1.9 0 112.7 2.7l-.1.1a1.6 1.6 0 00-.3 1.8v.1a1.6 1.6 0 001.5 1h.2a1.9 1.9 0 110 3.8h-.1a1.6 1.6 0 00-1.5 1z',
  }),
])

export const IconFile = svg(() => [
  h('path', { d: 'M13.4 3.4H7a2 2 0 00-2 2v13.2a2 2 0 002 2h10a2 2 0 002-2V9.4z' }),
  h('path', { d: 'M13.4 3.4v6h5.6' }),
])

export const IconTag = svg(() => [
  h('path', { d: 'M20.2 12.6l-7.6 7.6a2 2 0 01-2.8 0l-6.4-6.4a2 2 0 01-.6-1.4V5.4a2 2 0 012-2h7a2 2 0 011.4.6l7 7a2 2 0 010 2.6z' }),
  h('circle', { cx: 8, cy: 8, r: 1.3 }),
])

export const IconLink = svg(() => [
  h('path', { d: 'M10.6 13.4a3.6 3.6 0 005.1 0l2.8-2.8a3.6 3.6 0 10-5.1-5.1L11.9 7' }),
  h('path', { d: 'M13.4 10.6a3.6 3.6 0 00-5.1 0l-2.8 2.8a3.6 3.6 0 105.1 5.1L12.1 17' }),
])

export const IconLogout = svg(() => [
  h('path', { d: 'M9.4 20H6.6a2 2 0 01-2-2V6a2 2 0 012-2h2.8' }),
  h('path', { d: 'M15.6 16.4L20 12l-4.4-4.4' }),
  h('path', { d: 'M20 12H9.4' }),
])

export const IconDashboard = svg(() => [
  h('rect', { x: 3.4, y: 3.4, width: 7.2, height: 7.2, rx: 1.8 }),
  h('rect', { x: 13.4, y: 3.4, width: 7.2, height: 7.2, rx: 1.8 }),
  h('rect', { x: 3.4, y: 13.4, width: 7.2, height: 7.2, rx: 1.8 }),
  h('rect', { x: 13.4, y: 13.4, width: 7.2, height: 7.2, rx: 1.8 }),
])

export const IconExpand = svg(() => [
  h('path', { d: 'M9 3.4H3.4V9' }),
  h('path', { d: 'M15 3.4h5.6V9' }),
  h('path', { d: 'M20.6 15v5.6H15' }),
  h('path', { d: 'M3.4 15v5.6H9' }),
])

export const IconShrink = svg(() => [
  h('path', { d: 'M3.4 9H9V3.4' }),
  h('path', { d: 'M20.6 9H15V3.4' }),
  h('path', { d: 'M15 20.6V15h5.6' }),
  h('path', { d: 'M9 20.6V15H3.4' }),
])

export const IconExternal = svg(() => [
  h('path', { d: 'M14 4.6h5.4V10' }),
  h('path', { d: 'M19 5L11.4 12.6' }),
  h('path', { d: 'M18 14v4.4a2 2 0 01-2 2H5.6a2 2 0 01-2-2V7.6a2 2 0 012-2H10' }),
])
