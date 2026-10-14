"""Backup do LocaMais: clientes novos (CSV) + cópia do banco, para SSD, HD e Google Drive.

Google Drive: usa a pasta do "Google Drive para computador" (que sincroniza sozinha com a nuvem).
Os destinos ficam salvos em backup_config.json e são escolhidos na tela Clientes.
"""
import csv
import json
import os
import shutil
import sqlite3
from datetime import datetime

import banco

ARQ_CONFIG = "backup_config.json"
ARQ_ESTADO = "backup_estado.json"
HORA_BACKUP_AUTOMATICO = 17  # a partir das 17h, 1x por dia

DESTINOS = {"ssd": "SSD", "hd": "HD", "drive": "Google Drive (pasta sincronizada)"}


def _ler(arquivo, padrao):
    try:
        with open(arquivo, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def _gravar(arquivo, dados):
    with open(arquivo, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


def carregar_config():
    config = _ler(ARQ_CONFIG, {})
    return {chave: config.get(chave, "") for chave in DESTINOS}


def salvar_config(config):
    _gravar(ARQ_CONFIG, {k: (v or "").strip() for k, v in config.items()})


def carregar_estado():
    estado = _ler(ARQ_ESTADO, {})
    return {
        "ultimo_cliente_id": int(estado.get("ultimo_cliente_id", 0)),
        "ultimo_backup": estado.get("ultimo_backup"),
        "ultimo_automatico": estado.get("ultimo_automatico"),
    }


def clientes_novos():
    ultimo = carregar_estado()["ultimo_cliente_id"]
    return [c for c in banco.listar_clientes() if c["id"] > ultimo]


def fazer_backup(automatico=False):
    """Retorna (ok, mensagens). Só marca os clientes como 'já salvos' se pelo menos um destino deu certo."""
    config = carregar_config()
    destinos = {k: v for k, v in config.items() if v}
    if not destinos:
        return False, ["Nenhuma pasta de backup configurada."]

    novos = clientes_novos()
    agora = datetime.now()
    carimbo = agora.strftime("%Y-%m-%d_%H%M")
    mensagens = []
    algum_ok = False

    for chave, pasta in destinos.items():
        nome = DESTINOS[chave]
        try:
            os.makedirs(pasta, exist_ok=True)

            # 1) cópia completa e consistente do banco (contratos, equipamentos, clientes)
            origem = sqlite3.connect(banco.DB_NAME)
            destino = sqlite3.connect(os.path.join(pasta, f"locapro_{carimbo}.db"))
            origem.backup(destino)
            destino.close()
            origem.close()

            # 2) planilha só com os clientes novos desde o último backup
            if novos:
                caminho_csv = os.path.join(pasta, f"clientes_novos_{carimbo}.csv")
                with open(caminho_csv, "w", newline="", encoding="utf-8-sig") as f:
                    escritor = csv.writer(f, delimiter=";")
                    escritor.writerow(["id", "nome", "cpf_cnpj", "telefone", "endereco"])
                    for c in novos:
                        escritor.writerow([c["id"], c["nome"], c["doc"], c["telefone"], c["endereco"]])

            mensagens.append(f"✅ {nome}: ok")
            algum_ok = True
        except Exception as exc:
            mensagens.append(f"❌ {nome}: falhou ({exc})")

    if algum_ok:
        estado = carregar_estado()
        if novos:
            estado["ultimo_cliente_id"] = max(c["id"] for c in novos)
        estado["ultimo_backup"] = agora.strftime("%d/%m/%Y %H:%M")
        if automatico:
            estado["ultimo_automatico"] = agora.date().isoformat()
        _gravar(ARQ_ESTADO, estado)
        mensagens.append(f"{len(novos)} cliente(s) novo(s) incluído(s) neste backup.")
    return algum_ok, mensagens


def backup_automatico_se_for_hora():
    """Chame ao abrir o app. Faz o backup 1x por dia depois das 17h, se houver pasta configurada."""
    agora = datetime.now()
    if agora.hour < HORA_BACKUP_AUTOMATICO:
        return None
    if carregar_estado()["ultimo_automatico"] == agora.date().isoformat():
        return None
    if not any(carregar_config().values()):
        return None
    return fazer_backup(automatico=True)
