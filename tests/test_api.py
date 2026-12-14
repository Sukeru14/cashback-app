"""Testes das rotas com PostgreSQL de verdade. Pulados se DATABASE_URL não estiver definida."""
import importlib
import os

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="precisa de DATABASE_URL")


@pytest.fixture
def app_module():
    import psycopg2
    with psycopg2.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS consultas")
    import app
    return importlib.reload(app)


@pytest.fixture
def client(app_module):
    return app_module.app.test_client()


def test_calcula_salva_e_mostra_no_historico_do_mesmo_navegador(client):
    r = client.post("/api/calcular", json={"valor_compra": 600, "desconto_percentual": 0, "tipo_cliente": "vip"})
    assert r.status_code == 200
    assert r.get_json()["cashback_final"] == 66.0
    assert "cliente_id=" in r.headers["Set-Cookie"]

    h = client.get("/api/historico").get_json()
    assert h["total"] == 1
    assert h["historico"][0]["cashback_final"] == 66.0
    assert "ip" not in h


def test_outro_navegador_nao_ve_o_historico(app_module, client):
    client.post("/api/calcular", json={"valor_compra": 100})
    outro = app_module.app.test_client()
    assert outro.get("/api/historico").get_json()["total"] == 0


def test_entrada_invalida_devolve_400(client):
    r = client.post("/api/calcular", json={"valor_compra": -5})
    assert r.status_code == 400
    assert "erro" in r.get_json()


def test_banco_da_versao_anterior_continua_funcionando():
    """Tabela antiga tinha ip NOT NULL e não tinha cliente_id."""
    import psycopg2
    with psycopg2.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS consultas")
        cur.execute("""
            CREATE TABLE consultas (
                id SERIAL PRIMARY KEY, ip TEXT NOT NULL, tipo_cliente TEXT NOT NULL,
                valor_compra NUMERIC(12,2) NOT NULL, desconto_percentual NUMERIC(5,2) NOT NULL,
                desconto_valor NUMERIC(12,2) NOT NULL, valor_final NUMERIC(12,2) NOT NULL,
                cashback_base NUMERIC(12,2) NOT NULL, bonus_vip NUMERIC(12,2) NOT NULL,
                cashback_pre_dobro NUMERIC(12,2) NOT NULL, dobro_aplicado BOOLEAN NOT NULL,
                cashback_final NUMERIC(12,2) NOT NULL, criado_em TIMESTAMP DEFAULT NOW())
        """)
    import app
    client = importlib.reload(app).app.test_client()
    assert client.post("/api/calcular", json={"valor_compra": 100}).status_code == 200
    assert client.get("/api/historico").get_json()["total"] == 1
