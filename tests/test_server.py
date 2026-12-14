import pytest
from mcp import Client

from froopyland.server import mcp

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    async with Client(mcp) as connected:
        yield connected


def _text(result):
    return result.content[0].text


async def test_lists_all_tools(client):
    names = {tool.name for tool in (await client.list_tools()).tools}
    assert names == {
        "get_combination",
        "find_combinations_by_color",
        "search_colors",
        "random_combination",
        "list_combinations",
        "color_range",
        "render_palette",
    }


async def test_get_combination(client):
    result = await client.call_tool("get_combination", {"number": 1})
    assert not result.is_error
    colors = result.structured_content["colors"]
    assert [color["name"] for color in colors] == ["English Red", "Cerulian Blue"]


async def test_get_combination_rejects_out_of_range(client):
    result = await client.call_tool("get_combination", {"number": 349})
    assert result.is_error


async def test_find_combinations_by_color(client):
    result = await client.call_tool(
        "find_combinations_by_color", {"hex": "f9c1ce", "limit": 2}
    )
    content = result.structured_content
    assert content["query"] == "#f9c1ce"
    assert content["matches"][0]["color"]["name"] == "Hermosa Pink"
    assert content["matches"][0]["color"]["combinations"] == [176, 227, 273]


async def test_search_colors(client):
    result = await client.call_tool("search_colors", {"query": "hermosa"})
    assert [c["name"] for c in result.structured_content["colors"]] == ["Hermosa Pink"]


async def test_random_combination_respects_size(client):
    result = await client.call_tool("random_combination", {"size": 4})
    assert len(result.structured_content["colors"]) == 4


async def test_list_combinations_pages(client):
    result = await client.call_tool(
        "list_combinations", {"offset": 10, "limit": 3, "size": 2}
    )
    content = result.structured_content
    assert content["total"] == 120
    assert len(content["combinations"]) == 3
    assert all(len(c["colors"]) == 2 for c in content["combinations"])


async def test_color_range(client):
    result = await client.call_tool(
        "color_range", {"hex": "#ff0000", "mode": "lightness", "degrees": 20}
    )
    steps = result.structured_content["steps"]
    assert [step["hex"] for step in steps] == [
        "#ffffff",
        "#ff9999",
        "#ff3333",
        "#cc0000",
        "#660000",
        "#000000",
    ]
    assert steps[0]["is_dark"] is False
    assert steps[-1]["is_dark"] is True


async def test_color_range_reports_bad_degrees(client):
    result = await client.call_tool(
        "color_range", {"hex": "#ff0000", "mode": "chroma", "degrees": 200}
    )
    assert result.is_error
    assert "degrees must be" in _text(result)


async def _render(client, output_dir, **arguments):
    result = await client.call_tool(
        "render_palette", {"output_dir": str(output_dir), **arguments}
    )
    assert not result.is_error
    return result.structured_content


async def test_render_palette_writes_index_html_into_output_dir(client, tmp_path):
    out = tmp_path / "docs" / "palette"
    written = await _render(client, out, combination=176, modes=["lightness"])
    assert written == {
        "output_dir": str(out),
        "index_html": str(out / "index.html"),
        "errors": [],
    }
    page = (out / "index.html").read_text()
    assert page.startswith("<!DOCTYPE html>")
    assert "<title>Wada combination 176</title>" in page
    assert "Hermosa Pink" in page
    assert [path.name for path in out.iterdir()] == ["index.html"]


async def test_render_palette_shows_every_mode_asked_for(client, tmp_path):
    await _render(
        client, tmp_path, colors=["#d6b442"], modes=["hue", "chroma", "lightness"]
    )
    page = (tmp_path / "index.html").read_text()
    assert page.count('<section class="band ranges">') == 3
    for heading in ("Hue", "Chroma", "Lightness"):
        assert f"{heading} range per color" in page


async def test_render_palette_names_wada_colors_in_a_custom_list(client, tmp_path):
    await _render(client, tmp_path, colors=["#F9C1CE", "#123456"], title="Mine")
    page = (tmp_path / "index.html").read_text()
    assert "<strong>Hermosa Pink</strong>" in page
    assert "<strong>#123456</strong>" in page


async def test_render_palette_replaces_an_earlier_page(client, tmp_path):
    (tmp_path / "index.html").write_text("old")
    await _render(client, tmp_path, combination=2)
    assert (tmp_path / "index.html").read_text().startswith("<!DOCTYPE html>")


async def test_render_palette_expands_home(client, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    written = await _render(client, "~/palettes", combination=2)
    assert written["index_html"] == str(tmp_path / "palettes" / "index.html")
    assert (tmp_path / "palettes" / "index.html").exists()


async def test_render_palette_refuses_a_relative_output_dir(
    client, tmp_path, monkeypatch
):
    # The server runs in its own clone, not in the caller's project, so a
    # relative path would land in the wrong repository.
    monkeypatch.chdir(tmp_path)
    written = await _render(client, "docs/palette", combination=2)
    assert written["index_html"] == ""
    assert "absolute" in written["errors"][0]
    assert not (tmp_path / "docs").exists()


async def test_render_palette_needs_exactly_one_source(client, tmp_path):
    neither = await _render(client, tmp_path)
    both = await _render(client, tmp_path, combination=1, colors=["#000000"])
    for written in (neither, both):
        assert written["index_html"] == ""
        assert "either combination or colors" in written["errors"][0]
    assert list(tmp_path.iterdir()) == []


async def test_render_palette_reports_a_folder_it_cannot_write(client, tmp_path):
    blocker = tmp_path / "taken"
    blocker.write_text("a file, not a folder")
    written = await _render(client, blocker / "palette", combination=2)
    assert written["index_html"] == ""
    assert "could not write" in written["errors"][0]
