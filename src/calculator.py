"""Простое приложение Parts Unlimited: расчёт стоимости заказа."""


def order_total(prices, discount=0):
    """Сумма заказа с учётом скидки в процентах (0..100)."""
    if not 0 <= discount <= 100:
        raise ValueError("discount must be between 0 and 100")
    subtotal = sum(prices)
    total = subtotal * (1 - discount / 100)
    return round(total, 2)


if __name__ == "__main__":
    print("Parts Unlimited order total:", order_total([100, 200], 10))
