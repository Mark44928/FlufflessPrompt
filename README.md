# Fluffless Prompt

[![CI](https://github.com/Mark44928/FlufflessPrompt/actions/workflows/ci.yml/badge.svg)](https://github.com/Mark44928/FlufflessPrompt/actions/workflows/ci.yml)
[![Pages](https://github.com/Mark44928/FlufflessPrompt/actions/workflows/pages.yml/badge.svg)](https://github.com/Mark44928/FlufflessPrompt/actions/workflows/pages.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**A quiet Oh My Zsh theme — directory, Git state (branch, dirty, ahead/behind), SSH identity, command duration, failure/status and a small clock. No boxes, no glyph soup, no retro phosphor cosplay.**

Warm neutrals. Dense and calm. Made for people who like their terminal readable, not theatrical.

<img src="docs/screenshot-prompt.png" width="720" alt="Fluffless Prompt in zsh">

## What it shows

Left side, in order: SSH identity (only when you are connected over SSH), current directory, Git branch with a dirty dot and ahead/behind counts against the upstream branch, the duration of the previous command (once it runs long enough), the exit code of the last failed command, and the prompt marker.

Right side: a small clock.

```text
~/code/fluffless-prompt main• ❯
~/code/fluffless-prompt main• 2 ❯
~/code/fluffless-prompt main• ↑2↓1 12s ❯
```

Over SSH the left side grows a quiet `user@host` prefix:

```text
you@server ~/code/fluffless-prompt main 09:41
```

## Install

```bash
cp fluffless.zsh-theme ~/.oh-my-zsh/custom/themes/
```

Set it in `~/.zshrc`:

```zsh
ZSH_THEME="fluffless"
```

Reload:

```zsh
source ~/.zshrc
```

No plugins required. Git state is refreshed on each prompt cycle and cached per directory for five seconds; drawing the prompt never forks — the branch, dirty dot and ahead/behind counts all come from that cache.

## Customize

All colors are 256-color indexes. Override before Oh My Zsh loads the theme:

```zsh
FLUFFLESS_FG=252
FLUFFLESS_DIM=244
FLUFFLESS_MUTED=238
FLUFFLESS_ACCENT=180
FLUFFLESS_ERROR=203
```

Segments and behavior (set before the theme loads; anything other than `1` disables a toggle):

| Variable | Default | Meaning |
|---|---|---|
| `FLUFFLESS_SHOW_GIT` | `1` | branch + dirty dot segment |
| `FLUFFLESS_SHOW_AHEAD_BEHIND` | `1` | `↑`/`↓` counts against the upstream branch (needs an upstream) |
| `FLUFFLESS_SHOW_SSH` | `1` | `user@host` prefix when connected over SSH |
| `FLUFFLESS_SHOW_CMD_TIME` | `1` | duration of the previous command |
| `FLUFFLESS_CMD_TIME_MIN` | `2` | minimum seconds before a duration is shown |
| `FLUFFLESS_GIT_CACHE_TTL` | `5` | seconds a git refresh is cached per directory |
| `FLUFFLESS_SHOW_CLOCK` | `1` | clock on the right |
| `FLUFFLESS_SHOW_SECONDS` | `0` | show seconds on the clock |
| `FLUFFLESS_SHOW_DATE` | `0` | show the date in front of the clock |

Set `FLUFFLESS_SHOW_GIT=0` to drop the branch/dirty segment, `FLUFFLESS_SHOW_CLOCK=0` for a left-only prompt, and so on.

### zstyle overrides

Every boolean toggle also accepts a `:fluffless` zstyle, which wins over the environment variable. Set them before Oh My Zsh loads the theme:

```zsh
zstyle ':fluffless' show-git no
zstyle ':fluffless' show-clock off
zstyle ':fluffless' show-cmd-time yes
```

`0`, `no`, `false` and `off` disable a segment; anything else enables it. The numeric settings (`FLUFFLESS_GIT_CACHE_TTL`, `FLUFFLESS_CMD_TIME_MIN`) stay environment-only.

## Design

- warm near-black and off-white, never phosphor green
- no borders, boxes, pictograms or alphabet soup
- no glyph-only setup that breaks on stock fonts
- one color for the prompt, one for Git state, one for failure
- subdued clock in the far right corner
- the hot path is fork-free: git runs in precmd with a per-directory cache, never while the prompt is drawn
- loads `zsh/datetime` for timestamps and falls back to the shell's own `SECONDS` if it is unavailable

## Related Mark44928 projects

- [Greenit](https://github.com/Mark44928/Greenit) · [Bluney](https://github.com/Mark44928/Bluney) · [Yellen](https://github.com/Mark44928/Yellen) — full theme families
- [Weatui](https://github.com/Mark44928/Weatui) — friendly terminal weather TUI
- [SnakTUI](https://github.com/Mark44928/SnakTUI) — neon terminal Snake
- [TuxMorph](https://github.com/Mark44928/TuxMorph) — living ASCII Tux
- Full hub: [Mark44928](https://mark44928.github.io/Mark44928/)

## Test

```bash
make check
```

## License

MIT.

---

<div align="center">
<img width="100%" src="https://api.star-history.com/svg?repos=Mark44928/FlufflessPrompt&type=Date" alt="Star history" />
</div>
