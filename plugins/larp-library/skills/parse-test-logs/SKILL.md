---
name: parse-test-logs
description: "Parse a test log dump via a cheap Haiku agent and return a structured failure list. Trigger when user says \"обработай дамп тестов\" or provides a test log to analyze."
---

## When to use

When the user says "обработай дамп тестов", "разбери логи тестов", "что упало в CI", or pastes / references a test output file.

## Steps

1. **Get the dump location.**
   - If the user pasted text in the chat → write it to `/tmp/test-dump.txt` via Write tool.
   - If the user gave a file path → use that path directly.
   - If unclear → ask: "Вставь текст дампа или укажи путь к файлу."

2. **Spawn the agent** (foreground — result needed before continuing):

```
Agent({
  description: "Parse test logs",
  subagent_type: "larp-library:parse-test-logs",
  run_in_background: false,
  prompt: """
File path: <path>

Read the file, extract all failures and errors, return the structured list.
  """
})
```

3. **Present the result** to the user as-is. Do not reformat or add commentary unless the user asks for analysis.

## Notes

- The agent reads the file and returns only the failure list — it never writes or commits anything.
- If the dump is very large (>5000 lines), tell the user the agent may truncate — they can split the file if needed.
- After the agent returns, you may be asked to fix specific failures. That's a separate task — do not start fixing until explicitly asked.
