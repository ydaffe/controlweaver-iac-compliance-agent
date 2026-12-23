from compliance_copilot.catalog import load_catalog
from compliance_copilot.retrieval.chunks import Strategy, chunk_catalog, chunk_control


def test_split_keeps_the_title_on_both_chunks():
    control = load_catalog().get("sc-28")
    chunks = chunk_control(control, Strategy.SPLIT)
    assert len(chunks) == 2
    assert all(c.text.startswith("Protection of Information at Rest") for c in chunks)


def test_every_control_is_searchable():
    catalog = load_catalog()
    for strategy in Strategy:
        assert {c.control_id for c in chunk_catalog(catalog, strategy)} == set(catalog.controls)
