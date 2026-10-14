import sqlite3
from datetime import date

DB_NAME = "locapro.db"

# Colunas novas: são adicionadas sozinhas ao abrir o app, sem apagar nenhum dado.
COLUNAS_NOVAS = {
    "clientes": [("endereco", "TEXT")],
    "equipamentos": [
        ("voltagem", "TEXT"),
        ("observacao", "TEXT"),
        ("em_manutencao", "INTEGER DEFAULT 0"),
        ("aguardando_retirada", "INTEGER DEFAULT 0"),
        ("aguardando_desde", "TEXT"),
        ("ultimo_endereco", "TEXT"),
        ("ultimo_cliente", "TEXT"),
        ("ultima_locacao_em", "TEXT"),
    ],
    "contratos": [("retirada_agendada", "TEXT")],
}

CHAVE_RESUMO = {
    "disponivel": "disponiveis",
    "alugado": "alugados",
    "aguardando": "aguardando",
    "manutencao": "manutencao",
}


def conectar():
    conexao = sqlite3.connect(DB_NAME, check_same_thread=False)
    conexao.row_factory = sqlite3.Row
    return conexao


def hoje_iso():
    return date.today().isoformat()


def base_modelo(modelo):
    """'Betoneira CSM 400L #03' -> 'Betoneira CSM 400L'"""
    return modelo.rsplit(" #", 1)[0] if " #" in modelo else modelo


def _lista(cursor, sql, params=()):
    cursor.execute(sql, params)
    return [dict(linha) for linha in cursor.fetchall()]


def _garantir_colunas(cursor):
    for tabela, colunas in COLUNAS_NOVAS.items():
        existentes = [linha[1] for linha in cursor.execute(f"PRAGMA table_info({tabela})").fetchall()]
        for nome, tipo in colunas:
            if nome not in existentes:
                cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN {nome} {tipo}")


def _preencher_ultimo_endereco(cursor):
    """Para equipamentos já alugados hoje, preenche o 'último local' automaticamente."""
    cursor.execute("""
        UPDATE equipamentos
        SET ultimo_endereco = (
                SELECT c.endereco
                FROM contrato_equipamentos ce
                JOIN contrato_itens ci ON ci.id = ce.contrato_item_id
                JOIN contratos c ON c.id = ci.contrato_id
                WHERE ce.equipamento_id = equipamentos.id
                LIMIT 1),
            ultimo_cliente = (
                SELECT cl.nome
                FROM contrato_equipamentos ce
                JOIN contrato_itens ci ON ci.id = ce.contrato_item_id
                JOIN contratos c ON c.id = ci.contrato_id
                JOIN clientes cl ON cl.id = c.cliente_id
                WHERE ce.equipamento_id = equipamentos.id
                LIMIT 1),
            ultima_locacao_em = (
                SELECT date(c.criado_em)
                FROM contrato_equipamentos ce
                JOIN contrato_itens ci ON ci.id = ce.contrato_item_id
                JOIN contratos c ON c.id = ci.contrato_id
                WHERE ce.equipamento_id = equipamentos.id
                LIMIT 1)
        WHERE ultimo_endereco IS NULL
          AND id IN (SELECT equipamento_id FROM contrato_equipamentos)
    """)


def criar_tabelas():
    conexao = conectar()
    cursor = conexao.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            doc TEXT,
            telefone TEXT,
            endereco TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            modelo TEXT NOT NULL,
            tipo TEXT,
            voltagem TEXT
        )
    """)

    # Contrato = uma única ficha para o cliente/obra.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contratos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL,
            endereco TEXT,
            vencimento TEXT NOT NULL,
            valor REAL DEFAULT 0,
            status TEXT DEFAULT 'ativo',
            notificado INTEGER DEFAULT 0,
            pagamento TEXT DEFAULT 'pendente',
            criado_em TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Itens = modelos/quantidades dentro de cada contrato.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contrato_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contrato_id INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            modelo TEXT NOT NULL,
            quantidade INTEGER NOT NULL DEFAULT 1,
            quantidade_devolvida INTEGER NOT NULL DEFAULT 0,
            valor_unitario REAL NOT NULL DEFAULT 0,
            FOREIGN KEY (contrato_id) REFERENCES contratos(id)
        )
    """)

    # Cada unidade física é vinculada ao item do contrato durante o aluguel.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contrato_equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contrato_item_id INTEGER NOT NULL,
            equipamento_id INTEGER NOT NULL,
            FOREIGN KEY (contrato_item_id) REFERENCES contrato_itens(id),
            FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
        )
    """)

    # Migração de instalações antigas: a tabela antiga tinha equipamento_id dentro de contratos.
    colunas = [r[1] for r in cursor.execute("PRAGMA table_info(contratos)").fetchall()]
    if "equipamento_id" in colunas:
        cursor.execute("ALTER TABLE contratos RENAME TO contratos_legado")
        cursor.execute("""
            CREATE TABLE contratos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                endereco TEXT,
                vencimento TEXT NOT NULL,
                valor REAL DEFAULT 0,
                status TEXT DEFAULT 'ativo',
                notificado INTEGER DEFAULT 0,
                pagamento TEXT DEFAULT 'pendente',
                criado_em TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS contrato_itens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contrato_id INTEGER NOT NULL,
                tipo TEXT NOT NULL,
                modelo TEXT NOT NULL,
                quantidade INTEGER NOT NULL DEFAULT 1,
                quantidade_devolvida INTEGER NOT NULL DEFAULT 0,
                valor_unitario REAL NOT NULL DEFAULT 0,
                FOREIGN KEY (contrato_id) REFERENCES contratos(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS contrato_equipamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contrato_item_id INTEGER NOT NULL,
                equipamento_id INTEGER NOT NULL UNIQUE,
                FOREIGN KEY (contrato_item_id) REFERENCES contrato_itens(id),
                FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
            )
        """)

        antigos = cursor.execute("SELECT * FROM contratos_legado ORDER BY id").fetchall()
        grupos = {}
        for row in antigos:
            chave = (row["cliente_id"], row["endereco"], row["vencimento"])
            if chave not in grupos:
                cursor.execute(
                    """INSERT INTO contratos
                       (cliente_id, endereco, vencimento, valor, status, notificado, pagamento)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (row["cliente_id"], row["endereco"], row["vencimento"], 0,
                     row["status"], row["notificado"], row["pagamento"])
                )
                grupos[chave] = cursor.lastrowid

            contrato_id = grupos[chave]
            equipamento = cursor.execute(
                "SELECT modelo, tipo FROM equipamentos WHERE id = ?",
                (row["equipamento_id"],)
            ).fetchone()
            if equipamento:
                cursor.execute(
                    """INSERT INTO contrato_itens
                       (contrato_id, tipo, modelo, quantidade, quantidade_devolvida, valor_unitario)
                       VALUES (?, ?, ?, 1, ?, ?)""",
                    (contrato_id, equipamento["tipo"] or "Equipamento", equipamento["modelo"],
                     1 if row["status"] != "ativo" else 0, row["valor"] or 0)
                )
                item_id = cursor.lastrowid
                cursor.execute(
                    "INSERT OR IGNORE INTO contrato_equipamentos (contrato_item_id, equipamento_id) VALUES (?, ?)",
                    (item_id, row["equipamento_id"])
                )
                cursor.execute(
                    "UPDATE contratos SET valor = valor + ? WHERE id = ?",
                    (row["valor"] or 0, contrato_id)
                )

    _garantir_colunas(cursor)
    _preencher_ultimo_endereco(cursor)

    conexao.commit()
    conexao.close()


# ======================================================================
# CLIENTES
# ======================================================================
def listar_clientes():
    conexao = conectar()
    resultado = _lista(conexao.cursor(), "SELECT * FROM clientes ORDER BY nome")
    conexao.close()
    return resultado


def inserir_cliente(nome, doc, telefone, endereco=""):
    conexao = conectar()
    conexao.execute(
        "INSERT INTO clientes (nome, doc, telefone, endereco) VALUES (?, ?, ?, ?)",
        (nome, doc, telefone, endereco)
    )
    conexao.commit()
    conexao.close()


def popular_clientes_exemplo():
    if not listar_clientes():
        inserir_cliente("Construtora Alves Ltda", "12.345.678/0001-90", "(16) 99111-2233")
        inserir_cliente("Pereira Engenharia", "98.765.432/0001-11", "(16) 99222-3344")
        inserir_cliente("José Ricardo Souza", "222.333.444-55", "(16) 99333-4455")


def atualizar_cliente(cliente_id, nome, doc, telefone, endereco):
    conexao = conectar()
    conexao.execute(
        "UPDATE clientes SET nome = ?, doc = ?, telefone = ?, endereco = ? WHERE id = ?",
        (nome, doc, telefone, endereco, cliente_id)
    )
    conexao.commit()
    conexao.close()


def excluir_cliente(id_cliente):
    conexao = conectar()
    total = conexao.execute(
        "SELECT COUNT(*) FROM contratos WHERE cliente_id = ?", (id_cliente,)
    ).fetchone()[0]
    if total > 0:
        conexao.close()
        return False
    conexao.execute("DELETE FROM clientes WHERE id = ?", (id_cliente,))
    conexao.commit()
    conexao.close()
    return True


# ======================================================================
# EQUIPAMENTOS
# ======================================================================
def listar_equipamentos():
    conexao = conectar()
    resultado = _lista(conexao.cursor(), "SELECT * FROM equipamentos ORDER BY tipo, modelo, id")
    conexao.close()
    return resultado


def listar_equipamentos_com_situacao():
    """Todos os equipamentos, já com a situação calculada, em UMA consulta só:
    'alugado', 'manutencao', 'aguardando' (ainda na obra) ou 'disponivel' (no pátio)."""
    conexao = conectar()
    sql = """
        SELECT e.*,
               CASE WHEN a.equipamento_id IS NULL THEN 0 ELSE 1 END AS alugado_agora
        FROM equipamentos e
        LEFT JOIN (
            SELECT DISTINCT ce.equipamento_id
            FROM contrato_equipamentos ce
            JOIN contrato_itens ci ON ci.id = ce.contrato_item_id
            JOIN contratos c ON c.id = ci.contrato_id
            WHERE c.status = 'ativo' AND ci.quantidade_devolvida < ci.quantidade
        ) a ON a.equipamento_id = e.id
        ORDER BY e.tipo, e.modelo, e.id
    """
    lista = _lista(conexao.cursor(), sql)
    conexao.close()
    for e in lista:
        if e["alugado_agora"]:
            e["situacao"] = "alugado"
        elif e["em_manutencao"]:
            e["situacao"] = "manutencao"
        elif e["aguardando_retirada"]:
            e["situacao"] = "aguardando"
        else:
            e["situacao"] = "disponivel"
    return lista


def inserir_equipamento(modelo, tipo, voltagem=None):
    conexao = conectar()
    conexao.execute(
        "INSERT INTO equipamentos (modelo, tipo, voltagem) VALUES (?, ?, ?)",
        (modelo, tipo, voltagem)
    )
    conexao.commit()
    conexao.close()


def proximo_numero(modelo_base, tipo):
    """Descobre de qual número continuar (#01, #02...) e quantas unidades desse modelo já existem."""
    maior = 0
    existentes = 0
    for e in listar_equipamentos():
        if e["tipo"] == tipo and base_modelo(e["modelo"]) == modelo_base:
            existentes += 1
            if " #" in e["modelo"]:
                try:
                    maior = max(maior, int(e["modelo"].rsplit(" #", 1)[1]))
                except ValueError:
                    pass
    return maior + 1, existentes


def popular_equipamentos_exemplo():
    if not listar_equipamentos():
        inserir_equipamento("Container 20 pés - Almoxarifado", "Container")
        inserir_equipamento("Container 20 pés - WC/Vestiário", "Container")
        inserir_equipamento("Betoneira 400L", "Betoneira")
        inserir_equipamento("Andaime tubular 6m", "Andaime")


def popular_estoque_completo():
    estoque = [
        ("Andaime 1,5x1m", "Andaime", 70),
        ("Andaime 1m", "Andaime", 30),
        ("Banheiro Químico", "Banheiro Químico", 4),
        ("Betoneira Sorrag 400L", "Betoneira", 15),
        ("Betoneira CSM 400L", "Betoneira", 6),
        ("Betoneira Menegotti", "Betoneira", 6),
        ("Container", "Container", 60),
        ("Plataforma 1,5m", "Plataforma", 20),
        ("Plataforma 1m", "Plataforma", 10),
        ("Rodízio Giratório", "Rodízio Giratório", 10),
        ("Trava para Andaime", "Trava para Andaime", 10),
        ("Sapata Ajustável", "Sapata Ajustável", 6),
    ]
    for nome_base, tipo, quantidade in estoque:
        for i in range(1, quantidade + 1):
            inserir_equipamento(f"{nome_base} #{i:02d}", tipo)


def atualizar_equipamento(equip_id, modelo, tipo, voltagem=None):
    conexao = conectar()
    conexao.execute(
        "UPDATE equipamentos SET modelo = ?, tipo = ?, voltagem = ? WHERE id = ?",
        (modelo, tipo, voltagem, equip_id)
    )
    conexao.commit()
    conexao.close()


def atualizar_manutencao(equip_id, em_manutencao, observacao):
    conexao = conectar()
    conexao.execute(
        "UPDATE equipamentos SET em_manutencao = ?, observacao = ? WHERE id = ?",
        (1 if em_manutencao else 0, (observacao or "").strip() or None, equip_id)
    )
    conexao.commit()
    conexao.close()


def marcar_retirados(ids):
    """Equipamento que estava 'ainda na obra' foi buscado: volta para o pátio."""
    conexao = conectar()
    conexao.executemany(
        "UPDATE equipamentos SET aguardando_retirada = 0, aguardando_desde = NULL WHERE id = ?",
        [(i,) for i in ids]
    )
    conexao.commit()
    conexao.close()


def marcar_retirado(equip_id):
    marcar_retirados([equip_id])


def excluir_equipamento(id_equipamento):
    conexao = conectar()
    em_uso = conexao.execute(
        "SELECT COUNT(*) FROM contrato_equipamentos WHERE equipamento_id = ?", (id_equipamento,)
    ).fetchone()[0]
    if em_uso > 0:
        conexao.close()
        return False
    conexao.execute("DELETE FROM equipamentos WHERE id = ?", (id_equipamento,))
    conexao.commit()
    conexao.close()
    return True


# ======================================================================
# ESTOQUE
# ======================================================================
def equipamentos_alugados_ids():
    return [e["id"] for e in listar_equipamentos_com_situacao() if e["situacao"] == "alugado"]


def resumo_estoque(equipamentos=None):
    if equipamentos is None:
        equipamentos = listar_equipamentos_com_situacao()
    resumo = {}
    for e in equipamentos:
        base = base_modelo(e["modelo"])
        chave = (e["tipo"], base)
        if chave not in resumo:
            resumo[chave] = {
                "tipo": e["tipo"], "modelo": base, "total": 0,
                "disponiveis": 0, "alugados": 0, "aguardando": 0, "manutencao": 0,
            }
        resumo[chave]["total"] += 1
        resumo[chave][CHAVE_RESUMO[e["situacao"]]] += 1
    return list(resumo.values())


def modelos_disponiveis():
    """Unidades que podem entrar num novo contrato.
    ids_obra  = aguardando retirada (dá pra levar direto de uma obra para outra)
    ids_patio = disponíveis no pátio
    ids_disponiveis = primeiro as da obra, depois as do pátio."""
    grupos = {}
    for e in listar_equipamentos_com_situacao():
        base = base_modelo(e["modelo"])
        chave = (e["tipo"], base)
        if chave not in grupos:
            grupos[chave] = {"tipo": e["tipo"], "modelo": base, "ids_patio": [], "ids_obra": []}
        if e["situacao"] == "disponivel":
            grupos[chave]["ids_patio"].append(e["id"])
        elif e["situacao"] == "aguardando":
            grupos[chave]["ids_obra"].append(e["id"])
    resultado = []
    for g in grupos.values():
        g["ids_disponiveis"] = g["ids_obra"] + g["ids_patio"]
        resultado.append(g)
    return resultado


# ======================================================================
# CONTRATOS
# ======================================================================
def listar_contratos():
    conexao = conectar()
    resultado = _lista(conexao.cursor(), "SELECT * FROM contratos ORDER BY vencimento, id")
    conexao.close()
    return resultado


def listar_contrato_itens(contrato_id):
    conexao = conectar()
    sql = """
        SELECT ci.*, (ci.quantidade - ci.quantidade_devolvida) AS quantidade_ativa
        FROM contrato_itens ci
        WHERE ci.contrato_id = ?
        ORDER BY ci.tipo, ci.modelo, ci.id
    """
    resultado = _lista(conexao.cursor(), sql, (contrato_id,))
    conexao.close()
    return resultado


def inserir_contrato(cliente_id, endereco, vencimento, itens):
    """Cria UM contrato com vários itens e registra o 'último local' de cada equipamento.

    itens: [{tipo, modelo, quantidade, valor_unitario, equipamento_ids}]
    """
    conexao = conectar()
    cursor = conexao.cursor()
    try:
        valor_total = sum(float(i.get("quantidade", 0)) * float(i.get("valor_unitario", 0)) for i in itens)
        venc = vencimento.isoformat() if hasattr(vencimento, "isoformat") else str(vencimento)
        cursor.execute(
            """INSERT INTO contratos (cliente_id, endereco, vencimento, valor, status, notificado, pagamento)
               VALUES (?, ?, ?, ?, 'ativo', 0, 'pendente')""",
            (cliente_id, endereco, venc, valor_total)
        )
        contrato_id = cursor.lastrowid

        cliente = cursor.execute("SELECT nome FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        nome_do_cliente = cliente["nome"] if cliente else ""

        for item in itens:
            quantidade = int(item["quantidade"])
            ids = item.get("equipamento_ids") or []
            if len(ids) != quantidade:
                raise ValueError(f"Quantidade de equipamentos físicos insuficiente para {item['modelo']}.")
            cursor.execute(
                """INSERT INTO contrato_itens
                   (contrato_id, tipo, modelo, quantidade, quantidade_devolvida, valor_unitario)
                   VALUES (?, ?, ?, ?, 0, ?)""",
                (contrato_id, item["tipo"], item["modelo"], quantidade, float(item.get("valor_unitario", 0)))
            )
            item_id = cursor.lastrowid
            for equip_id in ids:
                cursor.execute(
                    "INSERT INTO contrato_equipamentos (contrato_item_id, equipamento_id) VALUES (?, ?)",
                    (item_id, equip_id)
                )
                cursor.execute(
                    """UPDATE equipamentos
                       SET ultimo_endereco = ?, ultimo_cliente = ?, ultima_locacao_em = ?,
                           aguardando_retirada = 0, aguardando_desde = NULL
                       WHERE id = ?""",
                    (endereco, nome_do_cliente, hoje_iso(), equip_id)
                )
        conexao.commit()
        return contrato_id
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()


def _destino_do_equipamento(cursor, equip_id, ainda_na_obra):
    if ainda_na_obra:
        cursor.execute(
            "UPDATE equipamentos SET aguardando_retirada = 1, aguardando_desde = ? WHERE id = ?",
            (hoje_iso(), equip_id)
        )
    else:
        cursor.execute(
            "UPDATE equipamentos SET aguardando_retirada = 0, aguardando_desde = NULL WHERE id = ?",
            (equip_id,)
        )


def _atualizar_status_contrato(cursor, contrato_id):
    pendentes = cursor.execute(
        "SELECT COUNT(*) FROM contrato_itens WHERE contrato_id = ? AND quantidade_devolvida < quantidade",
        (contrato_id,)
    ).fetchone()[0]
    cursor.execute(
        "UPDATE contratos SET status = ? WHERE id = ?",
        ("ativo" if pendentes else "devolvido", contrato_id)
    )


def devolver_quantidade_item(item_id, quantidade, ainda_na_obra=False):
    quantidade = int(quantidade)
    if quantidade <= 0:
        return False
    conexao = conectar()
    cursor = conexao.cursor()
    try:
        item = cursor.execute("SELECT * FROM contrato_itens WHERE id = ?", (item_id,)).fetchone()
        if not item:
            return False
        if quantidade > item["quantidade"] - item["quantidade_devolvida"]:
            return False
        cursor.execute(
            "UPDATE contrato_itens SET quantidade_devolvida = quantidade_devolvida + ? WHERE id = ?",
            (quantidade, item_id)
        )
        links = cursor.execute(
            "SELECT id, equipamento_id FROM contrato_equipamentos WHERE contrato_item_id = ? ORDER BY id LIMIT ?",
            (item_id, quantidade)
        ).fetchall()
        for link in links:
            cursor.execute("DELETE FROM contrato_equipamentos WHERE id = ?", (link["id"],))
            _destino_do_equipamento(cursor, link["equipamento_id"], ainda_na_obra)
        _atualizar_status_contrato(cursor, item["contrato_id"])
        conexao.commit()
        return True
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()


def devolver_contrato(contrato_id, ainda_na_obra=False):
    conexao = conectar()
    cursor = conexao.cursor()
    try:
        itens = cursor.execute(
            "SELECT id, quantidade, quantidade_devolvida FROM contrato_itens WHERE contrato_id = ?",
            (contrato_id,)
        ).fetchall()
        for item in itens:
            if item["quantidade"] - item["quantidade_devolvida"] > 0:
                links = cursor.execute(
                    "SELECT equipamento_id FROM contrato_equipamentos WHERE contrato_item_id = ?",
                    (item["id"],)
                ).fetchall()
                for link in links:
                    _destino_do_equipamento(cursor, link["equipamento_id"], ainda_na_obra)
                cursor.execute(
                    "UPDATE contrato_itens SET quantidade_devolvida = quantidade WHERE id = ?", (item["id"],)
                )
                cursor.execute("DELETE FROM contrato_equipamentos WHERE contrato_item_id = ?", (item["id"],))
        cursor.execute(
            "UPDATE contratos SET status = 'devolvido', retirada_agendada = NULL WHERE id = ?",
            (contrato_id,)
        )
        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()


def agendar_retirada(contrato_id, data_iso):
    """data_iso = 'AAAA-MM-DD'. Passe None para cancelar o agendamento."""
    conexao = conectar()
    conexao.execute("UPDATE contratos SET retirada_agendada = ? WHERE id = ?", (data_iso, contrato_id))
    conexao.commit()
    conexao.close()


def renovar_contrato(contrato_id, dias=30):
    """Empurra o vencimento (a partir do vencimento atual), reabre a cobrança e limpa aviso/agendamento."""
    conexao = conectar()
    conexao.execute(
        """UPDATE contratos
           SET vencimento = date(vencimento, ?), notificado = 0,
               retirada_agendada = NULL, pagamento = 'pendente'
           WHERE id = ?""",
        (f"+{int(dias)} days", contrato_id)
    )
    conexao.commit()
    conexao.close()


def atualizar_pagamento(contrato_id, novo_status):
    conexao = conectar()
    conexao.execute("UPDATE contratos SET pagamento = ? WHERE id = ?", (novo_status, contrato_id))
    conexao.commit()
    conexao.close()


def marcar_notificado(contrato_id):
    conexao = conectar()
    conexao.execute("UPDATE contratos SET notificado = 1 WHERE id = ?", (contrato_id,))
    conexao.commit()
    conexao.close()