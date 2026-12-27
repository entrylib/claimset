# Coding agents

The tools and skills work with any coding agent and any model. Two commands connect them.

## `claimset guide`: where an agent starts

`claimset guide` prints what to do, by situation (doing research, writing up, answering reviews, reviewing), and the rules every agent follows. `claimset guide <skill>` prints that skill's instructions. Both come from the installed version, so they always match its tools and specification.

## `claimset init`: setting a project up

```
claimset init                                                 # for the agent running this shell, recognised from its environment
claimset init --agent codex --agent gemini --agent claude     # several; --agent all for every agent claimset knows
claimset init --agent opencode --guard                        # also the lab record's guard, where the agent has hooks
claimset init --list                                          # the agents, and what each reads
```

It does three things, from one template (`for-agents/` in the repository):

- **Skills**, installed in the fewest folders that reach every agent chosen: `.agents/skills/` for Codex, Gemini CLI, Qwen Code, opencode, Kilo Code, GitHub Copilot, Cursor, Windsurf, Amp, Goose, Factory, Crush, Zed and MiniMax Code; `.claude/skills/` for Claude Code; their own folders for Junie, Kiro and Deep Code. Aider has no skills: start it with `aider --read AGENTS.md`.
- **Instructions**: one block in `AGENTS.md`, which `CLAUDE.md` and `GEMINI.md` import rather than copy. It names the skills by path, so an agent whose harness does not load skills reads them as files.
- **The guard** (with `--guard`), registered in each agent's hook configuration: Claude Code, Codex, Gemini CLI, Qwen Code, opencode (a plugin), GitHub Copilot, Cursor and Cline. It refuses tool calls that would modify the lab record other than through `claimset lab`. Codex, Gemini CLI, Qwen Code and Copilot run a project's hooks only once you trust them. It restricts the agent, so the human decides whether to install it.

Running `init` again updates what it wrote and leaves the rest of those files alone. Models from any provider work the same way: DeepSeek, MiniMax, Qwen or Kimi through opencode, Kilo Code, Crush or another harness.

## Plugins: the skills in every project

Claude Code and Gemini CLI install this repository as a plugin, for the person rather than for one project: its five skills, and EntryLib's MCP server (https://entrylib.org/mcp), which searches and reads entries and validates, scores and submits claimsets.

```
/plugin install claimset --marketplace entrylib/claimset                 # Claude Code 2.1.275 or later
/plugin marketplace add entrylib/claimset                                # Claude Code, earlier versions: then
/plugin install claimset@entrylib
gemini extensions install https://github.com/entrylib/claimset          # Gemini CLI
```

The plugin follows `main`, so it matches the latest release, and each skill carries the tool it needs (`python3 <skill>/scripts/claimset` where `claimset` is not installed). It holds no guard: the guard protects one project's lab record, so `claimset init --guard` registers it in that project. Its manifests (`.claude-plugin/`, `gemini-extension.json`) are written by `tools/sync_skills.py` from `claimset.agents.plugins`; never edit them by hand. Gemini CLI reads `for-agents/RULES.md` as the extension's context; Claude Code reads no context from a plugin, and the skills carry the rules.

## Which model, which harness

`claimset lab actor --kind agent` records the agent's model and the harness it runs in (`system`), which most harnesses announce in the environment; `--system "NAME|VERSION"` gives it when they do not. An agent that cannot tell which model it is leaves `--model` out, and the tool takes `$CLAIMSET_MODEL` (`provider|name|version|identifier`), set by the human, recording it as reported by the human.

## Messages for the agent, questions for the person

The tool's messages are written for agents: an error names its rule (`ERROR [L23] …`) and the command that fixes it. The agent tells the person what happened in plain words (the rules in `claimset guide` say so). Where the way on is the person's decision, the error is followed by a line the agent passes on as written:

```
ERROR [L23] run: plan PL1 requires approval and has none since it was written: …
claimset: ask: This test needs your approval of its plan before I run it. …
```

## Sandboxes without network

Some harnesses run commands in a sandbox without network. A study's record is pushed when a plan is recorded, when a question moves to confirmation, before a deciding run and at export, and `claimset submit` reaches entrylib.org, so both fail there; the error says how that harness lets the git host and entrylib.org through (for Codex: `codex -c sandbox_workspace_write.network_access=true`). `claimset init --list` shows what is known for each agent.
