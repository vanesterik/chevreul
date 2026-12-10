import random

import pytest

from froopyland.wada import COMBINATION_COUNT, load


@pytest.fixture(scope="module")
def dictionary():
    return load()


def test_dataset_has_159_colors_and_348_combinations(dictionary):
    assert len(dictionary.colors) == 159
    assert [combo.number for combo in dictionary.combinations] == list(
        range(1, COMBINATION_COUNT + 1)
    )


def test_every_combination_has_two_to_four_colors(dictionary):
    sizes = {len(combo.colors) for combo in dictionary.combinations}
    assert sizes == {2, 3, 4}


def test_combination_by_number(dictionary):
    combo = dictionary.combination(1)
    assert [color.name for color in combo.colors] == ["English Red", "Cerulian Blue"]
    assert all(1 in color.combinations for color in combo.colors)


@pytest.mark.parametrize("number", [0, 349, -1])
def test_combination_out_of_range(dictionary, number):
    with pytest.raises(ValueError, match="between 1 and 348"):
        dictionary.combination(number)


def test_search_ignores_case_spaces_and_dashes(dictionary):
    assert [c.name for c in dictionary.search("hermosa-PINK")] == ["Hermosa Pink"]
    assert len(dictionary.search("green")) > 5


def test_search_rejects_empty_query(dictionary):
    with pytest.raises(ValueError):
        dictionary.search(" - ")


def test_nearest_finds_exact_color_first(dictionary):
    matches = dictionary.nearest("#F9C1CE", limit=3)
    assert len(matches) == 3
    assert matches[0].color.name == "Hermosa Pink"
    assert matches[0].delta_e == 0
    assert matches[0].delta_e <= matches[1].delta_e <= matches[2].delta_e


def test_nearest_rejects_bad_input(dictionary):
    with pytest.raises(ValueError):
        dictionary.nearest("#zzzzzz")
    with pytest.raises(ValueError):
        dictionary.nearest("#ffffff", limit=0)


def test_select_by_size(dictionary):
    assert len(dictionary.select()) == COMBINATION_COUNT
    assert all(len(c.colors) == 4 for c in dictionary.select(4))
    with pytest.raises(ValueError):
        dictionary.select(5)


def test_random_is_reproducible_with_seed(dictionary):
    first = dictionary.random(size=3, rng=random.Random(7))
    second = dictionary.random(size=3, rng=random.Random(7))
    assert first == second
    assert len(first.colors) == 3
