# 💰 Financial Couple — Guia do Usuário

O **Financial Couple** é um bot de Telegram para registrar e acompanhar despesas do dia a dia. Ele ajuda você a saber para onde o dinheiro está indo, comparar meses, acompanhar orçamentos, organizar compras parceladas e planejar metas de economia.

O bot é focado no **controle de despesas**. Ele não movimenta dinheiro e, no momento, não faz controle de receitas ou saldo de conta.

> Cada pessoa acessa apenas os próprios lançamentos. Os dados ficam salvos no bot e continuam disponíveis entre uma conversa e outra. Para preservar a privacidade, use o bot em conversa privada.

---

## 🚀 Primeiros passos

1. Abra o bot no Telegram.
2. Envie `/start` ou `/inicio` para receber as boas-vindas.
3. Envie `/ajuda` a qualquer momento para ver a lista de comandos.

Durante qualquer conversa, você pode:

- digitar **`cancelar`** para sair da operação atual;
- enviar outro comando para interromper o fluxo e começar uma nova ação.

---

## 📋 Comandos disponíveis

| Comando | O que faz |
|---|---|
| `/inicio` ou `/start` | Mostra a mensagem de boas-vindas e os comandos |
| `/ajuda` | Mostra todos os comandos disponíveis |
| `/adicionar` | Registra uma nova despesa |
| `/listar` | Lista todas as suas despesas |
| `/buscar` | Busca despesas pelo nome |
| `/buscar_por_data` | Busca despesas em um período usando o calendário |
| `/editar` | Edita uma despesa existente |
| `/deletar` | Exclui uma despesa |
| `/resumo_mensal` | Mostra o resumo detalhado do mês atual |
| `/relatorio` | Compara o mês atual com o mês anterior |
| `/comparativo` | Mostra a variação de gastos por categoria entre os dois últimos meses |
| `/categorias` | Lista suas categorias e permite criar uma nova |
| `/definir_orcamento` | Define um orçamento mensal para uma categoria |
| `/orcamentos` | Mostra os orçamentos e quanto já foi gasto no mês |
| `/adicionar_recorrente` | Cadastra uma despesa que se repete todo mês |
| `/recorrentes` | Lista suas despesas recorrentes |
| `/remover_recorrente` | Remove uma despesa recorrente |
| `/adicionar_meta` | Cria uma meta de economia |
| `/metas` | Mostra suas metas e o progresso de cada uma |
| `/contribuir_meta` | Adiciona um valor a uma meta |

---

## ➕ Registrando despesas

Use `/adicionar`. O bot vai conduzir você passo a passo:

1. **Valor** — informe um número maior que zero (ex.: `45.90`).
2. **Nome** — um nome de até 50 caracteres (ex.: `Mercado`).
3. **Data** — use o formato `DD-MM-AAAA` ou digite `hoje`.
   - Datas futuras não são aceitas.
4. **Forma de pagamento** — escolha entre **Pix**, **Dinheiro** ou **Crédito**.
5. **Parcelas** — aparece apenas para pagamentos no crédito.
   - Escolha de 1 a 12 nos botões ou digite outro número, até 1.000.
6. **Categoria** — escolha uma categoria existente ou toque em **Outra** para criar uma nova na hora.

Ao final, o bot confirma o lançamento com nome, valor, data e, quando houver, o número de parcelas.

> 💡 Se a despesa fizer você ultrapassar o orçamento definido para aquela categoria, o bot envia um aviso logo após o registro.

### Compras parceladas

Compras no crédito podem ser divididas em parcelas. O valor é registrado como uma compra parcelada, e os relatórios mostram a parcela correspondente ao mês, além do progresso (por exemplo, `3/10`).

---

## 🔎 Consultando e organizando despesas

### Listar todas as despesas

Use `/listar` para ver todos os seus lançamentos, com identificação, valor, data e parcelas.

### Buscar pelo nome

Use `/buscar` e digite parte do nome da despesa. O bot mostra os lançamentos encontrados com:

- número de identificação (`#ID`);
- valor;
- data;
- parcelas;
- forma de pagamento.

### Buscar por período

Use `/buscar_por_data` e escolha no calendário:

1. a **data de início**;
2. a **data de fim**.

O bot mostra as despesas do período, o total gasto e permite navegar entre os meses no calendário. O intervalo máximo de consulta é de **6 meses**, e datas futuras não podem ser selecionadas.

### Editar uma despesa

Use `/editar`, informe o ID da despesa e escolha o que deseja alterar:

- valor;
- nome;
- data;
- parcelas;
- categoria;
- forma de pagamento.

Nos campos digitados, o bot mostra o valor atual. Digite o novo valor ou `ok` para manter o que já está lá.

### Excluir uma despesa

Use `/deletar`, informe o ID e confirme com `sim` ou `não`. A exclusão só acontece após a confirmação.

---

## 📊 Relatórios

### Resumo mensal — `/resumo_mensal`

Mostra o retrato do **mês atual**:

- total do mês;
- quantidade de despesas registradas;
- top 5 despesas;
- gastos por categoria.

Nas compras parceladas, o valor exibido no resumo é o da parcela, com o progresso (por exemplo, `3/10`).

### Relatório rápido — `/relatorio`

Compara o **mês atual** com o **mês anterior**:

- total e quantidade de despesas em cada mês;
- variação percentual (aumentou, diminuiu ou ficou igual);
- quantidade de compras parceladas no mês;
- top 3 categorias do mês atual.

### Comparativo — `/comparativo`

Mostra a evolução dos gastos **por categoria**, comparando o mês atual com o anterior. Cada categoria recebe uma indicação:

- `↑` gastou mais;
- `↓` gastou menos;
- `→` gastou o mesmo;
- `NOVO` apareceu apenas neste mês.

---

## 📂 Categorias

Use `/categorias` para ver suas categorias.

O bot já vem com categorias como **Alimentação**, **Transporte**, **Moradia**, **Saúde**, **Educação**, **Lazer**, **Vestuário**, **Assinaturas**, **Salário** e **Outros**.

Você também pode criar categorias personalizadas:

- pelo botão **➕ Nova Categoria** em `/categorias`;
- ou escolhendo **Outra** durante o cadastro de uma despesa.

Cada pessoa pode ter suas próprias categorias, além das categorias padrão compartilhadas.

---

## 💰 Orçamentos

Os orçamentos ajudam a definir um limite de gasto por categoria no mês.

### Definir um orçamento

Use `/definir_orcamento`, escolha a categoria e informe o valor mensal desejado. O orçamento vale para o **mês atual**.

Se já existir um orçamento para aquela categoria no mês, o novo valor substitui o anterior.

### Consultar os orçamentos

Use `/orcamentos` para ver, para cada categoria:

- quanto foi gasto;
- quanto era o orçamento;
- o percentual utilizado.

O cálculo considera o valor total das despesas lançadas no mês naquela categoria.

Quando um novo lançamento faz a categoria ultrapassar o orçamento, o bot avisa na hora.

---

## 🔄 Despesas recorrentes

Use despesas recorrentes para contas que se repetem todo mês, como aluguel, internet ou assinaturas.

### Cadastrar

Use `/adicionar_recorrente` e informe:

1. nome da despesa;
2. valor;
3. forma de pagamento;
4. categoria;
5. dia do vencimento (de 1 a 31).

O bot lança a despesa automaticamente **uma vez por mês**, com base no dia informado.

> 📌 Para garantir o lançamento em todos os meses, dias 29, 30 e 31 são registrados no dia 28.

O lançamento automático acontece no primeiro início do bot no mês. Se o bot ficar parado por um período, os lançamentos pendentes são gerados quando ele voltar a rodar.

### Listar e remover

- `/recorrentes` mostra as despesas recorrentes cadastradas;
- `/remover_recorrente` permite escolher uma para remover.

Remover uma recorrência **não apaga** os lançamentos já gerados nos meses anteriores.

---

## 🎯 Metas de economia

Use metas para planejar objetivos, como uma viagem, uma reserva de emergência ou a compra de algo importante.

### Criar uma meta

Use `/adicionar_meta` e informe:

1. nome da meta;
2. valor alvo;
3. prazo no formato `DD-MM-AAAA` ou `0` se não houver prazo.

### Acompanhar

Use `/metas` para ver:

- valor já acumulado;
- valor alvo;
- percentual concluído;
- prazo.

### Contribuir

Use `/contribuir_meta`, escolha a meta e informe o valor que deseja adicionar. O valor é somado ao progresso da meta.

> As metas são um controle separado. Contribuir para uma meta não cria nem altera despesas automaticamente.

---

## 💡 Dicas de uso

- Registre as despesas no mesmo dia para não esquecer os detalhes.
- Use nomes simples e consistentes, como `Mercado`, `Farmácia` ou `Uber`, para facilitar as buscas.
- Defina orçamentos apenas nas categorias que você realmente quer controlar.
- Cadastre como recorrentes as contas fixas do mês.
- Use `/comparativo` no início do mês para entender o que mudou em relação ao mês anterior.
- Consulte `/buscar_por_data` para fechar as contas de um período específico.

---

## 📏 Regras e limites

| Item | Regra |
|---|---|
| Moeda | Real brasileiro (R$) |
| Nome da despesa | Até 50 caracteres |
| Valor | Maior que zero |
| Data da despesa | `DD-MM-AAAA` ou `hoje`; sem datas futuras |
| Parcelas | De 1 a 1.000 (botões rápidos de 1 a 12) |
| Intervalo de consulta | Até 6 meses |
| Dia da despesa recorrente | De 1 a 31 (29 a 31 são lançados no dia 28) |
| Orçamento | Definido por categoria para o mês atual |
| Metas | Prazo opcional |

---

## ❓ Perguntas frequentes

**O bot controla receitas e saldo?**
Não. O foco atual é o registro e o acompanhamento de despesas.

**Como descubro o ID de uma despesa?**
O ID aparece em `/listar`, `/buscar` e `/buscar_por_data`, no formato `#12`.

**Posso mudar uma despesa já lançada?**
Sim. Use `/editar` para alterar valor, nome, data, parcelas, categoria ou forma de pagamento.

**Apaguei uma despesa por engano. Tem como recuperar?**
Não há recuperação de despesas excluídas. É preciso cadastrar novamente.

**O que acontece se eu ultrapassar o orçamento?**
O lançamento é salvo normalmente, mas o bot envia um aviso de que o orçamento da categoria foi ultrapassado.

**A despesa recorrente é lançada todos os meses?**
Sim, uma vez por mês, de forma automática, enquanto a recorrência estiver cadastrada.

**Meus dados ficam separados de outras pessoas?**
Sim. Cada usuário do Telegram acessa apenas os próprios lançamentos, categorias, orçamentos, recorrências e metas.

**O bot tem versão em outro idioma ou moeda?**
Não no momento. A interface e os valores são em português e em reais.

---

## 🔒 Privacidade

O bot usa os dados apenas para registrar e exibir suas informações financeiras dentro do próprio Telegram. Os lançamentos ficam armazenados no banco de dados do bot e não são compartilhados com outros usuários.

Como as respostas são enviadas no chat em que o comando foi feito, prefira usar o bot em **conversa privada**. Em grupos, outras pessoas podem ver os valores e relatórios exibidos.
