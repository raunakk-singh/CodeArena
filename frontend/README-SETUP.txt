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
- Submit runs the source against all test cases configured for the problem and records the result.
- The backend sends code to Judge0. Configure `JUDGE0_BASE_URL`, `JUDGE0_AUTH_TOKEN`, `JUDGE0_AUTH_USER`, and `JUDGE0_TIMEOUT` in the backend environment. Judge0 language IDs are discovered from its `/languages` API unless all eight are supplied as JSON in `JUDGE0_LANGUAGE_IDS`.
- Keep Judge0 credentials server-side and never add them to frontend environment variables. RapidAPI credentials remain supported through `JUDGE0_API_KEY` and `JUDGE0_API_HOST` for existing deployments.
- Before starting against an existing database, apply the additive problem metadata migration with `venv\Scripts\python.exe -m app.migrate_problem_metadata`.
- Problem `time_limit` is measured in seconds and `memory_limit` in KiB. `starter_code` is an optional language-to-code map. `execution_mode` accepts `stdin` or `function`; function-mode execution is not implemented yet.
- Install the importer-only dependency with `venv\Scripts\python.exe -m pip install datasets`. Analyze with `venv\Scripts\python.exe -m app.importers.taco --analyze`; check database duplicates without writing with `--dry-run`. Database writes are always explicit, for example `--import --limit 10`; review the dry-run report before using the 500-problem target.
