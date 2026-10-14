import base64
import os
from collections import Counter
from datetime import date, timedelta

import streamlit as st
import streamlit.components.v1 as components
from fpdf import FPDF, XPos, YPos

import banco
import backup_clientes

banco.criar_tabelas()
banco.popular_clientes_exemplo()
banco.popular_equipamentos_exemplo()

st.set_page_config(page_title="LocaMais", layout="wide")

# =====================================================================
# DADOS FIXOS DA EMPRESA (LOCADOR)
# =====================================================================
LOCADOR_NOME = "27.169.430 FLAVIO NATANAEL SCHIAVINATO"
LOCADOR_CNPJ = "27.169.430/0001-98"
LOCADOR_IE = "664.201.011.110"
LOCADOR_INSCR_MUN = "126.764"
LOCADOR_FANTASIA = "SCHIAVINATO LOCAÇÃO CONTAINER"
LOCADOR_ENDERECO = "Av. Amâncio Lopes, nº153, Bairro: Jd Imperial, Cidade: Sertãozinho/SP"
LOCADOR_TELEFONE = "(16) 9334-5234"
VALOR_NOTA_PROMISSORIA = 5000.00

TIPOS_EQUIPAMENTO = [
    "Andaime", "Banheiro Químico", "Betoneira", "Container",
    "Plataforma", "Rodízio Giratório", "Trava para Andaime", "Sapata Ajustável",
]

EMOJIS = {
    "Andaime": "🏗️",
    "Banheiro Químico": "🚻",
    "Betoneira": "🧱",
    "Container": "📦",
    "Plataforma": "📐",
    "Rodízio Giratório": "🔄",
    "Trava para Andaime": "🔩",
    "Sapata Ajustável": "🔧",
}

SITUACAO = {
    "disponivel": ("🟢", "Disponível"),
    "alugado": ("🔴", "Alugado"),
    "aguardando": ("🟠", "Aguardando retirada"),
    "manutencao": ("🟡", "Manutenção"),
}

DESTINO_RETIRADO = "Já foi retirado (voltou pro pátio)"
DESTINO_NA_OBRA = "Ainda está na obra (aguardando retirada)"

CLIENTES_POR_ID = {c["id"]: c for c in banco.listar_clientes()}


# =====================================================================
# FUNÇÕES AUXILIARES
# =====================================================================
def guardar_mensagem(texto):
    """Guarda uma mensagem para aparecer logo depois do st.rerun()."""
    st.session_state["_mensagem"] = texto


def mostrar_mensagem():
    texto = st.session_state.pop("_mensagem", None)
    if texto:
        st.toast(texto)


_auto = backup_clientes.backup_automatico_se_for_hora()
if _auto:
    st.toast("Backup automático das 17h: " + " | ".join(_auto[1]))


def nome_cliente(cliente_id):
    cliente = CLIENTES_POR_ID.get(cliente_id)
    return cliente["nome"] if cliente else "?"


def cliente_por_id(cliente_id):
    return CLIENTES_POR_ID.get(cliente_id)


def dinheiro(valor):
    return f"R$ {float(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def data_br(valor):
    if not valor:
        return "—"
    return date.fromisoformat(valor).strftime("%d/%m/%Y")


def dias_ate(data_iso):
    return (date.fromisoformat(data_iso) - date.today()).days


def rotulo_unidade(unidade):
    icone, nome = SITUACAO[unidade["situacao"]]
    return f"{unidade['modelo']} — {icone} {nome}"


def exibir_pdf(pdf_bytes, altura=600):
    b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    st.markdown(
        f'<iframe src="data:application/pdf;base64,{b64}" width="100%" height="{altura}" style="border:none;"></iframe>',
        unsafe_allow_html=True,
    )


def limpar_texto_pdf(texto):
    """A fonte padrão do PDF só aceita caracteres latinos; troca os que não aceita."""
    texto = "" if texto is None else str(texto)
    trocas = {"–": "-", "—": "-", "“": '"', "”": '"', "‘": "'", "’": "'", "•": "-", "…": "..."}
    for velho, novo in trocas.items():
        texto = texto.replace(velho, novo)
    return texto.encode("latin-1", "replace").decode("latin-1")


def gerar_pdf_contrato(contrato):
    cliente = cliente_por_id(contrato["cliente_id"])
    itens = banco.listar_contrato_itens(contrato["id"])

    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Cada bloco termina com o cursor de volta na margem esquerda (new_x=LMARGIN).
    # É isso que evita o texto "saindo largo" da folha.
    def bloco(texto, negrito=False, tamanho=10, depois=2, alinhar="L"):
        pdf.set_font("Helvetica", "B" if negrito else "", tamanho)
        pdf.multi_cell(0, 5, limpar_texto_pdf(texto), align=alinhar, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(depois)

    def linha_centralizada(texto, negrito=False, tamanho=10, altura=6):
        pdf.set_font("Helvetica", "B" if negrito else "", tamanho)
        pdf.cell(0, altura, limpar_texto_pdf(texto), align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if os.path.exists("logo.png"):
        pdf.image("logo.png", x=85, w=40)
        pdf.ln(3)
    else:
        linha_centralizada("SCHIAVINATO CONTAINER", negrito=True, tamanho=16, altura=10)
        pdf.ln(2)

    linha_centralizada("CONTRATO DE LOCAÇÃO", negrito=True, tamanho=13, altura=8)
    pdf.ln(5)

    bloco(
        f"LOCADOR: {LOCADOR_NOME}\n"
        f"CNPJ: {LOCADOR_CNPJ}  I.E: {LOCADOR_IE}  INSCR.MUN: {LOCADOR_INSCR_MUN}\n"
        f"Nome Fantasia: {LOCADOR_FANTASIA}\n"
        f"Endereço: {LOCADOR_ENDERECO}\n"
        f"Telefone: {LOCADOR_TELEFONE}",
        depois=4,
    )

    bloco(
        f"LOCATÁRIO: Nome/Razão Social: {cliente['nome']}\n"
        f"CPF/CNPJ: {cliente['doc'] or 'Não informado'}\n"
        f"Endereço Locatário: {cliente['endereco'] or 'Não informado'}\n"
        f"Endereço Obra: {contrato['endereco'] or 'Não informado'}\n"
        f"Telefone: {cliente['telefone'] or 'Não informado'}\n"
        f"Vencimento: {data_br(contrato['vencimento'])}",
        depois=5,
    )

    bloco("EQUIPAMENTOS LOCADOS", negrito=True, depois=1)
    for item in itens:
        em_uso = item["quantidade"] - item["quantidade_devolvida"]
        bloco(
            f"{item['tipo']} - {item['modelo']}\n"
            f"Quantidade contratada: {item['quantidade']}  |  Em uso: {em_uso}\n"
            f"Valor unitário mensal: {dinheiro(item['valor_unitario'])}",
            depois=2,
        )
    pdf.ln(2)

    def clausula(titulo, texto):
        bloco(titulo, negrito=True, depois=0)
        bloco(texto, depois=3)

    clausula(
        "CLÁUSULA 1 - OBJETIVO (RESPONSABILIDADE INTEGRAL)",
        "O presente contrato tem por objeto a locação dos equipamentos discriminados neste documento, "
        "entregues em perfeitas condições de uso, funcionamento e segurança, obrigando-se o LOCATÁRIO "
        "a devolvê-los no mesmo estado, ressalvado apenas o desgaste natural decorrente do uso regular.",
    )
    clausula(
        "CLÁUSULA 2 - PRAZO (OBRIGAÇÃO CERTA E EXIGÍVEL)",
        "A permanência dos equipamentos após o término do prazo implica renovação automática da cobrança, "
        "nas mesmas condições financeiras, até a devolução efetiva.",
    )
    clausula(
        "CLÁUSULA 3 - AGENDAMENTO E DEVOLUÇÃO",
        "A retirada e devolução dos equipamentos deverão ser obrigatoriamente agendadas com antecedência "
        "mínima de 5 (cinco) dias antes do vencimento.",
    )
    clausula(
        "CLÁUSULA 4 - VALOR",
        f"O valor total mensal da locação é de {dinheiro(contrato['valor'])}.",
    )
    clausula(
        "CLÁUSULA 5 - MULTA, JUROS E CORREÇÃO",
        "Multa de 10% sobre o débito, juros de 1% ao mês e correção monetária.",
    )
    clausula(
        "CLÁUSULA 6 - NOTA PROMISSÓRIA",
        f"O LOCATÁRIO emite NOTA PROMISSÓRIA no valor de {dinheiro(VALOR_NOTA_PROMISSORIA)}.",
    )
    clausula(
        "CLÁUSULA 7 - PROTESTO E COBRANÇA JUDICIAL",
        "O inadimplemento autoriza protesto e cobrança judicial na forma da lei.",
    )
    clausula(
        "CLÁUSULA 8 - LIMPEZA",
        "A devolução em condições inadequadas poderá gerar cobrança adicional.",
    )
    clausula(
        "CLÁUSULA 9 - DANOS, FURTO OU ROUBO",
        "O LOCATÁRIO responde por danos, perda, furto ou roubo dos equipamentos.",
    )
    clausula(
        "CLÁUSULA 10 - FORO",
        "Fica eleito o Foro da Comarca de Sertãozinho/SP.",
    )

    pdf.ln(12)
    linha_centralizada("_" * 50)
    linha_centralizada(cliente["nome"])
    linha_centralizada("LOCATÁRIO")

    return bytes(pdf.output())


def render_equipamento_card(r, unidades):
    emoji = EMOJIS.get(r["tipo"], "📦")
    with st.container(border=True):
        st.subheader(f"{emoji} {r['modelo']}")
        c1, c2, c3 = st.columns(3)
        c1.metric("Total", r["total"])
        c2.metric("Disponíveis", r["disponiveis"])
        c3.metric("Alugados", r["alugados"])

        extras = []
        if r["aguardando"]:
            extras.append(f"🟠 {r['aguardando']} aguardando retirada")
        if r["manutencao"]:
            extras.append(f"🟡 {r['manutencao']} em manutenção")
        if extras:
            st.caption(" · ".join(extras))

        with st.expander("Ver / editar unidades"):
            por_id = {u["id"]: u for u in unidades}
            escolhido = st.selectbox(
                "Unidade",
                options=list(por_id.keys()),
                format_func=lambda i: rotulo_unidade(por_id[i]),
                key=f"unidade_{r['tipo']}_{r['modelo']}",
            )
            equip = por_id[escolhido]

            icone, nome_situacao = SITUACAO[equip["situacao"]]
            st.write(f"**Situação:** {icone} {nome_situacao}")
            if equip["ultimo_endereco"]:
                st.caption(
                    f"📍 Último local: {equip['ultimo_endereco']} · "
                    f"{equip['ultimo_cliente'] or 'cliente não registrado'} · "
                    f"desde {data_br(equip['ultima_locacao_em'])}"
                )
            else:
                st.caption("📍 Ainda sem locação registrada.")

            if equip["situacao"] == "aguardando":
                st.warning(f"Ainda na obra desde {data_br(equip['aguardando_desde'])}.")
                if st.button("✅ Marcar como retirado", key=f"retirar_card_{equip['id']}"):
                    banco.marcar_retirado(equip["id"])
                    guardar_mensagem("Equipamento retirado — voltou para o pátio.")
                    st.rerun()

            with st.form(f"form_unidade_{equip['id']}"):
                novo_modelo = st.text_input("Modelo", value=equip["modelo"])
                tipo_atual = equip["tipo"] if equip["tipo"] in TIPOS_EQUIPAMENTO else TIPOS_EQUIPAMENTO[0]
                novo_tipo = st.selectbox("Tipo", TIPOS_EQUIPAMENTO, index=TIPOS_EQUIPAMENTO.index(tipo_atual))
                nova_voltagem = None
                if novo_tipo == "Betoneira":
                    opcoes = ["", "110V", "220V"]
                    atual = equip["voltagem"] if equip["voltagem"] in opcoes else ""
                    nova_voltagem = st.selectbox("Voltagem", opcoes, index=opcoes.index(atual))
                em_manutencao = st.checkbox("🔧 Em manutenção", value=bool(equip["em_manutencao"]))
                observacao = st.text_area(
                    "Observações (defeito, peça aguardando, detalhes...)",
                    value=equip["observacao"] or "",
                )
                salvar = st.form_submit_button("Salvar")

            if salvar:
                banco.atualizar_equipamento(equip["id"], novo_modelo, novo_tipo, nova_voltagem or None)
                banco.atualizar_manutencao(equip["id"], em_manutencao, observacao)
                guardar_mensagem("Equipamento atualizado!")
                st.rerun()


def card_aviso(contrato):
    dias = dias_ate(contrato["vencimento"])
    itens = [i for i in banco.listar_contrato_itens(contrato["id"]) if i["quantidade"] > i["quantidade_devolvida"]]

    with st.container(border=True):
        col1, col2 = st.columns([4, 2])
        with col1:
            st.subheader(nome_cliente(contrato["cliente_id"]))
            st.caption(f"Contrato #{contrato['id']} · 📍 {contrato['endereco'] or 'Endereço não informado'}")
            st.write(" • ".join(f"{i['quantidade'] - i['quantidade_devolvida']}x {i['modelo']}" for i in itens))
        with col2:
            if dias < 0:
                st.error(f"🚨 Vencido há {abs(dias)} dia(s)")
            elif dias == 0:
                st.error("⏰ Vence HOJE")
            else:
                st.warning(f"Vence em {dias} dia(s) ({data_br(contrato['vencimento'])})")
            if contrato["retirada_agendada"]:
                st.info(f"📅 Retirada agendada: {data_br(contrato['retirada_agendada'])}")
            if contrato["notificado"]:
                st.caption("✅ Cliente marcado como avisado")

        b1, b2, b3 = st.columns(3)
        with b1:
            if not contrato["notificado"]:
                if st.button("📲 Avisar cliente", key=f"avisar_{contrato['id']}", use_container_width=True):
                    banco.marcar_notificado(contrato["id"])
                    guardar_mensagem("Cliente marcado como avisado.")
                    st.rerun()
        with b2:
            if st.button("🔄 Renovar +30 dias", key=f"renovar_{contrato['id']}", use_container_width=True):
                banco.renovar_contrato(contrato["id"], 30)
                guardar_mensagem("Contrato renovado por mais 30 dias.")
                st.rerun()
        with b3:
            with st.expander("📅 Agendar retirada"):
                if contrato["retirada_agendada"]:
                    padrao = date.fromisoformat(contrato["retirada_agendada"])
                else:
                    padrao = max(date.fromisoformat(contrato["vencimento"]), date.today())
                data_ret = st.date_input(
                    "Data da retirada", value=padrao, key=f"data_ret_{contrato['id']}", format="DD/MM/YYYY"
                )
                if st.button("Salvar agendamento", key=f"salvar_ret_{contrato['id']}"):
                    banco.agendar_retirada(contrato["id"], data_ret.isoformat())
                    guardar_mensagem(f"Retirada agendada para {data_ret.strftime('%d/%m/%Y')}.")
                    st.rerun()
                if contrato["retirada_agendada"]:
                    if st.button("Cancelar agendamento", key=f"cancel_ret_{contrato['id']}"):
                        banco.agendar_retirada(contrato["id"], None)
                        guardar_mensagem("Agendamento cancelado.")
                        st.rerun()


mostrar_mensagem()

# =====================================================================
# MENU LATERAL + ALERTAS
# =====================================================================
st.sidebar.title("LOCAPRO")

_ativos = [c for c in banco.listar_contratos() if c["status"] == "ativo"]
_vencidos = [c for c in _ativos if dias_ate(c["vencimento"]) < 0]
_retiradas_pendentes = [
    c for c in _ativos if c["retirada_agendada"] and c["retirada_agendada"] <= date.today().isoformat()
]

if _vencidos:
    st.sidebar.error(f"🚨 {len(_vencidos)} contrato(s) vencido(s)")
if _retiradas_pendentes:
    st.sidebar.warning(f"📅 {len(_retiradas_pendentes)} retirada(s) para hoje ou atrasada(s)")

tela = st.sidebar.radio(
    "Navegação",
    ["Painel", "Avisos", "Retiradas", "Clientes", "Equipamentos", "Contratos", "Financeiro", "Excluir"],
)

# =====================================================================
# PAINEL
# =====================================================================
if tela == "Painel":
    st.title("Painel geral")
    contagem = Counter(e["situacao"] for e in banco.listar_equipamentos_com_situacao())

    if _vencidos:
        st.error(f"🚨 {len(_vencidos)} contrato(s) vencido(s). Veja em **Avisos**.")
    if _retiradas_pendentes:
        st.warning(f"📅 {len(_retiradas_pendentes)} retirada(s) para hoje ou atrasada(s). Veja em **Retiradas**.")

    c1, c2, c3 = st.columns(3)
    c1.metric("Contratos ativos", len(_ativos))
    c2.metric("Contratos vencidos", len(_vencidos))
    c3.metric("Retiradas hoje/atrasadas", len(_retiradas_pendentes))

    d1, d2, d3, d4 = st.columns(4)
    d1.metric("🟢 Disponíveis", contagem["disponivel"])
    d2.metric("🔴 Alugados", contagem["alugado"])
    d3.metric("🟠 Aguardando retirada", contagem["aguardando"])
    d4.metric("🟡 Em manutenção", contagem["manutencao"])

# =====================================================================
# AVISOS
# =====================================================================
elif tela == "Avisos":
    st.title("Avisos de vencimento")

    vencidos = sorted(_vencidos, key=lambda c: c["vencimento"])
    vencendo = sorted(
        [c for c in _ativos if 0 <= dias_ate(c["vencimento"]) <= 5], key=lambda c: c["vencimento"]
    )

    st.subheader(f"🚨 Contratos vencidos ({len(vencidos)})")
    if not vencidos:
        st.success("Nenhum contrato vencido. 👏")
    for contrato in vencidos:
        card_aviso(contrato)

    st.subheader(f"⏰ Vencendo em até 5 dias ({len(vencendo)})")
    if not vencendo:
        st.info("Nenhum contrato vencendo nos próximos 5 dias.")
    for contrato in vencendo:
        card_aviso(contrato)

# =====================================================================
# RETIRADAS
# =====================================================================
elif tela == "Retiradas":
    st.title("Retiradas")
    st.caption("Agenda de retiradas e equipamentos que ainda estão nas obras.")
    hoje = date.today()
    aba_agenda, aba_aguardando = st.tabs(["📅 Agenda de retiradas", "🟠 Aguardando retirada"])

    with aba_agenda:
        agendados = sorted([c for c in _ativos if c["retirada_agendada"]], key=lambda c: c["retirada_agendada"])
        sem_agenda = [c for c in _ativos if not c["retirada_agendada"] and dias_ate(c["vencimento"]) <= 7]
        if sem_agenda:
            st.warning(
                f"⚠️ {len(sem_agenda)} contrato(s) vencem em até 7 dias (ou já venceram) "
                "e ainda não têm retirada agendada. Agende na tela **Avisos**."
            )
        if not agendados:
            st.info("Nenhuma retirada agendada.")

        for contrato in agendados:
            dias_ret = (date.fromisoformat(contrato["retirada_agendada"]) - hoje).days
            itens = [i for i in banco.listar_contrato_itens(contrato["id"]) if i["quantidade"] > i["quantidade_devolvida"]]
            with st.container(border=True):
                c1, c2 = st.columns([4, 2])
                c1.subheader(nome_cliente(contrato["cliente_id"]))
                c1.caption(f"Contrato #{contrato['id']} · 📍 {contrato['endereco'] or 'Endereço não informado'}")
                c1.write(" • ".join(f"{i['quantidade'] - i['quantidade_devolvida']}x {i['modelo']}" for i in itens))
                c2.write(f"📅 **{data_br(contrato['retirada_agendada'])}**")
                if dias_ret < 0:
                    c2.error(f"Atrasada há {abs(dias_ret)} dia(s)")
                elif dias_ret == 0:
                    c2.warning("É HOJE")
                else:
                    c2.info(f"Em {dias_ret} dia(s)")

                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("✅ Retirei tudo", key=f"ret_tudo_{contrato['id']}", use_container_width=True):
                        banco.devolver_contrato(contrato["id"], ainda_na_obra=False)
                        guardar_mensagem("Contrato encerrado — equipamentos de volta ao pátio.")
                        st.rerun()
                with b2:
                    if st.button(
                        "🟠 Ainda na obra",
                        key=f"ret_obra_{contrato['id']}",
                        use_container_width=True,
                        help="Encerra o contrato, mas deixa o equipamento marcado como 'aguardando retirada' nesse endereço.",
                    ):
                        banco.devolver_contrato(contrato["id"], ainda_na_obra=True)
                        guardar_mensagem("Contrato encerrado — equipamentos aguardando retirada na obra.")
                        st.rerun()
                with b3:
                    with st.expander("Reagendar / cancelar"):
                        padrao = max(date.fromisoformat(contrato["retirada_agendada"]), hoje)
                        nova = st.date_input(
                            "Nova data", value=padrao, key=f"reag_{contrato['id']}", format="DD/MM/YYYY"
                        )
                        if st.button("Salvar nova data", key=f"reag_salvar_{contrato['id']}"):
                            banco.agendar_retirada(contrato["id"], nova.isoformat())
                            guardar_mensagem("Retirada reagendada.")
                            st.rerun()
                        if st.button("Cancelar agendamento", key=f"reag_cancel_{contrato['id']}"):
                            banco.agendar_retirada(contrato["id"], None)
                            guardar_mensagem("Agendamento cancelado.")
                            st.rerun()

    with aba_aguardando:
        aguardando = [e for e in banco.listar_equipamentos_com_situacao() if e["situacao"] == "aguardando"]
        if not aguardando:
            st.info("Nenhum equipamento aguardando retirada. 👏")

        grupos = {}
        for e in aguardando:
            chave = (e["ultimo_endereco"] or "Endereço não registrado", e["ultimo_cliente"] or "Cliente não registrado")
            grupos.setdefault(chave, []).append(e)

        for numero, ((endereco, cliente), unidades) in enumerate(grupos.items()):
            with st.container(border=True):
                st.subheader(f"📍 {endereco}")
                st.caption(f"Último cliente: {cliente} · {len(unidades)} equipamento(s) ainda na obra")
                for u in unidades:
                    c1, c2 = st.columns([5, 2])
                    if u["aguardando_desde"]:
                        espera = (hoje - date.fromisoformat(u["aguardando_desde"])).days
                        texto_espera = f" — esperando há {espera} dia(s)"
                    else:
                        texto_espera = ""
                    c1.write(f"{EMOJIS.get(u['tipo'], '📦')} **{u['modelo']}**{texto_espera}")
                    if c2.button("✅ Retirado", key=f"ret_lista_{u['id']}"):
                        banco.marcar_retirado(u["id"])
                        guardar_mensagem(f"{u['modelo']} retirado — voltou para o pátio.")
                        st.rerun()
                if len(unidades) > 1:
                    if st.button("✅ Marcar todos como retirados", key=f"ret_grupo_{numero}"):
                        banco.marcar_retirados([u["id"] for u in unidades])
                        guardar_mensagem("Todos os equipamentos desse endereço foram retirados.")
                        st.rerun()

# =====================================================================
# CLIENTES
# =====================================================================
elif tela == "Clientes":
    st.title("Clientes")
    busca = st.text_input("Buscar cliente")
    for cliente in banco.listar_clientes():
        if busca.lower() in cliente["nome"].lower():
            with st.expander(cliente["nome"]):
                st.caption(f"{cliente['doc'] or ''} · {cliente['telefone'] or ''}")
                with st.form(f"editar_cliente_{cliente['id']}"):
                    novo_nome = st.text_input("Nome", value=cliente["nome"])
                    novo_doc = st.text_input("CPF/CNPJ", value=cliente["doc"] or "")
                    novo_telefone = st.text_input("Telefone", value=cliente["telefone"] or "")
                    novo_endereco = st.text_input("Endereço do cliente", value=cliente["endereco"] or "")
                    salvar = st.form_submit_button("Salvar alterações")
                if salvar:
                    banco.atualizar_cliente(cliente["id"], novo_nome, novo_doc, novo_telefone, novo_endereco)
                    guardar_mensagem("Cliente atualizado!")
                    st.rerun()

    st.divider()
    st.subheader("Novo cliente")
    with st.form("novo_cliente"):
        nome = st.text_input("Nome")
        doc = st.text_input("CPF/CNPJ")
        telefone = st.text_input("Telefone")
        endereco_cliente = st.text_input("Endereço do cliente")
        enviado = st.form_submit_button("Cadastrar cliente")
    if enviado:
        if not nome.strip():
            st.error("Informe o nome do cliente.")
        else:
            banco.inserir_cliente(nome, doc, telefone, endereco_cliente)
            guardar_mensagem("Cliente cadastrado!")
            st.rerun()
        st.divider()
    st.subheader("💾 Backup")
    _cfg = backup_clientes.carregar_config()
    _estado = backup_clientes.carregar_estado()
    with st.expander("Pastas de destino do backup"):
        st.caption("Para o Google Drive, use a pasta do 'Google Drive para computador' (ela sobe sozinha pra nuvem).")
        novo_cfg = {
            chave: st.text_input(rotulo, value=_cfg[chave], placeholder=r"Ex: D:\Backup\LocaMais")
            for chave, rotulo in backup_clientes.DESTINOS.items()
        }
        if st.button("Salvar pastas"):
            backup_clientes.salvar_config(novo_cfg)
            guardar_mensagem("Pastas de backup salvas.")
            st.rerun()
    st.caption(
        f"Último backup: {_estado['ultimo_backup'] or 'nunca'} · "
        f"{len(backup_clientes.clientes_novos())} cliente(s) novo(s) ainda sem backup"
    )
    if st.button("💾 Fazer backup agora (SSD + HD + Google Drive)", type="primary"):
        ok, msgs = backup_clientes.fazer_backup()
        (st.success if ok else st.error)("\n\n".join(msgs))

# =====================================================================
# EQUIPAMENTOS
# =====================================================================
elif tela == "Equipamentos":
    st.title("Equipamentos")
    todos = banco.listar_equipamentos_com_situacao()
    aba_estoque, aba_manutencao = st.tabs(["📦 Estoque", "🔧 Em manutenção"])

    with aba_estoque:
        resumo = banco.resumo_estoque(todos)
        busca = st.text_input("🔎 Procurar equipamento")

        tipos_presentes = [t for t in TIPOS_EQUIPAMENTO if any(r["tipo"] == t for r in resumo)]
        tipos_presentes += sorted({r["tipo"] for r in resumo if r["tipo"] and r["tipo"] not in TIPOS_EQUIPAMENTO})

        for tipo in tipos_presentes:
            st.subheader(f"{EMOJIS.get(tipo, '📦')} {tipo}")
            modelos = [r for r in resumo if r["tipo"] == tipo and busca.lower() in r["modelo"].lower()]
            if not modelos:
                st.caption("Nenhum modelo encontrado.")
                continue
            cols = st.columns(3)
            for idx, r in enumerate(modelos):
                unidades = [e for e in todos if e["tipo"] == tipo and banco.base_modelo(e["modelo"]) == r["modelo"]]
                with cols[idx % 3]:
                    render_equipamento_card(r, unidades)

        st.divider()
        st.subheader("Novo equipamento")
        with st.form("novo_equipamento"):
            modelo = st.text_input("Modelo (ex: Betoneira CSM 400L)")
            tipo_novo = st.selectbox("Tipo", TIPOS_EQUIPAMENTO)
            quantidade = st.number_input("Quantidade a cadastrar", min_value=1, value=1, step=1)
            voltagem = None
            if tipo_novo == "Betoneira":
                voltagem = st.selectbox("Voltagem", ["110V", "220V"])
            enviado = st.form_submit_button("Cadastrar equipamento")
        if enviado:
            if not modelo.strip():
                st.error("Informe o modelo.")
            else:
                base = modelo.strip()
                inicio, existentes = banco.proximo_numero(base, tipo_novo)
                numerar = int(quantidade) > 1 or existentes > 0
                for i in range(int(quantidade)):
                    nome_final = f"{base} #{inicio + i:02d}" if numerar else base
                    banco.inserir_equipamento(nome_final, tipo_novo, voltagem)
                guardar_mensagem(f"{int(quantidade)} equipamento(s) cadastrado(s)!")
                st.rerun()

        st.divider()
        with st.expander("⚠️ Importar lista completa de equipamentos (usar só uma vez)"):
            st.write(
                "70 andaimes 1,5x1m, 30 andaimes 1m, 4 banheiros químicos, 15+6+6 betoneiras, "
                "60 containers, 20+10 plataformas, 10 rodízios, 10 travas e 6 sapatas."
            )
            confirmar = st.checkbox("Confirmo que quero importar essa lista agora")
            if st.button("Importar lista") and confirmar:
                banco.popular_estoque_completo()
                guardar_mensagem("Estoque importado!")
                st.rerun()

    with aba_manutencao:
        em_manutencao_lista = [e for e in todos if e["situacao"] == "manutencao"]
        if not em_manutencao_lista:
            st.info("Nenhum equipamento em manutenção.")
        for e in em_manutencao_lista:
            with st.container(border=True):
                c1, c2 = st.columns([5, 2])
                c1.write(f"{EMOJIS.get(e['tipo'], '📦')} **{e['modelo']}**")
                c1.caption(e["observacao"] or "Sem observação — abra o equipamento em 'Estoque' para anotar o defeito.")
                if c2.button("✅ Voltou da manutenção", key=f"volta_manut_{e['id']}"):
                    banco.atualizar_manutencao(e["id"], False, e["observacao"])
                    guardar_mensagem(f"{e['modelo']} voltou da manutenção.")
                    st.rerun()

# =====================================================================
# CONTRATOS
# =====================================================================
elif tela == "Contratos":
    st.title("Contratos")
    hoje = date.today()

    for contrato in sorted(_ativos, key=lambda c: c["vencimento"]):
        dias = dias_ate(contrato["vencimento"])
        itens = banco.listar_contrato_itens(contrato["id"])
        with st.container(border=True):
            cab1, cab2 = st.columns([4, 2])
            cab1.subheader(f"Contrato #{contrato['id']} — {nome_cliente(contrato['cliente_id'])}")
            cab1.caption(f"📍 {contrato['endereco'] or 'Endereço não informado'}")
            cab2.write(f"Vencimento: **{data_br(contrato['vencimento'])}**")
            if dias < 0:
                cab2.error(f"🚨 Vencido há {abs(dias)} dia(s)")
            elif dias <= 5:
                cab2.warning(f"{dias} dia(s) restantes")
            else:
                cab2.success(f"{dias} dias restantes")
            if contrato["retirada_agendada"]:
                cab2.info(f"📅 Retirada agendada: {data_br(contrato['retirada_agendada'])}")

            st.markdown("**Equipamentos do contrato**")
            for item in itens:
                em_uso = item["quantidade"] - item["quantidade_devolvida"]
                if em_uso <= 0:
                    continue
                emoji = EMOJIS.get(item["tipo"], "📦")
                c1, c2, c3 = st.columns([4, 2, 3])
                c1.write(f"{emoji} **{item['modelo']}**")
                c1.caption(
                    f"Contratado: {item['quantidade']} · Em uso: {em_uso} · Devolvidos: {item['quantidade_devolvida']}"
                )
                c2.write(dinheiro(item["valor_unitario"]) + "/un.")
                with c3:
                    with st.expander("↩️ Devolver"):
                        qtd = st.number_input(
                            "Quantidade", min_value=1, max_value=em_uso, value=1, step=1, key=f"qtd_dev_{item['id']}"
                        )
                        destino = st.radio(
                            "Situação do equipamento", [DESTINO_RETIRADO, DESTINO_NA_OBRA], key=f"destino_{item['id']}"
                        )
                        if st.button("Confirmar devolução", key=f"conf_dev_{item['id']}"):
                            if banco.devolver_quantidade_item(item["id"], int(qtd), ainda_na_obra=(destino == DESTINO_NA_OBRA)):
                                if destino == DESTINO_NA_OBRA:
                                    guardar_mensagem("Devolvido — equipamento ficou aguardando retirada na obra.")
                                else:
                                    guardar_mensagem("Equipamento devolvido ao estoque!")
                                st.rerun()

            st.caption(f"💰 Valor mensal: **{dinheiro(contrato['valor'])}**")

            a1, a2, a3, a4 = st.columns(4)
            with a1:
                if st.button("🔄 Renovar +30 dias", key=f"renovar_c_{contrato['id']}", use_container_width=True):
                    banco.renovar_contrato(contrato["id"], 30)
                    guardar_mensagem("Contrato renovado por mais 30 dias.")
                    st.rerun()
            with a2:
                with st.expander("↩️ Devolver contrato inteiro"):
                    destino_total = st.radio(
                        "Situação dos equipamentos", [DESTINO_RETIRADO, DESTINO_NA_OBRA], key=f"destino_total_{contrato['id']}"
                    )
                    if st.button("Confirmar", key=f"devolver_contrato_{contrato['id']}"):
                        banco.devolver_contrato(contrato["id"], ainda_na_obra=(destino_total == DESTINO_NA_OBRA))
                        guardar_mensagem("Contrato encerrado.")
                        st.rerun()
            pdf_key = f"pdf_{contrato['id']}"
            with a3:
                if st.button("📄 Gerar PDF", key=f"gerar_pdf_{contrato['id']}", use_container_width=True):
                    st.session_state[pdf_key] = gerar_pdf_contrato(contrato)

            if pdf_key in st.session_state:
                st.download_button(
                    "⬇️ Baixar PDF",
                    data=st.session_state[pdf_key],
                    file_name=f"contrato_{nome_cliente(contrato['cliente_id']).replace(' ', '_')}_{contrato['id']}.pdf",
                    mime="application/pdf",
                    key=f"baixar_{contrato['id']}",
                )
                with st.expander("👁️ Ver contrato na tela"):
                    exibir_pdf(st.session_state[pdf_key])
            with a4:
                with st.expander("📅 Agendar retirada"):
                    if contrato["retirada_agendada"]:
                        padrao_c = date.fromisoformat(contrato["retirada_agendada"])
                    else:
                        padrao_c = max(date.fromisoformat(contrato["vencimento"]), date.today())
                    data_ret_c = st.date_input(
                        "Data da retirada", value=padrao_c, key=f"data_ret_c_{contrato['id']}", format="DD/MM/YYYY"
                    )
                    if st.button("Salvar agendamento", key=f"salvar_ret_c_{contrato['id']}"):
                        banco.agendar_retirada(contrato["id"], data_ret_c.isoformat())
                        guardar_mensagem(f"Retirada agendada para {data_ret_c.strftime('%d/%m/%Y')}.")
                        st.rerun()

    st.divider()
    st.subheader("Novo contrato")

    if "carrinho_contrato" not in st.session_state:
        st.session_state.carrinho_contrato = {}
    if "categoria_contrato" not in st.session_state:
        st.session_state.categoria_contrato = TIPOS_EQUIPAMENTO[0]

    clientes = banco.listar_clientes()
    if not clientes:
        st.warning("Cadastre um cliente antes de criar um contrato.")
    else:
        cliente_escolhido = st.selectbox("Cliente", [c["id"] for c in clientes], format_func=nome_cliente)
        endereco = st.text_input("Endereço da obra")

        st.markdown("### 1. Escolha a categoria")
        cat_cols = st.columns(4)
        for idx, tipo in enumerate(TIPOS_EQUIPAMENTO):
            with cat_cols[idx % 4]:
                if st.button(f"{EMOJIS.get(tipo, '📦')} {tipo}", key=f"cat_{tipo}", use_container_width=True):
                    st.session_state.categoria_contrato = tipo
                    st.rerun()

        tipo_atual = st.session_state.categoria_contrato
        st.markdown(f"### 2. Escolha o modelo de {EMOJIS.get(tipo_atual, '📦')} {tipo_atual}")
        modelos = [m for m in banco.modelos_disponiveis() if m["tipo"] == tipo_atual]
        if not modelos:
            st.info("Nenhum equipamento cadastrado nessa categoria.")
        else:
            cols = st.columns(3)
            for idx, modelo in enumerate(modelos):
                total_disp = len(modelo["ids_disponiveis"])
                with cols[idx % 3]:
                    with st.container(border=True):
                        st.write(f"**{modelo['modelo']}**")
                        st.caption(f"🟢 {len(modelo['ids_patio'])} no pátio")
                        if modelo["ids_obra"]:
                            st.caption(
                                f"🟠 {len(modelo['ids_obra'])} aguardando retirada "
                                "(dá pra levar direto de uma obra pra outra)"
                            )
                        if total_disp == 0:
                            st.warning("Sem unidades disponíveis")
                        else:
                            chave_base = f"{tipo_atual}_{modelo['modelo']}".replace(" ", "_").replace("/", "_")
                            qtd = st.number_input(
                                "Quantidade", min_value=1, max_value=total_disp, value=1, step=1, key=f"q_{chave_base}"
                            )
                            valor_unit = st.number_input(
                                "Valor mensal por unidade (R$)", min_value=0.0, step=10.0, key=f"v_{chave_base}"
                            )
                            if st.button("➕ Adicionar ao contrato", key=f"btn_{chave_base}", use_container_width=True):
                                st.session_state.carrinho_contrato[(tipo_atual, modelo["modelo"])] = {
                                    "tipo": tipo_atual,
                                    "modelo": modelo["modelo"],
                                    "quantidade": int(qtd),
                                    "valor_unitario": float(valor_unit),
                                }
                                st.rerun()

        st.markdown("### 3. Equipamentos selecionados")
        carrinho = st.session_state.carrinho_contrato
        if not carrinho:
            st.info("Nenhum equipamento adicionado ainda.")
        else:
            total = 0.0
            for chave, item in list(carrinho.items()):
                subtotal = item["quantidade"] * item["valor_unitario"]
                total += subtotal
                c1, c2, c3, c4 = st.columns([4, 2, 2, 1])
                c1.write(f"{EMOJIS.get(item['tipo'], '📦')} **{item['modelo']}**")
                c1.caption(f"{item['quantidade']} unidade(s)")
                c2.write(dinheiro(item["valor_unitario"]) + "/un.")
                c3.write(dinheiro(subtotal))
                if c4.button("❌", key=f"rem_{item['tipo']}_{item['modelo']}"):
                    del st.session_state.carrinho_contrato[chave]
                    st.rerun()
            st.markdown(f"**Valor mensal total: {dinheiro(total)}**")

            col1, col2 = st.columns(2)
            with col1:
                dias_contrato = st.number_input("Duração (dias)", min_value=1, value=30, step=1, key="dias_novo_contrato")
            with col2:
                if st.button("🧹 Limpar seleção", key="limpar_carrinho"):
                    st.session_state.carrinho_contrato = {}
                    st.rerun()

            if st.button("✅ Criar contrato", type="primary", use_container_width=True):
                if not endereco.strip():
                    st.error("Informe o endereço da obra — ele fica registrado como último local do equipamento.")
                else:
                    contrato_criado = None
                    try:
                        disponiveis_agora = banco.modelos_disponiveis()
                        itens_finais = []
                        for item in carrinho.values():
                            grupo = next(
                                (m for m in disponiveis_agora if m["tipo"] == item["tipo"] and m["modelo"] == item["modelo"]),
                                None,
                            )
                            if not grupo or len(grupo["ids_disponiveis"]) < item["quantidade"]:
                                raise ValueError(f"Não há {item['quantidade']} unidade(s) disponível(is) de {item['modelo']}.")
                            item_final = dict(item)
                            item_final["equipamento_ids"] = grupo["ids_disponiveis"][: item["quantidade"]]
                            itens_finais.append(item_final)
                        contrato_criado = banco.inserir_contrato(
                            cliente_escolhido, endereco.strip(), hoje + timedelta(days=int(dias_contrato)), itens_finais
                        )
                    except Exception as exc:
                        st.error(f"Não foi possível criar o contrato: {exc}")
                    if contrato_criado:
                        st.session_state.carrinho_contrato = {}
                        guardar_mensagem(f"Contrato #{contrato_criado} criado com sucesso!")
                        st.rerun()

# =====================================================================
# FINANCEIRO
# =====================================================================
elif tela == "Financeiro":
    st.title("Financeiro")
    recebido = sum(c["valor"] for c in _ativos if c["pagamento"] == "pago")
    pendente = sum(c["valor"] for c in _ativos if c["pagamento"] == "pendente")
    atrasado = sum(c["valor"] for c in _ativos if c["pagamento"] == "atrasado")
    c1, c2, c3 = st.columns(3)
    c1.metric("Recebido", dinheiro(recebido))
    c2.metric("Pendente", dinheiro(pendente))
    c3.metric("Atrasado", dinheiro(atrasado))
    st.divider()

    icones = {"pago": "🟢", "pendente": "🟡", "atrasado": "🔴"}
    for contrato in _ativos:
        with st.container(border=True):
            c1, c2 = st.columns([4, 2])
            c1.write(f"**Contrato #{contrato['id']} — {nome_cliente(contrato['cliente_id'])}**")
            c1.caption(f"{dinheiro(contrato['valor'])}/mês")
            c2.write(f"{icones.get(contrato['pagamento'], '⚪')} {contrato['pagamento'].capitalize()}")
            opcoes = [o for o in ["pago", "pendente", "atrasado"] if o != contrato["pagamento"]]
            sub = st.columns(len(opcoes))
            for idx, opcao in enumerate(opcoes):
                if sub[idx].button(opcao.capitalize(), key=f"pag_{contrato['id']}_{opcao}"):
                    banco.atualizar_pagamento(contrato["id"], opcao)
                    st.rerun()
            itens = banco.listar_contrato_itens(contrato["id"])
            st.caption(
                " | ".join(
                    f"{i['quantidade'] - i['quantidade_devolvida']}x {i['modelo']}"
                    for i in itens
                    if i["quantidade"] > i["quantidade_devolvida"]
                )
            )

# =====================================================================
# EXCLUIR
# =====================================================================
elif tela == "Excluir":
    st.title("Excluir registros")
    aba1, aba2 = st.tabs(["Clientes", "Equipamentos"])

    with aba1:
        clientes_lista = banco.listar_clientes()
        if clientes_lista:
            opcoes = {f"{c['id']} - {c['nome']}": c["id"] for c in clientes_lista}
            selecionado = st.selectbox("Selecione o cliente", list(opcoes.keys()))
            if st.button("Excluir cliente"):
                if banco.excluir_cliente(opcoes[selecionado]):
                    guardar_mensagem("Cliente excluído!")
                    st.rerun()
                else:
                    st.error("Esse cliente tem contratos registrados e não pode ser excluído.")
        else:
            st.info("Nenhum cliente cadastrado.")

    with aba2:
        equipamentos_lista = banco.listar_equipamentos()
        if equipamentos_lista:
            opcoes = {f"{e['id']} - {e['modelo']}": e["id"] for e in equipamentos_lista}
            selecionado = st.selectbox("Selecione o equipamento", list(opcoes.keys()))
            if st.button("Excluir equipamento"):
                if banco.excluir_equipamento(opcoes[selecionado]):
                    guardar_mensagem("Equipamento excluído!")
                    st.rerun()
                else:
                    st.error("Esse equipamento está em um contrato ativo e não pode ser excluído.")
        else:
            st.info("Nenhum equipamento cadastrado.")

# =====================================================================
# Pede ao navegador para NÃO traduzir a página (evita palavras trocadas)
# =====================================================================
components.html(
    """
    <script>
      const raiz = window.parent.document.documentElement;
      raiz.setAttribute("lang", "pt-BR");
      raiz.setAttribute("translate", "no");
      raiz.classList.add("notranslate");
    </script>
    """,
    height=0,
)