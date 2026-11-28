<script setup lang="ts">
/**
 * Apple-style checkbox.
 *
 * `CheckboxRoot` from Reka UI owns the interaction: it renders a real
 * focusable `<button role="checkbox">` with `aria-checked` and Space toggles
 * it. This file only draws the 18px rounded square.
 *
 * The caption is a `<span>`, not a `<label for>`: a label only forwards clicks
 * to labelable elements, and Reka's root is a `<button>`. The span therefore
 * emits the toggled value itself, which needs no access to the component's
 * internal DOM node.
 */
import { CheckboxIndicator, CheckboxRoot, useId } from 'reka-ui'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    label?: string
    ariaLabel?: string
    disabled?: boolean
    id?: string
  }>(),
  { label: '', ariaLabel: undefined, disabled: false, id: undefined },
)

const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>()

const fieldId = props.id ?? useId(undefined, 'checkbox')

function toggleFromLabel(): void {
  if (props.disabled) return
  emit('update:modelValue', !props.modelValue)
}
</script>

<template>
  <div class="check" :class="{ 'is-disabled': disabled }">
    <CheckboxRoot
      :id="fieldId"
      :model-value="modelValue"
      :disabled="disabled"
      :aria-label="ariaLabel ?? (label || undefined)"
      class="check__box"
      @update:model-value="emit('update:modelValue', $event === true)"
    >
      <CheckboxIndicator class="check__mark">
        <svg
          viewBox="0 0 14 14"
          width="11"
          height="11"
          aria-hidden="true"
          focusable="false"
        >
          <path
            d="M1.8 7.4 5.2 10.8 12.2 3.4"
            fill="none"
            stroke="currentColor"
            stroke-width="2.2"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </CheckboxIndicator>
    </CheckboxRoot>
    <span
      v-if="label"
      class="check__label"
      @click="toggleFromLabel"
    >{{ label }}</span>
  </div>
</template>

<style scoped>
.check {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  user-select: none;
}

.check.is-disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.check__box {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  width: 18px;
  height: 18px;
  padding: 0;
  background: var(--c-bg);
  border: 1.5px solid var(--c-ink-tertiary);
  border-radius: 5px;
  cursor: inherit;
  transition:
    background-color var(--d-fast) var(--ease),
    border-color var(--d-fast) var(--ease);
}

.check__box[data-state='checked'] {
  background: var(--c-btn);
  border-color: var(--c-btn);
}

.check__box:focus-visible {
  outline: none;
  border-color: var(--c-accent);
  box-shadow: var(--focus-ring);
}

.check__mark {
  display: flex;
  color: var(--c-on-btn);
}

.check__label {
  font-size: 13px;
  color: var(--c-ink-secondary);
  cursor: inherit;
}
</style>
