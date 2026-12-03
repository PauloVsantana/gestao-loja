from flask import Flask, render_template, request, jsonify, send_file, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import uuid
import io
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import os
import secrets

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///loja.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
LOJA_NOME = os.environ.get('LOJA_NOME', 'Minha Boutique')
db = SQLAlchemy(app)


@app.context_processor
def nome_da_loja():
    return {'loja_nome': LOJA_NOME}

class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    senha = db.Column(db.String(200), nullable=False)
    nivel = db.Column(db.String(20), nullable=False)  # admin ou usuario
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'nome': self.nome,
            'nivel': self.nivel,
            'data_criacao': self.data_criacao.strftime('%d/%m/%Y %H:%M')
        }

class LogAtividade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    acao = db.Column(db.String(200), nullable=False)
    detalhes = db.Column(db.Text)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    
    usuario = db.relationship('Usuario', backref='atividades')
    
    def to_dict(self):
        return {
            'id': self.id,
            'usuario': self.usuario.nome if self.usuario else 'Sistema',
            'acao': self.acao,
            'detalhes': self.detalhes,
            'data_hora': self.data_hora.strftime('%d/%m/%Y %H:%M:%S')
        }

# Modelos do Banco de Dados
class Produto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(20), unique=True, nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    cor = db.Column(db.String(50), nullable=False)
    valor_compra = db.Column(db.Float, nullable=False)
    valor_venda = db.Column(db.Float, nullable=False)
    quantidade = db.Column(db.Integer, default=0)  # Controle de estoque
    data_cadastro = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'codigo': self.codigo,
            'nome': self.nome,
            'cor': self.cor,
            'valor_compra': self.valor_compra,
            'valor_venda': self.valor_venda,
            'quantidade': self.quantidade,
            'data_cadastro': self.data_cadastro.strftime('%d/%m/%Y')
        }

class Venda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    numero_venda = db.Column(db.String(20), unique=True, nullable=False)
    data_venda = db.Column(db.DateTime, default=datetime.utcnow)
    valor_total = db.Column(db.Float, nullable=False)
    forma_pagamento = db.Column(db.String(50), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    
    usuario = db.relationship('Usuario', backref='vendas')
    
    def to_dict(self):
        return {
            'id': self.id,
            'numero_venda': self.numero_venda,
            'data_venda': self.data_venda.strftime('%d/%m/%Y %H:%M'),
            'valor_total': self.valor_total,
            'forma_pagamento': self.forma_pagamento
        }

class ItemVenda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    venda_id = db.Column(db.Integer, db.ForeignKey('venda.id'), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey('produto.id'), nullable=False)
    valor_vendido = db.Column(db.Float, nullable=False)
    desconto = db.Column(db.Float, default=0.0)
    quantidade = db.Column(db.Integer, default=1)  # Quantidade vendida
    
    venda = db.relationship('Venda', backref='itens')
    produto = db.relationship('Produto', backref='vendas')

class PreDatado(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    venda_id = db.Column(db.Integer, db.ForeignKey('venda.id'), nullable=False)
    nome_cliente = db.Column(db.String(200), nullable=False)
    telefone = db.Column(db.String(20), nullable=False)
    data_pagamento = db.Column(db.Date, nullable=False)
    valor_total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pendente')  # pendente, vencido, pago
    negociacoes = db.Column(db.Text)  # JSON com histórico de negociações
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)
    
    venda = db.relationship('Venda', backref='pre_datado')
    
    def to_dict(self):
        hoje = datetime.now().date()
        atrasado = self.data_pagamento < hoje and self.status != 'pago'
        return {
            'id': self.id,
            'venda_id': self.venda_id,
            'nome_cliente': self.nome_cliente,
            'telefone': self.telefone,
            'data_pagamento': self.data_pagamento.strftime('%d/%m/%Y'),
            'valor_total': self.valor_total,
            'status': self.status,
            'negociacoes': self.negociacoes,
            'atrasado': atrasado,
            'data_criacao': self.data_criacao.strftime('%d/%m/%Y %H:%M')
        }

def registrar_atividade(acao, detalhes=''):
    usuario_id = session.get('usuario_id')
    log = LogAtividade(
        usuario_id=usuario_id,
        acao=acao,
        detalhes=detalhes
    )
    db.session.add(log)
    db.session.commit()

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'usuario_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'usuario_id' not in session:
            return redirect(url_for('login'))
        usuario = Usuario.query.get(session['usuario_id'])
        if not usuario or usuario.nivel != 'admin':
            return jsonify({'error': 'Acesso negado'}), 403
        return f(*args, **kwargs)
    return decorated_function

with app.app_context():
    db.create_all()
    # Criar usuário admin se não existir
    if not Usuario.query.filter_by(nivel='admin').first():
        senha_admin = os.environ.get('ADMIN_PASSWORD') or secrets.token_urlsafe(9)
        admin = Usuario(
            nome='admin',
            senha=generate_password_hash(senha_admin),
            nivel='admin'
        )
        db.session.add(admin)
        db.session.commit()
        if not os.environ.get('ADMIN_PASSWORD'):
            print(f"Usuário 'admin' criado com a senha: {senha_admin}")

@app.route('/')
def index():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    return render_template('index.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    usuario = Usuario.query.filter_by(nome=data['nome']).first()
    
    if usuario and check_password_hash(usuario.senha, data['senha']):
        session['usuario_id'] = usuario.id
        session['usuario_nome'] = usuario.nome
        session['usuario_nivel'] = usuario.nivel
        
        registrar_atividade('Login', f'Usuário {usuario.nome} fez login')
        
        return jsonify({
            'success': True,
            'usuario': usuario.to_dict()
        })
    
    return jsonify({'success': False, 'message': 'Credenciais inválidas'}), 401

@app.route('/api/logout', methods=['POST'])
def api_logout():
    usuario_nome = session.get('usuario_nome', 'Desconhecido')
    registrar_atividade('Logout', f'Usuário {usuario_nome} fez logout')
    session.clear()
    return jsonify({'success': True})

@app.route('/api/session')
def api_session():
    if 'usuario_id' in session:
        return jsonify({
            'logged_in': True,
            'usuario_id': session['usuario_id'],
            'usuario_nome': session['usuario_nome'],
            'usuario_nivel': session['usuario_nivel']
        })
    return jsonify({'logged_in': False})

@app.route('/api/usuarios', methods=['GET'])
@admin_required
def listar_usuarios():
    usuarios = Usuario.query.all()
    return jsonify([u.to_dict() for u in usuarios])

@app.route('/api/usuarios', methods=['POST'])
@admin_required
def criar_usuario():
    data = request.json
    
    # Verificar se usuário já existe
    if Usuario.query.filter_by(nome=data['nome']).first():
        return jsonify({'success': False, 'message': 'Usuário já existe'}), 400
    
    usuario = Usuario(
        nome=data['nome'],
        senha=generate_password_hash(data['senha']),
        nivel=data['nivel']
    )
    
    db.session.add(usuario)
    db.session.commit()
    
    registrar_atividade('Criar Usuário', f'Novo usuário criado: {usuario.nome} ({usuario.nivel})')
    
    return jsonify({'success': True, 'usuario': usuario.to_dict()})

@app.route('/api/logs', methods=['GET'])
@admin_required
def listar_logs():
    logs = LogAtividade.query.order_by(LogAtividade.data_hora.desc()).limit(100).all()
    return jsonify([log.to_dict() for log in logs])

# Rotas de produtos
@app.route('/api/produtos', methods=['GET'])
@login_required
def listar_produtos():
    produtos = Produto.query.all()
    return jsonify([p.to_dict() for p in produtos])

@app.route('/api/produtos', methods=['POST'])
@login_required
def adicionar_produto():
    data = request.json
    
    # Gerar código único
    codigo = str(uuid.uuid4())[:8].upper()
    
    produto = Produto(
        codigo=codigo,
        nome=data['nome'],
        cor=data['cor'],
        valor_compra=float(data['valor_compra']),
        valor_venda=float(data['valor_venda']),
        quantidade=int(data.get('quantidade', 0))
    )
    
    db.session.add(produto)
    db.session.commit()
    
    registrar_atividade('Cadastro de Produto', f'Produto cadastrado: {produto.nome} (Código: {produto.codigo}, Quantidade: {produto.quantidade})')
    
    return jsonify({'success': True, 'produto': produto.to_dict()})

@app.route('/api/produtos/buscar', methods=['GET'])
@login_required
def buscar_produtos():
    termo = request.args.get('termo', '')
    
    produtos = Produto.query.filter(
        db.or_(
            Produto.codigo.ilike(f'%{termo}%'),
            Produto.nome.ilike(f'%{termo}%'),
            Produto.cor.ilike(f'%{termo}%')
        )
    ).all()
    
    return jsonify([p.to_dict() for p in produtos])

@app.route('/api/vendas', methods=['GET'])
@login_required
def listar_vendas():
    hoje = datetime.now().date()
    vendas_hoje = Venda.query.filter(
        db.func.date(Venda.data_venda) == hoje
    ).order_by(Venda.data_venda.desc()).all()
    
    vendas_list = []
    for venda in vendas_hoje:
        venda_dict = venda.to_dict()
        # Adicionar itens da venda
        venda_dict['itens'] = []
        for item in venda.itens:
            produto = Produto.query.get(item.produto_id)
            if produto:
                venda_dict['itens'].append({
                    'produto_nome': produto.nome,
                    'produto_cor': produto.cor,
                    'quantidade': item.quantidade,
                    'valor_vendido': item.valor_vendido,
                    'desconto': item.desconto
                })
        vendas_list.append(venda_dict)
    
    return jsonify(vendas_list)

@app.route('/api/vendas', methods=['POST'])
@login_required
def criar_venda():
    data = request.json
    
    for item in data['itens']:
        produto = Produto.query.get(item['produto_id'])
        if not produto:
            return jsonify({'success': False, 'message': f'Produto não encontrado'}), 400
        
        quantidade = item.get('quantidade', 1)
        if produto.quantidade < quantidade:
            return jsonify({'success': False, 'message': f'Estoque insuficiente para {produto.nome}. Disponível: {produto.quantidade}'}), 400
    
    # Gerar número da venda
    numero_venda = f"VD{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    venda = Venda(
        numero_venda=numero_venda,
        valor_total=float(data['valor_total']),
        forma_pagamento=data['forma_pagamento'],
        usuario_id=session['usuario_id']
    )
    
    db.session.add(venda)
    db.session.flush()
    
    produtos_vendidos = []
    for item in data['itens']:
        quantidade = item.get('quantidade', 1)
        
        item_venda = ItemVenda(
            venda_id=venda.id,
            produto_id=item['produto_id'],
            valor_vendido=float(item['valor_vendido']),
            desconto=float(item.get('desconto', 0)),
            quantidade=quantidade
        )
        db.session.add(item_venda)
        
        # Abater do estoque
        produto = Produto.query.get(item['produto_id'])
        if produto:
            produto.quantidade -= quantidade
            produtos_vendidos.append(f"{produto.nome} (x{quantidade})")
    
    db.session.commit()
    
    registrar_atividade('Venda Realizada', f'Venda {numero_venda} - Total: R$ {venda.valor_total:.2f} - Produtos: {", ".join(produtos_vendidos)}')
    
    return jsonify({'success': True, 'venda_id': venda.id, 'numero_venda': numero_venda})

@app.route('/api/pre-datados', methods=['POST'])
@login_required
def criar_pre_datado():
    data = request.json
    
    pre_datado = PreDatado(
        venda_id=data['venda_id'],
        nome_cliente=data['nome_cliente'],
        telefone=data['telefone'],
        data_pagamento=datetime.strptime(data['data_pagamento'], '%Y-%m-%d').date(),
        valor_total=float(data['valor_total']),
        negociacoes='[]'
    )
    
    db.session.add(pre_datado)
    db.session.commit()
    
    registrar_atividade('Pré-Datado Criado', f'Cliente: {pre_datado.nome_cliente} - Valor: R$ {pre_datado.valor_total:.2f} - Vencimento: {pre_datado.data_pagamento.strftime("%d/%m/%Y")}')
    
    return jsonify({'success': True, 'pre_datado': pre_datado.to_dict()})

@app.route('/api/pre-datados', methods=['GET'])
@login_required
def listar_pre_datados():
    hoje = datetime.now().date()
    pre_datados_pendentes = PreDatado.query.filter_by(status='pendente').all()
    
    for pd in pre_datados_pendentes:
        if pd.data_pagamento < hoje:
            pd.status = 'vencido'
    
    db.session.commit()
    
    # Retornar pré-datados pendentes e vencidos
    pre_datados = PreDatado.query.filter(PreDatado.status.in_(['pendente', 'vencido'])).order_by(PreDatado.data_pagamento).all()
    return jsonify([pd.to_dict() for pd in pre_datados])

@app.route('/api/pre-datados/<int:id>/negociar', methods=['POST'])
@login_required
def negociar_pre_datado(id):
    data = request.json
    pre_datado = PreDatado.query.get_or_404(id)
    
    import json
    negociacoes = json.loads(pre_datado.negociacoes) if pre_datado.negociacoes else []
    negociacoes.append({
        'data': datetime.now().strftime('%d/%m/%Y %H:%M'),
        'descricao': data['negociacao'],
        'nova_data': data['nova_data']
    })
    
    pre_datado.negociacoes = json.dumps(negociacoes)
    pre_datado.data_pagamento = datetime.strptime(data['nova_data'], '%Y-%m-%d').date()
    pre_datado.status = 'pendente'
    
    db.session.commit()
    
    registrar_atividade('Negociação Pré-Datado', f'Cliente: {pre_datado.nome_cliente} - Nova data: {data["nova_data"]}')
    
    return jsonify({'success': True})

@app.route('/api/pre-datados/<int:id>/pagar', methods=['POST'])
@login_required
def pagar_pre_datado(id):
    pre_datado = PreDatado.query.get_or_404(id)
    pre_datado.status = 'pago'
    
    db.session.commit()
    
    registrar_atividade('Pré-Datado Pago', f'Cliente: {pre_datado.nome_cliente} - Valor: R$ {pre_datado.valor_total:.2f}')
    
    return jsonify({'success': True})

@app.route('/api/vendas/<int:venda_id>/recibo', methods=['GET'])
@login_required
def gerar_recibo(venda_id):
    venda = Venda.query.get_or_404(venda_id)
    
    # Criar PDF em memória
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=30,
        alignment=TA_CENTER
    )
    
    # Título
    title = Paragraph(LOJA_NOME.upper(), title_style)
    elements.append(title)
    elements.append(Spacer(1, 0.2*inch))
    
    # Informações da venda
    info_style = styles['Normal']
    elements.append(Paragraph(f"<b>Recibo de Venda</b>", styles['Heading2']))
    elements.append(Spacer(1, 0.1*inch))
    elements.append(Paragraph(f"Número da Venda: {venda.numero_venda}", info_style))
    elements.append(Paragraph(f"Data: {venda.data_venda.strftime('%d/%m/%Y %H:%M')}", info_style))
    elements.append(Paragraph(f"Forma de Pagamento: {venda.forma_pagamento}", info_style))
    elements.append(Spacer(1, 0.3*inch))
    
    # Tabela de produtos
    data_table = [['Código', 'Produto', 'Cor', 'Valor', 'Desconto', 'Total']]
    
    for item in venda.itens:
        produto = item.produto
        valor_final = item.valor_vendido - item.desconto
        data_table.append([
            produto.codigo,
            produto.nome,
            produto.cor,
            f'R$ {item.valor_vendido:.2f}',
            f'R$ {item.desconto:.2f}',
            f'R$ {valor_final:.2f}'
        ])
    
    # Adicionar total
    data_table.append(['', '', '', '', 'TOTAL:', f'R$ {venda.valor_total:.2f}'])
    
    table = Table(data_table, colWidths=[1*inch, 2*inch, 1.2*inch, 1*inch, 1*inch, 1*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -2), colors.beige),
        ('GRID', (0, 0), (-1, -2), 1, colors.black),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#ecf0f1')),
        ('LINEABOVE', (0, -1), (-1, -1), 2, colors.black),
    ]))
    
    elements.append(table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Política de troca
    elements.append(Paragraph("<b>Política de Troca:</b>", styles['Heading3']))
    elements.append(Paragraph("Prazo de troca: 7 dias corridos a partir da data da compra.", styles['Normal']))
    elements.append(Paragraph("Produto deve estar em perfeito estado, com etiqueta e nota fiscal.", styles['Normal']))
    elements.append(Spacer(1, 0.3*inch))
    
    # Rodapé
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.grey,
        alignment=TA_CENTER
    )
    elements.append(Paragraph("Obrigado pela preferência! Volte sempre!", footer_style))
    elements.append(Paragraph(LOJA_NOME, footer_style))
    
    doc.build(elements)
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f'recibo_{venda.numero_venda}.pdf'
    )

@app.route('/api/fechamento', methods=['GET'])
@admin_required
def fechamento():
    periodo = request.args.get('periodo', 'diario')
    
    hoje = datetime.now()
    if periodo == 'diario':
        data_inicio = hoje.replace(hour=0, minute=0, second=0, microsecond=0)
    elif periodo == 'semanal':
        data_inicio = hoje - timedelta(days=7)
    elif periodo == 'mensal':
        data_inicio = hoje - timedelta(days=30)
    else:
        data_inicio = datetime(2000, 1, 1)
    
    produtos_cadastrados = Produto.query.filter(Produto.data_cadastro >= data_inicio).all()
    total_valor_compra = sum(p.valor_compra for p in produtos_cadastrados)
    lucro_presumido = sum(p.valor_venda - p.valor_compra for p in produtos_cadastrados)
    
    vendas = Venda.query.filter(Venda.data_venda >= data_inicio).all()
    total_vendas = sum(v.valor_total for v in vendas)
    quantidade_vendas = len(vendas)
    
    pre_datados_pagos = PreDatado.query.filter(
        PreDatado.status == 'pago',
        PreDatado.data_criacao >= data_inicio
    ).all()
    total_pre_datados_pagos = sum(pd.valor_total for pd in pre_datados_pagos)
    
    itens_vendidos = db.session.query(ItemVenda).join(Venda).filter(Venda.data_venda >= data_inicio).all()
    custo_produtos_vendidos = 0
    lucro_real = 0
    
    for item in itens_vendidos:
        produto = Produto.query.get(item.produto_id)
        if produto:
            custo_produtos_vendidos += produto.valor_compra
            lucro_real += (item.valor_vendido - item.desconto) - produto.valor_compra
    
    return jsonify({
        'periodo': periodo,
        'data_inicio': data_inicio.strftime('%d/%m/%Y'),
        'data_fim': hoje.strftime('%d/%m/%Y'),
        'produtos_cadastrados': len(produtos_cadastrados),
        'total_investimento': total_valor_compra,
        'lucro_presumido_estoque': lucro_presumido,
        'quantidade_vendas': quantidade_vendas,
        'total_vendas': total_vendas + total_pre_datados_pagos,
        'custo_produtos_vendidos': custo_produtos_vendidos,
        'lucro_real': lucro_real,
        'total_pre_datados_pagos': total_pre_datados_pagos
    })

@app.route('/api/produtos/<int:id>/adicionar-quantidade', methods=['POST'])
@login_required
def adicionar_quantidade(id):
    data = request.json
    produto = Produto.query.get_or_404(id)
    
    quantidade_adicional = int(data['quantidade'])
    produto.quantidade += quantidade_adicional
    
    db.session.commit()
    
    registrar_atividade('Adição de Estoque', f'Adicionado {quantidade_adicional} unidades ao produto: {produto.nome} (Código: {produto.codigo})')
    
    return jsonify({'success': True, 'produto': produto.to_dict()})

if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')
