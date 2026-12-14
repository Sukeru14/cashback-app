from decimal import Decimal

import pytest

from cashback import calcular_cashback, validar_entrada


def d(valor):
    return Decimal(str(valor))


def test_cliente_regular_sem_desconto():
    r = calcular_cashback(d(100), d(0), vip=False)
    assert r["valor_final"] == d("100.00")
    assert r["cashback_base"] == d("5.00")
    assert r["bonus_vip"] == d("0.00")
    assert r["cashback_final"] == d("5.00")
    assert r["dobro_aplicado"] is False


def test_vip_ganha_10_por_cento_sobre_o_cashback():
    r = calcular_cashback(d(200), d(0), vip=True)
    assert r["cashback_base"] == d("10.00")
    assert r["bonus_vip"] == d("1.00")
    assert r["cashback_final"] == d("11.00")


def test_desconto_e_aplicado_antes_do_cashback():
    r = calcular_cashback(d(600), d(20), vip=False)
    assert r["valor_final"] == d("480.00")
    assert r["desconto_valor"] == d("120.00")
    assert r["dobro_aplicado"] is False  # 480 não passa de 500
    assert r["cashback_final"] == d("24.00")


def test_dobro_so_acima_de_500():
    assert calcular_cashback(d(500), d(0), vip=False)["dobro_aplicado"] is False
    r = calcular_cashback(d("500.01"), d(0), vip=True)
    assert r["dobro_aplicado"] is True
    assert r["cashback_final"] == d("55.00")  # 25,00 + 2,50 de bônus, em dobro


def test_arredondamento_em_centavos_sem_erro_de_float():
    # Em float, 0.1 + 0.2 vira 0.30000000000000004; com Decimal a conta fecha
    r = calcular_cashback(d("0.30"), d(0), vip=False)
    assert r["cashback_final"] == d("0.02")  # 0,015 arredonda para cima


@pytest.mark.parametrize("entrada", [
    {"valor_compra": 0},
    {"valor_compra": -10},
    {"valor_compra": "abc"},
    {"valor_compra": "NaN"},
    {"valor_compra": 100, "desconto_percentual": 100},
    {"valor_compra": 100, "desconto_percentual": -1},
    {"valor_compra": 100, "tipo_cliente": "gold"},
    None,
])
def test_entradas_invalidas(entrada):
    with pytest.raises(ValueError):
        validar_entrada(entrada)


def test_entrada_valida():
    assert validar_entrada({"valor_compra": "150.5", "desconto_percentual": 10, "tipo_cliente": "VIP"}) == (
        "vip", d("150.5"), d("10"))
