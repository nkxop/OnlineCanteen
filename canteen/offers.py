"""Наборы из меню. Цены и наличие всегда берём из текущей столовой."""

LUNCH = ("Борщ со сметаной", "Котлета пожарская с пюре", "Компот из сухофруктов")
PASTA = ("Паста Карбонара", "Булочка с корицей", "Компот из сухофруктов")


def offers_for(dishes):
    by_name = {dish.name: dish for dish in dishes}
    offers = []
    for title, names, saving in [("Студенческий обед", LUNCH, 60), ("Паста и выпечка", PASTA, 0)]:
        if not all(name in by_name for name in names):
            continue
        parts = [by_name[name] for name in names]
        original = sum(dish.price for dish in parts)
        # Скидка относится к горячему. При возврате его стоимость не может стать отрицательной.
        main = parts[1] if names == LUNCH else parts[0]
        discount = min(main.price, saving)
        offers.append({
            "title": title, "names": names, "ids": [str(dish.pk) for dish in parts],
            "original": original, "price": original - discount, "discount": discount,
            "main": main.pk, "available": all(d.stock and not d.stopped for d in parts),
        })
    return offers
