---
description: Run the Spendly security and quality reviewers together
argument-hint: "Files or branch to review (default: current changes)"
allowed-tools: Read, Glob, Grep, Agent
---

User input: $ARGUMENTS

Review Spendly code using two subagents.

## Step 1 — Set the scope
Use the files or branch in the user input. With no input, the scope is the
branch's changes against `main` plus uncommitted and untracked files.

## Step 2 — Review
Run the `spendly-security-reviewer` and `spendly-quality-reviewer` subagents in
parallel, giving both the same scope.

## Step 3 — Report
Wait for both, then give one combined report:
- Scope reviewed
- Security findings, ordered by severity
- Quality findings, ordered by priority
- A verdict: ready to merge, or what to fix first

List a problem found by both only once. If a reviewer fails, say that its half
was not reviewed and give no overall "ready to merge" verdict.

Do not change any code. If there are findings, ask which to fix.
