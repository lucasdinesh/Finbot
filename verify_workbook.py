from openpyxl import load_workbook

wb = load_workbook('Controle_Financas_Familiares.xlsx')
print('Sheets:', wb.sheetnames)
for name in wb.sheetnames:
    ws = wb[name]
    print(f'  {name}: {ws.max_row} rows x {ws.max_column} cols')
    if name == 'Lancamentos':
        print(f'    A2: {ws["A2"].value}')
        print(f'    J2: {ws["J2"].value}')
        print(f'    L2: {ws["L2"].value}')
    elif name == 'Painel':
        print(f'    B3: {ws["B3"].value}')
        print(f'    B6: {ws["B6"].value}')
    elif name == 'Orcamento':
        print(f'    D2: {ws["D2"].value}')
    elif name == 'Reembolsos':
        print(f'    F2: {ws["F2"].value}')
        print(f'    G2: {ws["G2"].value}')
        print(f'    H2: {ws["H2"].value}')
    elif name == 'Parcelas':
        print(f'    B2: {ws["B2"].value}')
        print(f'    I2: {ws["I2"].value}')

# Check charts
print('Charts in Painel:', len(wb["Painel"]._charts))
for i, chart in enumerate(wb["Painel"]._charts):
    print(f'  Chart {i}: {chart.title}')

# Check data validations
print('Data validations in Lancamentos:', len(wb["Lancamentos"].data_validations.dataValidation))
for dv in wb["Lancamentos"].data_validations.dataValidation:
    print(f'  {dv.sqref}: {dv.formula1}')

print('\nFile verification complete!')