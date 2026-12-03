"""Popula o banco com dados fictícios para demonstração.

    python seed_demo.py

Cria o usuário 'demo' (senha 'demo'), 30 produtos, vendas dos últimos dias
e alguns pré-datados. Todos os nomes e telefones são inventados.
"""
import random
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import app, db, Usuario, Produto, Venda, ItemVenda, PreDatado

PECAS = ["Vestido midi", "Blusa de linho", "Calça pantalona", "Saia plissada",
         "Cropped canelado", "Macacão", "Camisa social", "Short alfaiataria",
         "Jaqueta jeans", "Cardigã tricô"]
CORES = ["Preto", "Off-white", "Rosa", "Verde oliva", "Azul marinho", "Terracota"]
CLIENTES = ["Ana Souza", "Beatriz Lima", "Carla Mendes", "Daniela Rocha", "Elisa Prado"]
PAGAMENTOS = ["Dinheiro", "PIX", "Cartão de Débito", "Cartão de Crédito"]

random.seed(7)
with app.app_context():
    if not Usuario.query.filter_by(nome="demo").first():
        db.session.add(Usuario(nome="demo", senha=generate_password_hash("demo"), nivel="admin"))

    produtos = []
    for i in range(30):
        compra = random.choice([39.9, 49.9, 59.9, 79.9, 99.9])
        p = Produto(codigo=f"DEMO{i:04d}", nome=random.choice(PECAS), cor=random.choice(CORES),
                    valor_compra=compra, valor_venda=round(compra * random.uniform(1.8, 2.4), 2),
                    quantidade=random.randint(2, 15),
                    data_cadastro=datetime.now() - timedelta(days=random.randint(0, 40)))
        db.session.add(p)
        produtos.append(p)
    db.session.flush()

    for n in range(25):
        quando = datetime.now() - timedelta(days=random.randint(0, 20), hours=random.randint(0, 8))
        itens = random.sample(produtos, random.randint(1, 3))
        total = 0
        venda = Venda(numero_venda=f"VDDEMO{n:04d}", data_venda=quando, valor_total=0,
                      forma_pagamento=random.choice(PAGAMENTOS + ["Pré-Datado"]))
        db.session.add(venda)
        db.session.flush()
        for p in itens:
            desconto = random.choice([0, 0, 5, 10])
            db.session.add(ItemVenda(venda_id=venda.id, produto_id=p.id,
                                     valor_vendido=p.valor_venda, desconto=desconto))
            total += p.valor_venda - desconto
        venda.valor_total = round(total, 2)
        if venda.forma_pagamento == "Pré-Datado":
            db.session.add(PreDatado(venda_id=venda.id, nome_cliente=random.choice(CLIENTES),
                                     telefone="(00) 90000-0000", valor_total=venda.valor_total,
                                     data_pagamento=(quando + timedelta(days=random.randint(-5, 25))).date(),
                                     negociacoes="[]"))
    db.session.commit()
    print("Dados de demonstração criados. Entre com demo / demo.")
