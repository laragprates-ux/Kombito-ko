"""Folhas de etiquetas para impressão pelo navegador."""
from html import escape


CONSERVACAO = {
    "refrigerado": "Refrigerado a até 4 °C",
    "refrigerado_acima_4": "Refrigerado acima de 4 °C e abaixo de 5 °C",
    "congelado": "Congelado a −18 °C ou menos",
    "quente": "Conservado a quente acima de 60 °C",
}


def folha_etiquetas(produto, data_evento, validade, quantidade, lote="", *, tipo, conservacao=""):
    if tipo not in ("fracionado", "preparado"):
        raise ValueError("Selecione fracionamento ou preparo.")
    if not produto.strip() or type(quantidade) is not int or not 1 <= quantidade <= 240:
        raise ValueError("Informe o produto e uma quantidade de 1 a 240 etiquetas.")
    dias = (validade - data_evento).days
    if dias < 0:
        raise ValueError("A validade deve ser igual ou posterior à data informada.")
    if tipo == "preparado":
        if conservacao not in CONSERVACAO:
            raise ValueError("Selecione como o alimento preparado será conservado.")
        if conservacao == "refrigerado" and dias > 5:
            raise ValueError("O limite para alimento preparado a até 4 °C é de 5 dias. Use prazo menor se o procedimento exigir.")
        if conservacao == "refrigerado_acima_4" and dias >= 5:
            raise ValueError("Acima de 4 °C e abaixo de 5 °C, informe um prazo reduzido conforme o procedimento validado.")
        if conservacao == "quente" and dias != 0:
            raise ValueError("Para conservação a quente, use a data do preparo e controle o limite em horas no registro de temperatura.")
    data_rotulo = "Fracionamento" if tipo == "fracionado" else "Preparo"
    validade_rotulo = "Validade após abertura" if tipo == "fracionado" else "Validade"
    conservacao_html = f"<p>{CONSERVACAO[conservacao]}</p>" if tipo == "preparado" else ""
    lote_html = f"<p>Lote <b>{escape(lote)}</b></p>" if lote else ""
    etiqueta = (
        f"<article><h2>{escape(produto)}</h2>"
        f"<p>{data_rotulo} <b>{data_evento:%d/%m/%Y}</b></p>"
        f"<p>{validade_rotulo} <b>{validade:%d/%m/%Y}</b></p>{conservacao_html}{lote_html}</article>"
    )
    folhas = "".join(
        f"<section>{etiqueta * min(24, quantidade - inicio)}</section>"
        for inicio in range(0, quantidade, 24)
    )
    return f"""<!doctype html>
<html lang="pt-BR"><meta charset="utf-8"><title>Etiquetas | Kombito</title>
<style>
@page {{ size: A4; margin: 10mm; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; color: #111; font: 11pt system-ui, sans-serif; }}
section {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 2mm;
  width: 190mm; break-after: page; }}
section:last-child {{ break-after: auto; }}
article {{ min-height: 30mm; padding: 2.5mm; border: 1px solid #aaa;
  break-inside: avoid; overflow-wrap: anywhere; }}
h2 {{ font-size: 12pt; line-height: 1.15; margin: 0 0 1.5mm; }}
p {{ margin: 0.5mm 0; }}
@media screen {{ body {{ padding: 12px; overflow-x: auto; }} }}
@media print {{ button {{ display: none; }} }}
</style>
<button type="button" onclick="window.print()">Imprimir etiquetas</button>
{folhas}</html>"""
