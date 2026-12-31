import streamlit as st
import pandas as pd
import datetime
from datetime import datetime as dt_internal
import io
import requests
import base64
import re
import time
from fpdf import FPDF
import plotly.express as px
import psycopg2

# ==============================================================================
# 1. CONFIGURAÇÃO GLOBAL DA PÁGINA E ESTILOS CSS (BRANCO GELO + VERMELHO SANGUE)
# ==============================================================================
st.set_page_config(page_title="Portal Levo & Lavo - Central de Operações", layout="wide", page_icon="🧼")

st.markdown("""
    <style>
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #F4F6F9 !important;
    }
    [data-testid="stSidebar"] { 
        background-color: #EBF0F5 !important; 
        border-right: 1px solid #d1d9e6; 
    }
    .stButton>button, [data-testid="stFormSubmitButton"]>button, .stDownloadButton>button { 
        background-color: #8A0303 !important; 
        color: #FFFFFF !important; 
        border: none !important;
        border-radius: 12px !important; 
        font-weight: 600 !important;
        transition: all 0.2s ease-in-out !important;
    }
    .stButton>button:hover, [data-testid="stFormSubmitButton"]>button:hover, .stDownloadButton>button:hover { 
        background-color: #660000 !important; 
        color: #FFFFFF !important;
        box-shadow: 0 4px 12px rgba(138, 3, 3, 0.35) !important;
    }
    .stTextInput>div>div>input, .stSelectbox>div>div>div, .stNumberInput>div>div>input, .stDataEditor { 
        border-radius: 12px !important; 
        background-color: #FFFFFF !important;
    }
    h1, h2, h3 { color: #1E3A8A; font-family: 'Segoe UI', sans-serif; }
    [data-testid="stForm"], div[data-testid="stExpander"], .stMetric { 
        border-radius: 20px !important; 
        border: 1px solid #e2e8f0 !important; 
        background-color: #FFFFFF !important; 
        padding: 30px !important; 
        box-shadow: 0 12px 30px rgba(15, 23, 42, 0.06) !important; 
        margin-bottom: 25px !important;
    }
    div.block-container div[data-testid="stHorizontalBlock"] {
        background: #FFFFFF !important;
        padding: 15px 25px !important;
        border-radius: 20px !important;
        box-shadow: 0 10px 25px rgba(15, 23, 42, 0.06) !important; 
        margin-bottom: 25px !important;
        border: 1px solid #e2e8f0 !important;
    }
    div[data-testid="stVComponent"] > div[data-margin="true"], div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 20px !important;
        border: 1px solid #e2e8f0 !important;
        background-color: #FFFFFF !important;
        padding: 25px !important;
        box-shadow: 0 12px 30px rgba(15, 23, 42, 0.06) !important;
        margin-bottom: 25px !important;
    }
    .pt-box { 
        border: 3px double #8A0303; 
        padding: 20px; 
        background-color: #FFF5F5; 
        color: #000000; 
        font-family: monospace; 
        border-radius: 5px; 
    }
    .pt-title { text-align: center; color: #8A0303; margin-bottom: 20px; }
    </style>
    """, unsafe_allow_html=True)

# ==============================================================================
# 2. CONSTANTES, FUNÇÕES AUXILIARES E GERADORES DE PDF
# ==============================================================================
ITENS_DOBRAGEM = ["Lençol", "Fronha", "Capote", "Camisola", "Oleado", "Calça", "Camisa", "Cobertor", "Colcha", "Toalha", "Traçado"]

CAPACIDADE_LAVADORAS = {
    "Lavadora 01 (120kg)": 120.0,
    "Lavadora 02 (120kg)": 120.0,
    "Lavadora 03 (100kg)": 100.0,
    "Lavadora 04 (60kg)": 60.0,
    "Lavadora 05 (50kg)": 50.0
}

NIVEIS_SUJIDADE = {
    "Muita Sujidade": "Nível Máximo de Lavagem",
    "Pouca Sujidade": "Nível Médio de Lavagem",
    "Quase Nenhuma Sujidade": "Nível Baixo de Lavagem"
}

def seletor_data_hora(label, chave):
    c1, c2 = st.columns(2)
    d = c1.date_input(f"Data ({label}):", datetime.date.today(), key=f"d_{chave}")
    h = c2.time_input(f"Hora ({label}):", dt_internal.now().time(), key=f"h_{chave}")
    return f"{d.strftime('%Y-%m-%d')} {h.strftime('%H:%M:%S')}"

def obter_imagem_base64(caminho_arquivo):
    try:
        with open(caminho_arquivo, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    except Exception:
        return None

def exibir_marca_desenvolvedor():
    logo_dev_b64 = obter_imagem_base64("logo1.png")
    if logo_dev_b64:
        st.markdown(
            f"""
            <div style="position: fixed; bottom: 55px; right: 20px; z-index: 99999; text-align: center; background: rgba(255, 255, 255, 0.90); padding: 8px 12px; border-radius: 14px; border: 1px solid #e2e8f0; box-shadow: 0 4px 15px rgba(0, 0, 0, 0.08);">
                <span style="font-size: 9px; color: #64748b; font-weight: 600; text-transform: uppercase; display: block; margin-bottom: 3px;">Desenvolvido por</span>
                <img src="data:image/png;base64,{logo_dev_b64}" width="80">
            </div>
            """,
            unsafe_allow_html=True
        )

exibir_marca_desenvolvedor()

def eh_admin():
    perfil = str(st.session_state.get('usuario_funcao', '')).strip().lower()
    return perfil in ['administrador', 'diretoria', 'admin']

def obter_operador_e_horario(label_etapa, chave):
    usuario_logado = st.session_state.get('usuario_nome', 'Operador')
    if eh_admin():
        st.info("🔓 **Modo Administrador:** Selecione ou digite o operador e ajuste a data/hora.")
        df_ops = consultar_sqlite("SELECT nome FROM operadores")
        lista_ops = sorted(df_ops['nome'].dropna().unique().tolist()) if not df_ops.empty and 'nome' in df_ops.columns else []
        if usuario_logado not in lista_ops:
            lista_ops.insert(0, usuario_logado)
        lista_ops.append("➕ Digitar outro nome...")
        
        c_op1, c_op2 = st.columns(2)
        with c_op1:
            op_escolhido = st.selectbox(f"Operador ({label_etapa}):", lista_ops, key=f"sel_op_{chave}")
        with c_op2:
            if op_escolhido == "➕ Digitar outro nome...":
                op_final = st.text_input("Digite o nome do operador:", key=f"txt_op_{chave}")
            else:
                op_final = op_escolhido
                st.text_input("Operador Selecionado:", value=op_final, disabled=True, key=f"dis_op_{chave}")
        dt_str = seletor_data_hora(label_etapa, chave)
        return (op_final.strip() if op_final else usuario_logado), dt_str
    else:
        dt_agora = dt_internal.now().strftime("%Y-%m-%d %H:%M:%S")
        st.caption(f"👤 **Operador:** {usuario_logado} | 🕒 **Horário Automático:** {dt_agora}")
        return usuario_logado, dt_agora

def gerar_pdf_gerencial(df, titulo_relatorio, subtitulo=""):
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_font("Arial", "B", 15)
    pdf.set_text_color(30, 58, 138)
    pdf.cell(0, 10, titulo_relatorio.encode('latin-1', 'replace').decode('latin-1'), ln=True, align="C")
    pdf.set_font("Arial", "", 10)
    pdf.set_text_color(100, 116, 139)
    info_emissao = f"{subtitulo} | Emitido em: {dt_internal.now().strftime('%d/%m/%Y %H:%M')} por {st.session_state.get('usuario_nome', 'Sistema')}"
    pdf.cell(0, 6, info_emissao.encode('latin-1', 'replace').decode('latin-1'), ln=True, align="C")
    pdf.ln(6)

    if df.empty:
        pdf.set_font("Arial", "I", 11)
        pdf.cell(0, 10, "Nenhum dado registrado para este periodo.", ln=True, align="C")
        return bytes(pdf.output())

    colunas = [str(c) for c in df.columns]
    largura_col = 277.0 / max(len(colunas), 1)
    pdf.set_fill_color(138, 3, 3)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Arial", "B", 8)
    for col in colunas:
        pdf.cell(largura_col, 8, col[:22].encode('latin-1', 'replace').decode('latin-1'), border=1, align="C", fill=True)
    pdf.ln()

    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Arial", "", 8)
    for idx, row in df.iterrows():
        pdf.set_fill_color(244, 246, 249) if idx % 2 == 1 else pdf.set_fill_color(255, 255, 255)
        for col in colunas:
            val_str = str(row[col]) if pd.notna(row[col]) else "-"
            pdf.cell(largura_col, 7, val_str[:24].encode('latin-1', 'replace').decode('latin-1'), border=1, align="C", fill=True)
        pdf.ln()
    return bytes(pdf.output())

# ==============================================================================
# 3. CONEXÃO DEFINITIVA COM O SUPABASE E POSTGRESQL
# ==============================================================================
projeto_id = "otlzkpjlzorxdhagqksf"
SUPABASE_URL = f"https://{projeto_id}.supabase.co"
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "sb_publishable_UtC2lBc6OwE0ZrWFpL7U9g_VuTjjjSw").strip()
if st.button("🔄 Ler Tabela 'hospitais' Agora"):
        r_get = requests.get(
            f"{SUPABASE_URL}/rest/v1/hospitais?select=*",
            headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"}
        )
        st.write(f"**Código HTTP:** `{r_get.status_code}`")
        st.json(r_get.json() if r_get.status_code == 200 else {"erro": r_get.text})
def _sb_headers(prefer=""):
    h = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json"}
    if prefer: h["Prefer"] = prefer
    return h

def buscar_supabase(tabela: str, filtro: str = ""):
    url = f"{SUPABASE_URL}/rest/v1/{tabela}?select=*{('&' + filtro) if filtro else ''}"
    try:
        res = requests.get(url, headers=_sb_headers())
        if res.status_code == 200: return res.json()
    except Exception: pass
    return []

def inserir_supabase(tabela: str, payload: dict):
    try:
        res = requests.post(
            f"{SUPABASE_URL}/rest/v1/{tabela}", 
            headers=_sb_headers("return=representation"), 
            json=payload
        )
        if 200 <= res.status_code <= 299:
            time.sleep(0.35)
            return True
        else:
            st.error(f"Erro ao gravar na tabela '{tabela}' (Código {res.status_code}): {res.text}")
            return False
    except Exception as e:
        st.error(f"Falha de conexão com o Supabase: {e}")
        return False

def atualizar_supabase(tabela: str, payload: dict, filtro: str):
    try:
        res = requests.patch(
            f"{SUPABASE_URL}/rest/v1/{tabela}?{filtro}", 
            headers=_sb_headers("return=representation"), 
            json=payload
        )
        if 200 <= res.status_code <= 299:
            if res.json() == []:
                st.warning(f"⚠️ O Supabase recebeu o comando em '{tabela}', mas 0 linhas foram alteradas (verifique o RLS).")
            time.sleep(0.35)
            return True
        else:
            st.error(f"Erro ao atualizar '{tabela}' (Código {res.status_code}): {res.text}")
            return False
    except Exception as e:
        st.error(f"Falha de conexão ao atualizar: {e}")
        return False

def excluir_supabase(tabela: str, coluna_id: str, valor_id):
    try:
        val_enc = requests.utils.quote(str(valor_id))
        res = requests.delete(f"{SUPABASE_URL}/rest/v1/{tabela}?{coluna_id}=eq.{val_enc}", headers=_sb_headers())
        if 200 <= res.status_code <= 299:
            time.sleep(0.35)
            return True
    except Exception: pass
    return False

def consultar_sqlite(sql, params={}):
    sql_limpo = " ".join(sql.strip().split())
    if "MAX(id)" in sql_limpo:
        m = re.search(r'FROM\s+(\w+)', sql_limpo, re.IGNORECASE)
        if m:
            dados = buscar_supabase(m.group(1), "order=id.desc&limit=1")
            if dados: return pd.DataFrame([{"mid": dados[0]["id"]}])
        return pd.DataFrame([{"mid": 0}])

    m_tab = re.search(r'FROM\s+(\w+)', sql_limpo, re.IGNORECASE)
    if not m_tab: return pd.DataFrame()
    tabela = m_tab.group(1)

    filtros = []
    m_where = re.search(r'WHERE\s+(.+?)(?:\s+ORDER|\s+GROUP|\s+LIMIT|$)', sql_limpo, re.IGNORECASE)
    if m_where:
        conds = re.split(r'\s+AND\s+', m_where.group(1), flags=re.IGNORECASE)
        for c in conds:
            c = c.strip()
            if "!=" in c:
                col, val = [x.strip() for x in c.split("!=", 1)]
                val = params[val[1:]] if val.startswith(":") else val.strip("'\"")
                filtros.append(f"{col}=neq.{requests.utils.quote(str(val))}")
            elif " IN " in c.upper():
                col, vals_raw = re.split(r'\s+IN\s+', c, flags=re.IGNORECASE)
                vals = [requests.utils.quote(v.strip().strip("'\"")) for v in vals_raw.strip("()").split(",")]
                filtros.append(f"{col.strip()}=in.({','.join(vals)})")
            elif "=" in c:
                col, val = [x.strip() for x in c.split("=", 1)]
                val = params[val[1:]] if val.startswith(":") else val.strip("'\"")
                filtros.append(f"{col}=eq.{requests.utils.quote(str(val))}")

    if "ORDER BY id DESC" in sql_limpo.upper():
        filtros.append("order=id.desc")
    elif "ORDER BY data DESC" in sql_limpo.upper():
        filtros.append("order=data.desc,id.desc")

    dados = buscar_supabase(tabela, "&".join(filtros))
    df = pd.DataFrame(dados)
    if df.empty: return df

    if "GROUP BY categoria" in sql_limpo and "categoria" in df.columns and "quantidade" in df.columns:
        return df.groupby("categoria")["quantidade"].sum().reset_index().rename(columns={"quantidade": "total"})
    return df

def executar_sqlite(sql, params={}):
    sql_limpo = " ".join(sql.strip().split())
    if sql_limpo.upper().startswith("CREATE TABLE"): return

    m_ins = re.match(r'INSERT INTO\s+(\w+)\s*\((.+?)\)\s*VALUES\s*\((.+?)\)', sql_limpo, re.IGNORECASE)
    if m_ins:
        tabela = m_ins.group(1)
        cols = [c.strip() for c in m_ins.group(2).split(",")]
        vals_raw = [v.strip() for v in m_ins.group(3).split(",")]
        payload = {}
        for col, v in zip(cols, vals_raw):
            if v.startswith(":"): payload[col] = params.get(v[1:])
            else:
                v_clean = v.strip("'\"")
                try: payload[col] = float(v_clean) if "." in v_clean else int(v_clean)
                except ValueError: payload[col] = v_clean
        res = requests.post(f"{SUPABASE_URL}/rest/v1/{tabela}", headers=_sb_headers("return=representation"), json=payload)
        if not (200 <= res.status_code <= 299): st.error(f"Erro ao gravar em '{tabela}': {res.text}")
        else: time.sleep(0.35)
        return

    m_upd = re.match(r'UPDATE\s+(\w+)\s+SET\s+(.+?)\s+WHERE\s+(.+)', sql_limpo, re.IGNORECASE)
    if m_upd:
        tabela = m_upd.group(1)
        sets = re.split(r',\s*(?=[a-zA-Z0-9_]+\s*=)', m_upd.group(2))
        payload = {}
        for s in sets:
            col, v = [x.strip() for x in s.split("=", 1)]
            if v.upper() == "NULL": payload[col] = None
            elif v.startswith(":"): payload[col] = params.get(v[1:])
            else:
                v_clean = v.strip("'\"")
                try: payload[col] = float(v_clean) if "." in v_clean else int(v_clean)
                except ValueError: payload[col] = v_clean
        w_col, w_val = [x.strip() for x in m_upd.group(3).split("=", 1)]
        w_val = params.get(w_val[1:]) if w_val.startswith(":") else w_val.strip("'\"")
        w_val_url = requests.utils.quote(str(w_val))
        res = requests.patch(f"{SUPABASE_URL}/rest/v1/{tabela}?{w_col}=eq.{w_val_url}", headers=_sb_headers("return=representation"), json=payload)
        if not (200 <= res.status_code <= 299): st.error(f"Erro ao atualizar '{tabela}': {res.text}")
        else: time.sleep(0.35)
        return

    m_del = re.match(r'DELETE FROM\s+(\w+)(?:\s+WHERE\s+(.+))?', sql_limpo, re.IGNORECASE)
    if m_del:
        tabela = m_del.group(1)
        if m_del.group(2):
            w_col, w_val = [x.strip() for x in m_del.group(2).split("=", 1)]
            w_val = params.get(w_val[1:]) if w_val.startswith(":") else w_val.strip("'\"")
            excluir_supabase(tabela, w_col, w_val)
        else:
            requests.delete(f"{SUPABASE_URL}/rest/v1/{tabela}?id=gt.0", headers=_sb_headers())
            time.sleep(0.35)
        return

def listar_hospitais():
    df_h = consultar_sqlite("SELECT nome FROM hospitais")
    if not df_h.empty and "nome" in df_h.columns:
        return sorted(df_h["nome"].dropna().unique().tolist())
    return ["Hospital A", "Hospital B", "Hospital C"]

def gerar_pdf_fechamento_geral():
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.set_text_color(138, 3, 3)
    pdf.cell(0, 10, "PORTAL LEVO & LAVO - FECHAMENTO EXECUTIVO CONSOLIDADO", ln=True, align="C")
    pdf.set_font("Arial", "", 10)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 6, f"Emitido em: {dt_internal.now().strftime('%d/%m/%Y %H:%M')} | Responsavel: {st.session_state.get('usuario_nome', 'Admin')}", ln=True, align="C")
    pdf.ln(6)

    def desenhar_secao(titulo, df_sec):
        pdf.set_font("Arial", "B", 11)
        pdf.set_text_color(30, 58, 138)
        pdf.cell(0, 8, titulo.encode('latin-1', 'replace').decode('latin-1'), ln=True)
        if df_sec.empty:
            pdf.set_font("Arial", "I", 9)
            pdf.set_text_color(100, 100, 100)
            pdf.cell(0, 6, "Sem registros lancados ate o momento.", ln=True)
            pdf.ln(4)
            return
        cols = [str(c) for c in df_sec.columns]
        larg = 277.0 / max(len(cols), 1)
        pdf.set_fill_color(138, 3, 3)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 8)
        for c in cols:
            pdf.cell(larg, 7, c[:22].encode('latin-1', 'replace').decode('latin-1'), border=1, align="C", fill=True)
        pdf.ln()
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", "", 8)
        for i, r in df_sec.iterrows():
            pdf.set_fill_color(244, 246, 249) if i % 2 == 1 else pdf.set_fill_color(255, 255, 255)
            for c in cols:
                v = str(r[c]) if pd.notna(r[c]) else "-"
                pdf.cell(larg, 6, v[:24].encode('latin-1', 'replace').decode('latin-1'), border=1, align="C", fill=True)
            pdf.ln()
        pdf.ln(5)

    df_l = pd.DataFrame(buscar_supabase("lotes_hosp"))
    if not df_l.empty:
        df_l['peso_entrada'] = pd.to_numeric(df_l['peso_entrada'], errors='coerce').fillna(0)
        df_l['peso_saida'] = pd.to_numeric(df_l['peso_saida'], errors='coerce').fillna(0)
        res_h = df_l.groupby('hospital').agg(Lotes=('id', 'count'), Suja_kg=('peso_entrada', 'sum'), Limpa_kg=('peso_saida', 'sum')).reset_index()
        res_h.columns = ["Hospital", "Qtd Lotes", "Peso Suja (kg)", "Peso Limpa (kg)"]
    else: res_h = pd.DataFrame()
    desenhar_secao("1. PRODUCAO HOSPITALAR POR CLIENTE", res_h)

    df_cr = pd.DataFrame(buscar_supabase("coleta_relave"))
    if not df_cr.empty:
        df_cr['coleta_kg'] = pd.to_numeric(df_cr['coleta_kg'], errors='coerce').fillna(0)
        df_cr['relave_kg'] = pd.to_numeric(df_cr['relave_kg'], errors='coerce').fillna(0)
        res_cr = df_cr.groupby('hospital').agg(Coleta=('coleta_kg', 'sum'), Relave=('relave_kg', 'sum')).reset_index()
        res_cr['Perc_%'] = res_cr.apply(lambda x: round((x['Relave']/x['Coleta'])*100, 2) if x['Coleta'] > 0 else 0.0, axis=1)
        res_cr.columns = ["Hospital", "Coleta Total (kg)", "Relave Total (kg)", "Indice Relave (%)"]
    else: res_cr = pd.DataFrame()
    desenhar_secao("2. BALANCO DE COLETA E INDICE DE RELAVE (%)", res_cr)

    df_g = pd.DataFrame(buscar_supabase("consumo_gas"))
    df_a = pd.DataFrame(buscar_supabase("consumo_agua"))
    tot_gas = pd.to_numeric(df_g['consumo_kg'], errors='coerce').sum() if not df_g.empty else 0.0
    tot_agua = pd.to_numeric(df_a['consumo_m3'], errors='coerce').sum() if not df_a.empty else 0.0
    res_ins = pd.DataFrame([{"Leituras Gas": len(df_g), "Total Gas (kg)": round(tot_gas, 2), "Leituras Agua": len(df_a), "Total Agua (m3)": round(tot_agua, 2)}])
    desenhar_secao("3. RESUMO DE INSUMOS (GAS E AGUA)", res_ins)

    df_est = pd.DataFrame(buscar_supabase("estoque_insumos", "order=local.asc,item.asc"))
    if not df_est.empty:
        res_est = df_est[['local', 'fabricante', 'item', 'unidade', 'estoque_minimo', 'saldo_atual']].copy()
        res_est.columns = ["Local", "Fabricante", "Produto", "Unidade", "Minimo", "Saldo Atual"]
    else: res_est = pd.DataFrame()
    desenhar_secao("4. POSICAO ATUAL DE QUIMICOS E CONSUMIVEIS", res_est)
    return bytes(pdf.output())

db_postgres = None
if "banco_dados" in st.secrets and "uri" in st.secrets["banco_dados"]:
    try: db_postgres = psycopg2.connect(st.secrets["banco_dados"]["uri"])
    except Exception: pass

# ==============================================================================
# 4. SESSÃO, BOAS-VINDAS E LOGIN UNIFICADO
# ==============================================================================
for key, val in {
    'entrou_portal': False, 'logado': False, 'usuario_nome': "", 
    'usuario_funcao': "", 'tambor': [], 'pt_gerada_html': None, 
    'pt_gerada_txt': None, 'pt_os_id': None
}.items():
    if key not in st.session_state:
        st.session_state[key] = val

if not st.session_state['entrou_portal']:
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, col_centro, _ = st.columns([1, 2, 1])
    with col_centro:
        logo_b64 = obter_imagem_base64("logo.png")
        if logo_b64:
            st.markdown(f"<div style='text-align: center;'><img src='data:image/png;base64,{logo_b64}' width='180'></div>", unsafe_allow_html=True)
        else:
            st.markdown("<h1 style='text-align: center; font-size: 60px;'>🧼</h1>", unsafe_allow_html=True)
        st.markdown("<h1 style='text-align: center; color: #1E3A8A; margin-top: 15px; letter-spacing: 2px;'>PORTAL LEVO & LAVO</h1>", unsafe_allow_html=True)
        st.markdown("<p style='text-align: center; color: #64748b; font-size: 16px; margin-bottom: 30px;'>Central de Operações Integradas & Gestão Hospitalar</p>", unsafe_allow_html=True)
        _, col_btn, _ = st.columns([1, 1.5, 1])
        with col_btn:
            if st.button("🚀 Entrar no Portal", use_container_width=True):
                st.session_state['entrou_portal'] = True
                st.rerun()
    st.stop()

if not st.session_state['logado']:
    _, col_b2, _ = st.columns([1, 1.5, 1])
    with col_b2:
        st.markdown("<h2 style='text-align: center; margin-top: 10px;'>Acesso ao Sistema</h2>", unsafe_allow_html=True)
        with st.form("formulario_login_unificado"):
            email_input = st.text_input("Usuário ou E-mail")
            senha_input = st.text_input("Senha", type="password")
            botao_entrar = st.form_submit_button("Entrar", use_container_width=True)
        if botao_entrar:
            if email_input.strip() == "admin@lavolevo.com" and senha_input.strip() == "LavoLevo2026":
                st.session_state.update({'logado': True, 'usuario_nome': "Administrador Geral", 'usuario_funcao': "Diretoria"})
                st.rerun()
            else:
                res_op = consultar_sqlite("SELECT nome, funcao FROM operadores WHERE nome=:u AND senha=:s", {"u": email_input.strip(), "s": senha_input.strip()})
                if not res_op.empty:
                    st.session_state.update({'logado': True, 'usuario_nome': res_op.iloc[0]['nome'], 'usuario_funcao': res_op.iloc[0]['funcao']})
                    st.rerun()
                else:
                    st.error("❌ Credenciais incorretas.")
        if st.button("⬅️ Voltar à Tela Inicial", use_container_width=True):
            st.session_state['entrou_portal'] = False
            st.rerun()
    st.stop()

# ==============================================================================
# 5. CABEÇALHO E AS 7 ABAS DO SISTEMA
# ==============================================================================
col_top1, col_top2 = st.columns([5, 1])
with col_top1:
    st.markdown(f"👤 **Operador:** {st.session_state['usuario_nome']} | **Perfil:** {st.session_state['usuario_funcao']}")
with col_top2:
    if st.button("🚪 Sair", use_container_width=True):
        st.session_state['logado'] = False
        st.rerun()

aba_hospitalar, aba_5w2h, aba_operacional, aba_manutencao, aba_insumos, aba_costura_frota, aba_coleta_dados = st.tabs([
    "🏥 Lavanderia Hospitalar", "📊 Plano 5W2H", "🧼 Controle Operacional",
    "⚙️ Manutenção & PT", "⛽ Insumos & Produtividade", "🧵 Costura & 🚚 Frota", "📥 Coleta de Dados & Sala 101"
])

# ==============================================================================
# APP 1: LAVANDERIA HOSPITALAR PRO (ETAPAS 1 E 2)
# ==============================================================================
with aba_hospitalar:
    st.title("🏥 Gestão Lavanderia Hospitalar Pro")
    menu_h = st.radio(
        "Módulos de Fluxo Hospitalar:", 
        [
            "Painel Geral", "1. Área Suja (Lavagem)", "2. Barreira e Secagem", 
            "3. Dobra e Passadeira", "4. Gaiolas e Expedição", 
            "5. Relatórios e Produtividade", "⚙️ Gestão Interna"
        ], 
        horizontal=True,
        key="menu_fluxo_hospitalar_final"
    )

    # --- PAINEL GERAL + PDF EXECUTIVO CONSOLIDADO ---
    if menu_h == "Painel Geral":
        c_pg1, c_pg2 = st.columns([2, 1])
        with c_pg1:
            st.markdown("### 📈 Lotes em Processamento Ativo")
        with c_pg2:
            if st.button("📄 Gerar PDF Executivo Consolidado", use_container_width=True):
                pdf_geral_bytes = gerar_pdf_fechamento_geral()
                st.download_button(
                    label="📥 Baixar Fechamento Geral (.pdf)",
                    data=pdf_geral_bytes,
                    file_name=f"Fechamento_Geral_LevoLavo_{dt_internal.now().strftime('%Y%m%d')}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
        df_l = consultar_sqlite("SELECT id, hospital, peso_entrada, status, maquina_lavar, nivel_lavagem, entrada_lavagem, op_area_suja FROM lotes_hosp WHERE status != 'Entregue'")
        if not df_l.empty:
            st.dataframe(df_l, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum lote hospitalar em processamento ativo no momento.")

    # --- 1. ÁREA SUJA (LAVAGEM COM TRAVA DE PESO E HORÁRIO LIVRE) ---
    elif menu_h == "1. Área Suja (Lavagem)":
        st.header("📥 1. Área Suja - Recebimento e Lavagem")
        col_m1, col_m2 = st.columns(2)
        with col_m1:
            maq_sel = st.selectbox("Escolha a Lavadora:", list(CAPACIDADE_LAVADORAS.keys()), key="sel_lav_f")
            cap_maxima = CAPACIDADE_LAVADORAS[maq_sel]
        with col_m2:
            suj_sel = st.selectbox("Grau de Sujidade do Lote:", list(NIVEIS_SUJIDADE.keys()), key="sel_suj_f")
            nivel_auto = NIVEIS_SUJIDADE[suj_sel]
            st.info(f"⚙️ **Ciclo Definido:** {nivel_auto}")

        peso_acumulado = sum(float(item['p']) for item in st.session_state.tambor)
        peso_restante = cap_maxima - peso_acumulado

        st.progress(min(peso_acumulado / cap_maxima, 1.0))
        st.caption(f"Capacidade: **{peso_acumulado:.2f} kg** usados / **{cap_maxima:.2f} kg** máximo (Disponível: **{max(peso_restante, 0.0):.2f} kg**)")

        with st.form("form_tambor_f", clear_on_submit=True):
            c_f1, c_f2 = st.columns(2)
            with c_f1:
                hosp_n = st.selectbox("Hospital de Origem:", listar_hospitais())
            with c_f2:
                peso_in = st.number_input("Peso da Carga (kg):", min_value=0.1, max_value=float(cap_maxima), value=10.0, step=0.1, format="%.2f")
            if st.form_submit_button("➕ Adicionar ao Tambor"):
                if (peso_acumulado + float(peso_in)) > cap_maxima:
                    st.error(f"🚫 Capacidade excedida! Máximo permitido: {cap_maxima} kg.")
                else:
                    st.session_state.tambor.append({"h": hosp_n, "p": float(peso_in), "s": suj_sel, "n": nivel_auto})
                    st.rerun()

        if st.session_state.tambor:
            df_t = pd.DataFrame(st.session_state.tambor)
            df_t.columns = ["Hospital", "Peso (kg)", "Sujidade", "Nível de Lavagem"]
            st.dataframe(df_t, use_container_width=True, hide_index=True)
            
            st.markdown("#### 🕒 Registro do Início do Processo de Lavagem")
            if eh_admin():
                op_lavador, _ = obter_operador_e_horario("Lavador Responsável", "lav_op_f")
            else:
                op_lavador = st.session_state['usuario_nome']
                st.caption(f"👤 **Lavador Responsável:** {op_lavador}")
                
            dt_lav_str = seletor_data_hora("Início da Lavagem", "lav_in_f")
            
            c_btn1, c_btn2 = st.columns(2)
            if c_btn1.button("🗑️ Limpar Tambor", use_container_width=True):
                st.session_state.tambor = []
                st.rerun()
            if c_btn2.button("🚀 INICIAR LAVAGEM E CENTRIFUGAÇÃO", use_container_width=True):
                for item in st.session_state.tambor:
                    executar_sqlite(
                        """INSERT INTO lotes_hosp (hospital, peso_entrada, maquina_lavar, sujidade, nivel_lavagem, status, entrada_lavagem, op_area_suja) 
                        VALUES (:h, :p, :m, :s, :n, 'Lavando', :dt, :op)""",
                        {"h": item['h'], "p": float(item['p']), "m": maq_sel, "s": item['s'], "n": item['n'], "dt": dt_lav_str, "op": op_lavador}
                    )
                st.session_state.tambor = []
                st.success(f"✅ Lavagem iniciada às **{dt_lav_str}** por **{op_lavador}**!")
                st.rerun()

    # --- 2. BARREIRA SANITÁRIA & SECAGEM ---
    elif menu_h == "2. Barreira e Secagem":
        st.header("🔥 2. Barreira Sanitária e Secadoras (Área Limpa)")
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            st.subheader("📥 Recolher da Lavadora")
            df_lavando = consultar_sqlite("SELECT id, hospital, maquina_lavar, peso_entrada FROM lotes_hosp WHERE status='Lavando'")
            if not df_lavando.empty:
                opcoes_lav = {f"Lote #{r['id']} | {r['hospital']} ({r['peso_entrada']}kg) - {r['maquina_lavar']}": r['id'] for _, r in df_lavando.iterrows()}
                lote_rec_sel = st.selectbox("Lote Centrifugado:", list(opcoes_lav.keys()), key="sel_rec_f")
                secadora_dest = st.selectbox("Secadora Destino:", ["Secadora 01 (100kg)", "Secadora 02 (100kg)", "Secadora 03 (60kg)", "Secadora 04 (50kg)"])
                op_secador, dt_sec_in = obter_operador_e_horario("Saída Lavagem / Entrada Secagem", "sec_in_f")
                if st.button("✅ Iniciar Secagem", use_container_width=True):
                    executar_sqlite(
                        "UPDATE lotes_hosp SET status='Secando', saida_lavagem=:dt, entrada_secagem=:dt, secadora=:sec, op_area_limpa=:op WHERE id=:id",
                        {"dt": dt_sec_in, "sec": secadora_dest, "op": op_secador, "id": opcoes_lav[lote_rec_sel]}
                    )
                    st.rerun()
            else:
                st.info("Nenhuma roupa lavando no momento.")

        with col_s2:
            st.subheader("📤 Finalizar Secagem")
            df_secando = consultar_sqlite("SELECT id, hospital, secadora FROM lotes_hosp WHERE status='Secando'")
            if not df_secando.empty:
                opcoes_sec = {f"Lote #{r['id']} | {r['hospital']} - {r['secadora']}": r['id'] for _, r in df_secando.iterrows()}
                lote_fim_sec = st.selectbox("Lote Seco:", list(opcoes_sec.keys()), key="sel_fim_f")
                _, dt_sec_out = obter_operador_e_horario("Fim da Secagem", "sec_out_f")
                if st.button("🧺 Liberar p/ Dobra", use_container_width=True):
                    executar_sqlite(
                        "UPDATE lotes_hosp SET status='Aguardando Dobra', saida_secagem=:dt, entrada_dobra=:dt WHERE id=:id",
                        {"dt": dt_sec_out, "id": opcoes_sec[lote_fim_sec]}
                    )
                    st.rerun()
            else:
                st.info("Nenhuma secadora em operação.")

    # --- 3. DOBRA E PASSADEIRA ---
    elif menu_h == "3. Dobra e Passadeira":
        st.header("🧺 3. Dobra e Passadeira - Contagem por Colaborador")
        df_dobra = consultar_sqlite("SELECT id, hospital, peso_entrada, entrada_dobra FROM lotes_hosp WHERE status='Aguardando Dobra'")
        if not df_dobra.empty:
            opcoes_dob = {f"Lote #{r['id']} | {r['hospital']} ({r['peso_entrada']}kg)": (r['id'], r['hospital']) for _, r in df_dobra.iterrows()}
            lote_dob_sel = st.selectbox("Selecione o Lote em Bancada:", list(opcoes_dob.keys()), key="sel_lote_dob_f")
            id_lote_dob, hosp_lote_dob = opcoes_dob[lote_dob_sel]
            
            st.markdown("---")
            col_d1, col_d2 = st.columns([1.2, 1])
            with col_d1:
                st.subheader("✍️ Lançar Produção Individual")
                nome_colab, dt_reg_dob = obter_operador_e_horario("Dobra/Passadeira", "dob_reg_f")
                with st.form("form_dobra_f", clear_on_submit=True):
                    cat_peca = st.selectbox("Categoria do Enxoval:", ITENS_DOBRAGEM)
                    qtd_dobrada = st.number_input("Quantidade Dobrada (peças):", min_value=1, value=1, step=1)
                    if st.form_submit_button("➕ Registrar Contagem do Colaborador", use_container_width=True):
                        if nome_colab.strip():
                            executar_sqlite(
                                """INSERT INTO contagem_dobra (lote_id, hospital, colaborador, categoria, quantidade, data_hora) 
                                VALUES (:lid, :h, :col, :cat, :qtd, :dt)""",
                                {"lid": id_lote_dob, "h": hosp_lote_dob, "col": nome_colab.strip(), "cat": cat_peca, "qtd": int(qtd_dobrada), "dt": dt_reg_dob}
                            )
                            st.success(f"✅ +{qtd_dobrada} {cat_peca}(s) registrados para **{nome_colab}**!")
                            st.rerun()
            with col_d2:
                st.subheader(f"📊 Resumo Atual - {hosp_lote_dob}")
                df_contagem = consultar_sqlite("SELECT colaborador, categoria, quantidade, data_hora FROM contagem_dobra WHERE lote_id=:lid", {"lid": id_lote_dob})
                if not df_contagem.empty:
                    resumo_cat = df_contagem.groupby("categoria")["quantidade"].sum().reset_index()
                    resumo_cat.columns = ["Categoria", "Total de Peças"]
                    st.dataframe(resumo_cat, use_container_width=True, hide_index=True)
                    with st.expander("Ver Detalhamento por Colaborador"):
                        st.dataframe(df_contagem, use_container_width=True, hide_index=True)
                    st.markdown("---")
                    _, dt_fim_dob = obter_operador_e_horario("Conclusão da Dobra", "dob_fim_f")
                    if st.button("✅ Finalizar Dobra e Liberar p/ Ensacamento", use_container_width=True):
                        executar_sqlite("UPDATE lotes_hosp SET status='Pronto p/ Gaiola', saida_dobra=:dt WHERE id=:id", {"dt": dt_fim_dob, "id": id_lote_dob})
                        st.rerun()
                else:
                    st.info("Nenhuma peça lançada neste lote ainda.")
        else:
            st.info("Nenhum lote aguardando dobra no momento.")

    # --- 4. GAIOLAS E EXPEDIÇÃO ---
    elif menu_h == "4. Gaiolas e Expedição":
        st.header("🚚 4. Ensacamento, Gaiolas e Saída Motorista")
        tab_gaiola, tab_motorista = st.tabs(["📦 Montar Gaiola por Hospital", "🚛 Despacho para Motorista"])
        with tab_gaiola:
            df_prontos = consultar_sqlite("SELECT id, hospital, peso_entrada FROM lotes_hosp WHERE status='Pronto p/ Gaiola'")
            if not df_prontos.empty:
                opcoes_gai = {f"Lote #{r['id']} | {r['hospital']} (Entrada: {r['peso_entrada']}kg)": (r['id'], r['hospital'], r['peso_entrada']) for _, r in df_prontos.iterrows()}
                lote_gai_sel = st.selectbox("Selecione o Lote Ensacado:", list(opcoes_gai.keys()), key="sel_lote_gai_f")
                id_lote_gai, hosp_lote_gai, peso_ent_ref = opcoes_gai[lote_gai_sel]
                df_itens_gai = consultar_sqlite("SELECT categoria, SUM(quantidade) as total FROM contagem_dobra WHERE lote_id=:lid GROUP BY categoria", {"lid": id_lote_gai})
                if not df_itens_gai.empty:
                    st.dataframe(df_itens_gai, use_container_width=True, hide_index=True)
                with st.form("form_fechar_gaiola_f"):
                    c_g1, c_g2 = st.columns(2)
                    num_gaiola = c_g1.text_input("Identificação / N° da Gaiola:", placeholder="Ex: GAIOLA-04")
                    peso_final = c_g2.number_input("Peso Líquido Final (kg):", min_value=0.1, value=float(peso_ent_ref) if peso_ent_ref else 10.0, step=0.1, format="%.2f")
                    if st.form_submit_button("🔒 Lacrar Gaiola para Transporte", use_container_width=True):
                        if num_gaiola.strip():
                            etiqueta_gaiola = f"{hosp_lote_gai.upper()} - {num_gaiola.strip().upper()}"
                            executar_sqlite("UPDATE lotes_hosp SET status='Na Gaiola', gaiola_num=:g, peso_saida=:ps WHERE id=:id", {"g": etiqueta_gaiola, "ps": float(peso_final), "id": id_lote_gai})
                            st.rerun()
            else:
                st.info("Não há lotes aguardando ensacamento.")

        with tab_motorista:
            df_doca = consultar_sqlite("SELECT id, hospital, gaiola_num, peso_saida FROM lotes_hosp WHERE status='Na Gaiola'")
            if not df_doca.empty:
                st.dataframe(df_doca, use_container_width=True, hide_index=True)
                opcoes_doca = {f"{r['gaiola_num']} (Lote #{r['id']} - {r['peso_saida']}kg)": r['id'] for _, r in df_doca.iterrows()}
                gaiola_entrega = st.selectbox("Selecione a Gaiola para Embarque:", list(opcoes_doca.keys()))
                motorista, dt_saida_mot = obter_operador_e_horario("Motorista / Saída da Doca", "mot_saida_f")
                if st.button("🚚 Registrar Saída do Motorista", use_container_width=True):
                    if motorista.strip():
                        executar_sqlite("UPDATE lotes_hosp SET status='Entregue', motorista_nome=:mot, saida_motorista=:dt WHERE id=:id", {"mot": motorista.strip(), "dt": dt_saida_mot, "id": opcoes_doca[gaiola_entrega]})
                        st.rerun()
            else:
                st.info("Nenhuma gaiola aguardando transporte.")

    # --- 5. RELATÓRIOS DE PRODUTIVIDADE + FINANCEIRO ---
    elif menu_h == "5. Relatórios e Produtividade":
        st.header("📊 5. Relatórios de Produtividade e Desempenho")
        df_lotes = consultar_sqlite("SELECT * FROM lotes_hosp")
        df_dobras = consultar_sqlite("SELECT * FROM contagem_dobra")
        if df_lotes.empty:
            st.info("Ainda não existem lotes registrados.")
        else:
            col_f1, col_f2 = st.columns(2)
            hosp_filtro = col_f1.selectbox("Filtrar por Hospital:", ["Todos"] + sorted(df_lotes['hospital'].dropna().unique().tolist()))
            apenas_fin = col_f2.checkbox("Considerar apenas lotes finalizados", value=False)
            if hosp_filtro != "Todos":
                df_lotes = df_lotes[df_lotes['hospital'] == hosp_filtro]
                if not df_dobras.empty: df_dobras = df_dobras[df_dobras['hospital'] == hosp_filtro]
            if apenas_fin:
                df_lotes = df_lotes[df_lotes['status'].isin(['Pronto p/ Gaiola', 'Na Gaiola', 'Entregue'])]

            for col_dt in ['entrada_lavagem', 'saida_lavagem', 'entrada_secagem', 'saida_secagem']:
                df_lotes[col_dt + '_dt'] = pd.to_datetime(df_lotes[col_dt], errors='coerce')
            df_lotes['min_lavagem'] = (df_lotes['saida_lavagem_dt'] - df_lotes['entrada_lavagem_dt']).dt.total_seconds() / 60.0
            df_lotes['min_secagem'] = (df_lotes['saida_secagem_dt'] - df_lotes['entrada_secagem_dt']).dt.total_seconds() / 60.0

            st.subheader("🏥 1. Balanço de Peso por Hospital")
            res_hosp = df_lotes.groupby('hospital').agg(
                Qtd_Lotes=('id', 'count'), Peso_Entrada_Total_kg=('peso_entrada', 'sum'),
                Peso_Saida_Total_kg=('peso_saida', 'sum'), Tempo_Medio_Lavagem_min=('min_lavagem', 'mean'),
                Tempo_Medio_Secagem_min=('min_secagem', 'mean')
            ).reset_index().round(1)
            st.dataframe(res_hosp, use_container_width=True, hide_index=True)

            st.subheader("💰 1.5 Análise de Custo e Faturamento por Quilo")
            c_fin1, c_fin2 = st.columns(2)
            custo_kg = c_fin1.number_input("Custo Operacional por Kg (R$):", min_value=0.0, value=2.50, step=0.10)
            preco_venda_kg = c_fin2.number_input("Valor Cobrado por Kg Limpo (R$):", min_value=0.0, value=6.80, step=0.10)

            res_fin = res_hosp[['hospital', 'Peso_Entrada_Total_kg', 'Peso_Saida_Total_kg']].copy()
            peso_base = res_fin['Peso_Saida_Total_kg'].fillna(res_fin['Peso_Entrada_Total_kg'])
            res_fin['Custo_Total_R$'] = (res_fin['Peso_Entrada_Total_kg'] * custo_kg).round(2)
            res_fin['Faturamento_Bruto_R$'] = (peso_base * preco_venda_kg).round(2)
            res_fin['Margem_Operacional_R$'] = (res_fin['Faturamento_Bruto_R$'] - res_fin['Custo_Total_R$']).round(2)
            res_fin.columns = ["Hospital", "Peso Sujo (kg)", "Peso Limpo (kg)", "Custo (R$)", "Faturamento (R$)", "Margem (R$)"]
            st.dataframe(res_fin, use_container_width=True, hide_index=True)

            c_exp_h1, c_exp_h2 = st.columns(2)
            with c_exp_h1:
                buf_rel = io.BytesIO()
                with pd.ExcelWriter(buf_rel, engine='xlsxwriter') as writer:
                    res_hosp.to_excel(writer, sheet_name='Peso_Por_Hospital', index=False)
                    res_fin.to_excel(writer, sheet_name='Financeiro', index=False)
                st.download_button("📥 Baixar Excel (.xlsx)", buf_rel.getvalue(), "Relatorio_Hospitais.xlsx", use_container_width=True)
            with c_exp_h2:
                pdf_hosp = gerar_pdf_gerencial(res_fin, "BALANCO FINANCEIRO E PESO POR HOSPITAL", f"Hospital: {hosp_filtro}")
                st.download_button("📄 Baixar PDF Gerência (.pdf)", pdf_hosp, "Relatorio_Hospitais.pdf", mime="application/pdf", use_container_width=True)

    # --- GESTÃO INTERNA ---
    elif menu_h == "⚙️ Gestão Interna":
        st.header("⚙️ Gestão Administrativa (Nuvem)")
        col_adm1, col_adm2 = st.columns(2)
        with col_adm1:
            st.subheader("🏥 Cadastro e Edição de Hospitais")
            with st.form("form_novo_hosp_f", clear_on_submit=True):
                novo_h = st.text_input("Novo Hospital:")
                if st.form_submit_button("➕ Adicionar Hospital", use_container_width=True):
                    if novo_h.strip():
                        executar_sqlite("INSERT INTO hospitais (nome) VALUES (:n)", {"n": novo_h.strip()})
                        st.rerun()
            lista_h = listar_hospitais()
            if lista_h:
                hosp_editar = st.selectbox("Editar Hospital:", lista_h)
                novo_nome_h = st.text_input("Novo Nome:", value=hosp_editar)
                c_eh1, c_eh2 = st.columns(2)
                if c_eh1.button("✏️ Salvar Novo Nome", use_container_width=True):
                    if novo_nome_h.strip() and novo_nome_h.strip() != hosp_editar:
                        executar_sqlite("UPDATE hospitais SET nome=:novo WHERE nome=:antigo", {"novo": novo_nome_h.strip(), "antigo": hosp_editar})
                        executar_sqlite("UPDATE lotes_hosp SET hospital=:novo WHERE hospital=:antigo", {"novo": novo_nome_h.strip(), "antigo": hosp_editar})
                        st.rerun()
                if c_eh2.button("🗑️ Excluir Hospital", use_container_width=True):
                    if len(lista_h) > 1:
                        executar_sqlite("DELETE FROM hospitais WHERE nome=:n", {"n": hosp_editar})
                        st.rerun()
        with col_adm2:
            st.subheader("👷 Cadastro de Operadores")
            with st.form("form_novo_op_f", clear_on_submit=True):
                n = st.text_input("Nome do Operador (Login):")
                s = st.text_input("Senha de Acesso:", type="password")
                f = st.selectbox("Função Designada:", ["Operador", "Motorista", "Administrador"])
                if st.form_submit_button("💾 Salvar Operador", use_container_width=True):
                    if n and s:
                        executar_sqlite("INSERT INTO operadores (nome, senha, funcao) VALUES (:n, :s, :f)", {"n": n.strip(), "s": s.strip(), "f": f})
                        st.success(f"Operador '{n}' registrado!")

# ==============================================================================
# APP 2: PLANO DE AÇÃO 5W2H (SUPABASE)
# ==============================================================================
with aba_5w2h:
    st.title("📊 Gestão Estratégica 5W2H - Lavo e Levo")
    acoes_data = buscar_supabase("Acoes") or buscar_supabase("acoes")
    with st.form("form_5w2h_f", clear_on_submit=True):
        col_a, col_b = st.columns(2)
        desc = col_a.text_input("O que fazer? *")
        porque = col_a.text_input("Por que fazer?")
        onde = col_a.text_input("Onde será feito?")
        resp = col_a.text_input("Quem vai fazer? *")
        prazo = col_b.date_input("Até quando?", datetime.date.today())
        como = col_b.text_area("Como será feito?")
        st_atual = col_b.selectbox("Status inicial:", ["Não Iniciado", "Em Andamento", "Concluído"])
        if st.form_submit_button("💾 Gravar Plano Estratégico"):
            if desc and resp:
                payload = {"descricao_acao": desc, "porque": porque, "onde": onde, "id_responsavel": resp, "prazo": prazo.strftime('%Y-%m-%d'), "como": como, "status": st_atual}
                if inserir_supabase("Acoes", payload) or inserir_supabase("acoes", payload):
                    st.rerun()
    if acoes_data:
        st.dataframe(pd.DataFrame(acoes_data), use_container_width=True, hide_index=True)

# ==============================================================================
# APP 3: CONTROLE OPERACIONAL (POSTGRESQL)
# ==============================================================================
with aba_operacional:
    st.title("🧼 Controle Operacional (PostgreSQL)")
    if not db_postgres:
        st.info("Módulo PostgreSQL aguardando configuração opcional nos Secrets.")
    else:
        st.success("Conectado ao banco PostgreSQL.")

# ==============================================================================
# APP 4: MANUTENÇÃO & PT (CONECTADO AO PROJETO [supabase] DE EQUIPAMENTOS)
# ==============================================================================
_sb_manut_cfg = st.secrets.get("supabase", {})
MANUT_SB_URL = str(_sb_manut_cfg.get("url", "https://auhaaqvzuajrwqhzxybu.supabase.co")).strip().rstrip("/")
MANUT_SB_KEY = str(_sb_manut_cfg.get("key", "sb_publishable_9WXXCss6nvGEspViiebUBg_ZWJ8lseh")).strip()

def _manut_headers(prefer=""):
    h = {
        "apikey": MANUT_SB_KEY,
        "Authorization": f"Bearer {MANUT_SB_KEY}",
        "Content-Type": "application/json",
    }
    if prefer:
        h["Prefer"] = prefer
    return h

def buscar_manut_sb(tabela: str, filtro: str = ""):
    url = f"{MANUT_SB_URL}/rest/v1/{tabela}?select=*{('&' + filtro) if filtro else ''}"
    try:
        res = requests.get(url, headers=_manut_headers())
        if res.status_code == 200:
            return res.json()
    except Exception:
        pass
    return []

def inserir_manut_sb(tabela: str, payload: dict):
    try:
        res = requests.post(
            f"{MANUT_SB_URL}/rest/v1/{tabela}",
            headers=_manut_headers("return=representation"),
            json=payload,
        )
        if 200 <= res.status_code <= 299:
            time.sleep(0.35)
            return True
        st.error(f"Erro ao gravar em '{tabela}' ({res.status_code}): {res.text}")
    except Exception as e:
        st.error(f"Falha ao conectar no banco de manutenção: {e}")
    return False

def excluir_manut_sb(tabela: str, coluna_id: str, valor_id):
    try:
        val_enc = requests.utils.quote(str(valor_id))
        res = requests.delete(
            f"{MANUT_SB_URL}/rest/v1/{tabela}?{coluna_id}=eq.{val_enc}",
            headers=_manut_headers(),
        )
        if 200 <= res.status_code <= 299:
            time.sleep(0.35)
            return True
        st.error(f"Erro ao excluir em '{tabela}' ({res.status_code}): {res.text}")
    except Exception as e:
        st.error(f"Falha ao excluir no banco de manutenção: {e}")
    return False
def atualizar_manut_sb(tabela: str, payload: dict, filtro: str):
    try:
        res = requests.patch(
            f"{MANUT_SB_URL}/rest/v1/{tabela}?{filtro}",
            headers=_manut_headers("return=representation"),
            json=payload,
        )
        if 200 <= res.status_code <= 299:
            time.sleep(0.35)
            return True
        st.error(f"Erro ao atualizar '{tabela}' ({res.status_code}): {res.text}")
    except Exception as e:
        st.error(f"Falha ao atualizar no banco de manutenção: {e}")
    return False

with aba_manutencao:
    st.title("⚙️ Manutenção Industrial e Permissão de Trabalho (PT)")
    menu_m = st.selectbox(
        "Ação:",
        [
            "🔍 Parque de Máquinas",
            "🧰 Lista de Materiais por Equipamento",
            "📅 Ordens de Serviço (OS)",
            "⚠️ Emissão de PT",
        ],
        key="nav_manut_f",
    )

    nome_tabela_eq = st.session_state.get("tabela_equip_supabase", "maquinas")
    equipamentos = buscar_manut_sb(nome_tabela_eq)
    if not equipamentos and nome_tabela_eq == "maquinas":
        for tentativa in ["equipamentos", "Equipamentos", "Maquinas"]:
            achou = buscar_manut_sb(tentativa)
            if achou:
                equipamentos = achou
                nome_tabela_eq = tentativa
                st.session_state["tabela_equip_supabase"] = tentativa
                break

    todos_agendamentos = buscar_manut_sb("planejamento")
    todos_materiais = buscar_manut_sb("materiais_equipamento", "order=id.desc")

    def rotulo_equipamento(eq):
        eq_id = str(eq.get("id", eq.get("tag", eq.get("codigo", "")))).strip()
        eq_nome = str(eq.get("nome", eq.get("equipamento", eq.get("descricao", eq_id)))).strip()
        return eq_id, eq_nome, f"{eq_id} - {eq_nome}" if eq_id else eq_nome

    if menu_m == "🔍 Parque de Máquinas":
        with st.expander("⚙️ Origem da Tabela no Projeto de Manutenção"):
            tab_manual = st.text_input(
                "Nome da tabela de equipamentos:",
                value=nome_tabela_eq,
                key="inp_tab_eq_sb",
            ).strip()
            if tab_manual and tab_manual != nome_tabela_eq:
                st.session_state["tabela_equip_supabase"] = tab_manual
                st.rerun()

        with st.form("form_maq_f", clear_on_submit=True):
            id_eq = st.text_input("Tag (Ex: MQ-01):").strip()
            nome_eq = st.text_input("Nome do Equipamento:").strip()
            local_eq = st.text_input("Localização:")
            crit_eq = st.selectbox("Criticidade:", ["Baixa", "Média", "Alta"])
            if st.form_submit_button("Salvar Equipamento", use_container_width=True):
                if id_eq and nome_eq:
                    if inserir_manut_sb(
                        nome_tabela_eq,
                        {
                            "id": id_eq,
                            "nome": nome_eq,
                            "localizacao": local_eq,
                            "criticidade": crit_eq,
                        },
                    ):
                        st.rerun()

        if equipamentos:
            st.dataframe(pd.DataFrame(equipamentos), use_container_width=True, hide_index=True)
        else:
            st.info(f"Nenhum registro encontrado na tabela '{nome_tabela_eq}'.")

    elif menu_m == "🧰 Lista de Materiais por Equipamento":
        st.subheader("🧰 Materiais e Peças de Manutenção por Equipamento")
        if not equipamentos:
            st.warning(f"Nenhum equipamento carregado da tabela '{nome_tabela_eq}'. Ajuste o nome da tabela em 'Parque de Máquinas'.")
        else:
            mapa_eq = {}
            for eq in equipamentos:
                eid, enome, label = rotulo_equipamento(eq)
                mapa_eq[label] = (eid, enome)

            eq_escolhido = st.selectbox("Selecione o Equipamento:", list(mapa_eq.keys()), key="sel_eq_mat_f")
            eq_id_sel, eq_nome_sel = mapa_eq[eq_escolhido]

            with st.form("form_mat_eq_f", clear_on_submit=True):
                c_m1, c_m2 = st.columns([2, 1])
                mat_nome = c_m1.text_input("Material / Peça (Ex: Rolamento 6205, Correia B-52):").strip()
                mat_cod = c_m2.text_input("Código / Referência:").strip()
                c_m3, c_m4, c_m5 = st.columns([1, 1, 2])
                mat_qtd = c_m3.number_input("Quantidade:", min_value=0.1, value=1.0, step=0.5, format="%.2f")
                mat_un = c_m4.selectbox("Unidade:", ["un", "pç", "m", "L", "kg", "kit", "par"])
                mat_obs = c_m5.text_input("Aplicação / Observação:").strip()
                if st.form_submit_button("➕ Adicionar Material ao Equipamento", use_container_width=True):
                    if mat_nome:
                        if inserir_manut_sb(
                            "materiais_equipamento",
                            {
                                "equipamento_id": eq_id_sel,
                                "equipamento_nome": eq_nome_sel,
                                "material": mat_nome,
                                "codigo_spec": mat_cod,
                                "quantidade": float(mat_qtd),
                                "unidade": mat_un,
                                "observacao": mat_obs,
                            },
                        ):
                            st.rerun()
                    else:
                        st.error("Informe o nome do material ou peça.")

            mats_do_eq = [
                m for m in todos_materiais
                if str(m.get("equipamento_id", "")).strip() == eq_id_sel
                or str(m.get("equipamento_nome", "")).strip() == eq_nome_sel
            ]
            if mats_do_eq:
                df_mat = pd.DataFrame(mats_do_eq)
                cols_ver = [c for c in ["material", "codigo_spec", "quantidade", "unidade", "observacao"] if c in df_mat.columns]
                st.dataframe(df_mat[cols_ver], use_container_width=True, hide_index=True)

                opcoes_rem = {f"#{m['id']} - {m.get('material', '')} ({m.get('quantidade', '')} {m.get('unidade', '')})": m["id"] for m in mats_do_eq if "id" in m}
                if opcoes_rem:
                    c_r1, c_r2 = st.columns([3, 1])
                    mat_rem = c_r1.selectbox("Remover item da lista:", list(opcoes_rem.keys()), key="sel_rem_mat_f")
                    if c_r2.button("🗑️ Remover", use_container_width=True, key="btn_rem_mat_f"):
                        if excluir_manut_sb("materiais_equipamento", "id", opcoes_rem[mat_rem]):
                            st.rerun()
            else:
                st.info(f"Nenhum material vinculado a '{eq_escolhido}' ainda.")

    elif menu_m == "📅 Ordens de Serviço (OS)":       
        tab_abrir_os, tab_baixa_os, tab_hist_os, tab_rel_os = st.tabs([
            "➕ Emitir OS (Preventiva / Corretiva)",
            "✅ Executar e Dar Baixa na OS",
            "📋 Painel Geral de OS",
            "📊 Relatório (Semanal / Mensal / Anual)",
        ])


        with tab_abrir_os:
            mapa_os = {}
            for eq in equipamentos:
                eid, enome, label = rotulo_equipamento(eq)
                mapa_os[label] = (eid, enome)
            if not mapa_os:
                mapa_os["Lavadora Geral"] = ("GERAL", "Lavadora Geral")

            eq_label_os = st.selectbox("Equipamento:", list(mapa_os.keys()), key="sel_eq_os_f")
            eq_id_os, eq_alvo = mapa_os[eq_label_os]

            mats_os = [
                m for m in todos_materiais
                if str(m.get("equipamento_id", "")).strip() == eq_id_os
                or str(m.get("equipamento_nome", "")).strip() == eq_alvo
            ]
            resumo_mats_os = ", ".join(
                f"{m.get('material', '')} ({m.get('quantidade', '')} {m.get('unidade', '')})"
                for m in mats_os
            )
            if mats_os:
                st.caption(f"🧰 Materiais vinculados a este equipamento: {resumo_mats_os}")

            tipo_os = st.radio(
                "Tipo de Manutenção:",
                ["Preventiva", "Corretiva"],
                horizontal=True,
                key="rad_tipo_os_f",
            )

            with st.form("form_os_f", clear_on_submit=True):
                if tipo_os == "Preventiva":
                    periodo = st.selectbox("Periodicidade da Preventiva:", ["Semanal", "Mensal", "Anual"])
                else:
                    periodo = "Corretiva"
                    st.caption("🔧 Atendimento corretivo (sem periodicidade fixa).")
                prazo_manut = st.date_input("Data Prevista:", datetime.date.today())
                escopo = st.text_area("Escopo do Serviço / Materiais da OS:", value=resumo_mats_os)
                if st.form_submit_button("💾 Emitir OS", use_container_width=True):
                    if inserir_manut_sb(
                        "planejamento",
                        {
                            "equipamento": eq_alvo,
                            "tipo_manutencao": tipo_os,
                            "periodo": periodo,
                            "data_prevista": prazo_manut.strftime("%d/%m/%Y"),
                            "pecas": escopo,
                            "status": "Pendente",
                        },
                    ):
                        st.rerun()

        with tab_baixa_os:
            ordens_abertas = [p for p in todos_agendamentos if p.get("status") != "Concluída"]
            if ordens_abertas:
                opcoes_baixa = {
                    f"OS #{p['id']} | {p.get('tipo_manutencao') or p.get('periodo', '-')} ({p.get('periodo', '-')}) - {p.get('equipamento', '')}": p
                    for p in ordens_abertas
                }
                sel_baixa = st.selectbox("Selecione a OS executada para dar baixa:", list(opcoes_baixa.keys()), key="sel_baixa_os_f")
                os_b = opcoes_baixa[sel_baixa]
                st.caption(f"Materiais / Escopo previstos: {os_b.get('pecas', '-')}")

                with st.form("form_baixa_os_f"):
                    colab_exec = st.text_input("Colaborador que executou o serviço:", value=st.session_state.get("usuario_nome", "")).strip()
                    c_ini1, c_ini2 = st.columns(2)
                    dt_ini = c_ini1.date_input("Dia de Início:", datetime.date.today())
                    hr_ini = c_ini2.time_input("Hora de Início:", dt_internal.now().time())
                    c_fim1, c_fim2 = st.columns(2)
                    dt_fim = c_fim1.date_input("Dia de Término:", datetime.date.today())
                    hr_fim = c_fim2.time_input("Hora de Término:", dt_internal.now().time())
                    pecas_usadas = st.text_area("Materiais efetivamente utilizados:", value=str(os_b.get("pecas", "")))
                    obs_baixa = st.text_area("Relatório / Observações da execução:")

                    if st.form_submit_button("✅ Dar Baixa e Concluir OS", use_container_width=True):
                        if not colab_exec:
                            st.error("Informe o nome do colaborador que executou o serviço.")
                        else:
                            ini_str = f"{dt_ini.strftime('%d/%m/%Y')} {hr_ini.strftime('%H:%M')}"
                            fim_str = f"{dt_fim.strftime('%d/%m/%Y')} {hr_fim.strftime('%H:%M')}"
                            if atualizar_manut_sb(
                                "planejamento",
                                {
                                    "status": "Concluída",
                                    "executante": colab_exec,
                                    "data_hora_inicio": ini_str,
                                    "data_hora_fim": fim_str,
                                    "pecas": pecas_usadas,
                                    "obs_baixa": obs_baixa,
                                },
                                f"id=eq.{os_b['id']}",
                            ):
                                st.success(f"OS #{os_b['id']} baixada ({ini_str} até {fim_str}).")
                                st.rerun()
            else:
                st.info("Nenhuma OS aberta aguardando baixa.")

        with tab_hist_os:
            if todos_agendamentos:
                filtro_st = st.selectbox("Filtrar status:", ["Todas", "Pendente", "Concluída"], key="fil_st_os_f")
                df_os = pd.DataFrame(todos_agendamentos)
                if filtro_st != "Todas" and "status" in df_os.columns:
                    df_os = df_os[df_os["status"] == filtro_st]
                st.dataframe(df_os, use_container_width=True, hide_index=True)
            else:
                st.info("Nenhuma OS cadastrada.")
        with tab_rel_os:
            st.subheader("📊 Relatório de OS Concluídas por Equipamento")
            os_concluidas = [
                p for p in todos_agendamentos
                if str(p.get("status", "")).strip() == "Concluída"
            ]
            if not os_concluidas:
                st.info("Nenhuma OS concluída para gerar o relatório ainda.")
            else:
                df_rel = pd.DataFrame(os_concluidas).copy()
                for col_gar in ["tipo_manutencao", "periodo", "equipamento", "executante", "data_hora_inicio", "data_hora_fim", "pecas"]:
                    if col_gar not in df_rel.columns:
                        df_rel[col_gar] = ""

                dt_ini_s = pd.to_datetime(df_rel["data_hora_inicio"], format="%d/%m/%Y %H:%M", errors="coerce")
                dt_fim_s = pd.to_datetime(df_rel["data_hora_fim"], format="%d/%m/%Y %H:%M", errors="coerce")
                df_rel["horas_gastas"] = ((dt_fim_s - dt_ini_s).dt.total_seconds() / 3600.0).clip(lower=0).fillna(0.0).round(2)
                df_rel["tipo_limpo"] = df_rel["tipo_manutencao"].replace("", pd.NA).fillna(df_rel["periodo"]).fillna("Não informado")

                visao_os = st.selectbox(
                    "Agrupar relatório por:",
                    ["Semanal", "Mensal", "Anual"],
                    index=1,
                    key="visao_rel_os_manut",
                )
                dt_ref = dt_fim_s.fillna(dt_ini_s)
                if visao_os == "Semanal":
                    df_rel["Periodo"] = dt_ref.dt.strftime("%Y - Sem %W").fillna("Sem data")
                elif visao_os == "Mensal":
                    df_rel["Periodo"] = dt_ref.dt.strftime("%Y-%m").fillna("Sem data")
                else:
                    df_rel["Periodo"] = dt_ref.dt.strftime("%Y").fillna("Sem data")

                resumo_os = (
                    df_rel.groupby(["Periodo", "equipamento", "tipo_limpo"], dropna=False)
                    .agg(
                        Qtd_OS=("id", "count"),
                        Horas_Totais=("horas_gastas", "sum"),
                        Materiais_Usados=("pecas", lambda s: "; ".join(dict.fromkeys([str(x).strip() for x in s if str(x).strip()]))),
                    )
                    .reset_index()
                    .sort_values(by=["Periodo", "Horas_Totais"], ascending=[False, False])
                )
                resumo_os["Horas_Totais"] = resumo_os["Horas_Totais"].round(2)
                resumo_os.columns = [
                    f"Período ({visao_os})",
                    "Equipamento",
                    "Tipo",
                    "Qtd OS",
                    "Horas Gastas",
                    "Materiais Usados",
                ]

                k1, k2, k3 = st.columns(3)
                k1.metric("OS Concluídas", f"{len(df_rel)}")
                k2.metric("Tempo Total", f"{df_rel['horas_gastas'].sum():.2f} h")
                k3.metric("Equipamentos Atendidos", f"{df_rel['equipamento'].nunique()}")

                st.dataframe(resumo_os, use_container_width=True, hide_index=True)

                detalhe_cols = ["Periodo", "id", "equipamento", "tipo_limpo", "periodo", "executante", "data_hora_inicio", "data_hora_fim", "horas_gastas", "pecas"]
                df_det_export = df_rel[detalhe_cols].copy()
                df_det_export.columns = ["Período", "OS", "Equipamento", "Tipo", "Periodicidade", "Executante", "Início", "Término", "Horas", "Materiais"]

                c_ex1, c_ex2 = st.columns(2)
                with c_ex1:
                    buf_os = io.BytesIO()
                    with pd.ExcelWriter(buf_os, engine="xlsxwriter") as wr:
                        resumo_os.to_excel(wr, index=False, sheet_name=f"Resumo_{visao_os}")
                        df_det_export.to_excel(wr, index=False, sheet_name="OS_Detalhadas")
                    st.download_button(
                        label=f"📥 Baixar Excel ({visao_os})",
                        data=buf_os.getvalue(),
                        file_name=f"Relatorio_Manutencao_{visao_os}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                    )
                with c_ex2:
                    pdf_os = gerar_pdf_gerencial(
                        resumo_os,
                        f"RELATORIO DE MANUTENCAO - OS CONCLUIDAS ({visao_os.upper()})",
                        f"Total de OS: {len(df_rel)} | Horas: {df_rel['horas_gastas'].sum():.2f} h",
                    )
                    st.download_button(
                        label=f"📄 Baixar PDF Gerência ({visao_os})",
                        data=pdf_os,
                        file_name=f"Relatorio_Manutencao_{visao_os}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )

    elif menu_m == "⚠️ Emissão de PT":
        ordens_pend = [p for p in todos_agendamentos if p.get("status") == "Pendente"]
        if ordens_pend:
            opcoes_os = {
                f"OS #{p['id']} ({p.get('periodo', '-')}) - {p['equipamento']}": p
                for p in ordens_pend
            }
            os_sel = st.selectbox("Selecione a OS:", list(opcoes_os.keys()))
            os_dados = opcoes_os[os_sel]
            eq_os_nome = str(os_dados.get("equipamento", "")).strip()

            mats_eq_pt = [
                m for m in todos_materiais
                if str(m.get("equipamento_nome", "")).strip().lower() == eq_os_nome.lower()
                or str(m.get("equipamento_id", "")).strip().lower() == eq_os_nome.lower()
            ]

            marcar_todos_pt = False
            if mats_eq_pt:
                marcar_todos_pt = st.checkbox(
                    "☑️ Marcar todos os materiais de uma vez",
                    value=False,
                    key=f"pt_all_{os_dados.get('id')}",
                )

            lista_nrs = [
                "NR-06 (EPIs obrigatórios)",
                "NR-10 (Segurança em Eletricidade)",
                "NR-11 (Transporte e Movimentação de Cargas)",
                "NR-12 (Segurança em Máquinas e Equipamentos)",
                "NR-13 (Caldeiras, Vasos de Pressão e Tubulações)",
                "NR-17 (Ergonomia)",
                "NR-18 / NR-34 (Trabalho a Quente - Solda / Corte)",
                "NR-20 (Inflamáveis e Combustíveis / Gás GLP)",
                "NR-23 (Proteção Contra Incêndios)",
                "NR-25 (Resíduos Industriais)",
                "NR-26 (Sinalização de Segurança)",
                "NR-33 (Espaço Confinado)",
                "NR-35 (Trabalho em Altura)",
            ]

            lista_controles_amb = [
                "Cilindro / extintor de emergência de incêndio no local",
                "Bloqueio elétrico e etiquetagem (LOTO)",
                "Sinalização e isolamento da área de trabalho",
                "Bloqueio / fechamento de válvulas de vapor, gás ou água",
                "Ventilação / exaustão do ambiente",
                "Contenção de vazamentos / bandeja coletora de óleo ou químico",
                "Descarte segregado de resíduos, estopas e peças trocadas",
                "Remoção de materiais inflamáveis próximos ao serviço",
            ]

            with st.form("form_pt_f"):
                executante = st.text_input("Técnico / Colaborador Executante:")
                c_dt1, c_dt2 = st.columns(2)
                dt_prev_ini = c_dt1.date_input("Dia previsto de início:", datetime.date.today())
                hr_prev_fim = c_dt2.time_input("Hora prevista de término:", dt_internal.now().time())

                st.markdown("**🦺 Normas Regulamentadoras (NRs) pertinentes ao serviço:**")
                nrs_marcadas = []
                cols_nr = st.columns(2)
                for idx_nr, nr_item in enumerate(lista_nrs):
                    if cols_nr[idx_nr % 2].checkbox(nr_item, key=f"pt_nr_{os_dados.get('id')}_{idx_nr}"):
                        nrs_marcadas.append(nr_item)
                nr_extra = st.text_input("Outra NR pertinente (opcional):").strip()

                st.markdown("**🌱 Marcações ambientais e condições de segurança no local:**")
                amb_marcados = []
                cols_amb = st.columns(2)
                for idx_amb, amb_item in enumerate(lista_controles_amb):
                    if cols_amb[idx_amb % 2].checkbox(amb_item, key=f"pt_amb_{os_dados.get('id')}_{idx_amb}"):
                        amb_marcados.append(amb_item)
                amb_extra = st.text_input("Outra condição ambiental / de segurança (opcional):").strip()

                st.markdown("**🧰 Marque os materiais necessários para esta manutenção:**")
                mats_marcados = []
                if mats_eq_pt:
                    for idx, m in enumerate(mats_eq_pt):
                        cod = f" [{m.get('codigo_spec')}]" if m.get("codigo_spec") else ""
                        label_mat = f"{m.get('material', '')}{cod} - {m.get('quantidade', '')} {m.get('unidade', '')}"
                        if st.checkbox(
                            label_mat,
                            value=marcar_todos_pt,
                            key=f"pt_mat_{os_dados.get('id')}_{m.get('id', idx)}_{marcar_todos_pt}",
                        ):
                            mats_marcados.append(label_mat)
                else:
                    st.caption("Nenhum material cadastrado na lista deste equipamento.")

                mat_extra = st.text_input("Material extra (opcional):").strip()

                if st.form_submit_button("Emitir PT", use_container_width=True):
                    if executante:
                        if nr_extra:
                            nrs_marcadas.append(nr_extra)
                        if amb_extra:
                            amb_marcados.append(amb_extra)
                        if mat_extra:
                            mats_marcados.append(mat_extra)

                        nrs_txt = ", ".join(nrs_marcadas) if nrs_marcadas else "Nenhuma NR específica marcada"
                        amb_txt = ", ".join(amb_marcados) if amb_marcados else "Nenhuma marcação ambiental adicional"
                        tipo_info = f"{os_dados.get('tipo_manutencao') or 'Manutenção'} ({os_dados.get('periodo', '-')})"
                        prev_exec_txt = f"Início: {dt_prev_ini.strftime('%d/%m/%Y')} | Término previsto: {hr_prev_fim.strftime('%H:%M')}"

                        if mats_marcados:
                            mats_html = "<ul>" + "".join(f"<li>[X] {item}</li>" for item in mats_marcados) + "</ul>"
                            mats_lista_pdf = [f"[X] {item}" for item in mats_marcados]
                        else:
                            pecas_fallback = str(os_dados.get("pecas", "-"))
                            mats_html = f"<p>{pecas_fallback}</p>"
                            mats_lista_pdf = [pecas_fallback]

                        st.session_state["pt_gerada_html"] = (
                            f"<div class='pt-box'>"
                            f"<h2 class='pt-title'>PERMISSÃO DE TRABALHO - OS #{os_dados.get('id')}</h2>"
                            f"<p><b>Tipo:</b> {tipo_info} | <b>Equipamento:</b> {eq_os_nome}</p>"
                            f"<p><b>Técnico:</b> {executante} | <b>{prev_exec_txt}</b></p>"
                            f"<p><b>NRs aplicáveis:</b> {nrs_txt}</p>"
                            f"<p><b>Condições ambientais / segurança:</b> {amb_txt}</p>"
                            f"<p><b>Materiais selecionados:</b></p>{mats_html}"
                            f"</div>"
                        )

                        pdf_pt = FPDF(orientation="P", unit="mm", format="A4")
                        pdf_pt.add_page()
                        pdf_pt.set_font("Arial", "B", 15)
                        pdf_pt.set_text_color(138, 3, 3)
                        titulo_pt = f"PERMISSAO DE TRABALHO (PT) - OS #{os_dados.get('id')}"
                        pdf_pt.cell(0, 10, titulo_pt.encode("latin-1", "replace").decode("latin-1"), ln=True, align="C")
                        pdf_pt.ln(3)

                        pdf_pt.set_text_color(0, 0, 0)
                        pdf_pt.set_font("Arial", "", 10)
                        linhas_cab = [
                            f"Emitido em: {dt_internal.now().strftime('%d/%m/%Y %H:%M')} | Emitente: {st.session_state.get('usuario_nome', '-')}",
                            f"Tipo: {tipo_info} | Equipamento: {eq_os_nome}",
                            f"Tecnico Executante: {executante}",
                            prev_exec_txt,
                        ]
                        for ln_txt in linhas_cab:
                            pdf_pt.multi_cell(0, 6, ln_txt.encode("latin-1", "replace").decode("latin-1"))

                        pdf_pt.ln(3)
                        pdf_pt.set_font("Arial", "B", 10)
                        pdf_pt.cell(0, 6, "NRs pertinentes ao servico:", ln=True)
                        pdf_pt.set_font("Arial", "", 9)
                        for nr_sel in (nrs_marcadas or ["Nenhuma NR especifica marcada"]):
                            pdf_pt.multi_cell(0, 5, f"[X] {nr_sel}".encode("latin-1", "replace").decode("latin-1"))

                        pdf_pt.ln(3)
                        pdf_pt.set_font("Arial", "B", 10)
                        pdf_pt.cell(0, 6, "Marcacoes ambientais e seguranca no local:", ln=True)
                        pdf_pt.set_font("Arial", "", 9)
                        for amb_sel in (amb_marcados or ["Nenhuma marcacao adicional"]):
                            pdf_pt.multi_cell(0, 5, f"[X] {amb_sel}".encode("latin-1", "replace").decode("latin-1"))

                        pdf_pt.ln(3)
                        pdf_pt.set_font("Arial", "B", 10)
                        pdf_pt.cell(0, 6, "Materiais selecionados:", ln=True)
                        pdf_pt.set_font("Arial", "", 9)
                        for m_txt in mats_lista_pdf:
                            pdf_pt.multi_cell(0, 5, m_txt.encode("latin-1", "replace").decode("latin-1"))

                        pdf_pt.ln(8)
                        pdf_pt.set_font("Arial", "", 9)
                        pdf_pt.cell(0, 6, "Execucao real - Inicio: ___/___/_____ ___:___   Termino: ___/___/_____ ___:___", ln=True)
                        pdf_pt.ln(10)
                        pdf_pt.cell(90, 6, "_________________________________", align="C")
                        pdf_pt.cell(90, 6, "_________________________________", ln=True, align="C")
                        pdf_pt.cell(90, 6, "Assinatura Emitente / Supervisor", align="C")
                        pdf_pt.cell(90, 6, "Assinatura Tecnico Executante", ln=True, align="C")

                        st.session_state["pt_gerada_pdf"] = bytes(pdf_pt.output())
                        st.session_state["pt_os_id"] = os_dados.get("id")
                    else:
                        st.error("Informe o nome do técnico executante antes de emitir a PT.")

            if st.session_state.get("pt_gerada_html"):
                st.markdown(st.session_state["pt_gerada_html"], unsafe_allow_html=True)
                if st.session_state.get("pt_gerada_pdf"):
                    st.download_button(
                        label="📄 Baixar PT em PDF (.pdf)",
                        data=st.session_state["pt_gerada_pdf"],
                        file_name=f"PT_OS_{st.session_state.get('pt_os_id', 'manutencao')}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )
        else:
            st.info("Nenhuma OS pendente.")


# ==============================================================================
# APP 5: INSUMOS, ÁGUA & ESTOQUE DE QUÍMICOS (COM TOTAL, SAÍDA E ABASTECIMENTO)
# ==============================================================================
with aba_insumos:
    st.title("⛽ Controle de Insumos, Água & Estoque de Químicos")
    sub_ins = st.radio(
        "Selecione o Controle:",
        ["🧪 Estoque Químicos & Consumíveis", "🔥 Gás Copagás (7 Cilindros)", "💧 Água (3 Hidrômetros)", "📊 Produtividade (Semanal / Mensal / Anual)"],
        horizontal=True,
        key="nav_ins_f"
    )
    st.markdown("---")

    if sub_ins == "🧪 Estoque Químicos & Consumíveis":
        st.subheader("🧪 Controle de Estoque - Loja 104 & Sala de Materiais")
        dados_est_raw = buscar_supabase("estoque_insumos", "order=local.asc,item.asc")
        df_est = pd.DataFrame(dados_est_raw)

        if not df_est.empty:
            df_est['saldo_atual'] = pd.to_numeric(df_est['saldo_atual'], errors='coerce').fillna(0.0)
            df_est['estoque_minimo'] = pd.to_numeric(df_est['estoque_minimo'], errors='coerce').fillna(0.0)

            m_e1, m_e2, m_e3 = st.columns(3)
            m_e1.metric("Produtos Cadastrados", f"{len(df_est)} itens")
            m_e2.metric("Total Geral em Estoque", f"{df_est['saldo_atual'].sum():.1f} un/bombonas")
            criticos = df_est[df_est['saldo_atual'] <= df_est['estoque_minimo']]
            m_e3.metric("Alertas de Estoque Mínimo", f"{len(criticos)} alertas", delta_color="inverse")

            if not criticos.empty:
                st.error(f"🚨 **ALERTA DE REPOSIÇÃO:** {len(criticos)} produto(s) abaixo do mínimo!")
                st.dataframe(criticos[['local', 'fabricante', 'item', 'saldo_atual', 'estoque_minimo', 'unidade']], use_container_width=True, hide_index=True)

        tab_saida_q, tab_abast_q, tab_novo_q = st.tabs([
            "📤 Registrar Saída / Uso de Bombonas", 
            "📥 Abastecer Estoque (Chegada)", 
            "➕ Cadastrar Novo Produto"
        ])

        with tab_saida_q:
            if not df_est.empty:
                with st.form("form_saida_quim_f", clear_on_submit=True):
                    opcoes_s = {f"[{r['local']}] {r['item']} ({r['fabricante']}) — Saldo: {r['saldo_atual']} {r['unidade']}": r for _, r in df_est.iterrows()}
                    sel_s = st.selectbox("Produto Utilizado:", list(opcoes_s.keys()))
                    dados_s = opcoes_s[sel_s]
                    c_s1, c_s2, c_s3 = st.columns(3)
                    qtd_uso = c_s1.number_input("Qtd. Utilizada (Bombonas/Un):", min_value=0.1, value=1.0, step=0.5, format="%.2f")
                    dt_uso = c_s2.date_input("Data da Saída:", datetime.date.today())
                    setor_uso = c_s3.text_input("Destino:", value="Lavanderia Hospitalar")
                    if st.form_submit_button("📤 Confirmar Saída e Renovar Saldo", use_container_width=True):
                        novo_saldo = round(max(float(dados_s['saldo_atual']) - float(qtd_uso), 0.0), 2)
                        atualizar_supabase("estoque_insumos", {"saldo_atual": novo_saldo, "ultima_atualizacao": dt_uso.strftime('%Y-%m-%d')}, f"id=eq.{dados_s['id']}")
                        inserir_supabase("mov_estoque", {"data": dt_uso.strftime('%Y-%m-%d'), "item": dados_s['item'], "tipo": f"Saída ({setor_uso})", "quantidade": float(qtd_uso), "responsavel": st.session_state['usuario_nome']})
                        st.success(f"✅ Saída registrada! Novo saldo: **{novo_saldo}**.")
                        st.rerun()

        with tab_abast_q:
            if not df_est.empty:
                with st.form("form_abast_quim_f", clear_on_submit=True):
                    opcoes_a = {f"[{r['local']}] {r['item']} ({r['fabricante']}) — Saldo: {r['saldo_atual']} {r['unidade']}": r for _, r in df_est.iterrows()}
                    sel_a = st.selectbox("Produto Recebido:", list(opcoes_a.keys()))
                    dados_a = opcoes_a[sel_a]
                    c_a1, c_a2, c_a3 = st.columns(3)
                    qtd_chegou = c_a1.number_input("Qtd. Recebida (Abastecimento):", min_value=0.1, value=5.0, step=0.5, format="%.2f")
                    dt_chegou = c_a2.date_input("Data da Chegada:", datetime.date.today())
                    nf_obs = c_a3.text_input("Nota Fiscal / Fornecedor:")
                    if st.form_submit_button("📥 Confirmar Abastecimento e Somar Saldo", use_container_width=True):
                        novo_saldo = round(float(dados_a['saldo_atual']) + float(qtd_chegou), 2)
                        atualizar_supabase("estoque_insumos", {"saldo_atual": novo_saldo, "ultima_atualizacao": dt_chegou.strftime('%Y-%m-%d')}, f"id=eq.{dados_a['id']}")
                        inserir_supabase("mov_estoque", {"data": dt_chegou.strftime('%Y-%m-%d'), "item": dados_a['item'], "tipo": f"Abastecimento ({nf_obs})", "quantidade": float(qtd_chegou), "responsavel": st.session_state['usuario_nome']})
                        st.success(f"✅ Abastecimento concluído! Novo saldo: **{novo_saldo}**.")
                        st.rerun()

        with tab_novo_q:
            with st.form("form_cad_insumo_f", clear_on_submit=True):
                c_n1, c_n2 = st.columns(2)
                loc_n = c_n1.selectbox("Localização:", ["LOJA 104", "Sala Materiais"])
                fab_n = c_n2.text_input("Fabricante:")
                c_n3, c_n4 = st.columns(2)
                nome_n = c_n3.text_input("Nome do Produto:")
                cat_n = c_n4.text_input("Categoria / Função:")
                c_n5, c_n6, c_n7 = st.columns(3)
                un_n = c_n5.text_input("Unidade:", value="Bombona")
                min_n = c_n6.number_input("Estoque Mínimo:", min_value=0.0, value=3.0, step=1.0)
                sal_n = c_n7.number_input("Saldo Inicial:", min_value=0.0, value=5.0, step=1.0)
                if st.form_submit_button("💾 Salvar Produto no Estoque", use_container_width=True):
                    if nome_n.strip():
                        ok = inserir_supabase("estoque_insumos", {"local": loc_n, "fabricante": fab_n.strip().upper(), "item": nome_n.strip().upper(), "categoria": cat_n.strip() or "Geral", "unidade": un_n.strip(), "estoque_minimo": float(min_n), "saldo_atual": float(sal_n), "ultima_atualizacao": datetime.date.today().strftime('%Y-%m-%d')})
                        if ok:
                            st.rerun()

        st.markdown("#### 📋 Posição Atualizada do Almoxarifado")
        if not df_est.empty:
            df_exibir = df_est[['local', 'fabricante', 'item', 'categoria', 'unidade', 'estoque_minimo', 'saldo_atual', 'ultima_atualizacao']].copy()
            df_exibir.columns = ["Local", "Fabricante", "Produto", "Categoria", "Unidade", "Mínimo", "Saldo Atual", "Última Mov."]
            st.dataframe(df_exibir, use_container_width=True, hide_index=True)

    elif sub_ins == "🔥 Gás Copagás (7 Cilindros)":
        st.subheader("🔥 Leitura Diária dos 7 Cilindros de Gás (Copagás)")
        with st.form("form_gas_f", clear_on_submit=True):
            c_g1, c_g2 = st.columns(2)
            dt_gas = c_g1.date_input("Data da Leitura:", datetime.date.today())
            obs_gas = c_g2.text_input("Observação / Abastecimento:")
            cols_cil = st.columns(7)
            leituras = [cols_cil[i].number_input(f"Cil 0{i+1}", 0.0, 1.0, 0.0, 0.01, format="%.2f", key=f"cf_{i}") for i in range(7)]
            c_kg1, c_kg2 = st.columns(2)
            cons_man = c_kg1.number_input("Consumo Total (Kg) [0 = auto]:", 0.0, value=0.0, step=0.5)
            abast_kg = c_kg2.number_input("Abastecimento (Kg):", 0.0, value=0.0, step=10.0)
            if st.form_submit_button("💾 Gravar Leitura do Gás", use_container_width=True):
                cons_final = cons_man if cons_man > 0 else round(sum(x * 2.5 for x in leituras), 3)
                inserir_supabase("consumo_gas", {"data": dt_gas.strftime('%Y-%m-%d'), "turno_obs": obs_gas, "c1": leituras[0], "c2": leituras[1], "c3": leituras[2], "c4": leituras[3], "c5": leituras[4], "c6": leituras[5], "c7": leituras[6], "consumo_kg": cons_final, "abastecimento_kg": abast_kg})
                st.rerun()
        df_gh = pd.DataFrame(buscar_supabase("consumo_gas", "order=data.desc,id.desc&limit=30"))
        if not df_gh.empty:
            st.dataframe(df_gh.drop(columns=['id']), use_container_width=True, hide_index=True)

    elif sub_ins == "💧 Água (3 Hidrômetros)":
        st.subheader("💧 Leitura Diária dos 3 Hidrômetros (m³)")
        ult_a = buscar_supabase("consumo_agua", "order=data.desc,id.desc&limit=1")
        u1 = float(ult_a[0]['med01']) if ult_a else 0.0
        u2 = float(ult_a[0]['med02']) if ult_a else 0.0
        u3 = float(ult_a[0]['med03']) if ult_a else 0.0
        with st.form("form_agua_f", clear_on_submit=True):
            dt_a = st.date_input("Data:", datetime.date.today())
            ca1, ca2, ca3 = st.columns(3)
            m1 = ca1.number_input(f"MED 01 (Ant: {u1:.0f}):", 0.0, value=u1, step=1.0)
            m2 = ca2.number_input(f"MED 02 (Ant: {u2:.0f}):", 0.0, value=u2, step=1.0)
            m3 = ca3.number_input(f"MED 03 (Ant: {u3:.0f}):", 0.0, value=u3, step=1.0)
            if st.form_submit_button("💾 Registrar Leitura", use_container_width=True):
                tot_d = (max(m1 - u1, 0.0) if u1 > 0 else 0.0) + (max(m2 - u2, 0.0) if u2 > 0 else 0.0) + (max(m3 - u3, 0.0) if u3 > 0 else 0.0)
                inserir_supabase("consumo_agua", {"data": dt_a.strftime('%Y-%m-%d'), "med01": m1, "med02": m2, "med03": m3, "consumo_m3": tot_d})
                st.rerun()
        df_ah = pd.DataFrame(buscar_supabase("consumo_agua", "order=data.desc,id.desc&limit=30"))
        if not df_ah.empty:
            st.dataframe(df_ah.drop(columns=['id']), use_container_width=True, hide_index=True)

    elif sub_ins == "📊 Produtividade (Semanal / Mensal / Anual)":
        st.subheader("📊 Fechamento de Produtividade (Roupa Lavada vs. Gás/Água)")
        visao = st.selectbox("Agrupar por:", ["Semanal", "Mensal", "Anual"], key="visao_ins_f")
        df_l = pd.DataFrame(buscar_supabase("lotes_hosp"))
        df_g = pd.DataFrame(buscar_supabase("consumo_gas"))
        df_a = pd.DataFrame(buscar_supabase("consumo_agua"))
        if df_l.empty and df_g.empty and df_a.empty:
            st.info("Sem registros suficientes para o cruzamento.")
        else:
            def fmt_p(s, t):
                d = pd.to_datetime(s, errors='coerce')
                return d.dt.strftime('%Y - Sem %W') if t == "Semanal" else (d.dt.strftime('%Y-%m') if t == "Mensal" else d.dt.strftime('%Y'))

            prod_p = df_l.assign(Periodo=fmt_p(df_l['entrada_lavagem'], visao)).groupby('Periodo').agg(Kg_Suja=('peso_entrada', 'sum'), Kg_Limpa=('peso_saida', 'sum')).reset_index() if not df_l.empty else pd.DataFrame(columns=['Periodo', 'Kg_Suja', 'Kg_Limpa'])
            gas_p = df_g.assign(Periodo=fmt_p(df_g['data'], visao)).groupby('Periodo')['consumo_kg'].sum().reset_index().rename(columns={'consumo_kg': 'Gas_Kg'}) if not df_g.empty else pd.DataFrame(columns=['Periodo', 'Gas_Kg'])
            agua_p = df_a.assign(Periodo=fmt_p(df_a['data'], visao)).groupby('Periodo')['consumo_m3'].sum().reset_index().rename(columns={'consumo_m3': 'Agua_m3'}) if not df_a.empty else pd.DataFrame(columns=['Periodo', 'Agua_m3'])
            
            df_m = pd.merge(pd.merge(prod_p, gas_p, on='Periodo', how='outer'), agua_p, on='Periodo', how='outer').fillna(0).sort_values('Periodo', ascending=False)
            df_m.columns = [f"Período ({visao})", "Suja (kg)", "Limpa (kg)", "Gás (kg)", "Água (m³)"]
            st.dataframe(df_m, use_container_width=True, hide_index=True)
            
            c_i1, c_i2 = st.columns(2)
            with c_i1:
                b_i = io.BytesIO()
                with pd.ExcelWriter(b_i, engine='xlsxwriter') as w:
                    df_m.to_excel(w, index=False)
                st.download_button(f"📥 Excel ({visao})", b_i.getvalue(), f"Insumos_{visao}.xlsx", use_container_width=True)
            with c_i2:
                st.download_button(f"📄 PDF Gerência ({visao})", gerar_pdf_gerencial(df_m, f"PRODUTIVIDADE INSUMOS ({visao.upper()})"), f"Insumos_{visao}.pdf", mime="application/pdf", use_container_width=True)

# ==============================================================================
# APP 6: COSTURA & CHECKLIST DE FROTA
# ==============================================================================
with aba_costura_frota:
    st.title("🧵 Reparos de Costura & 🚚 Inspeção de Frota")
    sub_cf = st.radio("Módulo:", ["🧵 Reparos de Costura", "🚚 Checklist Semanal de Veículos"], horizontal=True, key="nav_cf_f")
    
    if sub_cf == "🧵 Reparos de Costura":
        c1, c2 = st.columns(2)
        with c1:
            with st.form("form_cost_f", clear_on_submit=True):
                dt_e = st.date_input("Data Envio:", datetime.date.today())
                cost = st.selectbox("Costureira:", ["Edna", "Janice", "Marcelia", "Solange", "Outra"])
                cli = st.selectbox("Cliente:", listar_hospitais())
                qtd_e = st.number_input("Qtd. Peças:", 1, value=10)
                mot_c = st.text_input("Motorista:")
                if st.form_submit_button("💾 Registrar Envio", use_container_width=True):
                    inserir_supabase("reparo_costura", {"data_envio": dt_e.strftime('%Y-%m-%d'), "costureira": cost, "cliente": cli, "qtd_enviada": int(qtd_e), "peso_kg": 0.0, "motorista": mot_c, "qtd_retorno": 0, "status": "Em Reparo"})
                    st.rerun()
        with c2:
            df_pc = pd.DataFrame(buscar_supabase("reparo_costura", "status=eq.Em%20Reparo"))
            if not df_pc.empty:
                ops_c = {f"#{r['id']} | {r['costureira']} - {r['cliente']} (Env: {r['qtd_enviada']} | Ret: {r['qtd_retorno']})": r for _, r in df_pc.iterrows()}
                sc = st.selectbox("Lote em Reparo:", list(ops_c.keys()))
                dc = ops_c[sc]
                qr = st.number_input("Qtd. Retornando:", 1, value=int(dc['qtd_enviada']) - int(dc['qtd_retorno']))
                if st.button("✅ Confirmar Retorno", use_container_width=True):
                    n_ret = int(dc['qtd_retorno']) + int(qr)
                    n_st = "Concluído" if n_ret >= int(dc['qtd_enviada']) else "Em Reparo"
                    atualizar_supabase("reparo_costura", {"data_retorno": datetime.date.today().strftime('%Y-%m-%d'), "qtd_retorno": n_ret, "status": n_st}, f"id=eq.{dc['id']}")
                    st.rerun()
        df_hc = pd.DataFrame(buscar_supabase("reparo_costura", "order=id.desc&limit=30"))
        if not df_hc.empty:
            st.dataframe(df_hc.drop(columns=['id']), use_container_width=True, hide_index=True)

    elif sub_cf == "🚚 Checklist Semanal de Veículos":
        frota = {"DUCATO FIAT (MVY 3458)": ("DUCATO FIAT", "MVY 3458"), "BONGO (LLM 8J50)": ("BONGO", "LLM 8J50"), "BOXER (LOT 3I70)": ("BOXER", "LOT 3I70"), "FURGÃO (HMP 7541)": ("FURGÃO", "HMP 7541")}
        with st.form("form_frota_f", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            vs = c1.selectbox("Veículo:", list(frota.keys()))
            dt_v = c2.date_input("Data:", datetime.date.today())
            mt_v = c3.text_input("Motorista:", value=st.session_state['usuario_nome'])
            k1, k2 = st.columns(2)
            ki = k1.number_input("Km Saída:", 0.0, step=1.0)
            kf = k2.number_input("Km Retorno:", 0.0, step=1.0)
            i1, i2, i3, i4 = st.columns(4)
            pn = i1.selectbox("Pneus:", ["OK", "Atenção"])
            ol = i2.selectbox("Óleo:", ["OK", "Baixo"])
            ag = i3.selectbox("Água:", ["OK", "Baixo"])
            lp = i4.selectbox("Limpeza:", ["Limpo", "Lavar"])
            obs_v = st.text_area("Observações:")
            if st.form_submit_button("💾 Salvar Checklist", use_container_width=True):
                mod, plc = frota[vs]
                inserir_supabase("checklist_frota", {"data": dt_v.strftime('%Y-%m-%d'), "veiculo": mod, "placa": plc, "motorista": mt_v, "km_saida": ki, "km_retorno": kf, "km_percorrido": max(kf - ki, 0.0), "pneus": pn, "oleo": ol, "agua": ag, "limpeza_carga": lp, "observacoes": obs_v})
                st.rerun()
        df_fv = pd.DataFrame(buscar_supabase("checklist_frota", "order=id.desc&limit=20"))
        if not df_fv.empty:
            st.dataframe(df_fv.drop(columns=['id']), use_container_width=True, hide_index=True)

# ==============================================================================
# APP 7: COLETA DE DADOS, RELAVE & SALA 101 (SEMANAL / MENSAL / ANUAL)
# ==============================================================================
with aba_coleta_dados:
    st.title("📥 Coleta de Dados, Relave & Sala 101")
    sub_cd = st.radio("Planilha:", ["⚖️ Coleta Diária & % Relave", "🧺 Estoque Enxoval (Sala 101)", "🧵 Tecidos & Corte", "📊 Manchados por Hospital"], horizontal=True, key="nav_cd_f")

    def grp_cd(df_in, col_d, vis):
        d = pd.to_datetime(df_in[col_d], errors='coerce')
        return d.dt.strftime('%Y-%m-%d') if vis == "Diário" else (d.dt.strftime('%Y - Sem %W') if vis == "Semanal" else (d.dt.strftime('%Y-%m') if vis == "Mensal" else d.dt.strftime('%Y')))

    if sub_cd == "⚖️ Coleta Diária & % Relave":
        hosps = sorted(list(set(listar_hospitais() + ["PORFHIRIO", "HELAGOS", "HC UNIMED", "ARRAIAL DO CABO", "FIGUEIRA", "SÃO JOÃO DA BARRA", "SÃO PEDRO", "UPA PEDIATRIA", "NAZARETH"])))
        with st.form("form_cr_f", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            dt_c = c1.date_input("Data:", datetime.date.today())
            hp_c = c2.selectbox("Hospital:", hosps)
            kg_c = c3.number_input("Coleta (kg):", 0.0, step=0.1, format="%.2f")
            kg_r = c4.number_input("Relave (kg):", 0.0, step=0.1, format="%.2f")
            if st.form_submit_button("💾 Salvar Coleta", use_container_width=True):
                perc = round((kg_r / kg_c) * 100, 2) if kg_c > 0 else 0.0
                inserir_supabase("coleta_relave", {"data": dt_c.strftime('%Y-%m-%d'), "hospital": hp_c, "coleta_kg": kg_c, "relave_kg": kg_r, "perc_relave": perc})
                st.rerun()
        df_cr = pd.DataFrame(buscar_supabase("coleta_relave", "order=data.desc,id.desc"))
        if not df_cr.empty:
            vis_cr = st.selectbox("Agrupar Relatório:", ["Diário", "Semanal", "Mensal", "Anual"], index=2, key="vcr_f")
            df_cr['Periodo'] = grp_cd(df_cr, 'data', vis_cr)
            res_cr = df_cr.groupby(['Periodo', 'hospital']).agg(Coleta=('coleta_kg', 'sum'), Relave=('relave_kg', 'sum')).reset_index()
            res_cr['% Relave'] = res_cr.apply(lambda r: round((r['Relave'] / r['Coleta']) * 100, 2) if r['Coleta'] > 0 else 0.0, axis=1)
            res_cr.columns = [f"Período ({vis_cr})", "Hospital", "Coleta (kg)", "Relave (kg)", "% Relave"]
            st.dataframe(res_cr, use_container_width=True, hide_index=True)
            c_e1, c_e2 = st.columns(2)
            with c_e1:
                b_c = io.BytesIO()
                with pd.ExcelWriter(b_c, engine='xlsxwriter') as w:
                    res_cr.to_excel(w, index=False)
                st.download_button(f"📥 Excel ({vis_cr})", b_c.getvalue(), f"Relave_{vis_cr}.xlsx", use_container_width=True)
            with c_e2:
                st.download_button(f"📄 PDF Gerência ({vis_cr})", gerar_pdf_gerencial(res_cr, f"COLETA E RELAVE ({vis_cr.upper()})"), f"Relave_{vis_cr}.pdf", mime="application/pdf", use_container_width=True)

    elif sub_cd == "🧺 Estoque Enxoval (Sala 101)":
        df_s1 = pd.DataFrame(buscar_supabase("estoque_sala101", "order=descritivo.asc"))
        c1, c2 = st.columns(2)
        with c1:
            if not df_s1.empty:
                with st.form("form_ms1_f", clear_on_submit=True):
                    ops = {f"{r['descritivo']} ({r['cor']}) - Saldo: {r['saldo']}": r for _, r in df_s1.iterrows()}
                    sel = st.selectbox("Item:", list(ops.keys()))
                    d_i = ops[sel]
                    tp = st.radio("Tipo:", ["Saída", "Entrada"], horizontal=True)
                    qt = st.number_input("Qtd:", 1, value=1)
                    if st.form_submit_button("✅ Atualizar Sala 101", use_container_width=True):
                        ns = (int(d_i['saldo']) + int(qt)) if tp == "Entrada" else max(int(d_i['saldo']) - int(qt), 0)
                        atualizar_supabase("estoque_sala101", {"saldo": ns, "ultima_mov": datetime.date.today().strftime('%Y-%m-%d')}, f"id=eq.{d_i['id']}")
                        st.rerun()
        with c2:
            with st.form("form_cs1_f", clear_on_submit=True):
                dn = st.text_input("Descritivo:")
                cn = st.text_input("Cor:", value="Branco")
                mn = st.text_input("Medida:", value="Padrão")
                mi = st.number_input("Mínimo:", 0, value=50)
                sa = st.number_input("Saldo Inicial:", 0, value=100)
                if st.form_submit_button("💾 Cadastrar Item", use_container_width=True):
                    if dn.strip():
                        inserir_supabase("estoque_sala101", {"localizacao": "sala 101", "descritivo": dn.strip(), "cor": cn, "silkado": "Padrão", "medida": mn, "minimo": int(mi), "saldo": int(sa), "ultima_mov": datetime.date.today().strftime('%Y-%m-%d')})
                        st.rerun()
        if not df_s1.empty:
            st.dataframe(df_s1.drop(columns=['id']), use_container_width=True, hide_index=True)

    elif sub_cd == "🧵 Tecidos & Corte":
        with st.form("form_tec_f", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            dt_t = c1.date_input("Data:", datetime.date.today())
            tc_t = c2.text_input("Tecido:", value="LOGAN CRU")
            rl_t = c3.number_input("Rolos:", 0.5, value=1.0)
            pc_t = st.text_input("Peça a Fabricar:")
            pv_t = st.number_input("Previsão Peças:", 0, value=50)
            if st.form_submit_button("💾 Salvar Ordem Corte", use_container_width=True):
                inserir_supabase("controle_tecidos", {"data": dt_t.strftime('%Y-%m-%d'), "tecido": tc_t, "qtd_rolos": rl_t, "metragem": 0.0, "responsavel_corte": "SERGIO", "peca_fabricar": pc_t, "previsao_pecas": int(pv_t), "pecas_recebidas": 0, "status": "EM ANDAMENTO"})
                st.rerun()
        df_t = pd.DataFrame(buscar_supabase("controle_tecidos", "order=id.desc"))
        if not df_t.empty:
            st.dataframe(df_t.drop(columns=['id']), use_container_width=True, hide_index=True)

    elif sub_cd == "📊 Manchados por Hospital":
        with st.form("form_m_f", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            dt_m = c1.date_input("Data:", datetime.date.today())
            hp_m = c2.selectbox("Hospital:", ["PORFHIRIO", "NAZARETH", "HELAGOS", "HC UNIMED"])
            ct_m = c3.selectbox("Peça:", ["Lençol", "Capote", "Traçado", "Fronha", "Campo", "Toalhas Banho", "Cobertor"])
            qt_m = c4.number_input("Qtd:", 1, value=1)
            if st.form_submit_button("💾 Registrar Manchado", use_container_width=True):
                inserir_supabase("controle_manchados", {"data": dt_m.strftime('%Y-%m-%d'), "hospital": hp_m, "categoria": ct_m, "qtd_manchada": int(qt_m)})
                st.rerun()
        df_m = pd.DataFrame(buscar_supabase("controle_manchados", "order=data.desc"))
        if not df_m.empty:
            st.dataframe(df_m.drop(columns=['id']), use_container_width=True, hide_index=True)

if __name__ == "__main__":
    pass

