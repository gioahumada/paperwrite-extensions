# Contributing

Every folder at the root of this repository is one extension, named after its `id`. To add
one or change one, open a pull request that touches only its folder: nothing else needs
updating. The store lists the extensions on its own once the pull request is merged.

## A pull request

1. Make `<id>/` with `package.toml`, `LICENSE`, its source `main.rs` and the module
   `main.wasm` built from it with the command at the top of `main.rs` (after
   `rustup target add wasm32-unknown-unknown`). The format is below.
2. Changing an extension that's already here? Raise its `version`: the app installs updates
   by version, keeping the access people gave it that it still declares.
3. Check it: `python3 .github/scripts/packages.py check --base origin/main` (Python 3.11+).
4. Write commits and the pull request's title as [Conventional
   Commits](https://www.conventionalcommits.org): `type(scope): summary`, the scope being
   the extension's id, such as `feat(word-count): count characters too` or
   `fix(terminal): describe its access`. Types: `feat`, `fix`, `docs`, `style`,
   `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.

The checks run on every pull request and it can't be merged until they pass.

## Verified extensions

The store marks some extensions as verified: reviewed by the maintainers, module and source
alike, who list their ids in `.github/VERIFIED`, one a line. Only maintainers change that
file; ask for it in your pull request's description. An extension that isn't verified still
asks for each access before it runs.

## How the store reads this repository

On every push to `main`, `.github/workflows/publish.yml` writes `index.json` (each
extension's manifest fields, whether it's verified, its files with their SHA-256 and size,
and a SHA-256 over all of them, sorted by path, each as `path\0bytes\0`) to the `index`
branch, with the commit it describes. The app reads it from there and downloads each file
from that commit, checking every file and the whole package before installing it. Nobody
writes the index by hand.

## The package format, version 1

Use the standard `[package]` header with a unique id, kind, version, name, description, authors and license.

#### `kind = "extension"`

Put `package.toml`, `LICENSE`, `main.rs` and `main.wasm` in `<id>/`. Add a `preview.svg` or `preview.png` (16:9, such as 640×360, `preview.<language>.svg` for another language) to show in the store's card and page; without one the store draws a plain cover. Add an `icon.svg` or `icon.png` (square, such as 256×256, edge to edge: the store rounds its corners) for its tile in the store and in Settings; without one it shows a puzzle piece. The maintainers' extensions each have a color and a pattern of their own, in their icon and on their cover.
See `word-count/main.rs` for a buildable example.

```toml
[extension]
api = 1
surfaces = ["status-bar"]
permissions = ["editor:read"]
```

Declare one or more surfaces and exactly the union of their permissions:

| Surface | ABI number | Permission | When invoked |
| --- | --- | --- | --- |
| `status-bar` | 1 | `editor:read` | Open or edit prose; result in the editor footer |
| `environment` | 2 | `editor:read` | Same; result in a native property row |
| `selection-menu` | 3 | `selection:read` | Click the extension's name in the selection menu; result in a notice |
| `assistant` | 4 | `agent:send`, `manuscript:read`, `selection:read`, `editor:propose` | User sends a message or chooses a writing action |
| `terminal` | 5 | `terminal:run` | Never: the host runs the person's shell in the project's folder, under the page, opened beside Export |

The `assistant` surface supplies instructions only. The guest receives the app language and one action (`chat`, `custom`, `rewrite`, `translate`, `proofread` or `shorten`), not the manuscript or credentials. The host owns the composer, client selection, isolation, context and review. Only `agent:send` is needed to start the composer. Other permissions separately enable manuscript context, selection actions and reviewed edits. The optional `agent:web-search` permission enables native search in Claude Code or OpenCode. It never grants shell access. All are off by default. See `writing-assistant/main.rs`. The `terminal` surface is the host's alone: the module is never called, and `terminal:run` lets the host start a shell whose commands run as the person (`terminal/`).

#### Settings and translations

Each installed extension has its own page in Settings → Extensions: its permissions, then its preferences under their `group` headings. A package can declare up to 32 preferences, each with a unique id, a `label`, an optional `description`, and a `default` (per language). Their `kind` says how the host edits them; every value reaches the extension as a string:

| `kind` | Edited as | Value |
| --- | --- | --- |
| `text` (default) | One line | The text |
| `choice` | One of its `options` (`value`, `label`); `default` must be one | The option's `value` |
| `prompt` | An instruction named by its label, with a switch to offer it; restorable | The instruction; empty when off |
| `prompts` | A list of one's own named instructions | One `Name = instruction` a line |
| `model` | A model ID for the agent the id names | The ID; empty for the agent's default |

```toml
[[extension.settings]]
id = "tone"
kind = "choice"
group = { en = "Style", es = "Estilo" }
label = { en = "Tone", es = "Tono" }
default = { en = "formal" }
options = [
  { value = "formal", label = { en = "Formal", es = "Formal" } },
  { value = "plain", label = { en = "Plain", es = "Sencillo" } },
]
```

For text surfaces declaring preferences the input is `language NUL JSON NUL text`, with JSON a map of the package’s own declared keys to their effective string values. Without preferences the original ABI below applies. The assistant is special: settings stay in the host. Its four action keys are `prompt`s (empty hides the action); `actions` (`prompts`) adds up to 12 of one's own; `context` chooses `active` or `manuscript`; client names are `model`s. The assistant’s `es.strings` holds its Spanish native labels, never permission explanations or host UI. An update installed from the store keeps the access it was given that it still declares; files changed on disk any other way lose it.

#### Runtime

Editor input is the open text blocks joined by newlines (not diagrams, tables, raw blocks or metadata), including all text sheets in continuous view. Selection input is only the selected plain text. Installation does not enable the extension or grant permissions. Each permission applies across projects, can be revoked in the store, and is bound to the exact manifest and module.

API 1 uses a fresh wasm32 instance per call without any imports, including WASI. Export `memory`, `input(length: i32) -> i32` and `run(pointer: i32, length: i32, surface: i32) -> i64`. The host writes UTF-8 `language`, a NUL byte, then UTF-8 input to the offset returned by `input`. Lengths count bytes. Return the UTF-8 output offset in the high 32 bits and its length in the low 32 bits. Output must be 1–256 bytes (up to 4096 for assistant instructions) of plain text without control characters. The module is limited to 512 KiB, input to 4 MiB, linear memory to 16 MiB, and execution to a fuel budget. No filesystem, network, process, UI or persistent state is exposed.
