#!/usr/bin/env python3
"""
Create Advanced Family Finance Spreadsheet
Compatible with Excel and Google Sheets
"""

from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.chart import PieChart, BarChart, Reference
from openpyxl.chart.label import DataLabelList
from copy import copy
import datetime

wb = Workbook()

# ============================================================
# STYLE DEFINITIONS
# ============================================================
header_font = Font(bold=True, color="FFFFFF", size=11)
header_fill = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
subheader_fill = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
subheader_font = Font(bold=True, size=11)
currency_format = '#,##0.00'
pct_format = '0.0%'
date_format = 'DD/MM/YYYY'
thin_border = Border(
    left=Side(style='thin'), right=Side(style='thin'),
    top=Side(style='thin'), bottom=Side(style='thin')
)
center_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
left_align = Alignment(horizontal='left', vertical='center', wrap_text=True)

# Person color fills
fills = {
    'Eu': PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"),      # Green
    'Esposa': PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"),   # Red
    'Casal': PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid"),    # Yellow
    'Sogra': PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid"),    # Blue
}

status_fills = {
    'Pendente': PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"),
    'Parcial': PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid"),
    'Quitado': PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"),
}

card_fills = {
    'Caixa': PatternFill(start_color="F2DCDB", end_color="F2DCDB", fill_type="solid"),
    'Bradesco': PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid"),
    'Dinheiro': PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid"),
}

def style_header_row(ws, row, max_col):
    for col in range(1, max_col + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border

def style_data_cell(ws, row, col, fmt=None):
    cell = ws.cell(row=row, column=col)
    cell.border = thin_border
    cell.alignment = left_align if col <= 3 else center_align
    if fmt:
        cell.number_format = fmt

def auto_width(ws, min_width=10, max_width=40):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max(max_len + 2, min_width), max_width)

# ============================================================
# SHEET 1: LEIA-ME (Instructions)
# ============================================================
ws_readme = wb.active
ws_readme.title = "Leia-me"
ws_readme.sheet_properties.tabColor = "2F5496"

readme_content = [
    ["CONTROLE DE FINANÇAS FAMILIARES - INSTRUÇÕES", "", "", "", ""],
    ["", "", "", "", ""],
    ["VISÃO GERAL", "", "", "", ""],
    ["Esta planilha gerencia finanças pessoais e compartilhadas do casal,", "", "", "", ""],
    ["incluindo cartão de crédito compartilhado (você, esposa, sogra),", "", "", "", ""],
    ["orçamentos, parcelamentos e reembolsos.", "", "", "", ""],
    ["", "", "", "", ""],
    ["ABA: LANÇAMENTOS", "", "", "", ""],
    ["• Registre cada compra na linha seguinte à última preenchida", "", "", "", ""],
    ["• Data Compra: quando a compra foi feita", "", "", "", ""],
    ["• Descrição: nome do estabelecimento/item", "", "", "", ""],
    ["• Valor Total: valor integral da compra", "", "", "", ""],
    ["• Responsável: Eu / Esposa / Casal / Sogra (dropdown)", "", "", "", ""],
    ["• Categoria: classifique o gasto (dropdown)", "", "", "", ""],
    ["• Cartão: Caixa / Bradesco / Dinheiro (dropdown)", "", "", "", ""],
    ["• Tipo: À vista / Parcelado / Recorrente (dropdown)", "", "", "", ""],
    ["• Parcela Atual / Total Parcelas: preencha se Parcelado", "", "", "", ""],
    ["• Valor na Fatura: valor cobrado neste mês (para parcelados, é a parcela)", "", "", "", ""],
    ["• Mês Fatura: MM/AAAA da fatura onde o valor aparece (pode diferir da data da compra)", "", "", "", ""],
    ["• ID Compra: preenchido automaticamente (formato: AAAAMMDD-NNN)", "", "", "", ""],
    ["", "", "", "", ""],
    ["ABA: ORÇAMENTO", "", "", "", ""],
    ["• Defina limite mensal por pessoa (Eu, Esposa, Casal)", "", "", "", ""],
    ["• Não defina orçamento para Sogra (é reembolsável)", "", "", "", ""],
    ["• Gasto Real é calculado automaticamente dos Lançamentos", "", "", "", ""],
    ["", "", "", "", ""],
    ["ABA: REEMBOLSOS", "", "", "", ""],
    ["• Apenas compras da Sogra aparecem aqui (filtro automático)", "", "", "", ""],
    ["• Valor Devido = Valor na Fatura da compra", "", "", "", ""],
    ["• Valor Reembolsado: soma dos pagamentos recebidos (aba Recebimentos)", "", "", "", ""],
    ["• Saldo Devedor = Valor Devido - Valor Reembolsado", "", "", "", ""],
    ["• Status: Pendente / Parcial / Quitado (atualizado por fórmula)", "", "", "", ""],
    ["", "", "", "", ""],
    ["ABA: RECEBIMENTOS", "", "", "", ""],
    ["• Registre cada pagamento que a sogra fizer", "", "", "", ""],
    ["• Selecione o ID Compra correspondente", "", "", "", ""],
    ["• Valor Pago: valor do reembolso recebido", "", "", "", ""],
    ["", "", "", "", ""],
    ["ABA: PARCELAS", "", "", "", ""],
    ["• Apenas para compras do tipo 'Parcelado'", "", "", "", ""],
    ["• Valor Total da compra, Valor da Parcela, Total de Parcelas", "", "", "", ""],
    ["• Parcelas Restantes = Total - Parcela Atual + 1", "", "", "", ""],
    ["• Próxima Fatura: mês da próxima cobrança", "", "", "", ""],
    ["• Esta aba é apenas previsão; NÃO some ao total da fatura atual", "", "", "", ""],
    ["", "", "", "", ""],
    ["ABA: PAINEL", "", "", "", ""],
    ["• Resumo automático por mês e por responsável", "", "", "", ""],
    ["• Gráficos de distribuição e uso do orçamento", "", "", "", ""],
    ["• Filtros por mês na célula B2", "", "", "", ""],
    ["", "", "", "", ""],
    ["COMO IMPORTAR NO GOOGLE SHEETS", "", "", "", ""],
    ["1. Faça upload do .xlsx no Google Drive", "", "", "", ""],
    ["2. Clique com botão direito → Abrir com → Google Sheets", "", "", "", ""],
    ["3. Menu Arquivo → Importar → Substituir planilha atual", "", "", "", ""],
    ["4. Validações, formatação condicional e fórmulas funcionam", "", "", "", ""],
    ["5. Gráficos podem precisar recriação no Sheets", "", "", "", ""],
    ["", "", "", "", ""],
    ["REGRAS CONTÁBEIS IMPORTANTES", "", "", "", ""],
    ["✓ Fatura total = soma de TODOS (Eu + Esposa + Casal + Sogra)", "", "", "", ""],
    ["✓ Sogra NÃO entra no orçamento pessoal nem do casal", "", "", "", ""],
    ["✓ Compras da sogra ficam visíveis na fatura + aba Reembolsos", "", "", "", ""],
    ["✓ Use Mês Fatura (não Data Compra) para fechar o mês", "", "", "", ""],
    ["✓ Parcelas futuras são previsão; não somam à fatura atual", "", "", "", ""],
    ["✓ Reembolsos parciais permitidos; status atualiza sozinho", "", "", "", ""],
]

for i, row_data in enumerate(readme_content, 1):
    for j, val in enumerate(row_data, 1):
        ws_readme.cell(row=i, column=j, value=val)

# Style readme
ws_readme.cell(row=1, column=1).font = Font(bold=True, size=14, color="2F5496")
ws_readme.merge_cells('A1:E1')
for row in ws_readme.iter_rows(min_row=3, max_row=len(readme_content), max_col=1):
    for cell in row:
        if cell.value and cell.value.startswith(("ABA:", "VISÃO", "COMO", "REGRAS")):
            cell.font = Font(bold=True, size=11, color="2F5496")

auto_width(ws_readme, 12, 80)
ws_readme.column_dimensions['A'].width = 60
ws_readme.column_dimensions['B'].width = 20

# ============================================================
# SHEET 2: LANÇAMENTOS (Transactions)
# ============================================================
ws_lanc = wb.create_sheet("Lançamentos")
ws_lanc.sheet_properties.tabColor = "548235"

lanc_headers = [
    "Data Compra", "Descrição", "Valor Total", "Responsável",
    "Categoria", "Cartão", "Tipo", "Parcela Atual",
    "Total Parcelas", "Valor na Fatura", "Mês Fatura",
    "ID Compra", "Observações"
]

for col_idx, header in enumerate(lanc_headers, 1):
    ws_lanc.cell(row=1, column=col_idx, value=header)
style_header_row(ws_lanc, 1, len(lanc_headers))

# Freeze header
ws_lanc.freeze_panes = 'A2'

# Auto-filter
ws_lanc.auto_filter.ref = f"A1:{get_column_letter(len(lanc_headers))}1"

# Data validations
dv_responsavel = DataValidation(
    type="list", formula1='"Eu,Esposa,Casal,Sogra"',
    allow_blank=True, showDropDown=False
)
dv_responsavel.error = "Selecione um responsável válido"
dv_responsavel.errorTitle = "Responsável inválido"
ws_lanc.add_data_validation(dv_responsavel)
dv_responsavel.add(f'D2:D5000')

dv_categoria = DataValidation(
    type="list",
    formula1='"Alimentação,Transporte,Moradia,Saúde,Lazer,Compras,Serviços,Educação,Outros"',
    allow_blank=True, showDropDown=False
)
ws_lanc.add_data_validation(dv_categoria)
dv_categoria.add(f'E2:E5000')

dv_cartao = DataValidation(
    type="list", formula1='"Caixa,Bradesco,Dinheiro"',
    allow_blank=True, showDropDown=False
)
ws_lanc.add_data_validation(dv_cartao)
dv_cartao.add(f'F2:F5000')

dv_tipo = DataValidation(
    type="list", formula1='"À vista,Parcelado,Recorrente"',
    allow_blank=True, showDropDown=False
)
ws_lanc.add_data_validation(dv_tipo)
dv_tipo.add(f'G2:G5000')

dv_mes_fatura = DataValidation(
    type="list",
    formula1='"01/2026,02/2026,03/2026,04/2026,05/2026,06/2026,07/2026,08/2026,09/2026,10/2026,11/2026,12/2026,01/2027,02/2027,03/2027"',
    allow_blank=True, showDropDown=False
)
ws_lanc.add_data_validation(dv_mes_fatura)
dv_mes_fatura.add(f'K2:K5000')

# ID Compra formula: =IF(B2="","",TEXT(A2,"YYYYMMDD")&"-"&TEXT(ROW()-1,"000"))
for row in range(2, 5001):
    ws_lanc.cell(row=row, column=12).value = f'=IF(B{row}="","",TEXT(A{row},"YYYYMMDD")&"-"&TEXT(ROW()-1,"000"))'
    ws_lanc.cell(row=row, column=12).number_format = '@'
    # Valor na Fatura formula: if Parcelado then Valor Total/Total Parcelas else Valor Total
    ws_lanc.cell(row=row, column=10).value = f'=IF(G{row}="Parcelado",IF(I{row}>0,C{row}/I{row},C{row}),C{row})'
    ws_lanc.cell(row=row, column=10).number_format = currency_format
    ws_lanc.cell(row=row, column=3).number_format = currency_format
    # Data format
    ws_lanc.cell(row=row, column=1).number_format = date_format

# Conditional formatting for Responsável column
for person, fill in fills.items():
    ws_lanc.conditional_formatting.add(
        f'D2:D5000',
        FormulaRule(formula=[f'$D2="{person}"'], fill=fill)
    )

# Conditional formatting for Cartão column
for card, fill in card_fills.items():
    ws_lanc.conditional_formatting.add(
        f'F2:F5000',
        FormulaRule(formula=[f'$F2="{card}"'], fill=fill)
    )

# Conditional formatting for Status-like (Tipo)
ws_lanc.conditional_formatting.add(
    'G2:G5000',
    FormulaRule(formula=['$G2="Parcelado"'], fill=PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid"))
)

# Column widths
col_widths_lanc = [12, 35, 14, 12, 18, 12, 12, 12, 14, 16, 12, 18, 30]
for i, w in enumerate(col_widths_lanc, 1):
    ws_lanc.column_dimensions[get_column_letter(i)].width = w

# ============================================================
# SHEET 3: ORÇAMENTO (Budget)
# ============================================================
ws_orc = wb.create_sheet("Orçamento")
ws_orc.sheet_properties.tabColor = "BF8F00"

orc_headers = [
    "Mês", "Responsável", "Limite Mensal", "Gasto Real",
    "Saldo Restante", "% Utilizado", "Status Orçamento"
]

for col_idx, header in enumerate(orc_headers, 1):
    ws_orc.cell(row=1, column=col_idx, value=header)
style_header_row(ws_orc, 1, len(orc_headers))
ws_orc.freeze_panes = 'A2'
ws_orc.auto_filter.ref = f"A1:{get_column_letter(len(orc_headers))}1"

# Data validation for Responsável
dv_orc_resp = DataValidation(type="list", formula1='"Eu,Esposa,Casal"', allow_blank=True)
ws_orc.add_data_validation(dv_orc_resp)
dv_orc_resp.add('B2:B1000')

# Data validation for Mês
dv_orc_mes = DataValidation(type="list",
    formula1='"01/2026,02/2026,03/2026,04/2026,05/2026,06/2026,07/2026,08/2026,09/2026,10/2026,11/2026,12/2026,01/2027,02/2027,03/2027"',
    allow_blank=True)
ws_orc.add_data_validation(dv_orc_mes)
dv_orc_mes.add('A2:A1000')

# Formulas for rows 2-100
for row in range(2, 101):
    # Gasto Real: SUMIFS on Lançamentos where Responsável matches, Mês Fatura matches, and NOT Sogra
    ws_orc.cell(row=row, column=4).value = (
        f'=IF(A{row}="","",'
        f'SUMIFS(Lançamentos!J:J,Lançamentos!D:D,B{row},Lançamentos!K:K,A{row},Lançamentos!D:D,"<>Sogra"))'
    )
    ws_orc.cell(row=row, column=4).number_format = currency_format
    
    ws_orc.cell(row=row, column=3).number_format = currency_format
    
    # Saldo Restante
    ws_orc.cell(row=row, column=5).value = f'=IF(A{row}="","",C{row}-D{row})'
    ws_orc.cell(row=row, column=5).number_format = currency_format
    
    # % Utilizado
    ws_orc.cell(row=row, column=6).value = f'=IF(A{row}="","",IF(C{row}=0,0,D{row}/C{row}))'
    ws_orc.cell(row=row, column=6).number_format = pct_format
    
    # Status Orçamento
    ws_orc.cell(row=row, column=7).value = (
        f'=IF(A{row}="","",'
        f'IF(F{row}>=1,"🔴 Estourado",IF(F{row}>=0.8,"🟡 Atenção","🟢 OK"))'
    )

# Conditional formatting for % Utilizado
ws_orc.conditional_formatting.add(
    'F2:F100',
    CellIsRule(operator='greaterThanOrEqual', formula=['1'], fill=PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"))
)
ws_orc.conditional_formatting.add(
    'F2:F100',
    CellIsRule(operator='between', formula=['0.8', '0.99'], fill=PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid"))
)
ws_orc.conditional_formatting.add(
    'F2:F100',
    CellIsRule(operator='lessThan', formula=['0.8'], fill=PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"))
)

# Person color fills for Responsável
for person, fill in fills.items():
    if person != 'Sogra':
        ws_orc.conditional_formatting.add(
            f'B2:B100',
            FormulaRule(formula=[f'$B2="{person}"'], fill=fill)
        )

col_widths_orc = [12, 14, 16, 16, 16, 14, 20]
for i, w in enumerate(col_widths_orc, 1):
    ws_orc.column_dimensions[get_column_letter(i)].width = w

# ============================================================
# SHEET 4: REEMBOLSOS (Reimbursements)
# ============================================================
ws_reemb = wb.create_sheet("Reembolsos")
ws_reemb.sheet_properties.tabColor = "C00000"

reemb_headers = [
    "ID Compra", "Data Compra", "Descrição", "Mês Fatura",
    "Valor na Fatura", "Valor Devido", "Valor Reembolsado",
    "Saldo Devedor", "Status", "Último Pagamento", "Observações"
]

for col_idx, header in enumerate(reemb_headers, 1):
    ws_reemb.cell(row=1, column=col_idx, value=header)
style_header_row(ws_reemb, 1, len(reemb_headers))
ws_reemb.freeze_panes = 'A2'
ws_reemb.auto_filter.ref = f"A1:{get_column_letter(len(reemb_headers))}1"

# Formulas - only for Sogra purchases
for row in range(2, 501):
    # ID Compra - user enters or we can link
    ws_reemb.cell(row=row, column=1).number_format = '@'
    
    # Data Compra - VLOOKUP from Lançamentos
    ws_reemb.cell(row=row, column=2).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:A,13,FALSE),""))'
    )
    ws_reemb.cell(row=row, column=2).number_format = date_format
    
    # Descrição
    ws_reemb.cell(row=row, column=3).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:B,2,FALSE),""))'
    )
    
    # Mês Fatura
    ws_reemb.cell(row=row, column=4).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:K,11,FALSE),""))'
    )
    
    # Valor na Fatura
    ws_reemb.cell(row=row, column=5).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:J,10,FALSE),""))'
    )
    ws_reemb.cell(row=row, column=5).number_format = currency_format
    
    # Valor Devido = Valor na Fatura
    ws_reemb.cell(row=row, column=6).value = f'=IF(A{row}="","",E{row})'
    ws_reemb.cell(row=row, column=6).number_format = currency_format
    
    # Valor Reembolsado - SUMIF from Recebimentos
    ws_reemb.cell(row=row, column=7).value = (
        f'=IF(A{row}="","",'
        f'SUMIF(Recebimentos!B:B,A{row},Recebimentos!D:D))'
    )
    ws_reemb.cell(row=row, column=7).number_format = currency_format
    
    # Saldo Devedor
    ws_reemb.cell(row=row, column=8).value = f'=IF(A{row}="","",F{row}-G{row})'
    ws_reemb.cell(row=row, column=8).number_format = currency_format
    
    # Status
    ws_reemb.cell(row=row, column=9).value = (
        f'=IF(A{row}="","",'
        f'IF(G{row}=0,"Pendente",IF(G{row}>=F{row},"Quitado","Parcial"))'
    )
    
    # Último Pagamento - MAXIFS from Recebimentos
    ws_reemb.cell(row=row, column=10).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(MAXIFS(Recebimentos!A:A,Recebimentos!B:B,A{row}),""))'
    )
    ws_reemb.cell(row=row, column=10).number_format = date_format

# Conditional formatting for Status
for status, fill in status_fills.items():
    ws_reemb.conditional_formatting.add(
        f'I2:I500',
        FormulaRule(formula=[f'$I2="{status}"'], fill=fill)
    )

# Sogra fill for ID column (all rows are Sogra)
ws_reemb.conditional_formatting.add(
    'A2:A500',
    FormulaRule(formula=['$A2<>""'], fill=fills['Sogra'])
)

col_widths_reemb = [18, 12, 35, 12, 16, 16, 18, 16, 12, 16, 30]
for i, w in enumerate(col_widths_reemb, 1):
    ws_reemb.column_dimensions[get_column_letter(i)].width = w

# ============================================================
# SHEET 5: RECEBIMENTOS (Payments Received)
# ============================================================
ws_rec = wb.create_sheet("Recebimentos")
ws_rec.sheet_properties.tabColor = "548235"

rec_headers = [
    "Data Pagamento", "ID Compra", "Descrição (auto)", "Valor Pago", "Observações"
]

for col_idx, header in enumerate(rec_headers, 1):
    ws_rec.cell(row=1, column=col_idx, value=header)
style_header_row(ws_rec, 1, len(rec_headers))
ws_rec.freeze_panes = 'A2'
ws_rec.auto_filter.ref = f"A1:{get_column_letter(len(rec_headers))}1"

# Data validation for ID Compra - list from Reembolsos
dv_rec_id = DataValidation(
    type="list",
    formula1="Reembolsos!A2:A500",
    allow_blank=True, showDropDown=False
)
dv_rec_id.error = "Selecione um ID de compra válido da aba Reembolsos"
ws_rec.add_data_validation(dv_rec_id)
dv_rec_id.add('B2:B5000')

# Formulas
for row in range(2, 5001):
    ws_rec.cell(row=row, column=1).number_format = date_format
    ws_rec.cell(row=row, column=4).number_format = currency_format
    
    # Descrição auto from Reembolsos
    ws_rec.cell(row=row, column=3).value = (
        f'=IF(B{row}="","",'
        f'IFERROR(VLOOKUP(B{row},Reembolsos!A:C,3,FALSE),""))'
    )

col_widths_rec = [16, 18, 35, 16, 30]
for i, w in enumerate(col_widths_rec, 1):
    ws_rec.column_dimensions[get_column_letter(i)].width = w

# ============================================================
# SHEET 6: PARCELAS (Installments)
# ============================================================
ws_parc = wb.create_sheet("Parcelas")
ws_parc.sheet_properties.tabColor = "7030A0"

parc_headers = [
    "ID Compra", "Descrição", "Responsável", "Cartão",
    "Valor Total", "Valor da Parcela", "Total Parcelas",
    "Parcela Atual", "Parcelas Restantes", "Próxima Fatura",
    "Última Fatura", "Status", "Observações"
]

for col_idx, header in enumerate(parc_headers, 1):
    ws_parc.cell(row=1, column=col_idx, value=header)
style_header_row(ws_parc, 1, len(parc_headers))
ws_parc.freeze_panes = 'A2'
ws_parc.auto_filter.ref = f"A1:{get_column_letter(len(parc_headers))}1"

# Data validation for ID Compra (from Lançamentos where Tipo=Parcelado)
# We'll use a simple list reference
dv_parc_id = DataValidation(
    type="list",
    formula1="Lançamentos!L2:L5000",
    allow_blank=True, showDropDown=False
)
ws_parc.add_data_validation(dv_parc_id)
dv_parc_id.add('A2:A500')

for row in range(2, 501):
    # Auto-fill from Lançamentos based on ID Compra
    ws_parc.cell(row=row, column=1).number_format = '@'
    
    # Descrição
    ws_parc.cell(row=row, column=2).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:B,2,FALSE),""))'
    )
    
    # Responsável
    ws_parc.cell(row=row, column=3).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:D,4,FALSE),""))'
    )
    
    # Cartão
    ws_parc.cell(row=row, column=4).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:F,6,FALSE),""))'
    )
    
    # Valor Total
    ws_parc.cell(row=row, column=5).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:C,3,FALSE),""))'
    )
    ws_parc.cell(row=row, column=5).number_format = currency_format
    
    # Valor da Parcela
    ws_parc.cell(row=row, column=6).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:J,10,FALSE),""))'
    )
    ws_parc.cell(row=row, column=6).number_format = currency_format
    
    # Total Parcelas
    ws_parc.cell(row=row, column=7).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:I,9,FALSE),""))'
    )
    
    # Parcela Atual
    ws_parc.cell(row=row, column=8).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:H,8,FALSE),""))'
    )
    
    # Parcelas Restantes
    ws_parc.cell(row=row, column=9).value = f'=IF(A{row}="","",IF(G{row}>0,G{row}-H{row}+1,0))'
    
    # Próxima Fatura
    ws_parc.cell(row=row, column=10).value = (
        f'=IF(A{row}="","",'
        f'IFERROR(VLOOKUP(A{row},Lançamentos!L:K,11,FALSE),""))'
    )
    
    # Última Fatura - calculate from Mês Fatura + Parcelas Restantes - 1
    ws_parc.cell(row=row, column=11).value = (
        f'=IF(A{row}="","",'
        f'IF(I{row}>0,TEXT(DATEVALUE("01/"&J{row})+I{row}-1,"MM/YYYY"),""))'
    )
    
    # Status
    ws_parc.cell(row=row, column=12).value = f'=IF(A{row}="","",IF(I{row}=0,"Quitado","Em andamento"))'

# Conditional formatting
ws_parc.conditional_formatting.add(
    'L2:L500',
    FormulaRule(formula=['$L2="Quitado"'], fill=PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"))
)
ws_parc.conditional_formatting.add(
    'L2:L500',
    FormulaRule(formula=['$L2="Em andamento"'], fill=PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid"))
)

col_widths_parc = [18, 35, 12, 12, 16, 16, 14, 14, 16, 14, 14, 14, 30]
for i, w in enumerate(col_widths_parc, 1):
    ws_parc.column_dimensions[get_column_letter(i)].width = w

# ============================================================
# SHEET 7: PAINEL (Dashboard)
# ============================================================
ws_painel = wb.create_sheet("Painel")
ws_painel.sheet_properties.tabColor = "FF0000"

# Title
ws_painel.merge_cells('A1:H1')
ws_painel['A1'] = "PAINEL DE CONTROLE FINANCEIRO"
ws_painel['A1'].font = Font(bold=True, size=16, color="2F5496")
ws_painel['A1'].alignment = Alignment(horizontal='center')

# Month selector
ws_painel['A3'] = "Mês de Referência:"
ws_painel['A3'].font = Font(bold=True, size=11)
ws_painel['B3'] = "11/2026"  # Default to Novembro 2026
ws_painel['B3'].number_format = '@'
ws_painel['B3'].alignment = center_align
ws_painel['B3'].border = thin_border

# Data validation for month selector
dv_painel_mes = DataValidation(type="list",
    formula1='"01/2026,02/2026,03/2026,04/2026,05/2026,06/2026,07/2026,08/2026,09/2026,10/2026,11/2026,12/2026,01/2027,02/2027,03/2027"',
    allow_blank=True)
ws_painel.add_data_validation(dv_painel_mes)
dv_painel_mes.add('B3')

# Summary table
summary_headers = ["Responsável", "Gasto no Mês", "% do Total", "Orçamento", "Saldo", "% Orçamento", "Status"]
for col_idx, header in enumerate(summary_headers, 1):
    ws_painel.cell(row=5, column=col_idx, value=header)
style_header_row(ws_painel, 5, len(summary_headers))

responsaveis = ["Eu", "Esposa", "Casal", "Sogra", "TOTAL FATURA"]
for i, resp in enumerate(responsaveis):
    row = 6 + i
    ws_painel.cell(row=row, column=1, value=resp)
    ws_painel.cell(row=row, column=1).font = Font(bold=True)
    ws_painel.cell(row=row, column=1).border = thin_border
    ws_painel.cell(row=row, column=1).alignment = left_align
    
    if resp == "TOTAL FATURA":
        # Total fatura = sum of all Valor na Fatura for the month
        ws_painel.cell(row=row, column=2).value = (
            f'=SUMIF(Lançamentos!K:K,$B$3,Lançamentos!J:J)'
        )
        ws_painel.cell(row=row, column=3).value = '100%'
    else:
        # Gasto no mês per person
        ws_painel.cell(row=row, column=2).value = (
            f'=IF($B$3="","",SUMIFS(Lançamentos!J:J,Lançamentos!D:D,A{row},Lançamentos!K:K,$B$3))'
        )
        ws_painel.cell(row=row, column=3).value = (
            f'=IF(B{row}=0,0,B{row}/B11)'
        )
    
    ws_painel.cell(row=row, column=2).number_format = currency_format
    ws_painel.cell(row=row, column=3).number_format = pct_format
    ws_painel.cell(row=row, column=2).border = thin_border
    ws_painel.cell(row=row, column=3).border = thin_border
    ws_painel.cell(row=row, column=3).alignment = center_align
    
    # Orçamento (from Orçamento sheet)
    if resp != "Sogra" and resp != "TOTAL FATURA":
        ws_painel.cell(row=row, column=4).value = (
            f'=IFERROR(VLOOKUP($B$3&"|"&A{row},Orçamento!A:B&"|"&Orçamento!B:B,3,FALSE),"")'
        )
        # Simpler: SUMIFS on Orçamento
        ws_painel.cell(row=row, column=4).value = (
            f'=IFERROR(SUMIFS(Orçamento!C:C,Orçamento!A:A,$B$3,Orçamento!B:B,A{row}),"")'
        )
        ws_painel.cell(row=row, column=4).number_format = currency_format
        
        # Saldo
        ws_painel.cell(row=row, column=5).value = f'=IF(D{row}="","",D{row}-B{row})'
        ws_painel.cell(row=row, column=5).number_format = currency_format
        
        # % Orçamento
        ws_painel.cell(row=row, column=6).value = f'=IF(D{row}="","",IF(D{row}=0,0,B{row}/D{row}))'
        ws_painel.cell(row=row, column=6).number_format = pct_format
        
        # Status
        ws_painel.cell(row=row, column=7).value = (
            f'=IF(D{row}="","",IF(F{row}>=1,"🔴 Estourado",IF(F{row}>=0.8,"🟡 Atenção","🟢 OK")))'
        )
    else:
        for col in range(4, 8):
            ws_painel.cell(row=row, column=col, value="—")
            ws_painel.cell(row=row, column=col).alignment = center_align
    
    for col in range(4, 8):
        ws_painel.cell(row=row, column=col).border = thin_border
    
    # Person color fill
    if resp in fills:
        for col in range(1, 8):
            ws_painel.cell(row=row, column=col).fill = fills[resp]

# Total row styling
for col in range(1, 8):
    ws_painel.cell(row=11, column=col).font = Font(bold=True)
    ws_painel.cell(row=11, column=col).fill = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
    ws_painel.cell(row=11, column=col).font = Font(bold=True, color="FFFFFF")
    ws_painel.cell(row=11, column=col).alignment = center_align

# Credit Card Bill Section
ws_painel.merge_cells('A13:H13')
ws_painel['A13'] = "DETALHE DA FATURA DO CARTÃO"
ws_painel['A13'].font = Font(bold=True, size=14, color="2F5496")
ws_painel['A13'].alignment = Alignment(horizontal='center')

fatura_headers = ["Cartão", "Total Fatura", "Seu Gasto", "Gasto Esposa", "Gasto Casal", "Gasto Sogra", "% Sogra"]
for col_idx, header in enumerate(fatura_headers, 1):
    ws_painel.cell(row=14, column=col_idx, value=header)
style_header_row(ws_painel, 14, len(fatura_headers))

cartoes = ["Caixa", "Bradesco", "Dinheiro", "TOTAL"]
for i, cartao in enumerate(cartoes):
    row = 15 + i
    ws_painel.cell(row=row, column=1, value=cartao)
    ws_painel.cell(row=row, column=1).font = Font(bold=True)
    ws_painel.cell(row=row, column=1).border = thin_border
    ws_painel.cell(row=row, column=1).alignment = left_align
    
    if cartao == "TOTAL":
        ws_painel.cell(row=row, column=2).value = f'=SUM(B15:B17)'
        ws_painel.cell(row=row, column=3).value = f'=SUM(C15:C17)'
        ws_painel.cell(row=row, column=4).value = f'=SUM(D15:D17)'
        ws_painel.cell(row=row, column=5).value = f'=SUM(E15:E17)'
        ws_painel.cell(row=row, column=6).value = f'=SUM(F15:F17)'
        ws_painel.cell(row=row, column=7).value = f'=IF(B{row}=0,0,F{row}/B{row})'
    else:
        # Total fatura per card
        ws_painel.cell(row=row, column=2).value = (
            f'=SUMIFS(Lançamentos!J:J,Lançamentos!F:F,A{row},Lançamentos!K:K,$B$3)'
        )
        # Seu gasto
        ws_painel.cell(row=row, column=3).value = (
            f'=SUMIFS(Lançamentos!J:J,Lançamentos!F:F,A{row},Lançamentos!K:K,$B$3,Lançamentos!D:D,"Eu")'
        )
        # Gasto Esposa
        ws_painel.cell(row=row, column=4).value = (
            f'=SUMIFS(Lançamentos!J:J,Lançamentos!F:F,A{row},Lançamentos!K:K,$B$3,Lançamentos!D:D,"Esposa")'
        )
        # Gasto Casal
        ws_painel.cell(row=row, column=5).value = (
            f'=SUMIFS(Lançamentos!J:J,Lançamentos!F:F,A{row},Lançamentos!K:K,$B$3,Lançamentos!D:D,"Casal")'
        )
        # Gasto Sogra
        ws_painel.cell(row=row, column=6).value = (
            f'=SUMIFS(Lançamentos!J:J,Lançamentos!F:F,A{row},Lançamentos!K:K,$B$3,Lançamentos!D:D,"Sogra")'
        )
        # % Sogra
        ws_painel.cell(row=row, column=7).value = f'=IF(B{row}=0,0,F{row}/B{row})'
    
    for col in range(2, 8):
        ws_painel.cell(row=row, column=col).number_format = currency_format if col != 7 else pct_format
        ws_painel.cell(row=row, column=col).border = thin_border
        ws_painel.cell(row=row, column=col).alignment = center_align
    
    # Card color
    if cartao in card_fills:
        for col in range(1, 8):
            ws_painel.cell(row=row, column=col).fill = card_fills[cartao]

# Total row
for col in range(1, 8):
    ws_painel.cell(row=18, column=col).font = Font(bold=True)
    ws_painel.cell(row=18, column=col).fill = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
    ws_painel.cell(row=18, column=col).font = Font(bold=True, color="FFFFFF")

# Reimbursement Summary
ws_painel.merge_cells('A20:H20')
ws_painel['A20'] = "REEMBOLSOS PENDENTES (SOGRA)"
ws_painel['A20'].font = Font(bold=True, size=14, color="C00000")
ws_painel['A20'].alignment = Alignment(horizontal='center')

reemb_sum_headers = ["Total Devido", "Total Reembolsado", "Saldo a Receber", "Qtd Compras Pendentes", "Qtd Parciais", "Qtd Quitadas"]
for col_idx, header in enumerate(reemb_sum_headers, 1):
    ws_painel.cell(row=21, column=col_idx, value=header)
style_header_row(ws_painel, 21, len(reemb_sum_headers))

ws_painel.cell(row=22, column=1).value = '=SUMIF(Reembolsos!I:I,"Pendente",Reembolsos!F:F)+SUMIF(Reembolsos!I:I,"Parcial",Reembolsos!H:H)'
ws_painel.cell(row=22, column=1).number_format = currency_format
ws_painel.cell(row=22, column=2).value = '=SUMIF(Reembolsos!I:I,"Quitado",Reembolsos!F:F)+SUMIF(Reembolsos!I:I,"Parcial",Reembolsos!G:G)'
ws_painel.cell(row=22, column=2).number_format = currency_format
ws_painel.cell(row=22, column=3).value = '=B22-C22'
ws_painel.cell(row=22, column=3).number_format = currency_format
ws_painel.cell(row=22, column=4).value = '=COUNTIF(Reembolsos!I:I,"Pendente")'
ws_painel.cell(row=22, column=5).value = '=COUNTIF(Reembolsos!I:I,"Parcial")'
ws_painel.cell(row=22, column=6).value = '=COUNTIF(Reembolsos!I:I,"Quitado")'

for col in range(1, 7):
    ws_painel.cell(row=22, column=col).border = thin_border
    ws_painel.cell(row=22, column=col).alignment = center_align
    ws_painel.cell(row=22, column=col).fill = fills['Sogra']

# Upcoming Installments
ws_painel.merge_cells('A24:H24')
ws_painel['A24'] = "PRÓXIMOS COMPROMISSOS (PARCELAS FUTURAS)"
ws_painel['A24'].font = Font(bold=True, size=14, color="7030A0")
ws_painel['A24'].alignment = Alignment(horizontal='center')

parc_sum_headers = ["Mês", "Total Parcelas a Vencer", "Seu Compromisso", "Compromisso Esposa", "Compromisso Casal"]
for col_idx, header in enumerate(parc_sum_headers, 1):
    ws_painel.cell(row=25, column=col_idx, value=header)
style_header_row(ws_painel, 25, len(parc_sum_headers))

# Next 6 months
for i in range(6):
    row = 26 + i
    mes_ref = f'=TEXT(EDATE(DATEVALUE("01/"&$B$3),{i}),"MM/YYYY")'
    ws_painel.cell(row=row, column=1).value = mes_ref
    ws_painel.cell(row=row, column=1).number_format = '@'
    ws_painel.cell(row=row, column=1).alignment = center_align
    
    # Total parcelas - SUMIFS on Parcelas where Próxima Fatura = mes_ref
    ws_painel.cell(row=row, column=2).value = (
        f'=IFERROR(SUMIFS(Parcelas!F:F,Parcelas!J:J,A{row}),0)'
    )
    ws_painel.cell(row=row, column=2).number_format = currency_format
    
    # Seu compromisso
    ws_painel.cell(row=row, column=3).value = (
        f'=IFERROR(SUMIFS(Parcelas!F:F,Parcelas!J:J,A{row},Parcelas!C:C,"Eu"),0)'
    )
    ws_painel.cell(row=row, column=3).number_format = currency_format
    
    # Compromisso Esposa
    ws_painel.cell(row=row, column=4).value = (
        f'=IFERROR(SUMIFS(Parcelas!F:F,Parcelas!J:J,A{row},Parcelas!C:C,"Esposa"),0)'
    )
    ws_painel.cell(row=row, column=4).number_format = currency_format
    
    # Compromisso Casal
    ws_painel.cell(row=row, column=5).value = (
        f'=IFERROR(SUMIFS(Parcelas!F:F,Parcelas!J:J,A{row},Parcelas!C:C,"Casal"),0)'
    )
    ws_painel.cell(row=row, column=5).number_format = currency_format
    
    for col in range(1, 6):
        ws_painel.cell(row=row, column=col).border = thin_border
        ws_painel.cell(row=row, column=col).alignment = center_align

# CHARTS
# Pie chart: Spending by person (row 6-10)
pie_chart = PieChart()
pie_chart.title = "Distribuição de Gastos por Responsável"
pie_chart.style = 10
data = Reference(ws_painel, min_col=2, min_row=5, max_row=10, max_col=2)
cats = Reference(ws_painel, min_col=1, min_row=6, max_row=10)
pie_chart.add_data(data, titles_from_data=True)
pie_chart.set_categories(cats)
pie_chart.dataLabels = DataLabelList()
pie_chart.dataLabels.showPercent = True
pie_chart.dataLabels.showVal = True
pie_chart.width = 20
pie_chart.height = 15
ws_painel.add_chart(pie_chart, "J3")

# Bar chart: Budget usage (row 6-9)
bar_chart = BarChart()
bar_chart.type = "col"
bar_chart.style = 10
bar_chart.title = "Uso do Orçamento por Responsável"
bar_chart.y_axis.title = "Percentual"
bar_chart.x_axis.title = "Responsável"
bar_chart.width = 20
bar_chart.height = 15
data_bar = Reference(ws_painel, min_col=6, min_row=5, max_row=9, max_col=6)
cats_bar = Reference(ws_painel, min_col=1, min_row=6, max_row=9)
bar_chart.add_data(data_bar, titles_from_data=True)
bar_chart.set_categories(cats_bar)
bar_chart.dataLabels = DataLabelList()
bar_chart.dataLabels.showVal = True
ws_painel.add_chart(bar_chart, "J20")

# Column widths for Painel
col_widths_painel = [18, 18, 14, 18, 18, 14, 20, 12]
for i, w in enumerate(col_widths_painel, 1):
    ws_painel.column_dimensions[get_column_letter(i)].width = w

# ============================================================
# SHEET 8: CONFIG (Hidden helper sheet for lists)
# ============================================================
ws_config = wb.create_sheet("Config")
ws_config.sheet_state = 'hidden'

config_data = {
    'A1': 'Responsáveis', 'A2': 'Eu', 'A3': 'Esposa', 'A4': 'Casal', 'A5': 'Sogra',
    'B1': 'Categorias', 'B2': 'Alimentação', 'B3': 'Transporte', 'B4': 'Moradia', 'B5': 'Saúde',
    'B6': 'Lazer', 'B7': 'Compras', 'B8': 'Serviços', 'B9': 'Educação', 'B10': 'Outros',
    'C1': 'Cartões', 'C2': 'Caixa', 'C3': 'Bradesco', 'C4': 'Dinheiro',
    'D1': 'Tipos', 'D2': 'À vista', 'D3': 'Parcelado', 'D4': 'Recorrente',
    'E1': 'Meses', 'E2': '01/2026', 'E3': '02/2026', 'E4': '03/2026', 'E5': '04/2026',
    'E6': '05/2026', 'E7': '06/2026', 'E8': '07/2026', 'E9': '08/2026', 'E10': '09/2026',
    'E11': '10/2026', 'E12': '11/2026', 'E13': '12/2026', 'E14': '01/2027', 'E15': '02/2027', 'E16': '03/2027',
}

for cell, val in config_data.items():
    ws_config[cell] = val

# ============================================================
# SAMPLE DATA (Novembro 26 example from HTML)
# ============================================================
# We'll add some sample rows to Lançamentos based on the HTML data
sample_data = [
    # (Data Compra, Descrição, Valor Total, Responsável, Categoria, Cartão, Tipo, Parcela Atual, Total Parcelas, Mês Fatura, Obs)
    ("28/03/2026", "Armários Cozinha - Bassonelli", 408.37, "Casal", "Moradia", "Caixa", "Parcelado", 8, 12, "11/2026", "08/12"),
    ("15/03/2026", "Santini/Óticas São José", 123.20, "Eu", "Saúde", "Caixa", "Parcelado", 3, 10, "11/2026", ""),
    ("08/05/2026", "Móvel Banheiro", 68.43, "Casal", "Moradia", "Caixa", "Parcelado", 6, 9, "11/2026", ""),
    ("08/05/2026", "Parafusadeira ML", 33.98, "Eu", "Compras", "Caixa", "Parcelado", 5, 5, "11/2026", "05/05"),
    ("15/03/2026", "Lojas Taqi", 21.46, "Eu", "Compras", "Caixa", "Parcelado", 8, 10, "11/2026", "08/10"),
    ("08/05/2026", "Compra sem descrição", 15.33, "Esposa", "Outros", "Caixa", "Parcelado", 5, 5, "11/2026", "05/05"),
    ("08/06/2026", "Shopee", 14.86, "Eu", "Compras", "Caixa", "Parcelado", 5, 6, "11/2026", "05/06"),
    ("15/10/2026", "Decatlhon", 50.00, "Casal", "Lazer", "Caixa", "Parcelado", 4, 4, "11/2026", ""),
    ("15/03/2026", "Fotos Formatura", 90.00, "Casal", "Outros", "Caixa", "Parcelado", 3, 5, "11/2026", ""),
    ("18/04/2026", "Vittude", 86.00, "Eu", "Saúde", "Caixa", "Parcelado", 3, 4, "11/2026", ""),
    ("18/04/2026", "Finpet", 86.00, "Sogra", "Outros", "Caixa", "Parcelado", 3, 4, "11/2026", ""),
    ("02/08/2026", "Clube Wevets - Minha Parte", 314.70, "Eu", "Lazer", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("01/11/2026", "Melimais", 19.90, "Sogra", "Outros", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("10/10/2026", "Revisão Carro", 372.67, "Casal", "Transporte", "Caixa", "Parcelado", 2, 3, "11/2026", ""),
    ("15/10/2026", "Seguro Carro", 224.00, "Casal", "Transporte", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("02/10/2026", "Show Menos é Mais", 65.71, "Eu", "Lazer", "Caixa", "Parcelado", 2, 6, "11/2026", ""),
    ("02/10/2026", "Mercado Livre/Coisas Carro", 224.00, "Casal", "Transporte", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("03/10/2026", "Sim Poa Ipiranga", 261.12, "Eu", "Transporte", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("03/10/2026", "Marino Autopeças", 55.00, "Eu", "Transporte", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("03/10/2026", "Churrascaria Santana", 177.00, "Casal", "Alimentação", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("06/10/2026", "AliExpress", 33.99, "Sogra", "Compras", "Caixa", "Parcelado", 1, 4, "11/2026", ""),
    ("08/10/2026", "Mercado Livre", 34.58, "Sogra", "Compras", "Caixa", "Parcelado", 1, 6, "11/2026", ""),
    ("04/10/2026", "Mercado Livre", 33.26, "Sogra", "Compras", "Caixa", "Parcelado", 1, 4, "11/2026", ""),
    ("04/10/2026", "Mercado Livre", 11.26, "Sogra", "Compras", "Caixa", "Parcelado", 1, 4, "11/2026", ""),
    ("08/10/2026", "Mercado Medianeira", 19.80, "Sogra", "Alimentação", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("07/10/2026", "Zaffari", 9.31, "Sogra", "Alimentação", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("07/10/2026", "Banca do Sabiá", 42.00, "Sogra", "Alimentação", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("07/10/2026", "Feira", 4.50, "Sogra", "Alimentação", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("13/10/2026", "Coisas pro Lucca", 91.96, "Sogra", "Compras", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("15/10/2026", "Spoiler", 100.00, "Sogra", "Outros", "Caixa", "À vista", 1, 1, "11/2026", ""),
    ("12/10/2026", "Zaffari", 46.23, "Sogra", "Alimentação", "Caixa", "À vista", 1, 1, "11/2026", ""),
    # Bradesco samples
    ("08/05/2026", "Mesa", 52.36, "Eu", "Moradia", "Bradesco", "Parcelado", 10, 12, "11/2026", "10/12"),
]

for i, (data_c, desc, val, resp, cat, cart, tipo, parc_atual, total_parc, mes_fat, obs) in enumerate(sample_data):
    row = 2 + i
    ws_lanc.cell(row=row, column=1, value=datetime.datetime.strptime(data_c, "%d/%m/%Y").date())
    ws_lanc.cell(row=row, column=1).number_format = date_format
    ws_lanc.cell(row=row, column=2, value=desc)
    ws_lanc.cell(row=row, column=3, value=val)
    ws_lanc.cell(row=row, column=3).number_format = currency_format
    ws_lanc.cell(row=row, column=4, value=resp)
    ws_lanc.cell(row=row, column=5, value=cat)
    ws_lanc.cell(row=row, column=6, value=cart)
    ws_lanc.cell(row=row, column=7, value=tipo)
    ws_lanc.cell(row=row, column=8, value=parc_atual)
    ws_lanc.cell(row=row, column=9, value=total_parc)
    ws_lanc.cell(row=row, column=10, value=val if tipo != "Parcelado" or total_parc == 0 else round(val / total_parc, 2))
    ws_lanc.cell(row=row, column=10).number_format = currency_format
    ws_lanc.cell(row=row, column=11, value=mes_fat)
    ws_lanc.cell(row=row, column=12).value = f'{data_c.replace("/","")[:8]}-{str(i+1).zfill(3)}'
    ws_lanc.cell(row=row, column=12).number_format = '@'
    ws_lanc.cell(row=row, column=13, value=obs)

# Add sample budget data for November 2026
sample_budget = [
    ("11/2026", "Eu", 1500.00),
    ("11/2026", "Esposa", 1500.00),
    ("11/2026", "Casal", 2000.00),
]
for i, (mes, resp, limite) in enumerate(sample_budget):
    row = 2 + i
    ws_orc.cell(row=row, column=1, value=mes)
    ws_orc.cell(row=row, column=2, value=resp)
    ws_orc.cell(row=row, column=3, value=limite)
    ws_orc.cell(row=row, column=3).number_format = currency_format

# Add sample installments for parcelados
parcelados = [d for d in sample_data if d[6] == "Parcelado"]
for i, (data_c, desc, val, resp, cat, cart, tipo, parc_atual, total_parc, mes_fat, obs) in enumerate(parcelados):
    row = 2 + i
    ws_parc.cell(row=row, column=1, value=f'{data_c.replace("/","")[:8]}-{str(i+1).zfill(3)}')
    ws_parc.cell(row=row, column=1).number_format = '@'
    ws_parc.cell(row=row, column=2, value=desc)
    ws_parc.cell(row=row, column=3, value=resp)
    ws_parc.cell(row=row, column=4, value=cart)
    ws_parc.cell(row=row, column=5, value=val)
    ws_parc.cell(row=row, column=5).number_format = currency_format
    ws_parc.cell(row=row, column=6, value=round(val/total_parc, 2))
    ws_parc.cell(row=row, column=6).number_format = currency_format
    ws_parc.cell(row=row, column=7, value=total_parc)
    ws_parc.cell(row=row, column=8, value=parc_atual)
    ws_parc.cell(row=row, column=13, value=obs)

# Add sample reimbursements for Sogra purchases
sogra_purchases = [d for d in sample_data if d[3] == "Sogra"]
for i, (data_c, desc, val, resp, cat, cart, tipo, parc_atual, total_parc, mes_fat, obs) in enumerate(sogra_purchases):
    row = 2 + i
    id_compra = f'{data_c.replace("/","")[:8]}-{str(sample_data.index((data_c, desc, val, resp, cat, cart, tipo, parc_atual, total_parc, mes_fat, obs))+1).zfill(3)}'
    ws_reemb.cell(row=row, column=1, value=id_compra)
    ws_reemb.cell(row=row, column=1).number_format = '@'

# ============================================================
# PRINT SETTINGS
# ============================================================
for ws in [ws_lanc, ws_orc, ws_reemb, ws_rec, ws_parc, ws_painel]:
    ws.sheet_view.showGridLines = True

# ============================================================
# SAVE
# ============================================================
output_path = r"C:\Users\lucas\Projects\FinancialCouple\Controle_Financas_Familiares.xlsx"
wb.save(output_path)
print(f"Workbook saved to: {output_path}")
print(f"Sheets: {wb.sheetnames}")