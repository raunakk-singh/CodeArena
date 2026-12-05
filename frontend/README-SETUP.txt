CODEARENA COMPONENT FILES

1. Merge the included src folder into your existing Vite + React project's src folder.
2. Ensure src/main.jsx imports both './index.css' and './App.jsx'.
3. Install the required packages:
     npm install framer-motion lucide-react @monaco-editor/react
4. Start the project:
     npm run dev

Expected structure:
src/
  App.jsx
  index.css
  constants/
    styles.js
  components/
    CodeArenaLogo.jsx
    Navbar.jsx
    Hero.jsx
    CodeEditor.jsx
    ProblemEditor.jsx
    Stats.jsx
    Features.jsx
    HowItWorks.jsx
    FinalCTA.jsx
    Footer.jsx
    InteractiveModal.jsx

Tailwind:
- index.css uses Tailwind CSS v3 directives.
- If your project uses Tailwind CSS v4, keep your existing v4 entry directive (@import "tailwindcss";) instead of the three @tailwind directives.
- Do not overwrite your existing Tailwind/Vite configuration.

This split preserves the original UI and interactions. The landing-page editor and modal forms are frontend demonstrations.

CodeArena problem workspace:
- Run sends the editor source and custom stdin/expected output to the backend `/submissions/run` endpoint.
- Submit runs the source against all configured test cases and records the result. Hidden test inputs and expected outputs are not returned to the frontend.
- Select the backend execution provider with `EXECUTION_PROVIDER`. `vercel` keeps the existing Vercel Sandbox runner; `onlinecompiler` uses OnlineCompiler's API. CodeArena currently supports C++17 execution with compiler `g++-15` (GNU C++17).
- For OnlineCompiler, set `ONLINECOMPILER_API_KEY` and `ONLINECOMPILER_BASE_URL` on the backend only. Use an API key, not a browser/widget key; the backend sends the bare key in the `Authorization` header. Never add it to frontend environment variables.
- OnlineCompiler's Free plan currently includes 100,000 runs per month and allows up to 32 tests in a request; each test counts as a run. CodeArena splits larger submissions within the conservative Free-plan/time limits. Check the provider's [limits and usage documentation](https://onlinecompiler.io/docs/limits) before relying on the quota.
- OnlineCompiler receives source code and test data for each run. Hidden tests are sent with `hidden: true` and their outputs are omitted from API results, but the provider retains run/submission data according to its plan. Do not use it for confidential tests unless that retention is acceptable.
- Each OnlineCompiler run is limited to 30 seconds and uses the provider's default 512 MB memory cap; CodeArena does not currently pass each problem's `memory_limit` to the provider.
- The Vercel Sandbox settings remain available when `EXECUTION_PROVIDER=vercel`. Judge0 variables are retained for existing deployments but are not used by the current submission route.
- Before starting against an existing database, apply the additive problem metadata migration with `venv\Scripts\python.exe -m app.migrate_problem_metadata`.
- Problem `time_limit` is measured in seconds and `memory_limit` in KiB. `starter_code` is an optional language-to-code map. `execution_mode` accepts `stdin` or `function`; function-mode execution is not implemented yet.
- Install the importer-only dependency with `venv\Scripts\python.exe -m pip install datasets`. Analyze with `venv\Scripts\python.exe -m app.importers.taco --analyze`; check database duplicates without writing with `--dry-run`. Database writes are always explicit, for example `--import --limit 10`; review the dry-run report before using the 500-problem target.
