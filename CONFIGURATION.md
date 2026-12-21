# tofUI Configuration

No config file is needed. To change something, pass a JSON file with `--config` (or the
action's `config` input). Every key is optional.

**Minimum**, for example to fix the theme:

```json
{ "theme": "dark" }
```

**Everything:**

```json
{
  "theme": "auto",
  "theme_overrides": {
    "--accent-create": "#0a7d33",
    "--radius-md": "0"
  },
  "sections": { "header": true, "footer": false },
  "embed_log": true,
  "properties": {
    "available_to_hide": ["tags", "tags_all", "timeouts"],
    "hidden_by_default": ["tags_all"]
  }
}
```

| Key | Purpose |
|---|---|
| `theme` | Theme name, below. `--theme` overrides it. |
| `theme_overrides` | Replace individual CSS tokens, below. |
| `sections` | Set `header` or `footer` to `false` to hide it. The tofUI credit line always shows. |
| `embed_log` | Put the log inside the HTML. Same as `--embed-log`. |
| `properties.available_to_hide` | Properties offered in the "Hide properties" menu (first 5). |
| `properties.hidden_by_default` | Which of those start hidden. |

## Themes

See them in the [theme gallery](https://65156.github.io/tofUI/theme-gallery-example.html).

| Theme | Description |
|---|---|
| `auto` *(default)* | `light` or `dark`, from the embedding page or the OS/browser setting |
| `light` | White surfaces |
| `dark` | Near-black surfaces |
| `cream` | Warm off-white surfaces |

All themes use green for create, yellow for update, red for delete and purple for
replace. The header is tinted by result: yellow = changes, green = no changes,
red = error or failed apply, purple = apply.

The 2.0.0 names still work: `maze-auto` → `auto`, `maze-dark` → `dark`,
`maze-light` → `cream`.

### Embedding in an iframe

With `auto`, the parent page can switch the theme (Maze UI does this):

```js
iframe.contentWindow.postMessage({ type: 'theme', value: 'dark' }, '*')  // or 'light'
```

### Presets

Two config files ship in the package:

| Preset | Description |
|---|---|
| `tofui_maze_embed.json` | For iframes: `auto` theme, no header or footer |
| `tofui_light.json` | `light` theme, all sections |

```bash
PRESETS=$(python -c "import tofui.presets, os; print(os.path.dirname(tofui.presets.__file__))")
tofui plan.json --build-name my-plan --config "$PRESETS/tofui_maze_embed.json"
```

## CSS tokens

Set any of these in `theme_overrides`:

| Token | Purpose |
|---|---|
| `--bg-page`, `--bg-surface`, `--bg-muted` | Page, card, and row/group backgrounds |
| `--bg-header`, `--header-fg` | Header and footer button background and text |
| `--bg-header-apply` | Default header background of apply reports |
| `--text-primary`, `--text-secondary`, `--text-muted`, `--text-tertiary` | Text, from strongest to faintest |
| `--border`, `--border-strong` | Borders |
| `--accent-{create,update,delete,replace,read}` | Resource row stripes |
| `--chip-{create,update,delete,replace}-{bg,fg}` | Filter chips |
| `--diff-{add,del,mod}-{bg,fg}` | Added, removed and changed values |
| `--terminal-bg`, `--terminal-fg` | Log |
| `--radius-{sm,md,lg}`, `--shadow-{sm,md}` | Corners and shadows |
