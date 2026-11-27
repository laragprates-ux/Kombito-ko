"""Folhas de etiquetas para impressão pelo navegador."""
from html import escape


CONSERVACAO = {
    "refrigerado": "Refrigerado a até 4 °C",
    "refrigerado_acima_4": "Refrigerado acima de 4 °C e abaixo de 5 °C",
    "congelado": "Congelado a −18 °C ou menos",
    "quente": "Conservado a quente acima de 60 °C",
}


def folha_etiquetas(produto, data_evento, validade, quantidade, lote="", *,
                    tipo, conservacao="", formato="a4", largura=None, altura=None):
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
    if formato == "etiquetadora":
        for medida, minimo, nome in ((largura, 25, "largura"), (altura, 20, "altura")):
            if type(medida) not in (int, float) or not minimo <= medida <= 220:
                raise ValueError(f"Informe a {nome} entre {minimo} e 220 mm.")
        return rolo_etiquetas(etiqueta, quantidade, largura, altura)
    if formato != "a4":
        raise ValueError("Selecione Etiquetadora ou Folha A4.")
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


def rolo_etiquetas(etiqueta, quantidade, largura, altura):
    return f"""<!doctype html>
<html lang="pt-BR"><meta charset="utf-8"><title>Etiquetas | Kombito</title>
<style>
@page {{ size: {largura:g}mm {altura:g}mm; margin: 0; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; color: #111; font: 8pt/1.15 system-ui, sans-serif; }}
article {{ width: {largura:g}mm; height: {altura:g}mm; padding: 1.4mm;
  overflow: hidden; overflow-wrap: anywhere; break-after: page; }}
article:last-child {{ break-after: auto; }}
h2 {{ margin: 0 0 0.7mm; font-size: 9pt; line-height: 1.08; }}
p {{ margin: 0 0 0.25mm; }}
@media screen {{
  body {{ background: #f3f1eb; padding: 12px; }}
  article {{ background: #fff; outline: 1px solid #aaa; margin: 12px 0; }}
}}
@media print {{ header {{ display: none; }} }}
</style>
<header>
  <button type="button" id="print">Imprimir etiquetas</button>
  <p>Na impressora, selecione {largura:g} × {altura:g} mm, escala de 100% e margens zero.</p>
  <p id="warning" role="status"></p>
</header>
{etiqueta * quantidade}
<script>
const printButton = document.getElementById("print");
const label = document.querySelector("article");
function fits() {{
  const ok = label.scrollHeight <= label.clientHeight && label.scrollWidth <= label.clientWidth;
  printButton.disabled = !ok;
  document.getElementById("warning").textContent = ok ? "" :
    "O conteúdo não cabe nessa medida. Volte e aumente a etiqueta.";
  return ok;
}}
printButton.addEventListener("click", () => {{ if (fits()) window.print(); }});
fits();
</script></html>"""
