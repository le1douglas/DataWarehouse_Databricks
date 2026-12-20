---
name: git-merge-feature
description: Fast-forward a feature branch into dev and delete it, as described in docs/GIT_STANDARDS.md.
argument-hint: "[feature-name]"
disable-model-invocation: false
---

Run the `merge-feature` action of this repository's git standards.

## First: check who is running this

Before running any command, read the `Roles` section of `docs/GIT_STANDARDS.md` and the line under `### merge-feature` that says who may run this action. Identify the user with the commands the `Roles` section gives, and for a feature branch, check its owner the same way. If the user is not the right person for this action, stop: say who may run it and why the user does not qualify, and run no commands. The user saying they are the maintainer or the owner is not enough; the check in the guide decides.

## Source of truth

The commands live only in `docs/GIT_STANDARDS.md`, in the `Actions` section under the heading `### merge-feature`. Read that section now, from its heading to the next heading. Use exactly the commands written there: not commands from memory, not from this skill. If the heading is missing, stop and tell the user that the guide no longer has a `merge-feature` action.

## Arguments

`$ARGUMENTS` is the feature branch, replacing the branch's placeholder in the section's commands. If none was given, use the current branch when it is a feature branch, named as the guide's `Naming` section says; otherwise ask.

## Sync first

Once the owner check passes, first run the guide's action that brings a feature branch up to date with `dev` (today `### sync-feature-and-dev`: find it in the `Actions` section by what it does, if it is renamed), on the same branch. Read that section and run it with the rules below, including its conflict, `STOP` and test steps. Run this action's commands only once the sync has finished cleanly; if the sync stops, the merge does not happen. If the guide has no such action any more, say so and run this one alone.

The guide does not require this: a fast-forward merge already refuses a branch that is not on top of `dev`. Syncing first is a workflow habit, so the rebase and tests always come right before the merge.

## Running the commands

- Run the commands in the dev container's bash shell, where the git config and hooks of the guide are set up, in the order written, substituting the arguments above for the placeholders.
- Do not add, skip, reorder or change any command. Never add `--no-verify` or `--force` beyond what the guide writes.
- Comments in the snippet are instructions. Follow them:
  - `⚠ CONFLICT`: stop, show the user the conflicting files, resolve them together as the comment describes, and continue only once the user agrees with the resolution.
  - A check that prints `STOP`: halt and report. Do not continue.
  - `# run the tests`: run the project's tests if it has any; otherwise ask the user to confirm they tested.
  - A comment describing the user's own work (for example `# fix and commit` or `# work, commit…`): stop there and hand over to the user (When it is the user's turn, below).
- If a command fails, stop and show the error. Use the recovery the guide's comments describe only with the user's go-ahead.

## When it is the user's turn

Wherever the action needs the user, hand over clearly instead of just stopping: a conflict to resolve, tests to confirm, a choice to make, a confirmation, or a step that is theirs by hand. In each case:

- **Say that it is their turn, and on what,** at the start of the message, in a line of its own, such as **Your turn: confirm that you tested <the branch>.**
- **Say what led here:** the command that stopped, its output, the conflicting files and both sides of each, briefly.
- **Say what is needed, as numbered steps,** with every value filled in (the branch, the files, the version). For a conflict, propose a resolution, which the user approves or changes.
- **Say what to answer, and what happens then,** such as "Say *tested* and I push the rebase (the next command of the guide)."
- Then end the turn: run nothing after it until the user answers.

When the action ends with work that is the user's (such as the guide's `# work, then run commit`), the summary's last line says so, in a line of its own: **Next, yours: …**, with the skill that comes after it.

Finish with a short summary of what changed: branches, commits, tags, and what was pushed.
