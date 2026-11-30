# TASK 006 ? Local dependency installation verification

Date: 2026-11-08. Owner-approved local installation only: `C:/Projects/VITALIS/frontend`.

## Exact direct versions

| Package | Version |
| --- | --- |
| next | 16.4.5 |
| react | 19.3.1 |
| react-dom | 19.3.1 |
| recharts | 3.10.1 |
| lucide-react | 1.70.0 |
| typescript | 7.0.2 |
| tailwindcss | 4.3.5 |
| @tailwindcss/postcss | 4.3.5 |
| postcss | 8.5.32 |
| @types/node | 24.19.2 |
| @types/react | 19.3.0 |
| @types/react-dom | 19.3.0 |
| vitest | 5.1.0 |
| vite | 8.3.6 |
| jsdom | 31.0.0 |
| @testing-library/react | 16.3.3 |
| @testing-library/dom | 10.4.2 |
| @testing-library/jest-dom | 7.0.1 |
| @playwright/test | 1.65.0 |

## Executed checks

- `npm.cmd install`: exit 0, 167 packages installed locally; `package-lock.json` created.
- Strict peer dependencies and Node engines enabled; no force/legacy-peer-deps override. Node 24.21.0, npm 11.19.0.
- `npm.cmd run typecheck`: passed.
- `npm.cmd test`: one real Testing Library/Vitest test passed; ESM configuration added to remove the initial Vite config warning.
- `npm.cmd run test:e2e`: one Playwright test passed against existing Microsoft Edge. It started Next.js, loaded the page and checked the computed 12px Tailwind utility.
- Browser downloads disabled with PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1; Next telemetry disabled. No browser install command was run.
- Initial npm TLS trust error was resolved with process-scoped NODE_USE_SYSTEM_CA=1, retaining TLS verification. No PowerShell policy/global npm change.
- Production build and full product tests remain later TASK006 verification gates, not claimed by this installation check.

## Files created

`package.json`, `package-lock.json`, `.npmrc`, `tsconfig.json`, `next-env.d.ts`, `next.config.ts`, `postcss.config.mjs`, `vitest.config.ts`, `playwright.config.ts`; minimal App Router layout/page/styles; development-label component/test; test setup; Playwright tooling smoke test. Existing .gitkeep files were retained.

Generated local artifacts: `node_modules/`, `.npm-cache/`, `.next/`, TypeScript build cache, Playwright results and `tooling/` registry/install/check evidence. Package artifacts/dependencies were installed only in the approved directory. Source/config/lock files are mirrored to the IDE checkout without installing dependencies there.

## Compatibility sources

[Next.js installation](https://nextjs.org/docs/app/getting-started/installation), [Tailwind Next.js guide](https://tailwindcss.com/docs/installation/framework-guides/nextjs), [Playwright branded browser channels](https://playwright.dev/docs/browsers). Exact engines/peer dependencies/licenses were checked against official npm registry metadata retained in `frontend/tooling/registry-metadata.json`. No synthetic or health records were sent to registries.

Next step: implement the approved read-only API; analytics modules, source schemas, Python dependencies and historical databases remain unchanged.
