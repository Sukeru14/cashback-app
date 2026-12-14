# Calculadora de cashback (Flask + PostgreSQL)

![testes](https://github.com/Sukeru14/cashback-app/actions/workflows/tests.yml/badge.svg)

API e página web que calculam o cashback de uma compra a partir do valor, do desconto e do tipo de cliente, e guardam o histórico de consultas de cada navegador no PostgreSQL. Publicada no Render.

*Flask + PostgreSQL API that calculates purchase cashback (discount, VIP bonus, double cashback above R$ 500) and keeps a per-browser history. Money is handled with `Decimal`, business rules are covered by pytest and the API is tested against a real PostgreSQL in GitHub Actions.*

## Regras de negócio

1. O desconto é aplicado primeiro: `valor_final = valor_compra × (1 − desconto%)`.
2. Cashback base de **5%** sobre o valor final.
3. Cliente **VIP** ganha bônus de **10% sobre o cashback base**.
4. Se o valor final passar de **R$ 500**, o cashback (base + bônus) é **dobrado**.
5. Todos os valores são calculados com `Decimal` e arredondados para centavos (meio centavo arredonda para cima).

Exemplo: compra VIP de R$ 600 sem desconto → base R$ 30,00 + bônus R$ 3,00 = R$ 33,00, em dobro = **R$ 66,00**.

## API

| Método | Rota | O que faz |
| --- | --- | --- |
| `GET` | `/` | Página da calculadora |
| `POST` | `/api/calcular` | Recebe `{"valor_compra": 600, "desconto_percentual": 0, "tipo_cliente": "vip"}` e devolve o detalhamento do cálculo |
| `GET` | `/api/historico` | Últimas 50 consultas do mesmo navegador |

Entradas inválidas (valor ≤ 0, desconto fora de 0–99, tipo diferente de `regular`/`vip`) devolvem `400` com `{"erro": "..."}`.

O histórico é separado por um id anônimo guardado em cookie. A aplicação não grava IP nem outro dado pessoal.

## Como rodar

```bash
pip install -r requirements.txt
export DATABASE_URL=postgresql://usuario:senha@localhost:5432/cashback
python app.py            # http://localhost:5000
```

A tabela é criada automaticamente na primeira execução. Em produção o Render roda `gunicorn app:app` (ver `Procfile`).

## Testes

```bash
pip install pytest
pytest -q tests                          # regras de negócio
DATABASE_URL=... pytest -q tests         # + rotas da API contra o PostgreSQL
```

No GitHub Actions os testes rodam com um PostgreSQL 16 de verdade a cada push.

## Estrutura

```
app.py           rotas Flask e acesso ao banco
cashback.py      regras de negócio e validação (sem Flask, fácil de testar)
static/          página da calculadora (HTML + JS)
tests/           pytest
Procfile         comando de produção (Render)
```
