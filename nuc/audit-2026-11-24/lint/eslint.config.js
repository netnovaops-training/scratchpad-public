import js from "@eslint/js";
import globals from "globals";
export default [
  js.configs.recommended,
  { files: ["src/**/*.js"], languageOptions: { ecmaVersion: "latest", sourceType: "script",
      globals: { ...globals.browser, ...globals.serviceworker } },
    rules: { "no-unused-vars": "warn", "no-empty": "warn" } },
  { files: ["src/n8n/**/*.js"], languageOptions: { sourceType: "commonjs", globals: { ...globals.node } } },
];
