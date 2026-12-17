import pytest

from rx_analyst.guardrails import UnsafeSQLError, enforce


def test_select_gets_limit():
    assert "LIMIT" in enforce("select * from gold.fct_prescriptions").upper()


@pytest.mark.parametrize(
    "sql",
    [
        "drop table gold.fct_prescriptions",
        "delete from gold.fct_prescriptions",
        "select * from raw.nppes_provider",
        "select 1; select 2",
    ],
)
def test_blocks_unsafe(sql):
    with pytest.raises(UnsafeSQLError):
        enforce(sql)
