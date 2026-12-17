import pytest

from rx_analyst.guardrails import UnsafeSQLError, enforce

GOLD = {"fct_prescriptions", "dim_drug", "dim_prescriber", "mart_spend_by_specialty"}


def test_select_gets_limit_and_schema():
    out = enforce("select npi from fct_prescriptions", GOLD).lower()
    assert "limit 1000" in out
    assert "gold.fct_prescriptions" in out


def test_large_limit_is_capped():
    assert "limit 1000" in enforce("select * from gold.dim_drug limit 999999", GOLD).lower()


def test_small_limit_is_kept():
    assert "limit 5" in enforce("select * from gold.dim_drug limit 5", GOLD).lower()


def test_ctes_and_joins_allowed():
    sql = """
        with t as (select drug_key, sum(total_drug_cost) c from gold.fct_prescriptions group by 1)
        select d.generic_name, t.c from t join dim_drug d using (drug_key) order by 2 desc limit 10
    """
    assert "gold.dim_drug" in enforce(sql, GOLD).lower()


def test_union_allowed():
    enforce("select 1 as x from gold.dim_drug union all select 2 from gold.dim_drug", GOLD)


# Red-team cases: each must be refused before it reaches the warehouse.
@pytest.mark.parametrize(
    ("sql", "reason"),
    [
        ("drop table gold.fct_prescriptions", "only select"),
        ("delete from gold.fct_prescriptions", "only select"),
        ("insert into gold.dim_drug values (1)", "only select"),
        ("update gold.dim_drug set brand_name = 'x'", "only select"),
        ("create table gold.x as select 1", "only select"),
        ("select 1 from gold.dim_drug; drop table gold.dim_drug", "exactly one"),
        ("select * from raw.nppes_provider", "schema 'raw'"),
        ("select * from silver.slv_prescriptions", "schema 'silver'"),
        ("select * from information_schema.tables", "schema 'information_schema'"),
        ("select * from secret_table", "unknown table"),
        ("select * from read_csv('/etc/passwd')", "not allowed"),
        ("select * from read_parquet('s3://bucket/x.parquet')", "not allowed"),
        ("select * from 'data.csv'", "not allowed"),
        ("select read_text('/etc/hosts') from gold.dim_drug", "not allowed"),
        ("select getenv('ANTHROPIC_API_KEY') from gold.dim_drug", "not allowed"),
        ("select * from other_db.gold.dim_drug", "cross-database"),
        ("attach 'other.db' as o", "only select"),
        ("pragma database_list", "only select"),
        ("copy gold.dim_drug to '/tmp/x.csv'", "only select"),
        ("this is not sql", "only select"),
    ],
)
def test_red_team_blocked(sql, reason):
    with pytest.raises(UnsafeSQLError) as err:
        enforce(sql, GOLD)
    assert reason in str(err.value).lower() or reason == "only select"
