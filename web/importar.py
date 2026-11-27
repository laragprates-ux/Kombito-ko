import math

UNITS = {
    "kg": ("massa", 1000), "g": ("massa", 1), "mg": ("massa", 0.001),
    "l": ("volume", 1000), "litro": ("volume", 1000), "ml": ("volume", 1),
    "cl": ("volume", 10), "dl": ("volume", 100),
    "xícara (240 ml)": ("volume", 240), "colher de sopa (15 ml)": ("volume", 15),
    "colher de chá (5 ml)": ("volume", 5), "un": ("contagem", 1),
    "unidade": ("contagem", 1), "dúzia": ("contagem", 12), "meia dúzia": ("contagem", 6),
}
BASE_UNITS = {"massa": "g", "volume": "ml", "contagem": "un"}
READS = (
    """SELECT i.id, i.nome, i.unidade, i.quantidade_embalagem, i.preco_unitario,
              r.peso_cru_g, r.peso_pronto_g
       FROM insumos i LEFT JOIN rendimentos_insumos r ON r.insumo_id = i.id ORDER BY i.id""",
    "SELECT id, nome FROM marmitas ORDER BY id",
    """SELECT marmita_id, insumo_id, quantidade, quantidade_pronta, fator_compra
       FROM ficha_tecnica ORDER BY id""",
    """SELECT quantidade, valor_total, marmita_nome, marmita_id, custo_unitario, data, cliente, custo_estimado
       FROM vendas ORDER BY data DESC, id DESC""",
)


def make_snapshot(supply_rows, recipe_rows, item_rows, sale_rows):
    supplies, recipes, sales = [], [], []
    supply_index, recipe_index, extra_units = {}, {}, {}
    for identifier, name, original_unit, amount, unit_cost, before, after in supply_rows:
        unit = original_unit.strip().lower()
        group, factor = UNITS.get(unit, (unit, 1))
        unit = {"l": "L", "litro": "L", "unidade": "un"}.get(unit, unit)
        if unit not in {"g", "kg", "ml", "L", "un"}:
            extra_units[unit] = [group, factor]
        amount = amount if amount is not None and amount > 0 else 1
        supply = {"name": name, "unit": unit, "amount": amount, "cost": unit_cost * amount}
        if group in BASE_UNITS and before and after:
            base = BASE_UNITS[group]
            supply["yield"] = {"before": before, "beforeUnit": base, "after": after, "afterUnit": base}
        supply_index[identifier] = len(supplies)
        supplies.append(supply)
    for identifier, name in recipe_rows:
        recipe_index[identifier] = len(recipes)
        recipes.append({"name": name, "items": []})
    for recipe_id, supply_id, amount, ready, factor in item_rows:
        if recipe_id not in recipe_index:
            continue
        items = recipes[recipe_index[recipe_id]]["items"]
        if supply_id not in supply_index:
            items.append({"missing": f"Insumo removido #{supply_id}", "amount": amount})
            continue
        index = supply_index[supply_id]
        unit = supplies[index]["unit"]
        group = UNITS.get(unit.lower(), (unit, 1))[0]
        if ready is not None and factor and group in BASE_UNITS:
            items.append({"supply": index, "amount": ready, "unit": BASE_UNITS[group], "prepared": True, "bought": amount})
        else:
            items.append({"supply": index, "amount": amount, "unit": unit, "equivalent": 0})
    for quantity, revenue, name, recipe_id, cost, date, customer, estimated in sale_rows:
        if not name and recipe_id in recipe_index:
            name = recipes[recipe_index[recipe_id]]["name"]
        sales.append({
            "name": name or f"Marmita removida #{recipe_id}", "quantity": quantity,
            "date": date, "customer": customer, "historical": True, "estimated": bool(estimated),
            "totals": {"revenue": math.floor(revenue * 100 + 0.5), "fee": None,
                       "supplies": None if cost is None else math.floor(cost * quantity * 100 + 0.5),
                       "profit": None},
        })
    return {"supplies": supplies, "recipes": recipes, "sales": sales, "units": extra_units}
