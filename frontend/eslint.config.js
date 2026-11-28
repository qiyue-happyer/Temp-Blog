// ESLint flat config — authoritative Vue 3 + TypeScript linting.
// eslint-plugin-vue is the Vue team's official SFC linter; typescript-eslint
// is the official TS ESLint integration. Everything here stays local to the
// frontend package; caches are redirected to D:\Code\.cache via env vars.
import js from '@eslint/js';
import pluginVue from 'eslint-plugin-vue';
import tseslint from 'typescript-eslint';
import vueParser from 'vue-eslint-parser';

export default tseslint.config(
  {
    ignores: [
      'dist/**',
      'node_modules/**',
      '*.tsbuildinfo',
      'vite.config.ts',
    ],
  },
  js.configs.recommended,
  // ESLint core no-undef is unaware of browser globals in <script lang="ts">
  // blocks; the TS compiler already checks undefined names. typescript-eslint
  // officially recommends disabling it for TypeScript code.
  {
    rules: { 'no-undef': 'off' },
  },
  ...tseslint.configs.recommended,
  ...pluginVue.configs['flat/recommended'],
  {
    files: ['**/*.vue'],
    languageOptions: {
      parser: vueParser,
      parserOptions: {
        // Let vue-eslint-parser hand <script lang="ts"> blocks to the TS parser.
        parser: tseslint.parser,
        ecmaVersion: 'latest',
        sourceType: 'module',
      },
    },
    rules: {
      // Apple-style templates use self-closing custom components; keep that.
      'vue/html-self-closing': 'off',
      // Multi-line attributes on one line are used in places; not a defect.
      'vue/max-attributes-per-line': 'off',
      // Component names are PascalCase in imports; SFC file names vary.
      'vue/multi-word-component-names': 'off',
    },
  },
  {
    files: ['**/*.ts'],
    rules: {
      '@typescript-eslint/no-explicit-any': 'warn',
    },
  },
);
