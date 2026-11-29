<script setup lang="ts">
/**
 * Apple-style switch.
 *
 * The interaction, keyboard handling and ARIA live on Reka UI's `SwitchRoot`
 * (it renders a real focusable button with `role="switch"`); this file only
 * draws the track and knob with the site's tokens.
 */
import { SwitchRoot, SwitchThumb, useId } from 'reka-ui'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    label?: string
    description?: string
    disabled?: boolean
    id?: string
  }>(),
  { label: '', description: '', disabled: false, id: undefined },
)

const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>()

/** Stable id so the visible label can be a real `<label for=...>`. */
const fieldId = props.id ?? useId(undefined, 'switch')
</script>

<template>
  <div class="switch" :class="{ 'is-disabled': disabled }">
    <SwitchRoot
      :id="fieldId"
      :model-value="modelValue"
      :disabled="disabled"
      :aria-label="label || undefined"
      class="switch__root"
      @update:model-value="emit('update:modelValue', Boolean($event))"
    >
      <span class="switch__track" aria-hidden="true">
        <SwitchThumb class="switch__knob" />
      </span>
    </SwitchRoot>
    <span v-if="label || description" class="switch__text">
      <label v-if="label" class="switch__label" :for="fieldId">{{ label }}</label>
      <span v-if="description" class="switch__desc">{{ description }}</span>
    </span>
  </div>
</template>

<style scoped>
.switch {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  user-select: none;
}

.switch.is-disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.switch__root {
  display: inline-flex;
  flex: 0 0 auto;
  padding: 0;
  background: none;
  border: none;
  cursor: inherit;
}

.switch__track {
  position: relative;
  display: block;
  width: 42px;
  height: 25px;
  border-radius: var(--r-pill);
  background: var(--c-hairline);
  transition: background-color var(--d-fast) var(--ease);
}

.switch__knob {
  position: absolute;
  top: 2px;
  left: 2px;
  display: block;
  width: 21px;
  height: 21px;
  border-radius: 50%;
  background: var(--c-surface);
  box-shadow: var(--shadow-knob);
  transform: translateX(0);
  transition: transform var(--d-fast) var(--ease);
  will-change: transform;
}

.switch__root[data-state='checked'] .switch__track {
  /* 开启态用黑底（跟随 --c-btn：浅色下黑色，深色下自动反白，避免融进黑背景）。 */
  background: var(--c-btn);
}

.switch__root[data-state='checked'] .switch__knob {
  transform: translateX(17px);
}

.switch__root:focus-visible {
  outline: none;
}

.switch__root:focus-visible .switch__track {
  outline: 2px solid var(--c-accent);
  outline-offset: 3px;
}

.switch__text {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.switch__label {
  font-size: 13px;
  color: var(--c-ink);
  cursor: inherit;
}

.switch__desc {
  font-size: 13px;
  color: var(--c-ink-muted);
}
</style>
