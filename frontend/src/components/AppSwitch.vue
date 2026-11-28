<script setup lang="ts">
/**
 * Apple-style switch.  A real ``<input type="checkbox">`` sits underneath for
 * keyboard support and screen readers; the track and knob are pure CSS.
 */
const props = withDefaults(
  defineProps<{
    modelValue: boolean
    label?: string
    description?: string
    disabled?: boolean
    id?: string
  }>(),
  { label: '', description: '', disabled: false, id: '' },
)

const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>()

const uid = props.id || `sw-${Math.random().toString(36).slice(2, 8)}`

function onChange(event: Event): void {
  emit('update:modelValue', (event.target as HTMLInputElement).checked)
}
</script>

<template>
  <label class="switch" :class="{ 'is-disabled': disabled }" :for="uid">
    <input
      :id="uid"
      class="switch__input"
      type="checkbox"
      role="switch"
      :checked="modelValue"
      :disabled="disabled"
      @change="onChange"
    />
    <span class="switch__track" aria-hidden="true"><span class="switch__knob" /></span>
    <span v-if="label || description" class="switch__text">
      <span v-if="label" class="switch__label">{{ label }}</span>
      <span v-if="description" class="switch__desc">{{ description }}</span>
    </span>
  </label>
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

.switch__input {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
  pointer-events: none;
}

.switch__track {
  position: relative;
  flex: 0 0 auto;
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
  width: 21px;
  height: 21px;
  border-radius: 50%;
  background: var(--c-surface);
  box-shadow: var(--shadow-knob);
  transition: transform var(--d-fast) var(--ease);
}

.switch__input:checked + .switch__track {
  background: var(--c-success);
}

.switch__input:checked + .switch__track .switch__knob {
  transform: translateX(17px);
}

.switch__input:focus-visible + .switch__track {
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
}

.switch__desc {
  font-size: 13px;
  color: var(--c-ink-muted);
}
</style>
