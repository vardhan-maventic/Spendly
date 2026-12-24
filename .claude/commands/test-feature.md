---
description: Write spec-based tests for a Spendly feature, then run and diagnose them
argument-hint: "Spec number or name e.g. 05 or profile (default: latest)"
allowed-tools: Read, Glob, Agent
---

User input: $ARGUMENTS

Test a Spendly feature using two subagents, one after the other.

## Step 1 — Find the spec
List `.claude/specs/*.md`. Pick the one matching the user input by number or
name. With no input, pick the highest-numbered one. If nothing matches, or
more than one does, show the list and ask which one. Stop until answered.

## Step 2 — Write the tests
Run the `spendly-test-writer` subagent. Give it the spec path and nothing
about the implementation, so the tests come from the spec alone.

Wait for it to finish. If it fails or writes no tests and no existing tests
cover the feature, report why and stop.

## Step 3 — Run the tests
Run the `spendly-test-runner` subagent. Give it the spec path and the test
file from Step 2, and ask it to run the whole suite. Do not start it before
Step 2 has finished.

## Step 4 — Report
Summarise both results:
- Spec and test file
- Passed, failed, skipped and error counts
- Each failure with its category, cause and suggested fix
- Spec items that could not be tested

Do not fix any code or tests. If there are failures, ask whether to fix them.
