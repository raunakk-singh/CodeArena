import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import Editor from '@monaco-editor/react';
import {
  ArrowLeft,
  CheckCircle2,
  Loader2,
  Play,
  RotateCcw,
  Send,
  Terminal,
} from 'lucide-react';
import {
  createSubmission,
  getTestCases,
  runCode,
} from '../services/auth.js';

const LANGUAGE_TEMPLATES = {
  javascript: {
    name: 'JavaScript',
    template: `const input = require('fs').readFileSync(0, 'utf8').trim();
// Parse input and write the result to standard output.
`,
  },
  typescript: {
    name: 'TypeScript',
    template: `import * as fs from 'fs';

const input = fs.readFileSync(0, 'utf8').trim();
// Parse input and write the result to standard output.
`,
  },
  python: {
    name: 'Python',
    template: `import sys

data = sys.stdin.read().strip()
# Parse input and write the result to standard output.
`,
  },
  java: {
    name: 'Java',
    template: `import java.util.*;

public class Main {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);
        // Read input and write the result to standard output.
    }
}
`,
  },
  cpp: {
    name: 'C++',
    template: `#include <iostream>
#include <string>
using namespace std;

int main() {
    string input;
    getline(cin, input);
    // Parse input and write the result to standard output.
    return 0;
}
`,
  },
  c: {
    name: 'C',
    template: `#include <stdio.h>

int main(void) {
    char input[10000];
    fgets(input, sizeof(input), stdin);
    // Parse input and write the result to standard output.
    return 0;
}
`,
  },
  go: {
    name: 'Go',
    template: `package main

import (
    "fmt"
)

func main() {
    var input string
    fmt.Scanln(&input)
    // Parse input and write the result to standard output.
}
`,
  },
  rust: {
    name: 'Rust',
    template: `use std::io::{self, Read};

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    // Parse input and write the result to standard output.
}
`,
  },
};

function getSafeSourceUrl(value) {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' || url.protocol === 'http:'
      ? url.href
      : null;
  } catch {
    return null;
  }
}

export default function ProblemEditor({ problem, onClose }) {
  const [language, setLanguage] = useState('python');
  const [codeByLanguage, setCodeByLanguage] = useState(() =>
    Object.fromEntries(
      Object.entries(LANGUAGE_TEMPLATES).map(([key, value]) => [
        key,
        typeof problem.starter_code?.[key] === 'string'
          ? problem.starter_code[key]
          : value.template,
      ])
    )
  );
  const [stdin, setStdin] = useState('');
  const [expectedOutput, setExpectedOutput] = useState('');
  const [sampleTestCases, setSampleTestCases] = useState([]);
  const [selectedTestCaseIndex, setSelectedTestCaseIndex] = useState(0);
  const [testCasesLoading, setTestCasesLoading] = useState(true);
  const [testCasesError, setTestCasesError] = useState('');
  const [activePanel, setActivePanel] = useState('testcase');
  const [executionResult, setExecutionResult] = useState(null);
  const [executing, setExecuting] = useState('');

  useEffect(() => {
    let cancelled = false;

    setTestCasesLoading(true);
    setTestCasesError('');
    getTestCases(problem.id)
      .then((testCases) => {
        if (cancelled) return;
        setSampleTestCases(testCases);
        setSelectedTestCaseIndex(0);
        if (testCases.length > 0) {
          setStdin(testCases[0].input_data);
          setExpectedOutput(testCases[0].expected_out);
        } else {
          setStdin('');
          setExpectedOutput('');
        }
      })
      .catch((requestError) => {
        if (!cancelled) {
          setTestCasesError(requestError.message);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setTestCasesLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [problem.id]);

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);

    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [onClose]);

  const resetCode = () => {
    setCodeByLanguage((current) => ({
      ...current,
      [language]:
        typeof problem.starter_code?.[language] === 'string'
          ? problem.starter_code[language]
          : LANGUAGE_TEMPLATES[language].template,
    }));
    setExecutionResult(null);
    setActivePanel('testcase');
  };

  const selectTestCase = (index) => {
    const testCase = sampleTestCases[index];
    if (!testCase) return;

    setSelectedTestCaseIndex(index);
    setStdin(testCase.input_data);
    setExpectedOutput(testCase.expected_out);
  };

  const execute = async (action) => {
    if (executing) return;

    setExecuting(action);
    setExecutionResult(null);
    setActivePanel('terminal');
    try {
      const token = window.localStorage.getItem('codearena.access_token');
      if (!token) throw new Error('Sign in again to run or submit code.');

      const sourceCode = codeByLanguage[language];
      const selectedTestCase = sampleTestCases[selectedTestCaseIndex];
      const runStdin =
        stdin.length > 0
          ? stdin
          : selectedTestCase?.input_data ?? '';
      const runExpectedOutput =
        expectedOutput.length > 0
          ? expectedOutput
          : selectedTestCase?.expected_out ?? null;
      const result =
        action === 'run'
          ? await runCode(token, {
              problem_id: problem.id,
              source_code: sourceCode,
              language,
              stdin: runStdin,
              expected_output: runExpectedOutput,
            })
          : await createSubmission(token, {
              problem_id: problem.id,
              source_code: sourceCode,
              language,
            });
      setExecutionResult({ ...result, action });
    } catch (error) {
      setExecutionResult({
        action,
        status: 'Execution error',
        stderr: error.message,
      });
    } finally {
      setExecuting('');
    }
  };

  const changeLanguage = (event) => {
    setLanguage(event.target.value);
    setExecutionResult(null);
  };

  const statusColor =
    executionResult?.status === 'Accepted'
      ? 'text-emerald-300'
      : executionResult
        ? 'text-rose-300'
        : 'text-amber-300';
  const sourceUrl = getSafeSourceUrl(problem.source_url);

  return createPortal(
    <div className="fixed inset-0 z-[100] flex flex-col bg-[#08090D] text-zinc-100">
      <header className="flex min-h-16 items-center justify-between gap-4 border-b border-white/10 bg-[#0D0E14] px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={onClose}
            className="inline-flex shrink-0 items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-sm text-zinc-300 transition hover:border-purple-400/40 hover:text-white"
          >
            <ArrowLeft className="h-4 w-4" />
            <span className="hidden sm:inline">Back</span>
          </button>
          <div className="min-w-0">
            <p className="text-[11px] font-mono text-purple-300">
              Problem #{problem.id} · {problem.difficulty}
            </p>
            <h1 className="truncate text-sm font-semibold text-white sm:text-base">
              {problem.title}
            </h1>
          </div>
        </div>
        <span className="hidden text-xs text-zinc-500 md:block">
          CodeArena workspace
        </span>
      </header>

      <main className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(280px,0.8fr)_minmax(0,1.5fr)]">
        <section className="hidden min-h-0 overflow-y-auto border-r border-white/10 bg-[#0D0E14] p-5 lg:block">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Problem
          </h2>
          <p className="mt-4 whitespace-pre-wrap text-sm leading-6 text-zinc-300">
            {problem.description}
          </p>
            <div className="mt-4 flex flex-wrap gap-2 text-[11px] text-zinc-400">
              {problem.source && (
                <span className="rounded-md border border-white/10 px-2 py-1">
                  Source: {problem.source}
                </span>
              )}
              {problem.original_id && (
                <span className="rounded-md border border-white/10 px-2 py-1">
                  Original ID: {problem.original_id}
                </span>
              )}
              <span className="rounded-md border border-white/10 px-2 py-1">
                Time: {problem.time_limit}s · Memory:{' '}
                {(problem.memory_limit / 1024).toFixed(0)} MB
              </span>
            </div>
            {sourceUrl && (
              <a
                href={sourceUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-3 inline-block text-xs text-purple-300 hover:text-purple-200"
              >
                Open original problem
              </a>
            )}
            {problem.tags?.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {problem.tags.map((tag) => (
                  <span
                    key={tag}
                    className="rounded-md bg-white/5 px-2 py-1 text-[11px] text-zinc-400"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            )}
          {problem.constraints && (
            <div className="mt-6 border-t border-white/10 pt-5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                Constraints
              </h3>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-zinc-300">
                {problem.constraints}
              </p>
            </div>
          )}
          {(problem.input_format || problem.output_format) && (
            <div className="mt-6 space-y-4 border-t border-white/10 pt-5 text-sm">
              {problem.input_format && (
                <p className="whitespace-pre-wrap leading-6 text-zinc-300">
                  <span className="mb-1 block text-xs font-semibold uppercase tracking-wider text-zinc-500">
                    Input
                  </span>
                  {problem.input_format}
                </p>
              )}
              {problem.output_format && (
                <p className="whitespace-pre-wrap leading-6 text-zinc-300">
                  <span className="mb-1 block text-xs font-semibold uppercase tracking-wider text-zinc-500">
                    Output
                  </span>
                  {problem.output_format}
                </p>
              )}
            </div>
          )}
        </section>

        <section className="flex min-h-0 flex-col">
          <details className="border-b border-white/10 bg-[#0D0E14] px-4 py-3 lg:hidden">
            <summary className="cursor-pointer text-sm font-medium text-zinc-200">
              Problem description
            </summary>
            <div className="max-h-48 overflow-y-auto whitespace-pre-wrap pt-3 text-sm leading-6 text-zinc-300">
              {problem.description}
              {problem.constraints && (
                <p className="mt-3 text-zinc-400">
                  <span className="font-medium text-zinc-300">Constraints: </span>
                  {problem.constraints}
                </p>
              )}
            </div>
          </details>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#101116] px-4 py-3">
            <label className="flex items-center gap-3 text-xs text-zinc-400">
              Language
              <select
                value={language}
                onChange={changeLanguage}
                disabled={Boolean(executing)}
                className="rounded-lg border border-white/10 bg-[#171923] px-3 py-2 text-sm text-white outline-none focus:border-purple-400/60"
                aria-label="Programming language"
              >
                {Object.entries(LANGUAGE_TEMPLATES).map(([key, item]) => (
                  <option key={key} value={key}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              onClick={resetCode}
              disabled={Boolean(executing)}
              className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-xs text-zinc-400 transition hover:text-white"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset code
            </button>
          </div>
          <div className="min-h-[220px] flex-[3]">
            <Editor
              height="100%"
              theme="vs-dark"
              language={language}
              value={codeByLanguage[language]}
              onChange={(value) =>
                setCodeByLanguage((current) => ({
                  ...current,
                  [language]: value ?? '',
                }))
              }
              options={{
                automaticLayout: true,
                fontSize: 14,
                minimap: { enabled: false },
                padding: { top: 16 },
                scrollBeyondLastLine: false,
                tabSize: 4,
                wordWrap: 'on',
              }}
              onMount={(editor) => editor.focus()}
              loading={
                <div className="flex h-full items-center justify-center text-sm text-zinc-500">
                  Loading editor…
                </div>
              }
            />
          </div>

          <section className="flex min-h-[230px] max-h-[45vh] flex-[2] flex-col border-t border-white/10 bg-[#0D0E14]">
            <div className="flex flex-wrap items-center gap-2 border-b border-white/10 px-4 py-2">
              <button
                type="button"
                onClick={() => setActivePanel('testcase')}
                className={`rounded-md px-3 py-1.5 text-xs ${
                  activePanel === 'testcase'
                    ? 'bg-white/10 text-white'
                    : 'text-zinc-500 hover:text-zinc-200'
                }`}
              >
                Testcase
              </button>
              <button
                type="button"
                onClick={() => setActivePanel('terminal')}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs ${
                  activePanel === 'terminal'
                    ? 'bg-white/10 text-white'
                    : 'text-zinc-500 hover:text-zinc-200'
                }`}
              >
                <Terminal className="h-3.5 w-3.5" />
                Terminal
              </button>
              <div className="ml-auto flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => execute('run')}
                  disabled={Boolean(executing) || !codeByLanguage[language].trim()}
                  className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-xs font-medium text-zinc-200 transition hover:border-purple-400/40 hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {executing === 'run' ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Play className="h-3.5 w-3.5" />
                  )}
                  Run
                </button>
                <button
                  type="button"
                  onClick={() => execute('submit')}
                  disabled={Boolean(executing) || !codeByLanguage[language].trim()}
                  className="inline-flex items-center gap-2 rounded-lg bg-purple-500 px-3 py-2 text-xs font-semibold text-white transition hover:bg-purple-400 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {executing === 'submit' ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Send className="h-3.5 w-3.5" />
                  )}
                  Submit
                </button>
              </div>
            </div>

            {activePanel === 'testcase' ? (
              <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-3">
                {testCasesLoading ? (
                  <p className="text-xs text-zinc-500">Loading sample test cases…</p>
                ) : testCasesError ? (
                  <p className="text-xs text-rose-300">{testCasesError}</p>
                ) : sampleTestCases.length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {sampleTestCases.map((testCase, index) => (
                      <button
                        type="button"
                        key={testCase.id ?? index}
                        onClick={() => selectTestCase(index)}
                        className={`rounded-md border px-3 py-1.5 text-xs transition ${
                          selectedTestCaseIndex === index
                            ? 'border-purple-400/50 bg-purple-500/10 text-purple-200'
                            : 'border-white/10 text-zinc-400 hover:text-white'
                        }`}
                      >
                        Sample {index + 1}
                      </button>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-zinc-500">
                    No public sample test cases are configured.
                  </p>
                )}
                <div className="grid min-h-0 flex-1 gap-3 sm:grid-cols-2">
                  <label className="flex min-h-0 flex-col gap-2 text-xs font-medium text-zinc-400">
                    Input
                    <textarea
                      value={stdin}
                      onChange={(event) => setStdin(event.target.value)}
                      placeholder="Enter standard input"
                      aria-label="Program input"
                      className="min-h-[120px] flex-1 resize-y rounded-lg border border-white/10 bg-[#08090D] p-3 font-mono text-xs leading-5 text-zinc-200 outline-none placeholder:text-zinc-700 focus:border-purple-400/50"
                    />
                  </label>
                  <label className="flex min-h-0 flex-col gap-2 text-xs font-medium text-zinc-400">
                    Expected output
                    <textarea
                      value={expectedOutput}
                      onChange={(event) => setExpectedOutput(event.target.value)}
                      placeholder="Enter expected output (optional)"
                      aria-label="Expected output"
                      className="min-h-[120px] flex-1 resize-y rounded-lg border border-white/10 bg-[#08090D] p-3 font-mono text-xs leading-5 text-zinc-200 outline-none placeholder:text-zinc-700 focus:border-purple-400/50"
                    />
                  </label>
                </div>
              </div>
            ) : (
              <div className="min-h-0 flex-1 overflow-y-auto p-4 font-mono text-xs">
                {executing ? (
                  <p className="flex items-center gap-2 text-zinc-400">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    {executing === 'run'
                      ? 'Running against your input…'
                      : 'Submitting against all test cases…'}
                  </p>
                ) : executionResult ? (
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                      <p className={`inline-flex items-center gap-2 font-semibold ${statusColor}`}>
                        {executionResult.status === 'Accepted' && (
                          <CheckCircle2 className="h-4 w-4" />
                        )}
                        {executionResult.status}
                      </p>
                      {executionResult.action === 'submit' && (
                        <span className="text-zinc-500">
                          {executionResult.test_cases_passed}/
                          {executionResult.test_cases_total} test cases passed
                        </span>
                      )}
                      {executionResult.execution_time != null && (
                        <span className="text-zinc-500">
                          {executionResult.execution_time.toFixed(2)} ms
                        </span>
                      )}
                      {executionResult.memory_used != null && (
                        <span className="text-zinc-500">
                          {executionResult.memory_used.toFixed(2)} MB
                        </span>
                      )}
                    </div>
                    <div>
                      <p className="mb-1 text-[11px] uppercase tracking-wide text-zinc-500">
                        Output
                      </p>
                      <pre className="min-h-10 whitespace-pre-wrap break-words rounded-lg border border-white/10 bg-[#08090D] p-3 text-zinc-200">
                        {executionResult.stdout || '(no output)'}
                      </pre>
                    </div>
                    {(executionResult.compile_output || executionResult.stderr) && (
                      <div>
                        <p className="mb-1 text-[11px] uppercase tracking-wide text-rose-300">
                          {executionResult.compile_output ? 'Compiler output' : 'Error'}
                        </p>
                        <pre className="whitespace-pre-wrap break-words rounded-lg border border-rose-500/20 bg-rose-500/5 p-3 text-rose-200">
                          {executionResult.compile_output || executionResult.stderr}
                        </pre>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-zinc-500">
                    Run your code to see output here.
                  </p>
                )}
              </div>
            )}
          </section>
          <div className="border-t border-white/10 bg-[#0D0E14] px-4 py-2 text-xs text-zinc-500">
            Code runs through Judge0. Use the editor’s standard keyboard shortcuts to copy and paste.
          </div>
        </section>
      </main>
    </div>,
    document.body
  );
}
