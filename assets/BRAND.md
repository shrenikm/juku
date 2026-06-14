# Juku — Brand assets

Drop-in logo kit for the Juku repo. The mark is the **JUKU** wordmark sitting on a
**gated learning path**: earned units (blue → teal → amber), a hard red **lock**, then
the unreachable next unit. Strict, linear, unforgiving.

## Files

| File | Size | Use |
|------|------|-----|
| `juku-wordmark-light.png` | 1896×1120, transparent | Full logo for **light** backgrounds — README header, site nav, docs banner |
| `juku-wordmark-dark.png`  | on ink | Same, for **dark** backgrounds |
| `juku-avatar-light.png`   | 512×512 | **Square** mark (J + path) — GitHub org/repo avatar, social profile *(primary)* |
| `juku-avatar-dark.png`    | 512×512 | Square mark for dark contexts |
| `favicon.ico`             | 16/32/48 | Multi-size favicon — point browsers here |
| `favicon-16/32/48.png`    | exact px | Individual PNG favicons if you prefer `<link>` tags |
| `apple-touch-icon.png`    | 180×180 | iOS home-screen icon |
| `juku-favicon.png`        | 512×512 | Master tile for regenerating favicons |

**Wide space → wordmark. Tiny square → avatar.** Same logo, two shapes.

## Add to the repo

**1. README header** — drop at the top of `README.md`:
```md
<p align="center">
  <img src="assets/juku-wordmark-light.png#gh-light-mode-only" width="320" alt="Juku">
  <img src="assets/juku-wordmark-dark.png#gh-dark-mode-only" width="320" alt="Juku">
</p>
```
(GitHub auto-swaps light/dark with the `#gh-*-mode-only` suffix.)

**2. GitHub avatar** — Settings → upload `juku-avatar-light.png`. GitHub crops it to a
circle; it's designed to survive that.

**3. Favicon** (if there's a docs site) — copy `favicon.ico` + `apple-touch-icon.png`
to the web root and add to `<head>`:
```html
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
```

Suggested location in the repo: `assets/` or `.github/`.

## Type
- **Anton** — wordmark
- **Space Grotesk** — UI / body
- **Space Mono** — labels / code

All free on Google Fonts.

## Color
| Token | Hex | Meaning |
|-------|-----|---------|
| Ink | `#14130E` | text / dark tiles |
| Paper | `#F4EFE4` | background |
| Unit 1 | `#2F5BFF` | earned (cool) |
| Unit 2 | `#0FB5A6` | earned |
| Current | `#FFB000` | where you are |
| Locked | `#E02718` | the lock — the only red |
