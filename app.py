import os
import logging
import uuid
from contextlib import closing
from datetime import timedelta, timezone
from decimal import Decimal

import psycopg2
import psycopg2.extras
from flask import Flask, request, jsonify, send_from_directory

from cashback import calcular_cashback, validar_entrada

FUSO_BRASIL = timezone(timedelta(hours=-3))

# Configuração
app = Flask(__name__, static_folder="static")
logging.basicConfig(level=logging.INFO)

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "Variável de ambiente DATABASE_URL não definida. "
        "Configure a string de conexão do PostgreSQL antes de iniciar o servidor."
    )

# Render usa "postgres://", mas psycopg2 exige "postgresql://"
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)


# Banco de dados
def get_db():
    # closing() fecha a conexão; o "with conn" do psycopg2 só encerra a transação
    return closing(psycopg2.connect(DATABASE_URL))


COOKIE_CLIENTE = "cliente_id"


def init_db():
    with get_db() as conn, conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS consultas (
                    id                  SERIAL PRIMARY KEY,
                    cliente_id          TEXT,
                    tipo_cliente        TEXT NOT NULL,
                    valor_compra        NUMERIC(12,2) NOT NULL,
                    desconto_percentual NUMERIC(5,2) NOT NULL,
                    desconto_valor      NUMERIC(12,2) NOT NULL,
                    valor_final         NUMERIC(12,2) NOT NULL,
                    cashback_base       NUMERIC(12,2) NOT NULL,
                    bonus_vip           NUMERIC(12,2) NOT NULL,
                    cashback_pre_dobro  NUMERIC(12,2) NOT NULL,
                    dobro_aplicado      BOOLEAN NOT NULL,
                    cashback_final      NUMERIC(12,2) NOT NULL,
                    criado_em           TIMESTAMP DEFAULT NOW()
                )
            """)
            # Bancos criados pela versão anterior guardavam o IP (dado pessoal pela LGPD).
            # O histórico agora usa um id anônimo em cookie; o IP deixa de ser gravado.
            cur.execute("ALTER TABLE consultas ADD COLUMN IF NOT EXISTS cliente_id TEXT")
            cur.execute("""
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'consultas' AND column_name = 'ip'
            """)
            if cur.fetchone():
                cur.execute("ALTER TABLE consultas ALTER COLUMN ip DROP NOT NULL")
    logging.info("Tabela 'consultas' verificada/criada com sucesso.")


def obter_cliente_id():
    """Id anônimo do navegador, guardado em cookie, para separar o histórico de cada pessoa."""
    cliente_id = request.cookies.get(COOKIE_CLIENTE, "")
    try:
        return str(uuid.UUID(cliente_id)), False
    except ValueError:
        return str(uuid.uuid4()), True


def com_cookie(resposta, cliente_id, novo):
    if novo:
        resposta.set_cookie(COOKIE_CLIENTE, cliente_id, max_age=60 * 60 * 24 * 365,
                            httponly=True, samesite="Lax", secure=request.is_secure)
    return resposta


def para_json(valor):
    return float(valor) if isinstance(valor, Decimal) else valor


# Rotas
@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/calcular", methods=["POST"])
def api_calcular():
    try:
        tipo_cliente, valor_compra, desconto_percentual = validar_entrada(request.get_json(silent=True))
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400

    try:
        resultado = calcular_cashback(valor_compra, desconto_percentual, tipo_cliente == "vip")
        cliente_id, novo = obter_cliente_id()

        with get_db() as conn, conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO consultas
                        (cliente_id, tipo_cliente, valor_compra, desconto_percentual,
                         desconto_valor, valor_final, cashback_base, bonus_vip,
                         cashback_pre_dobro, dobro_aplicado, cashback_final)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    cliente_id, tipo_cliente, valor_compra, desconto_percentual,
                    resultado["desconto_valor"], resultado["valor_final"],
                    resultado["cashback_base"], resultado["bonus_vip"],
                    resultado["cashback_pre_dobro"], resultado["dobro_aplicado"],
                    resultado["cashback_final"]
                ))

        corpo = {"tipo_cliente": tipo_cliente, "valor_compra": valor_compra,
                 "desconto_percentual": desconto_percentual, **resultado}
        return com_cookie(jsonify({k: para_json(v) for k, v in corpo.items()}), cliente_id, novo)

    except Exception:
        logging.exception("Erro ao calcular cashback")
        return jsonify({"erro": "Erro interno do servidor."}), 500


@app.route("/api/historico", methods=["GET"])
def api_historico():
    try:
        cliente_id, novo = obter_cliente_id()
        if novo:
            return com_cookie(jsonify({"total": 0, "historico": []}), cliente_id, novo)

        with get_db() as conn, conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("""
                    SELECT tipo_cliente, valor_compra, desconto_percentual,
                           desconto_valor, valor_final, cashback_base, bonus_vip,
                           cashback_pre_dobro, dobro_aplicado, cashback_final,
                           criado_em
                    FROM consultas
                    WHERE cliente_id = %s
                    ORDER BY criado_em DESC
                    LIMIT 50
                """, (cliente_id,))
                rows = cur.fetchall()

        historico = []
        for r in rows:
            item = {k: para_json(v) for k, v in dict(r).items()}

            horario_utc = item["criado_em"].replace(tzinfo=timezone.utc)
            item["criado_em"] = horario_utc.astimezone(FUSO_BRASIL).isoformat()
            historico.append(item)

        return jsonify({"total": len(historico), "historico": historico})

    except Exception:
        logging.exception("Erro ao buscar histórico")
        return jsonify({"erro": "Erro interno do servidor."}), 500


# Inicialização
init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("=" * 50)
    print(f"  Servidor de Cashback iniciado na porta {port}!")
    print("=" * 50)
    app.run(debug=False, host="0.0.0.0", port=port)
