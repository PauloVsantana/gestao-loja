# Gestão de loja para pequenas empresas

![Capa do projeto](docs/capa.png)

Sistema web para lojas pequenas (feito para uma boutique de roupas) controlarem **estoque, vendas, pré-datados e fechamento de caixa** sem planilha. Roda em um computador da loja, com login por usuário e registro de tudo o que cada um fez.

## Funcionalidades

- **Estoque:** cadastro com código gerado automaticamente, cor, custo, preço de venda e quantidade; entrada de novas unidades
- **Vendas:** busca por código, nome ou cor, vários itens por venda, desconto por item, baixa automática no estoque e bloqueio quando falta produto
- **Formas de pagamento:** dinheiro, PIX, débito, crédito e **pré-datado**
- **Pré-datados (fiado):** cliente, telefone e vencimento; marca como vencido sozinho, guarda o histórico de renegociações e registra o pagamento
- **Recibo em PDF** com itens, descontos, forma de pagamento e política de troca
- **Fechamento** diário, semanal ou mensal (admin): vendas, investimento em estoque, custo do que foi vendido e lucro real
- **Usuários e permissões:** perfis admin e usuário, com **log de atividades** (login, cadastro, venda, negociação)

## Como rodar

```bash
pip install -r requirements.txt
python seed_demo.py      # opcional: dados fictícios, login demo / demo
python app.py            # http://127.0.0.1:5000
```

Na primeira execução é criado o usuário `admin`. Defina a senha em `ADMIN_PASSWORD`; se não definir, uma senha aleatória aparece no terminal.

| Variável | Para quê |
|---|---|
| `LOJA_NOME` | Nome que aparece no sistema e no recibo (padrão: `Minha Boutique`) |
| `ADMIN_PASSWORD` | Senha do usuário `admin` criado na primeira execução |
| `SECRET_KEY` | Chave da sessão; sem ela, uma aleatória é gerada a cada início |
| `DATABASE_URL` | Banco do SQLAlchemy (padrão: SQLite em `instance/loja.db`) |
| `FLASK_DEBUG` | `1` para modo de desenvolvimento |

Para usar a marca da loja, substitua `static/logo.png`.

## Tecnologias

Python · Flask · Flask-SQLAlchemy · SQLite · ReportLab · HTML, CSS e JavaScript puro

## Autor

Paulo Vinicius Santana · [LinkedIn](https://www.linkedin.com/in/paulo-vinicius-santana)
