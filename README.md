# Chevreul

**Chevreul** is an MCP server for picking colors. It serves the 348 historical color combinations from Sanzo Wada's *A Dictionary of Color Combinations* (the palettes on [colorcombinations.org](https://colorcombinations.org/)), and from any color it derives a shade, a highlight or an alternative. Since a chat can't show color, Chevreul writes each palette as an HTML page into the folder you name, usually inside the project it's for. If your client can publish artifacts, Claude publishes that page as one for you to look at.

## Motivation

More times than not, when developing frontend applications, I find myself needing a color palette, and then a shade, a highlight or an alternative of a color in it. Chevreul started as a terminal tool for the second half of that. As an MCP server it does both from any Claude session: start from one of Wada's combinations, which have aged remarkably well, and fine-tune from there without opening a browser full of logins and ads.

## Name

The project is named after [Michel Eugène Chevreul](https://en.wikipedia.org/wiki/Michel_Eug%C3%A8ne_Chevreul) (1786–1889), a French chemist who spent much of his very long life studying color. As director of dyeing at the Gobelins tapestry works in Paris, he looked into complaints that some dyes looked dull. He found that the cause wasn't the chemistry but the colors next to them: a color changes depending on what surrounds it. He published his findings in 1839 as *De la loi du contraste simultané des couleurs* (*The Law of Simultaneous Contrast of Colours*), a study of how colors behave in combination, and the Impressionists, Seurat and generations of designers built on it. A tool for choosing which colors go together seemed like a fitting place for his name.

## What it can do

| Tool | What it does |
|---|---|
| `get_combination` | Combination 1 to 348, with every color's name, hex, RGB, CMYK and Lab values |
| `find_combinations_by_color` | The Wada colors closest to a given color (CIEDE2000), each with the combinations it appears in |
| `search_colors` | Search Wada's 159 colors by name |
| `random_combination` | A random combination, optionally of 2, 3 or 4 colors |
| `list_combinations` | Browse the combinations page by page |
| `color_range` | Hue (alternatives), chroma (saturation) or lightness (shades and highlights) steps from any color. The step is called `degrees`: degrees for hue, percent for chroma and lightness |
| `render_palette(output_dir, …)` | Writes a self-contained HTML palette page for a combination or a list of colors to `output_dir/index.html`: the colors, the WCAG contrast of every pair, and optionally lightness, chroma and hue ranges under each color |

## Installation

Chevreul needs [uv](https://docs.astral.sh/uv/). Clone the repository:

```bash
git clone https://github.com/vanesterik/chevreul.git
```

### Claude Code

Register it for every project, using the absolute path of your clone:

```bash
claude mcp add --scope user chevreul -- uv --directory /absolute/path/to/chevreul run chevreul
```

Start a new Claude session and run `/mcp` to check that Chevreul is connected.

### Claude Desktop and other MCP clients

Add Chevreul to the client's MCP configuration. In Claude Desktop that is `claude_desktop_config.json`, opened from Settings → Developer → Edit Config:

```json
{
  "mcpServers": {
    "chevreul": {
      "command": "/absolute/path/to/uv",
      "args": ["--directory", "/absolute/path/to/chevreul", "run", "chevreul"]
    }
  }
}
```

Give the absolute path to `uv` (`which uv` prints it): desktop apps often don't get your shell's `PATH`, so a bare `uv` may not be found. Restart the client afterwards.

### Updating

Run `git pull` in your clone and start a new session.

## Use

You don't call the tools yourself. Ask Claude in plain language and it picks the tools. For example:

> Give me a random three-color Wada combination.

> Which of Wada's colors are pink?

> Show me hue alternatives for #e63946.

When you want to see the colors, ask for a palette page and say where to put it:

> Find a Wada palette around #3a86ff, show me lightness shades for each color and write it to docs/palettes/brand.

Claude finds the combinations and calls `render_palette` with the folder as an absolute path inside the project you're working in. You get `docs/palettes/brand/index.html`, a page you can commit with the project. If your client can publish artifacts, Claude publishes the page so you can see it right away; otherwise open the file in a browser. Clicking any color on the page copies its hex code.

A page shows either a Wada combination or up to 12 colors of your own; colors that are in Wada's dictionary get their name. You can also ask for:

- **Ranges** under every color: lightness, chroma, hue, or any mix of the three.
- **A step size** for those ranges. It defaults to 30° for hue and 10% for chroma and lightness.
- **A title** and **a one-line note** under it.

`output_dir` must be absolute (or start with `~`) and is created if it is missing. The server runs inside its own clone, not in your project, so a relative path would end up in the wrong repository; it is refused instead. An `index.html` already in the folder is replaced, so give each palette a folder of its own. If anything goes wrong, nothing is written and the errors say why.

## Development

The tasks below run with [Task](https://taskfile.dev/):

```bash
task run       # run the server over stdio
task test      # uv run pytest
task lint      # uv run ruff check
task format    # uv run ruff format
task inspect   # open the server in the MCP Inspector
```

The color math in `src/chevreul/colors.py` is a port of the original Go version. `tests/data/go_golden.json` holds that version's output, so the tests prove the port gives the same colors.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

The color data comes from [dictionary-of-colour-combinations](https://github.com/mattdesl/dictionary-of-colour-combinations) by Matt DesLauriers, MIT licensed; see [`src/chevreul/data/LICENSE-colors.md`](src/chevreul/data/LICENSE-colors.md).

## Acknowledgements

- Sanzo Wada (1883–1967), for *A Dictionary of Color Combinations* (*Haishoku Sōkan*).
- [colorcombinations.org](https://colorcombinations.org/) and Matt DesLauriers' dataset, for making the combinations easy to use.
- Michel Eugène Chevreul (1786–1889), for the name and for *The Law of Simultaneous Contrast of Colours*.
