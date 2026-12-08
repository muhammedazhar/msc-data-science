# AGENTS.md

Instructions for AI coding agents working in this repository (Claude Code, Codex, Cursor, Gemini CLI and others). This file is the single source of truth for agents; `CLAUDE.md` is a link to it. Humans should start with [README.md](README.md).

## What this project is

The owner's MSc Data Science work at the University of Greenwich: one folder per module, each with weekly lab folders and a `Coursework/` folder. The repository is public.

## Status

Status (8 Dec 2026): the taught modules are finished coursework. `COMP1252-MP` (the Master's project) is under active work on the branch `codex/curated-deforestation-pilot` and has its own agent instructions.

## Layout

- `COMP1252-MP/`: Master's project. **Read `COMP1252-MP/AGENTS.md` and `COMP1252-MP/CONTINUE.md` before touching anything in it;** they override this file for that folder.
- `COMP1680-CGV`, `COMP1702-BD`, `COMP1800-DV`, `COMP1801-ML`, `COMP1804-AML`, `COMP1832-PF`, `COMP1835-GMD`, `STAT1050-SM`: taught modules.
- `Docs/Coursework.sty`: LaTeX style for reports. `Docs/GUIDE.md`: Git LFS troubleshooting.
- `.gitattributes`: PDFs go through Git LFS. `.gitignore`: LaTeX build files, R session files, `*.zip` and `Sentinel-2/` are ignored.

## Commands

Each module sets up its own environment; follow that module's `README.md`. There is no repository-wide build or test command.

## Rules

1. **Finished coursework is a record.** Don't rewrite, reformat or 'improve' a taught module's submitted work unless the owner asks for that module by name.
2. **Large files.** Never add datasets, model weights or archives to Git. Anything over GitHub's 100 MB limit breaks the push; see `Docs/GUIDE.md`.
3. **Public repository.** No personal data, no university login details, and no keys. Variable names only.
4. **Secrets.** Never open, print, copy, log or commit `.env` files, cookies, API keys or passwords. Refer to variables by name only.
5. **Plain language.** The owner is learning to code. Prefer simple, readable code over clever code, explain non-obvious changes in plain words, and say which folder each command runs in.
6. **Git.** Make small commits with clear messages. Don't push, merge or rewrite history unless the owner asks.
7. **British English** in docs, comments and messages.
8. **Keep the docs true.** If you change behaviour, paths or commands, update `README.md` and this file in the same change.
