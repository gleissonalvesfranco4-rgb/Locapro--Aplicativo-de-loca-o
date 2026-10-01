import streamlit as st
from datetime import date, timedelta
from fpdf import FPDF
import banco

banco.criar_tabelas()
banco.popular_clientes_exemplo()
banco.popular_equipamentos_exemplo()

st.set_page_config(page_title="LocaPro", layout="wide")

# --- Funções auxiliares ---
def nome_cliente(cliente_id):
    for c in banco.listar_clientes():
        if c["id"] == cliente_id:
            return c["nome"]
    return "?"

def nome_equipamento(equip_id):
    for e in banco.listar_equipamentos():
        if e["id"] == equip_id:
            return e["modelo"]
    return "?"

def equipamentos_alugados_ids():
    return [c["equipamento_id"] for c in banco.listar_contratos() if c["status"] == "ativo"]

def gerar_pdf_contrato(contrato):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Contrato de Locação de Equipamento", ln=True)
    pdf.set_font("Helvetica", "", 12)
    pdf.ln(5)
    texto = (
        f"Cliente: {nome_cliente(contrato['cliente_id'])}\n"
        f"Endereço: {contrato['endereco']}\n"
        f"Equipamento: {nome_equipamento(contrato['equipamento_id'])}\n"
        f"Valor mensal: R$ {contrato['valor']:.2f}\n"
        f"Vencimento: {contrato['vencimento']}"
    )
    pdf.multi_cell(0, 8, texto)
    return bytes(pdf.output())

# --- Menu lateral ---
st.sidebar.title("LOCAPRO")
tela = st.sidebar.radio("Navegação", ["Painel", "Avisos", "Clientes", "Equipamentos", "Contratos", "Financeiro"])

# --- Painel ---
if tela == "Painel":
    st.title("Painel geral")
    ativos = [c for c in banco.listar_contratos() if c["status"] == "ativo"]
    st.metric("Contratos ativos", len(ativos))

# --- Avisos ---
elif tela == "Avisos":
    st.title("Avisos de vencimento")
    st.write("Contratos vencendo em até 5 dias.")

    hoje = date.today()
    ativos = [c for c in banco.listar_contratos() if c["status"] == "ativo"]
    urgentes = [c for c in ativos if (date.fromisoformat(c["vencimento"]) - hoje).days <= 5]
    urgentes_ordenados = sorted(urgentes, key=lambda c: c["vencimento"])

    if not urgentes_ordenados:
        st.info("Nenhum contrato vencendo nos próximos 5 dias.")
    else:
        for contrato in urgentes_ordenados:
            dias = (date.fromisoformat(contrato["vencimento"]) - hoje).days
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
                    if not contrato["notificado"]:
                        if st.button("Avisar cliente", key=f'avisar_{contrato["id"]}'):
                            banco.marcar_notificado(contrato["id"])
                            st.toast("Lembrete enviado ao cliente!")
                            st.rerun()

# --- Clientes ---
elif tela == "Clientes":
    st.title("Clientes")

    busca = st.text_input("Buscar cliente")
    for cliente in banco.listar_clientes():
        if busca.lower() in cliente["nome"].lower():
            with st.container(border=True):
                st.subheader(cliente["nome"])
                st.write(f'{cliente["doc"]} · {cliente["telefone"]}')

    st.divider()
    st.subheader("Novo cliente")
    with st.form("novo_cliente"):
        nome = st.text_input("Nome")
        doc = st.text_input("CPF/CNPJ")
        telefone = st.text_input("Telefone")
        enviado = st.form_submit_button("Cadastrar cliente")

    if enviado:
        banco.inserir_cliente(nome, doc, telefone)
        st.success("Cliente cadastrado!")
        st.rerun()

# --- Equipamentos ---
elif tela == "Equipamentos":
    st.title("Equipamentos")
    alugados_ids = equipamentos_alugados_ids()
    for equip in banco.listar_equipamentos():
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
    ativos = [c for c in banco.listar_contratos() if c["status"] == "ativo"]
    contratos_ordenados = sorted(ativos, key=lambda c: c["vencimento"])

    for contrato in contratos_ordenados:
        dias = (date.fromisoformat(contrato["vencimento"]) - hoje).days
        with st.container(border=True):
            col1, col2, col3, col4, col5 = st.columns([3, 2, 2, 2, 2])
            with col1:
                st.write(f'**{nome_cliente(contrato["cliente_id"])}**')
                st.caption(nome_equipamento(contrato["equipamento_id"]))
            with col2:
                st.write(date.fromisoformat(contrato["vencimento"]).strftime("%d/%m/%Y"))
            with col3:
                if dias <= 5:
                    st.error(f"{dias} dias restantes")
                else:
                    st.success(f"{dias} dias restantes")
            with col4:
                if st.button("Devolver", key=f'devolver_{contrato["id"]}'):
                    banco.devolver_contrato(contrato["id"])
                    st.rerun()
            with col5:
                pdf_bytes = gerar_pdf_contrato(contrato)
                st.download_button(
                    "📄 PDF",
                    data=pdf_bytes,
                    file_name=f'contrato_{nome_cliente(contrato["cliente_id"]).replace(" ", "_")}.pdf',
                    mime="application/pdf",
                    key=f'pdf_{contrato["id"]}',
                )

    st.divider()
    st.subheader("Novo contrato")

    equipamentos_disponiveis = [e for e in banco.listar_equipamentos() if e["id"] not in equipamentos_alugados_ids()]

    with st.form("novo_contrato"):
        cliente_escolhido = st.selectbox(
            "Cliente",
            options=[c["id"] for c in banco.listar_clientes()],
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
        banco.inserir_contrato(
            cliente_escolhido,
            equipamento_escolhido,
            endereco,
            hoje + timedelta(days=int(dias_contrato)),
            valor,
        )
        st.success("Contrato criado!")
        st.rerun()

# --- Financeiro ---
elif tela == "Financeiro":
    st.title("Financeiro")

    ativos = [c for c in banco.listar_contratos() if c["status"] == "ativo"]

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
                opcoes = [o for o in ["pago", "pendente", "atrasado"] if o != contrato["pagamento"]]
                sub_cols = st.columns(len(opcoes))
                for idx, opcao in enumerate(opcoes):
                    if sub_cols[idx].button(opcao.capitalize(), key=f'{contrato["id"]}_{opcao}'):
                        banco.atualizar_pagamento(contrato["id"], opcao)
                        st.rerun()