<script setup lang="ts">
import { computed, useId } from 'vue'

/**
 * Labeled text control.  ``textarea`` switches the element; everything else
 * (styling, hint, error wiring) stays identical.
 */
const props = withDefaults(
  defineProps<{
    label?: string
    hint?: string
    error?: string
    type?: string
    placeholder?: string
    autocomplete?: string
    disabled?: boolean
    required?: boolean
    textarea?: boolean
    rows?: number
    maxlength?: number
    id?: string
  }>(),
  { type: 'text', disabled: false, required: false, textarea: false, rows: 4 },
)

const model = defineModel<string>({ default: '' })
const autoId = useId()
const fieldId = computed(() => props.id ?? `field-${autoId}`)
</script>

<template>
  <div class="field">
    <label v-if="label" class="field__label" :for="fieldId">
      {{ label }}
      <span v-if="required" aria-hidden="true">*</span>
    </label>
    <textarea
      v-if="textarea"
      :id="fieldId"
      v-model="model"
      class="textarea"
      :rows="rows"
      :placeholder="placeholder"
      :disabled="disabled"
      :required="required"
      :maxlength="maxlength"
      :aria-invalid="Boolean(error)"
    />
    <input
      v-else
      :id="fieldId"
      v-model="model"
      class="input"
      :type="type"
      :placeholder="placeholder"
      :autocomplete="autocomplete"
      :disabled="disabled"
      :required="required"
      :maxlength="maxlength"
      :aria-invalid="Boolean(error)"
    />
    <p v-if="error" class="field__error">{{ error }}</p>
    <p v-else-if="hint" class="field__hint">{{ hint }}</p>
  </div>
</template>
