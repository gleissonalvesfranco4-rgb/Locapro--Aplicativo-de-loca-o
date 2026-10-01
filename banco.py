import sqlite3

def conectar():
    conexao = sqlite3.connect("locapro.db", check_same_thread=False)
    conexao.row_factory = sqlite3.Row
    return conexao

def criar_tabelas():
    conexao = conectar()
    cursor = conexao.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            doc TEXT,
            telefone TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            modelo TEXT NOT NULL,
            tipo TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contratos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL,
            equipamento_id INTEGER NOT NULL,
            endereco TEXT,
            vencimento TEXT NOT NULL,
            valor REAL,
            status TEXT DEFAULT 'ativo',
            notificado INTEGER DEFAULT 0,
            pagamento TEXT DEFAULT 'pendente'
        )
    """)

    conexao.commit()
    conexao.close()

def listar_clientes():
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("SELECT * FROM clientes ORDER BY nome")
    resultado = cursor.fetchall()
    conexao.close()
    return [dict(linha) for linha in resultado]

def inserir_cliente(nome, doc, telefone):
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        "INSERT INTO clientes (nome, doc, telefone) VALUES (?, ?, ?)",
        (nome, doc, telefone)
    )
    conexao.commit()
    conexao.close()

def popular_clientes_exemplo():
    if len(listar_clientes()) == 0:
        inserir_cliente("Construtora Alves Ltda", "12.345.678/0001-90", "(16) 99111-2233")
        inserir_cliente("Pereira Engenharia", "98.765.432/0001-11", "(16) 99222-3344")
        inserir_cliente("José Ricardo Souza", "222.333.444-55", "(16) 99333-4455")

def listar_equipamentos():
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("SELECT * FROM equipamentos ORDER BY modelo")
    resultado = cursor.fetchall()
    conexao.close()
    return [dict(linha) for linha in resultado]

def inserir_equipamento(modelo, tipo):
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        "INSERT INTO equipamentos (modelo, tipo) VALUES (?, ?)",
        (modelo, tipo)
    )
    conexao.commit()
    conexao.close()

def popular_equipamentos_exemplo():
    if len(listar_equipamentos()) == 0:
        inserir_equipamento("Container 20 pés - Almoxarifado", "Container")
        inserir_equipamento("Container 20 pés - WC/Vestiário", "Container")
        inserir_equipamento("Betoneira 400L", "Betoneira")
        inserir_equipamento("Andaime tubular 6m", "Andaime")

def listar_contratos():
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("SELECT * FROM contratos")
    resultado = cursor.fetchall()
    conexao.close()
    return [dict(linha) for linha in resultado]

def inserir_contrato(cliente_id, equipamento_id, endereco, vencimento, valor):
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute(
        "INSERT INTO contratos (cliente_id, equipamento_id, endereco, vencimento, valor) VALUES (?, ?, ?, ?, ?)",
        (cliente_id, equipamento_id, endereco, vencimento.isoformat(), valor)
    )
    conexao.commit()
    conexao.close()

def devolver_contrato(contrato_id):
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("UPDATE contratos SET status = 'devolvido' WHERE id = ?", (contrato_id,))
    conexao.commit()
    conexao.close()

def atualizar_pagamento(contrato_id, novo_status):
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("UPDATE contratos SET pagamento = ? WHERE id = ?", (novo_status, contrato_id))
    conexao.commit()
    conexao.close()

def marcar_notificado(contrato_id):
    conexao = conectar()
    cursor = conexao.cursor()
    cursor.execute("UPDATE contratos SET notificado = 1 WHERE id = ?", (contrato_id,))
    conexao.commit()
    conexao.close()