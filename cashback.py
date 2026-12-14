"""Regras de negócio do cashback, sem dependência de Flask ou banco (fáceis de testar)."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

PERCENTUAL_CASHBACK = Decimal("0.05")
BONUS_VIP = Decimal("0.10")          # +10% sobre o cashback base
LIMITE_DOBRO = Decimal("500")        # compras acima disso têm cashback em dobro
CENTAVO = Decimal("0.01")


def _dinheiro(valor: Decimal) -> Decimal:
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def validar_entrada(data: dict) -> tuple[str, Decimal, Decimal]:
    """Devolve (tipo_cliente, valor_compra, desconto_percentual) ou levanta ValueError."""
    if not isinstance(data, dict):
        raise ValueError("Envie um objeto JSON.")
    tipo_cliente = str(data.get("tipo_cliente", "regular")).strip().lower()
    if tipo_cliente not in ("regular", "vip"):
        raise ValueError("tipo_cliente deve ser 'regular' ou 'vip'.")
    try:
        valor_compra = Decimal(str(data.get("valor_compra", 0)))
        desconto_percentual = Decimal(str(data.get("desconto_percentual", 0)))
    except InvalidOperation:
        raise ValueError("valor_compra e desconto_percentual devem ser números.")
    if not valor_compra.is_finite() or valor_compra <= 0:
        raise ValueError("Valor da compra deve ser maior que zero.")
    if not desconto_percentual.is_finite() or not (0 <= desconto_percentual < 100):
        raise ValueError("Desconto deve estar entre 0 e 99.")
    return tipo_cliente, valor_compra, desconto_percentual


def calcular_cashback(valor_compra: Decimal, desconto_percentual: Decimal, vip: bool) -> dict:
    valor_final = _dinheiro(valor_compra * (1 - desconto_percentual / 100))
    desconto_valor = _dinheiro(valor_compra - valor_final)

    cashback_base = valor_final * PERCENTUAL_CASHBACK
    bonus_vip = cashback_base * BONUS_VIP if vip else Decimal("0")
    cashback_pre_dobro = cashback_base + bonus_vip

    dobro_aplicado = valor_final > LIMITE_DOBRO
    cashback_final = cashback_pre_dobro * 2 if dobro_aplicado else cashback_pre_dobro

    return {
        "desconto_valor": desconto_valor,
        "valor_final": valor_final,
        "cashback_base": _dinheiro(cashback_base),
        "bonus_vip": _dinheiro(bonus_vip),
        "cashback_pre_dobro": _dinheiro(cashback_pre_dobro),
        "dobro_aplicado": dobro_aplicado,
        "cashback_final": _dinheiro(cashback_final),
    }
