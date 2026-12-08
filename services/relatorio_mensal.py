import csv
import io
import re
from datetime import datetime

MES_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def validar_ou_resolver_mes(mes: str | None) -> str:
    alvo = (mes or "").strip()
    if not alvo:
        return datetime.now().strftime("%Y-%m")
    if not MES_RE.match(alvo):
        raise ValueError("Formato de mês inválido. Use YYYY-MM.")
    return alvo


def _fmt_csv_valor(centavos: int | None) -> str:
    val = int(centavos or 0)
    return f"{val / 100:.2f}".replace(".", ",")


def gerar_relatorio_mensal(conn, mes: str = "") -> dict:
    mes_ref = validar_ou_resolver_mes(mes)
    filtro_data = f"{mes_ref}%"

    v = conn.execute(
        """
        SELECT
            COUNT(*) AS qtd_vendas,
            COALESCE(SUM(subtotal_cartas_centavos - desconto_centavos), 0) AS faturamento_bruto_total,
            COALESCE(SUM(CASE WHEN canal = 'MYP' THEN subtotal_cartas_centavos - desconto_centavos ELSE 0 END), 0) AS faturamento_bruto_myp,
            COALESCE(SUM(CASE WHEN canal = 'PRESENCIAL' THEN subtotal_cartas_centavos - desconto_centavos ELSE 0 END), 0) AS faturamento_bruto_presencial,
            COALESCE(SUM(desconto_centavos), 0) AS total_descontos,
            COALESCE(SUM(taxa_myp_centavos), 0) AS total_taxas_myp,
            COALESCE(SUM(frete_recebido_centavos - frete_custo_real_centavos - custo_embalagem_centavos), 0) AS saldo_fretes,
            COALESCE(SUM(liquido_centavos), 0) AS receita_liquida_vendas,
            COALESCE(SUM(CASE WHEN status_pagamento = 'PAGO' THEN subtotal_cartas_centavos - desconto_centavos ELSE 0 END), 0) AS recebido_bruto_caixa,
            COALESCE(SUM(CASE WHEN status_pagamento = 'PAGO' THEN liquido_centavos ELSE 0 END), 0) AS recebido_liquido_caixa,
            COALESCE(SUM(CASE WHEN status_pagamento = 'PENDENTE' THEN liquido_centavos ELSE 0 END), 0) AS a_receber_pendente,
            COALESCE(SUM(CASE WHEN status_pagamento = 'PENDENTE' THEN 1 ELSE 0 END), 0) AS qtd_vendas_pendentes
        FROM vendas
        WHERE data LIKE ?
        """,
        (filtro_data,),
    ).fetchone()

    qtd_cartas_vendidas = conn.execute(
        """
        SELECT COALESCE(SUM(vi.quantidade), 0)
        FROM venda_itens vi
        JOIN vendas vd ON vd.id = vi.venda_id
        WHERE vd.data LIKE ?
        """,
        (filtro_data,),
    ).fetchone()[0]

    total_compras_estoque = conn.execute(
        "SELECT COALESCE(SUM(valor_total_centavos), 0) FROM compras_lotes WHERE data LIKE ?",
        (filtro_data,),
    ).fetchone()[0]

    total_despesas_operacionais = conn.execute(
        "SELECT COALESCE(SUM(valor_centavos), 0) FROM despesas_operacionais WHERE data LIKE ?",
        (filtro_data,),
    ).fetchone()[0]

    despesas_cat_rows = conn.execute(
        """
        SELECT categoria, COUNT(*) AS qtd, COALESCE(SUM(valor_centavos), 0) AS total_centavos
        FROM despesas_operacionais
        WHERE data LIKE ?
        GROUP BY categoria
        ORDER BY total_centavos DESC, categoria ASC
        """,
        (filtro_data,),
    ).fetchall()

    vendas_rows = conn.execute(
        """
        SELECT
            id, data, canal, comprador, forma_pagamento, status_pagamento,
            subtotal_cartas_centavos, desconto_centavos,
            (subtotal_cartas_centavos - desconto_centavos) AS bruto_centavos,
            taxa_myp_centavos, liquido_centavos
        FROM vendas
        WHERE data LIKE ?
        ORDER BY data DESC, id DESC
        """,
        (filtro_data,),
    ).fetchall()

    compras_rows = conn.execute(
        """
        SELECT cp.id, cp.data, cp.tipo, cp.descricao, cp.colecao_id,
               c.nome_exibicao AS colecao_nome, cp.valor_total_centavos, cp.observacao
        FROM compras_lotes cp
        LEFT JOIN colecoes c ON c.id = cp.colecao_id
        WHERE cp.data LIKE ?
        ORDER BY cp.data DESC, cp.id DESC
        """,
        (filtro_data,),
    ).fetchall()

    despesas_rows = conn.execute(
        """
        SELECT id, data, categoria, descricao, valor_centavos
        FROM despesas_operacionais
        WHERE data LIKE ?
        ORDER BY data DESC, id DESC
        """,
        (filtro_data,),
    ).fetchall()

    receita_liquida = int(v["receita_liquida_vendas"])
    recebido_liquido = int(v["recebido_liquido_caixa"])
    compras_total = int(total_compras_estoque)
    despesas_total = int(total_despesas_operacionais)

    return {
        "mes": mes_ref,
        "qtd_vendas": int(v["qtd_vendas"]),
        "qtd_cartas_vendidas": int(qtd_cartas_vendidas),
        "faturamento_bruto_total": int(v["faturamento_bruto_total"]),
        "faturamento_bruto_myp": int(v["faturamento_bruto_myp"]),
        "faturamento_bruto_presencial": int(v["faturamento_bruto_presencial"]),
        "total_descontos": int(v["total_descontos"]),
        "total_taxas_myp": int(v["total_taxas_myp"]),
        "saldo_fretes": int(v["saldo_fretes"]),
        "receita_liquida_vendas": receita_liquida,
        "recebido_bruto_caixa": int(v["recebido_bruto_caixa"]),
        "recebido_liquido_caixa": recebido_liquido,
        "a_receber_pendente": int(v["a_receber_pendente"]),
        "qtd_vendas_pendentes": int(v["qtd_vendas_pendentes"]),
        "total_compras_estoque": compras_total,
        "total_despesas_operacionais": despesas_total,
        "despesas_por_categoria": [dict(r) for r in despesas_cat_rows],
        "resultado_competencia": receita_liquida - compras_total - despesas_total,
        "resultado_caixa": recebido_liquido - compras_total - despesas_total,
        "vendas_resumo": [dict(r) for r in vendas_rows],
        "compras": [dict(r) for r in compras_rows],
        "despesas": [dict(r) for r in despesas_rows],
    }


def gerar_csv_relatorio_mensal(rel: dict) -> str:
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, delimiter=";", lineterminator="\n")

    writer.writerow([f"RELATORIO MENSAL MEI - {rel['mes']}"])
    writer.writerow(["metrica", "valor"])
    metricas = [
        ("Qtd Vendas", str(rel["qtd_vendas"])),
        ("Qtd Cartas Vendidas", str(rel["qtd_cartas_vendidas"])),
        ("Faturamento Bruto Total (MEI)", _fmt_csv_valor(rel["faturamento_bruto_total"])),
        ("Faturamento Bruto MYP", _fmt_csv_valor(rel["faturamento_bruto_myp"])),
        ("Faturamento Bruto Presencial", _fmt_csv_valor(rel["faturamento_bruto_presencial"])),
        ("Total Descontos", _fmt_csv_valor(rel["total_descontos"])),
        ("Total Taxas MYP", _fmt_csv_valor(rel["total_taxas_myp"])),
        ("Saldo de Fretes", _fmt_csv_valor(rel["saldo_fretes"])),
        ("Receita Liquida Vendas (Competencia)", _fmt_csv_valor(rel["receita_liquida_vendas"])),
        ("Recebido Bruto Caixa (PAGO)", _fmt_csv_valor(rel["recebido_bruto_caixa"])),
        ("Recebido Liquido Caixa (PAGO)", _fmt_csv_valor(rel["recebido_liquido_caixa"])),
        ("A Receber Pendente", _fmt_csv_valor(rel["a_receber_pendente"])),
        ("Qtd Vendas Pendentes", str(rel["qtd_vendas_pendentes"])),
        ("Total Compras de Estoque", _fmt_csv_valor(rel["total_compras_estoque"])),
        ("Total Despesas Operacionais", _fmt_csv_valor(rel["total_despesas_operacionais"])),
        ("Resultado Competencia", _fmt_csv_valor(rel["resultado_competencia"])),
        ("Resultado Caixa", _fmt_csv_valor(rel["resultado_caixa"])),
    ]
    for nome, valor in metricas:
        writer.writerow([nome, valor])

    writer.writerow([])
    writer.writerow(["DESPESAS POR CATEGORIA"])
    writer.writerow(["categoria", "qtd", "total"])
    for cat in rel["despesas_por_categoria"]:
        writer.writerow([cat["categoria"], str(cat["qtd"]), _fmt_csv_valor(cat["total_centavos"])])

    writer.writerow([])
    writer.writerow(["LANCAMENTOS DO MES"])
    writer.writerow(["tipo_lancamento", "data", "categoria_ou_canal", "descricao_ou_cliente", "status", "valor_bruto", "valor_liquido"])
    for v in rel["vendas_resumo"]:
        writer.writerow([
            "VENDA",
            v["data"],
            v["canal"],
            v["comprador"] or f"Venda #{v['id']}",
            v["status_pagamento"],
            _fmt_csv_valor(v["bruto_centavos"]),
            _fmt_csv_valor(v["liquido_centavos"]),
        ])
    for cp in rel["compras"]:
        desc = cp["descricao"] + (f" ({cp['colecao_nome']})" if cp.get("colecao_nome") else "")
        writer.writerow([
            "COMPRA_ESTOQUE",
            cp["data"],
            cp["tipo"],
            desc,
            "PAGO",
            _fmt_csv_valor(-int(cp["valor_total_centavos"])),
            _fmt_csv_valor(-int(cp["valor_total_centavos"])),
        ])
    for dp in rel["despesas"]:
        writer.writerow([
            "DESPESA",
            dp["data"],
            dp["categoria"],
            dp["descricao"],
            "PAGO",
            _fmt_csv_valor(-int(dp["valor_centavos"])),
            _fmt_csv_valor(-int(dp["valor_centavos"])),
        ])

    return buf.getvalue()
