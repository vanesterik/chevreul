![Froopyland](./froopyland.webp)

# Froopyland

**Froopyland** is an MCP server for picking colors. It serves the 348 historical color combinations from Sanzo Wada's *A Dictionary of Color Combinations* (the palettes on [colorcombinations.org](https://colorcombinations.org/)), and from any color it derives a shade, a highlight or an alternative. Since a chat can't show color, Froopyland writes each palette as an HTML page into the folder you name, usually inside the project it's for, and Claude publishes that page as an artifact for you to look at.

## Motivation

More times than not, when developing frontend applications, I find myself needing a color palette, and then a shade, a highlight or an alternative of a color in it. Froopyland started as a terminal tool for the second half of that. As an MCP server it does both from any Claude session: start from one of Wada's combinations, which have aged remarkably well, and fine-tune from there without opening a browser full of logins and ads.

## Name

The name **Froopyland** is an episode in the TV show *Rick and Morty*. In the episode, Rick takes Beth to one of his earlier creations, an artificially generated world called **Froopyland** which he created to sequester Beth, who clearly showed strong psychotic tendencies as a child, and protect their neighborhood. It sounds a bit bleak, but the episode is actually a very funny and entertaining one. The world is very colorful and vibrant, which is why I thought it would be a good name for this project.

## What it can do

| Tool | What it does |
|---|---|
| `get_combination` | Combination 1 to 348, with every color's name, hex, RGB, CMYK and Lab values |
| `find_combinations_by_color` | The Wada colors closest to a given color (CIEDE2000), each with the combinations it appears in |
| `search_colors` | Search Wada's 159 colors by name |
| `random_combination` | A random combination, optionally of 2, 3 or 4 colors |
| `list_combinations` | Browse the combinations page by page |
| `color_range` | Hue (alternatives), chroma (saturation) or lightness (shades and highlights) steps from any color |
| `render_palette(output_dir, …)` | Writes a self-contained HTML palette page for a combination or a list of colors to `output_dir/index.html`: the colors, the WCAG contrast of every pair, and optionally lightness, chroma and hue ranges under each color |

## Use

In any Claude session, ask for a palette and say where to put it:

> Find a Wada palette around #3a86ff, show me lightness shades for each color and write it to docs/palettes/brand.

Claude finds the combinations and calls `render_palette` with the folder as an absolute path inside the project you're working in. You get `docs/palettes/brand/index.html`, a page you can commit with the project, and Claude publishes it as an artifact so you can see it right away. Clicking any color on the page copies its hex code.

`output_dir` must be absolute (or start with `~`) and is created if it is missing. The server runs inside its own clone, not in your project, so a relative path would end up in the wrong repository; it is refused instead. An `index.html` already in the folder is replaced, so give each palette a folder of its own. If anything goes wrong, nothing is written and the errors say why.

## Installation

Froopyland needs [uv](https://docs.astral.sh/uv/). Clone the repository:

```bash
git clone https://github.com/vanesterik/froopyland.git
```

Then register it with Claude Code for every project, using the absolute path of your clone:

```bash
claude mcp add --scope user froopyland -- uv --directory /absolute/path/to/froopyland run froopyland
```

Start a new Claude session and run `/mcp` to check that Froopyland is connected.

## Development

```bash
task test      # uv run pytest
task lint      # uv run ruff check
task format    # uv run ruff format
task inspect   # open the server in the MCP Inspector
```

The color math in `src/froopyland/colors.py` is a port of the original Go version. `tests/data/go_golden.json` holds that version's output, so the tests prove the port gives the same colors.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

The color data comes from [dictionary-of-colour-combinations](https://github.com/mattdesl/dictionary-of-colour-combinations) by Matt DesLauriers, MIT licensed; see [`src/froopyland/data/LICENSE-colors.md`](src/froopyland/data/LICENSE-colors.md).

## Acknowledgements

- Sanzo Wada (1883–1967), for *A Dictionary of Color Combinations* (*Haishoku Sōkan*).
- [colorcombinations.org](https://colorcombinations.org/) and Matt DesLauriers' dataset, for making the combinations easy to use.
- [Rick and Morty](https://rickandmorty.fandom.com/wiki/Froopyland), for the inspiration behind the name.
