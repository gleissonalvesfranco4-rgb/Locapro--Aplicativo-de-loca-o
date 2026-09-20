import streamlit as st
from datetime import date, timedelta

st.set_page_config(page_title="LocaPro", layout="wide")

# --- session_state guarda os dados enquanto o app está aberto ---
# Só inicializa na primeira vez (se "clientes" ainda não existe no session_state)
if "clientes" not in st.session_state:
    st.session_state.clientes = [
        {"id": "c1", "nome": "Construtora Alves Ltda", "doc": "12.345.678/0001-90", "telefone": "(16) 99111-2233"},
        {"id": "c2", "nome": "Pereira Engenharia", "doc": "98.765.432/0001-11", "telefone": "(16) 99222-3344"},
        {"id": "c3", "nome": "José Ricardo Souza", "doc": "222.333.444-55", "telefone": "(16) 99333-4455"},
    ]

if "equipamentos" not in st.session_state:
    st.session_state.equipamentos = [
        {"id": "e1", "modelo": "Container 20 pés - Almoxarifado", "tipo": "Container"},
        {"id": "e2", "modelo": "Container 20 pés - WC/Vestiário", "tipo": "Container"},
        {"id": "e3", "modelo": "Betoneira 400L", "tipo": "Betoneira"},
        {"id": "e7", "modelo": "Andaime tubular 6m", "tipo": "Andaime"},
    ]

if "contratos" not in st.session_state:
    st.session_state.contratos = [
        {"cliente_id": "c1", "equipamento_id": "e1", "endereco": "Av. Portugal, 450", "vencimento": date(2026, 9, 12), "valor": 480, "status":"ativo", "notificado": False, "pagamento":"pendente"},
    ]

# --- Funções auxiliares ---
def nome_cliente(cliente_id):
    for c in st.session_state.clientes:
        if c["id"] == cliente_id:
            return c["nome"]
    return "?"

def nome_equipamento(equip_id):
    for e in st.session_state.equipamentos:
        if e["id"] == equip_id:
            return e["modelo"]
    return "?"

def equipamentos_alugados_ids():
    return [c["equipamento_id"] for c in st.session_state.contratos if c["status"] == "ativo"]

# --- Menu lateral ---
st.sidebar.title("LOCAPRO")
tela = st.sidebar.radio("Navegação", ["Painel","Avisos","Clientes", "Equipamentos", "Contratos","Financeiro"])

# --- Painel ---
if tela == "Painel":
    st.title("Painel geral")
    st.metric("Contratos ativos", len(st.session_state.contratos))

#Avisos de contrato tela inicial(vencimento)
elif tela == "Avisos":
    st.title("Avisos de vencimento")
    st.write("Contratos vencendo em até 5 dias.")

    hoje = date.today()
    ativos = [c for c in st.session_state.contratos if c["status"] == "ativo"]
    urgentes = [c for c in ativos if (c["vencimento"] - hoje).days <= 5]
    urgentes_ordenados = sorted(urgentes, key=lambda c: c["vencimento"])

    if not urgentes_ordenados:
        st.info("Nenhum contrato vencendo nos próximos 5 dias.")
    else:
        for contrato in urgentes_ordenados:
            dias = (contrato["vencimento"] - hoje).days
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 2, 2])
                with col1:
                    st.write(f'**{nome_cliente(contrato["cliente_id"])}**')
                    st.caption(nome_equipamento(contrato["equipamento_id"]))
                    st.caption(f'📍 {contrato["endereco"]}')
                with col2:
                    st.error(f"{dias} dias restantes")
                    if contrato["notificado"]:
                        st.caption("✅ Cliente avisado")
                with col3:
                    chave = f'avisar_{contrato["cliente_id"]}_{contrato["equipamento_id"]}'
                    if not contrato["notificado"]:
                        if st.button("Avisar cliente", key=chave):
                            contrato["notificado"] = True
                            st.toast("Lembrete enviado ao cliente!")
                            st.rerun()
# --- Clientes ---
elif tela == "Clientes":
    st.title("Clientes")
    busca = st.text_input("Buscar cliente")
    for cliente in st.session_state.clientes:
        if busca.lower() in cliente["nome"].lower():
            with st.container(border=True):
                st.subheader(cliente["nome"])
                st.write(f'{cliente["doc"]} · {cliente["telefone"]}')

# --- Equipamentos ---
elif tela == "Equipamentos":
    st.title("Equipamentos")
    alugados_ids = equipamentos_alugados_ids()
    for equip in st.session_state.equipamentos:
        with st.container(border=True):
            col1, col2 = st.columns([3, 1])
            with col1:
                st.write(f'**{equip["modelo"]}**')
                st.caption(equip["tipo"])
            with col2:
                if equip["id"] in alugados_ids:
                    st.write("🔴 Alugado")
                else:
                    st.write("🟢 Disponível")

# --- Contratos ---
elif tela == "Contratos":
    st.title("Contratos")

    hoje = date.today()
    # Só mostra os que ainda estão ativos, ordenados por vencimento
    ativos = [c for c in st.session_state.contratos if c["status"] == "ativo"]
    contratos_ordenados = sorted(ativos, key=lambda c: c["vencimento"])

    for i, contrato in enumerate(contratos_ordenados):
        dias = (contrato["vencimento"] - hoje).days
        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
            with col1:
                st.write(f'**{nome_cliente(contrato["cliente_id"])}**')
                st.caption(nome_equipamento(contrato["equipamento_id"]))
            with col2:
                st.write(contrato["vencimento"].strftime("%d/%m/%Y"))
            with col3:
                if dias <= 5:
                    st.error(f"{dias} dias restantes")
                else:
                    st.success(f"{dias} dias restantes")
            with col4:
                # key único usando algo que não se repete, tipo cliente+equipamento
                chave = f'devolver_{contrato["cliente_id"]}_{contrato["equipamento_id"]}'
                if st.button("Devolver", key=chave):
                    contrato["status"] = "devolvido"
                    st.rerun()
    st.divider()
    st.subheader("Novo contrato")

    equipamentos_disponiveis = [e for e in st.session_state.equipamentos if e["id"] not in equipamentos_alugados_ids()]

    with st.form("novo_contrato"):
        cliente_escolhido = st.selectbox(
            "Cliente",
            options=[c["id"] for c in st.session_state.clientes],
            format_func=nome_cliente,
        )
        endereco = st.text_input("Endereço da obra")
        equipamento_escolhido = st.selectbox(
            "Equipamento",
            options=[e["id"] for e in equipamentos_disponiveis],
            format_func=nome_equipamento,
        )
        valor = st.number_input("Valor mensal (R$)", min_value=0.0, step=10.0)
        dias_contrato = st.number_input("Duração (dias)", min_value=1, value=30)

        enviado = st.form_submit_button("Criar contrato")

    if enviado:
        novo = {
            "cliente_id": cliente_escolhido,
            "equipamento_id": equipamento_escolhido,
            "endereco": endereco,
            "vencimento": hoje + timedelta(days=int(dias_contrato)),
            "valor": valor,
            "status": "ativo",
            "notificado":False,
            "pagamento": "pendente",
        }
        st.session_state.contratos.append(novo)
        st.success("Contrato criado!")
        st.rerun()

#Financeiro pagamentos
elif tela == "Financeiro":
    st.title("Financeiro")

    ativos = [c for c in st.session_state.contratos if c["status"] == "ativo"]

    recebido = sum(c["valor"] for c in ativos if c["pagamento"] == "pago")
    pendente = sum(c["valor"] for c in ativos if c["pagamento"] == "pendente")
    atrasado = sum(c["valor"] for c in ativos if c["pagamento"] == "atrasado")

    col1, col2, col3 = st.columns(3)
    col1.metric("Recebido", f"R$ {recebido:.2f}")
    col2.metric("Pendente", f"R$ {pendente:.2f}")
    col3.metric("Atrasado", f"R$ {atrasado:.2f}")

    st.divider()

    cor_pagamento = {"pago": "🟢", "pendente": "🟡", "atrasado": "🔴"}

    for contrato in ativos:
        with st.container(border=True):
            col1, col2, col3 = st.columns([3, 2, 3])
            with col1:
                st.write(f'**{nome_cliente(contrato["cliente_id"])}**')
                st.caption(f'R$ {contrato["valor"]:.2f}/mês')
            with col2:
                st.write(f'{cor_pagamento[contrato["pagamento"]]} {contrato["pagamento"].capitalize()}')
            with col3:
                chave_base = f'{contrato["cliente_id"]}_{contrato["equipamento_id"]}'
                opcoes = [o for o in ["pago", "pendente", "atrasado"] if o != contrato["pagamento"]]
                sub_cols = st.columns(len(opcoes))
                for idx, opcao in enumerate(opcoes):
                    if sub_cols[idx].button(opcao.capitalize(), key=f'{chave_base}_{opcao}'):
                        contrato["pagamento"] = opcao
                        st.rerun()