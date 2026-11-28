<script setup lang="ts">
/**
 * Apple-style select.
 *
 * Behaviour (keyboard nav, typeahead, ARIA combobox wiring, scroll lock,
 * collision handling) lives on Reka UI's `Select*` primitives; this file only
 * draws the trigger and the popup with the site's tokens.
 *
 * `AppSelect` renders its own trigger instead of using native `<select>` so the
 * popup can be themed — a native select list is drawn by the OS.
 */
import {
  SelectContent,
  SelectItem,
  SelectItemIndicator,
  SelectPortal,
  SelectRoot,
  SelectTrigger,
  SelectValue,
  SelectViewport,
} from 'reka-ui'
import { computed } from 'vue'

export interface SelectOption {
  value: string | number | null
  label: string
  disabled?: boolean
}

const props = withDefaults(
  defineProps<{
    modelValue: string | number | null
    options: SelectOption[]
    placeholder?: string
    disabled?: boolean
    id?: string
    /** Accessible name. Reka's trigger is a `<button>`, so a `<label for>` cannot name it. */
    label?: string
  }>(),
  { placeholder: '请选择', disabled: false, id: undefined, label: undefined },
)

const emit = defineEmits<{ 'update:modelValue': [value: string | number | null] }>()

/** The option whose value matches the model; `null` when nothing is selected. */
const current = computed<SelectOption | undefined>(
  () => props.options.find((option) => option.value === props.modelValue),
)

function onChange(value: unknown): void {
  emit('update:modelValue', (value ?? null) as string | number | null)
}
</script>

<template>
  <SelectRoot
    :model-value="modelValue"
    :disabled="disabled"
    @update:model-value="onChange"
  >
    <SelectTrigger
      :id="id"
      class="select"
      :aria-label="label"
    >
      <SelectValue :placeholder="placeholder">
        {{ current?.label ?? placeholder }}
      </SelectValue>
      <span
        class="select__caret"
        aria-hidden="true"
      />
    </SelectTrigger>

    <SelectPortal>
      <SelectContent
        class="select-pop"
        position="popper"
        :side-offset="6"
      >
        <SelectViewport class="select-pop__viewport">
          <SelectItem
            v-for="option in options"
            :key="String(option.value)"
            :value="option.value ?? ''"
            :disabled="option.disabled"
            class="select-pop__item"
          >
            <span class="select-pop__label">{{ option.label }}</span>
            <SelectItemIndicator class="select-pop__tick">
              ✓
            </SelectItemIndicator>
          </SelectItem>
        </SelectViewport>
      </SelectContent>
    </SelectPortal>
  </SelectRoot>
</template>
