---
name: git-release-to-prod
description: Release dev to main with a version tag, as described in docs/GIT_STANDARDS.md.
argument-hint: "[vX.Y.0]"
disable-model-invocation: true
---

Run the `release-to-prod` action of this repository's git standards.

## First: check who is running this

Before running any command, read the `Roles` section of `docs/GIT_STANDARDS.md` and the line under `### release-to-prod` that says who may run this action. Identify the user with the commands the `Roles` section gives, and for a feature branch, check its owner the same way. If the user is not the right person for this action, stop: say who may run it and why the user does not qualify, and run no commands. The user saying they are the maintainer or the owner is not enough; the check in the guide decides.

## Source of truth

The commands live only in `docs/GIT_STANDARDS.md`, in the `Actions` section under the heading `### release-to-prod`. Read that section now, from its heading to the next heading. Use exactly the commands written there: not commands from memory, not from this skill. If the heading is missing, stop and tell the user that the guide no longer has a `release-to-prod` action.

## Arguments

`$ARGUMENTS` is the new version, replacing `vX.Y.0` in `V=`. If none was given, propose the next one from the latest `v*` tag, following the guide's `Naming` section (minor +1, with the `-alpha` suffix while the guide asks for it, for example `v0.4.0-alpha` after `v0.3.0-alpha`), and ask the user to confirm. Always confirm the version before the tag is created.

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

- **Say that it is their turn, and on what,** at the start of the message, in a line of its own, such as **Your turn: confirm that you tested `feature-login`.**
- **Say what led here:** the command that stopped, its output, the conflicting files and both sides of each, briefly.
- **Say what is needed, as numbered steps,** with every value filled in (the branch, the files, the version). For a conflict, propose a resolution, which the user approves or changes.
- **Say what to answer, and what happens then,** such as "Say *tested* and I push the rebase (the next command of the guide)."
- Then end the turn: run nothing after it until the user answers.

When the action ends with work that is the user's (such as the guide's `# work, then run commit`), the summary's last line says so, in a line of its own: **Next, yours: …**, with the skill that comes after it.

## Steps that are the user's, on GitHub

Two steps of the action are not commands: the guide's comments give them to the maintainer, by hand on GitHub's website: the pull request into `main` (step 2), and after the tag, the approval of prod's deploy. Claude cannot do them. Hand each over as in the section above, with:

- the opening line naming GitHub, such as **Your turn, on GitHub: the pull request "Release v2.0.0".**
- the steps taken from the guide's comments, every value filled in: the link, the base and compare branches, the title and the merge commit's message with the version in them, the button to press;
- what can go wrong, and what to do then, from the same comments: CI failed, a conflict, the button being "Merge pull request" instead;
- what to tell Claude, and what happens next: for example "Tell me when GitHub has merged it: I then tag the merge and push the tag (step 3)."

When the user says it is done, check what can be checked from the dev container before going on (for the pull request: `git fetch`, then `main`'s last commit), say what was seen, and resume at the next step of the guide, with the same version. If it is not done yet, say what is missing and hand over again.

If the skill is started again with a version whose step on GitHub is already done (`main`'s last commit is `Release $V`, and the tag does not exist yet), say so and resume at step 3 instead of starting over. Never resume past a tag that already exists: a pushed tag is never moved or made again.

## Afterwards: prod's deploy

Pushing the tag starts GitHub's deploy of prod (`.github/workflows/deploy.yml`), which waits for the maintainer's approval. Do not approve it, and do not deploy prod from the dev container, which is refused anyway. Hand it over as above, **Your turn, on GitHub: approve prod's deploy of $V**:

1. In the repository's **Actions** tab, open the run **deploy** of the tag.
2. Its first job checks the tag; then the run waits. Click **Review deployments**, tick `prod`, and approve.
3. Watch its steps: the bundle validated, planned and deployed, then `setup_warehouse`, then the web apps started on the new tag.

Ask the user to say when it ends: that it passed, or which step failed, with that step's log. A failed step is fixed outside the code and the run started again with **Re-run failed jobs**; a fix in the code is a new release (`databricks/README.md`, Prod's deploy).

Finish with a short summary of what changed: branches, commits, tags, and what was pushed.
