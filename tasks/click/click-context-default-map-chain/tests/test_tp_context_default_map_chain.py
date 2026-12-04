import pytest

import click


def test_r1_rejects_non_sequence_chain():
    # A valid chain ensures this test also fails when the parameter is missing.
    click.Context(click.Command("valid"), default_map_chain=())

    with pytest.raises(TypeError):
        click.Context(click.Command("invalid"), default_map_chain=17)


def test_r1_rejects_non_mapping_items():
    click.Context(click.Command("valid"), default_map_chain=[{}])

    with pytest.raises(TypeError):
        click.Context(
            click.Command("invalid"),
            default_map_chain=[{"ok": 1}, "not-a-mapping"],
        )


def test_r2_property_orders_sources_and_is_read_only():
    highest = {"region": "west"}
    middle = {"region": "east", "tier": 1}
    lowest = {"tier": 2, "legacy": True}
    ctx = click.Context(
        click.Command("config"),
        default_map_chain=[highest, middle],
        default_map=lowest,
    )

    chain = ctx.default_map_chain
    assert isinstance(chain, tuple)
    assert chain == (highest, middle, lowest)

    with pytest.raises(AttributeError):
        ctx.default_map_chain = ()


def test_r2_property_handles_none_empty_and_omitted_chains():
    default_map = {"legacy": 12}

    with_default = click.Context(
        click.Command("with-default"),
        default_map=default_map,
        default_map_chain=None,
    )
    assert with_default.default_map_chain == (default_map,)

    empty_list = click.Context(
        click.Command("empty-list"),
        default_map_chain=[],
        default_map=default_map,
    )
    assert empty_list.default_map_chain == (default_map,)

    empty_tuple = click.Context(
        click.Command("empty-tuple"), default_map_chain=()
    )
    assert empty_tuple.default_map_chain == ()

    omitted = click.Context(click.Command("omitted"))
    assert omitted.default_map_chain == ()


def test_r3_lookup_prefers_first_real_value_and_falls_back():
    ctx = click.Context(
        click.Command("settings"),
        default_map_chain=[
            {"timeout": None},
            {"timeout": 0, "mode": "from-chain"},
            {"timeout": 90, "mode": "lower-precedence"},
        ],
        default_map={
            "timeout": 120,
            "mode": "from-default",
            "enabled": False,
        },
    )

    assert ctx.lookup_default("timeout") == 0
    assert ctx.lookup_default("mode") == "from-chain"
    assert ctx.lookup_default("enabled") is False


def test_r3_lookup_skips_unset_and_controls_callable_evaluation():
    from click.parser import UNSET

    calls = []

    def make_token():
        calls.append("called")
        return "generated-token"

    ctx = click.Context(
        click.Command("tokens"),
        default_map_chain=[{"token": UNSET}, {"token": make_token}],
        default_map={"token": "fallback-token"},
    )

    assert ctx.lookup_default("token") == "generated-token"
    assert calls == ["called"]

    assert ctx.lookup_default("token", call=False) is make_token
    assert calls == ["called"]


def test_r3_empty_chain_consults_default_map():
    ctx = click.Context(
        click.Command("empty-chain"),
        default_map_chain=[],
        default_map={"answer": 42},
    )

    assert ctx.lookup_default("answer") == 42


def test_r4_missing_name_returns_none():
    ctx = click.Context(
        click.Command("missing"),
        default_map_chain=[{"present": 1}],
        default_map={"other": 2},
    )

    assert ctx.lookup_default("absent") is None


def test_r4_all_none_or_unset_entries_return_none():
    from click.parser import UNSET

    ctx = click.Context(
        click.Command("empty-values"),
        default_map_chain=[{"value": None}, {"value": UNSET}],
        default_map={"value": None},
    )

    assert ctx.lookup_default("value") is None
