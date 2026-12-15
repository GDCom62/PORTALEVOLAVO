import streamlit as st
import pandas as pd
import datetime
from datetime import datetime as dt_internal
import io
import requests
import base64

from sqlalchemy import create_engine, text
import plotly.express as px
import psycopg2
from supabase import create_client, Client

# ==============================================================================
# 1. CONFIGURAÇÃO GLOBAL DA PÁGINA E ESTILOS CSS FLUTUANTE
# ==============================================================================
st.set_page_config(page_title="Portal Levo & Lavo - Central de Operações", layout="wide", page_icon="🧼")

st.markdown("""
    <style>
    /* Fundo principal em Branco Gelo suave */
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #F4F6F9 !important;
    }

    /* Barra lateral levemente contrastante */
    [data-testid="stSidebar"] { 
        background-color: #EBF0F5 !important; 
        border-right: 1px solid #d1d9e6; 
    }

    /* Botões em Vermelho Sangue com efeito hover */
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

    /* Arredondamento de inputs e tabelas */
    .stTextInput>div>div>input, .stSelectbox>div>div>div, .stNumberInput>div>div>input, .stDataEditor { 
        border-radius: 12px !important; 
        background-color: #FFFFFF !important;
    }

    /* Títulos e Tipografia */
    h1, h2, h3 { color: #1E3A8A; font-family: 'Segoe UI', sans-serif; }

    /* Cartões Flutuantes em Branco Puro para destacar sobre o fundo Gelo */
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

    /* Caixa de Permissão de Trabalho */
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
# 2. CONSTANTES E FUNÇÕES AUXILIARES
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
    from fpdf import FPDF

def gerar_pdf_gerencial(df, titulo_relatorio, subtitulo=""):
    pdf = FPDF(orientation="L", unit="mm", format="A4") # Paisagem (Landscape) para caber todas as colunas
    pdf.add_page()
    
    # Cabeçalho Executivo
    pdf.set_font("Arial", "B", 15)
    pdf.set_text_color(30, 58, 138) # Azul Institucional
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

    # Prepara colunas e largura dinâmica na folha A4 Paisagem (277mm úteis)
    colunas = [str(c) for c in df.columns]
    largura_col = 277.0 / max(len(colunas), 1)
    
    # Cabeçalho da Tabela (Fundo Vermelho Sangue)
    pdf.set_fill_color(138, 3, 3)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Arial", "B", 8)
    
    for col in colunas:
        texto_col = col[:22].encode('latin-1', 'replace').decode('latin-1')
        pdf.cell(largura_col, 8, texto_col, border=1, align="C", fill=True)
    pdf.ln()

    # Linhas de Dados
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Arial", "", 8)
    
    for idx, row in df.iterrows():
        fill = (idx % 2 == 1)
        pdf.set_fill_color(244, 246, 249) if fill else pdf.set_fill_color(255, 255, 255)
        for col in colunas:
            val_str = str(row[col]) if pd.notna(row[col]) else "-"
            texto_val = val_str[:24].encode('latin-1', 'replace').decode('latin-1')
            pdf.cell(largura_col, 7, texto_val, border=1, align="C", fill=True)
        pdf.ln()

    return bytes(pdf.output())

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
            <div style="
                position: fixed; 
                bottom: 55px; 
                right: 20px; 
                z-index: 99999; 
                text-align: center; 
                background: rgba(255, 255, 255, 0.90); 
                padding: 8px 12px; 
                border-radius: 14px; 
                border: 1px solid #e2e8f0;
                box-shadow: 0 4px 15px rgba(0, 0, 0, 0.08);
                backdrop-filter: blur(4px);
            ">
                <span style="font-size: 9px; color: #64748b; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; display: block; margin-bottom: 3px;">
                    Desenvolvido por
                </span>
                <img src="data:image/png;base64,{logo_dev_b64}" width="80">
            </div>
            """,
            unsafe_allow_html=True
        )

exibir_marca_desenvolvedor()
# Chama a marca globalmente para aparecer em todas as telas do sistema
exibir_marca_desenvolvedor()

def eh_admin():
    perfil = str(st.session_state.get('usuario_funcao', '')).strip().lower()
    return perfil in ['administrador', 'diretoria', 'admin']

def obter_operador_e_horario(label_etapa, chave):
    usuario_logado = st.session_state.get('usuario_nome', 'Operador')
    
    if eh_admin():
        st.info("🔓 **Modo Administrador:** Selecione ou digite o operador e ajuste a data/hora do lançamento.")
        
        df_ops = consultar_sqlite("SELECT nome FROM operadores ORDER BY nome ASC")
        lista_ops = df_ops['nome'].tolist() if not df_ops.empty else []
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
        
def obter_imagem_base64(caminho_arquivo):
    try:
        with open(caminho_arquivo, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    except Exception:
        return None

# ==============================================================================
# 3. CONEXÃO DEFINITIVA COM O SUPABASE (ADAPTADOR AUTOMÁTICO DE TABELAS)
# ==============================================================================
import re

SUPABASE_URL = st.secrets.get("SUPABASE_URL", "https://supabase.co").strip().rstrip("/")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "sb_publishable_UtC2lBc6OwE0ZrWFpL7U9g_VuTjjjSw").strip()

def _sb_headers(prefer=""):
    h = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json"
    }
    if prefer:
        h["Prefer"] = prefer
    return h

def buscar_supabase(tabela: str, filtro: str = ""):
    url = f"{SUPABASE_URL}/rest/v1/{tabela}?select=*{('&' + filtro) if filtro else ''}"
    try:
        res = requests.get(url, headers=_sb_headers())
        if res.status_code == 200:
            return res.json()
    except Exception:
        pass
    return []

def inserir_supabase(tabela: str, payload: dict):
    try:
        res = requests.post(f"{SUPABASE_URL}/rest/v1/{tabela}", headers=_sb_headers("return=representation"), json=payload)
        return 200 <= res.status_code <= 299
    except Exception:
        return False

def atualizar_supabase(tabela: str, payload: dict, filtro: str):
    try:
        res = requests.patch(f"{SUPABASE_URL}/rest/v1/{tabela}?{filtro}", headers=_sb_headers(), json=payload)
        return 200 <= res.status_code <= 299
    except Exception:
        return False

def excluir_supabase(tabela: str, coluna_id: str, valor_id):
    try:
        res = requests.delete(f"{SUPABASE_URL}/rest/v1/{tabela}?{coluna_id}=eq.{valor_id}", headers=_sb_headers())
        return 200 <= res.status_code <= 299
    except Exception:
        return False

# Adaptador para redirecionar comandos SQL antigos diretamente para o Supabase
def consultar_sqlite(sql, params={}):
    sql_limpo = " ".join(sql.strip().split())
    
    # Trata consulta de MAX(id) usada no simulador
    if "MAX(id)" in sql_limpo:
        m = re.search(r'FROM\s+(\w+)', sql_limpo, re.IGNORECASE)
        if m:
            dados = buscar_supabase(m.group(1), "order=id.desc&limit=1")
            if dados:
                return pd.DataFrame([{"mid": dados[0]["id"]}])
        return pd.DataFrame([{"mid": 0}])

    m_tab = re.search(r'FROM\s+(\w+)', sql_limpo, re.IGNORECASE)
    if not m_tab:
        return pd.DataFrame()
    tabela = m_tab.group(1)

    filtros = []
    # Trata condições WHERE simples (ex: status='Lavando' ou id=:id)
    m_where = re.search(r'WHERE\s+(.+?)(?:\s+ORDER|\s+GROUP|\s+LIMIT|$)', sql_limpo, re.IGNORECASE)
    if m_where:
        conds = re.split(r'\s+AND\s+', m_where.group(1), flags=re.IGNORECASE)
        for c in conds:
            c = c.strip()
            if "!=" in c:
                col, val = [x.strip() for x in c.split("!=", 1)]
                val = params[val[1:]] if val.startswith(":") else val.strip("'\"")
                filtros.append(f"{col}=neq.{val}")
            elif " IN " in c.upper():
                col, vals_raw = re.split(r'\s+IN\s+', c, flags=re.IGNORECASE)
                vals = [v.strip().strip("'\"") for v in vals_raw.strip("()").split(",")]
                filtros.append(f"{col.strip()}=in.({','.join(vals)})")
            elif "=" in c:
                col, val = [x.strip() for x in c.split("=", 1)]
                val = params[val[1:]] if val.startswith(":") else val.strip("'\"")
                filtros.append(f"{col}=eq.{val}")

    if "ORDER BY id DESC" in sql_limpo.upper():
        filtros.append("order=id.desc")
    elif "ORDER BY data DESC" in sql_limpo.upper():
        filtros.append("order=data.desc,id.desc")

    filtro_str = "&".join(filtros)
    url_req = f"{SUPABASE_URL}/rest/v1/{tabela}?select=*{('&' + filtro_str) if filtro_str else ''}"
    try:
        res_req = requests.get(url_req, headers=_sb_headers())
        dados = res_req.json() if res_req.status_code == 200 else []
    except Exception:
        dados = []

    df = pd.DataFrame(dados)
    if df.empty:
        return df

    # Trata GROUP BY categoria (usado na montagem de gaiolas)
    if "GROUP BY categoria" in sql_limpo and "categoria" in df.columns and "quantidade" in df.columns:
        return df.groupby("categoria")["quantidade"].sum().reset_index().rename(columns={"quantidade": "total"})

    return df

import time

def executar_sqlite(sql, params={}):
    sql_limpo = " ".join(sql.strip().split())
    if sql_limpo.upper().startswith("CREATE TABLE"):
        return

    # 1. INSERT INTO
    m_ins = re.match(r'INSERT INTO\s+(\w+)\s*\((.+?)\)\s*VALUES\s*\((.+?)\)', sql_limpo, re.IGNORECASE)
    if m_ins:
        tabela = m_ins.group(1)
        cols = [c.strip() for c in m_ins.group(2).split(",")]
        vals_raw = [v.strip() for v in m_ins.group(3).split(",")]
        payload = {}
        for col, v in zip(cols, vals_raw):
            if v.startswith(":"):
                payload[col] = params.get(v[1:])
            else:
                v_clean = v.strip("'\"")
                try:
                    payload[col] = float(v_clean) if "." in v_clean else int(v_clean)
                except ValueError:
                    payload[col] = v_clean
        res = requests.post(f"{SUPABASE_URL}/rest/v1/{tabela}", headers=_sb_headers("return=representation"), json=payload)
        if not (200 <= res.status_code <= 299):
            st.error(f"Erro ao gravar em '{tabela}': {res.text}")
        else:
            time.sleep(0.4)
        return

    # 2. UPDATE
    m_upd = re.match(r'UPDATE\s+(\w+)\s+SET\s+(.+?)\s+WHERE\s+(.+)', sql_limpo, re.IGNORECASE)
    if m_upd:
        tabela = m_upd.group(1)
        sets = re.split(r',\s*(?=[a-zA-Z0-9_]+\s*=)', m_upd.group(2))
        payload = {}
        for s in sets:
            col, v = [x.strip() for x in s.split("=", 1)]
            if v.upper() == "NULL":
                payload[col] = None
            elif v.startswith(":"):
                payload[col] = params.get(v[1:])
            else:
                v_clean = v.strip("'\"")
                try:
                    payload[col] = float(v_clean) if "." in v_clean else int(v_clean)
                except ValueError:
                    payload[col] = v_clean
                    
        w_col, w_val = [x.strip() for x in m_upd.group(3).split("=", 1)]
        w_val = params.get(w_val[1:]) if w_val.startswith(":") else w_val.strip("'\"")
        
        # Codifica espaços na URL (ex: "Hospital A" -> "Hospital%20A")
        w_val_url = requests.utils.quote(str(w_val))
        res = requests.patch(f"{SUPABASE_URL}/rest/v1/{tabela}?{w_col}=eq.{w_val_url}", headers=_sb_headers("return=representation"), json=payload)
        
        if not (200 <= res.status_code <= 299):
            st.error(f"Erro ao atualizar '{tabela}': {res.text}")
        elif res.json() == []:
            st.warning(f"⚠️ O Supabase recebeu o comando em '{tabela}', mas 0 linhas foram alteradas. Verifique as permissões RLS.")
        else:
            time.sleep(0.4)
        return

    # 3. DELETE
    m_del = re.match(r'DELETE FROM\s+(\w+)(?:\s+WHERE\s+(.+))?', sql_limpo, re.IGNORECASE)
    if m_del:
        tabela = m_del.group(1)
        if m_del.group(2):
            w_col, w_val = [x.strip() for x in m_del.group(2).split("=", 1)]
            w_val = params.get(w_val[1:]) if w_val.startswith(":") else w_val.strip("'\"")
            w_val_url = requests.utils.quote(str(w_val))
            res = requests.delete(f"{SUPABASE_URL}/rest/v1/{tabela}?{w_col}=eq.{w_val_url}", headers=_sb_headers())
        else:
            res = requests.delete(f"{SUPABASE_URL}/rest/v1/{tabela}?id=gt.0", headers=_sb_headers())
        if not (200 <= res.status_code <= 299):
            st.error(f"Erro ao excluir em '{tabela}': {res.text}")
        else:
            time.sleep(0.4)
        return


# Pré-cadastra os insumos reais no Supabase caso a tabela esteja vazia
if consultar_sqlite("SELECT * FROM estoque_insumos").empty:
    itens_iniciais = [
        ("LOJA 104", "INFINITY", "ALK SUPLA / HM-501", "Desincrustante alcalino", "Bombona", 3.0, 12.0),
        ("LOJA 104", "INFINITY", "DTEX PLUS", "Detergente Neutro", "Bombona", 3.0, 5.0),
        ("LOJA 104", "INFINITY", "SOUR PLUS / LQ-2006", "Neutralizante", "Bombona", 2.0, 2.0),
        ("LOJA 104", "INFINITY", "OXY", "Alvejante peróxido", "Bombona", 3.0, 2.0),
        ("LOJA 104", "INFINITY", "OXY APA / HM-905", "Ácido peracético", "Bombona", 3.0, 8.0),
        ("LOJA 104", "ITACLEAN", "HIPOCLORITO", "Hipoclorito", "Bombona", 1.0, 1.0),
        ("LOJA 104", "ITACLEAN", "SODA CÁUSTICA", "Soda Cáustica", "Bombona", 1.0, 2.0),
        ("LOJA 104", "GERAL", "AMACIANTE 5L", "Amaciante", "Galão", 5.0, 12.0),
        ("Sala Materiais", "URCA", "URCA MAX 4 Kg", "Sabão em pó", "Pacote", 5.0, 4.0),
        ("Sala Materiais", "SURF", "SURF 7 L", "Lava roupa líquido", "Galão", 10.0, 2.0),
        ("Sala Materiais", "PLÁSTICOS", "SACO PLÁSTICO 200L VERMELHO", "Saco de lixo", "Cento", 20.0, 103.0),
        ("Sala Materiais", "PICOFLEX", "BOBINA PICOFLEX 50x70", "Embalagem", "Bobina", 10.0, 41.0),
        ("Sala Materiais", "PICOFLEX", "BOBINA PICOFLEX 60x90", "Embalagem", "Bobina", 10.0, 1.0),
        ("Sala Materiais", "PICOFLEX", "BOBINA PICOFLEX 40x60", "Embalagem", "Bobina", 5.0, 29.0)
    ]
    dt_hoje = datetime.date.today().strftime('%Y-%m-%d')
    for loc, fab, it, cat, un, min_e, sal in itens_iniciais:
        inserir_supabase("estoque_insumos", {
            "local": loc, "fabricante": fab, "item": it, "categoria": cat,
            "unidade": un, "estoque_minimo": min_e, "saldo_atual": sal, "ultima_atualizacao": dt_hoje
        })

def listar_hospitais():
    df_h = consultar_sqlite("SELECT nome FROM hospitais")
    if not df_h.empty and "nome" in df_h.columns:
        return sorted(df_h["nome"].dropna().unique().tolist())
    return ["Hospital A", "Hospital B", "Hospital C"]

# Conexão Supabase
# --- CONEXÃO 2: Supabase (Nuvem) ---
SUPABASE_URL = st.secrets.get("SUPABASE_URL", "https://otlzkpjlzorxdhagqksf.supabase.co")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "sb_publishable_UtC2lBc6OwE0ZrWFpL7U9g_VuTjjjSw")

def buscar_supabase(tabela: str):
    headers = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"}
    try:
        response = requests.get(f"{SUPABASE_URL}/rest/v1/{tabela}?select=*", headers=headers)
        if response.status_code == 200: return response.json()
    except Exception: pass
    return []

def inserir_supabase(tabela: str, payload: dict):
    headers = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json"}
    try:
        response = requests.post(f"{SUPABASE_URL}/rest/v1/{tabela}", headers=headers, json=payload)
        return 200 <= response.status_code <= 299
    except Exception: return False

def excluir_supabase(tabela: str, coluna_id: str, valor_id):
    headers = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"}
    try:
        response = requests.delete(f"{SUPABASE_URL}/rest/v1/{tabela}?{coluna_id}=eq.{valor_id}", headers=headers)
        return 200 <= response.status_code <= 299
    except Exception: return False

# Conexão PostgreSQL
db_postgres = None
if "banco_dados" in st.secrets and "uri" in st.secrets["banco_dados"]:
    try:
        db_postgres = psycopg2.connect(st.secrets["banco_dados"]["uri"])
    except Exception as e:
        st.error(f"Erro ao conectar ao PostgreSQL: {e}")

# ==============================================================================
# 4. SESSÃO, TELA DE BOAS-VINDAS E LOGIN UNIFICADO
# ==============================================================================
estados_iniciais = {
    'entrou_portal': False, 'logado': False, 'usuario_nome': "", 
    'usuario_funcao': "", 'tambor': [], 'pt_gerada_html': None, 
    'pt_gerada_txt': None, 'pt_os_id': None
}
for key, val in estados_iniciais.items():
    if key not in st.session_state: st.session_state[key] = val

if not st.session_state['entrou_portal']:
    st.markdown("<br><br>", unsafe_allow_html=True)
    col_e1, col_centro, col_e2 = st.columns([1, 2, 1])
    with col_centro:
        logo_principal_b64 = obter_imagem_base64("logo.png")
        if logo_principal_b64:
            st.markdown(f"<div style='text-align: center;'><img src='data:image/png;base64,{logo_principal_b64}' width='180'></div>", unsafe_allow_html=True)
        else:
            st.markdown("<h1 style='text-align: center; font-size: 60px;'>🧼</h1>", unsafe_allow_html=True)
            
        st.markdown("<h1 style='text-align: center; color: #1E3A8A; margin-top: 15px; letter-spacing: 2px;'>PORTAL LEVO & LAVO</h1>", unsafe_allow_html=True)
        st.markdown("<p style='text-align: center; color: #64748b; font-size: 16px; margin-bottom: 30px;'>Central de Operações Integradas & Gestão Hospitalar</p>", unsafe_allow_html=True)
        
        col_btn1, col_btn2, col_btn3 = st.columns([1, 1.5, 1])
        with col_btn2:
            if st.button("🚀 Entrar no Portal", type="primary", use_container_width=True):
                st.session_state['entrou_portal'] = True
                st.rerun()

    logo_dev_b64 = obter_imagem_base64("logo1.png")
    if logo_dev_b64:
        st.markdown(f"""
            <div style="position: fixed; bottom: 55px; right: 20px; z-index: 9999; text-align: right; background: rgba(255,255,255,0.85); padding: 8px 12px; border-radius: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.08);">
                <span style="font-size: 10px; color: #64748b; display: block; margin-bottom: 2px;">Desenvolvido por</span>
                <img src="data:image/png;base64,{logo_dev_b64}" width="85">
            </div>""", unsafe_allow_html=True)
    st.stop()

if not st.session_state['logado']:
    col_b1, col_b2, col_b3 = st.columns([1, 1.5, 1])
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
                res_sqlite = consultar_sqlite("SELECT nome, funcao FROM operadores WHERE nome=:u AND senha=:s", {"u": email_input, "s": senha_input})
                if not res_sqlite.empty:
                    st.session_state.update({'logado': True, 'usuario_nome': res_sqlite.iloc[0]['nome'], 'usuario_funcao': res_sqlite.iloc[0]['funcao']})
                    st.rerun()
                else:
                    st.error("❌ Credenciais incorretas.")
                    
        if st.button("⬅️ Voltar à Tela Inicial", use_container_width=True):
            st.session_state['entrou_portal'] = False
            st.rerun()
    st.stop()

# ==============================================================================
# 5. CABEÇALHO E ABAS PRINCIPAIS DO SISTEMA
# ==============================================================================
col_top1, col_top2 = st.columns([5, 1])
with col_top1:
    st.markdown(f"👤 **Operador:** {st.session_state['usuario_nome']} | **Perfil:** {st.session_state['usuario_funcao']}")
with col_top2:
    if st.button("🚪 Sair", use_container_width=True):
        st.session_state['logado'] = False
        st.rerun()

aba_hospitalar, aba_5w2h, aba_operacional, aba_manutencao, aba_insumos, aba_costura_frota, aba_coleta_dados = st.tabs([
    "🏥 Lavanderia Hospitalar", 
    "📊 Plano 5W2H", 
    "🧼 Controle Operacional", 
    "⚙️ Manutenção & PT",
    "⛽ Insumos & Produtividade",
    "🧵 Costura & 🚚 Frota",
    "📥 Coleta de Dados & Sala 101"
])

# ==============================================================================
# APP 1: LAVANDERIA HOSPITALAR PRO (ETAPAS 1 E 2)
# ==============================================================================
with aba_hospitalar:
    st.title("🏥 Gestão Lavanderia Hospitalar Pro")
    menu_h = st.radio(
        "Módulos de Fluxo Hospitalar:", 
        [
            "Painel Geral", 
            "1. Área Suja (Lavagem)", 
            "2. Barreira e Secagem", 
            "3. Dobra e Passadeira", 
            "4. Gaiolas e Expedição", 
            "5. Relatórios e Produtividade", 
            "⚙️ Gestão Interna"
        ], 
        horizontal=True,
        key="menu_fluxo_hospitalar_v2"
    )

    # --- PAINEL GERAL ---
    if menu_h == "Painel Geral":
        df_l = consultar_sqlite("SELECT id, hospital, status, maquina_lavar, nivel_lavagem, entrada_lavagem FROM lotes_hosp WHERE status != 'Entregue'")
        if not df_l.empty:
            st.markdown("### 📈 Lotes em Processamento Ativo")
            st.dataframe(df_l, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum lote hospitalar em processamento ativo no momento.")

        # --- 1. ÁREA SUJA (LAVAGEM COM TRAVA DE PESO, SUJIDADE E MODO ADMIN) ---
    elif menu_h == "1. Área Suja (Lavagem)":
        st.header("📥 1. Área Suja - Recebimento e Lavagem")
        col_m1, col_m2 = st.columns(2)
        with col_m1:
            maq_sel = st.selectbox("Escolha a Lavadora:", list(CAPACIDADE_LAVADORAS.keys()), key="sel_lav_v2")
            cap_maxima = CAPACIDADE_LAVADORAS[maq_sel]
        with col_m2:
            suj_sel = st.selectbox("Grau de Sujidade do Lote:", list(NIVEIS_SUJIDADE.keys()), key="sel_suj_v2")
            nivel_auto = NIVEIS_SUJIDADE[suj_sel]
            st.info(f"⚙️ **Ciclo Definido:** {nivel_auto}")

        peso_acumulado = sum(item['p'] for item in st.session_state.tambor)
        peso_restante = cap_maxima - peso_acumulado

        st.progress(min(peso_acumulado / cap_maxima, 1.0))
        st.caption(f"Capacidade: **{peso_acumulado:.2f} kg** usados / **{cap_maxima:.2f} kg** máximo (Disponível: **{max(peso_restante, 0.0):.2f} kg**)")

        with st.form("form_tambor_v2", clear_on_submit=True):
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
            
            # Se for Admin, permite escolher/digitar o lavador; se for operador, usa o próprio login
            if eh_admin():
                op_lavador, _ = obter_operador_e_horario("Lavador Responsável", "lav_op_adm")
            else:
                op_lavador = st.session_state['usuario_nome']
                st.caption(f"👤 **Lavador Responsável:** {op_lavador}")
                
            # Campo de Data e Hora visível para todos informarem quando a máquina foi ligada
            dt_lav_str = seletor_data_hora("Início da Lavagem", "lav_in_livre")
            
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

       # --- 2. BARREIRA SANITÁRIA & SECAGEM (COM MODO ADMIN) ---
    elif menu_h == "2. Barreira e Secagem":
        st.header("🔥 2. Barreira Sanitária e Secadoras (Área Limpa)")
        col_s1, col_s2 = st.columns(2)
        
        with col_s1:
            st.subheader("📥 Recolher da Lavadora")
            df_lavando = consultar_sqlite("SELECT id, hospital, maquina_lavar, peso_entrada FROM lotes_hosp WHERE status='Lavando'")
            if not df_lavando.empty:
                opcoes_lav = {f"Lote #{r['id']} | {r['hospital']} ({r['peso_entrada']}kg) - {r['maquina_lavar']}": r['id'] for _, r in df_lavando.iterrows()}
                lote_rec_sel = st.selectbox("Lote Centrifugado:", list(opcoes_lav.keys()), key="sel_rec_barreira")
                secadora_dest = st.selectbox("Secadora Destino:", ["Secadora 01 (100kg)", "Secadora 02 (100kg)", "Secadora 03 (60kg)", "Secadora 04 (50kg)"])
                
                # Libera seleção/digitação de operador e data/hora para o Admin
                op_secador, dt_sec_in = obter_operador_e_horario("Saída Lavagem / Entrada Secagem", "sec_in")
                
                if st.button("✅ Iniciar Secagem", use_container_width=True):
                    executar_sqlite(
                        "UPDATE lotes_hosp SET status='Secando', saida_lavagem=:dt, entrada_secagem=:dt, secadora=:sec, op_area_limpa=:op WHERE id=:id",
                        {"dt": dt_sec_in, "sec": secadora_dest, "op": op_secador, "id": opcoes_lav[lote_rec_sel]}
                    )
                    st.success(f"✅ Secagem iniciada por **{op_secador}**!")
                    st.rerun()
            else:
                st.info("Nenhuma roupa lavando no momento.")

        with col_s2:
            st.subheader("📤 Finalizar Secagem")
            df_secando = consultar_sqlite("SELECT id, hospital, secadora FROM lotes_hosp WHERE status='Secando'")
            if not df_secando.empty:
                opcoes_sec = {f"Lote #{r['id']} | {r['hospital']} - {r['secadora']}": r['id'] for _, r in df_secando.iterrows()}
                lote_fim_sec = st.selectbox("Lote Seco:", list(opcoes_sec.keys()), key="sel_fim_sec")
                
                # Permite ajustar data/hora de fim da secagem no modo Admin
                _, dt_sec_out = obter_operador_e_horario("Fim da Secagem", "sec_out")
                
                if st.button("🧺 Liberar p/ Dobra", use_container_width=True):
                    executar_sqlite(
                        "UPDATE lotes_hosp SET status='Aguardando Dobra', saida_secagem=:dt, entrada_dobra=:dt WHERE id=:id", 
                        {"dt": dt_sec_out, "id": opcoes_sec[lote_fim_sec]}
                    )
                    st.success("✅ Lote seco e liberado para a dobra!")
                    st.rerun()
            else:
                st.info("Nenhuma secadora em operação.")

       # --- 3. DOBRA E PASSADEIRA (CONTAGEM INDIVIDUAL POR COLABORADOR - MODO ADMIN) ---
    elif menu_h == "3. Dobra e Passadeira":
        st.header("🧺 3. Dobra e Passadeira - Contagem por Colaborador")
        
        df_dobra = consultar_sqlite("SELECT id, hospital, peso_entrada, entrada_dobra FROM lotes_hosp WHERE status='Aguardando Dobra'")
        
        if not df_dobra.empty:
            opcoes_dob = {f"Lote #{r['id']} | {r['hospital']} ({r['peso_entrada']}kg)": (r['id'], r['hospital']) for _, r in df_dobra.iterrows()}
            lote_dob_sel = st.selectbox("Selecione o Lote em Bancada:", list(opcoes_dob.keys()), key="sel_lote_dob")
            id_lote_dob, hosp_lote_dob = opcoes_dob[lote_dob_sel]
            
            st.markdown("---")
            col_d1, col_d2 = st.columns([1.2, 1])
            
            with col_d1:
                st.subheader("✍️ Lançar Produção Individual")
                
                # Fica fora do st.form para permitir atualizar o campo "Digitar outro nome" na hora
                nome_colab, dt_reg_dob = obter_operador_e_horario("Dobra/Passadeira", "dob_reg")
                
                with st.form("form_dobra_individual", clear_on_submit=True):
                    cat_peca = st.selectbox("Categoria do Enxoval:", ITENS_DOBRAGEM)
                    qtd_dobrada = st.number_input("Quantidade Dobrada (peças):", min_value=1, value=1, step=1)
                    
                    if st.form_submit_button("➕ Registrar Contagem do Colaborador", use_container_width=True):
                        if nome_colab.strip():
                            executar_sqlite(
                                """INSERT INTO contagem_dobra (lote_id, hospital, colaborador, categoria, quantidade, data_hora) 
                                VALUES (:lid, :h, :col, :cat, :qtd, :dt)""",
                                {
                                    "lid": id_lote_dob, "h": hosp_lote_dob, 
                                    "col": nome_colab.strip(), "cat": cat_peca, 
                                    "qtd": int(qtd_dobrada), "dt": dt_reg_dob
                                }
                            )
                            st.success(f"✅ +{qtd_dobrada} {cat_peca}(s) registrados para **{nome_colab}**!")
                            st.rerun()
                        else:
                            st.error("Informe o nome do colaborador.")
                            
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
                    _, dt_fim_dob = obter_operador_e_horario("Conclusão da Dobra", "dob_fim")
                    if st.button("✅ Finalizar Dobra e Liberar p/ Ensacamento", type="primary", use_container_width=True):
                        executar_sqlite(
                            "UPDATE lotes_hosp SET status='Pronto p/ Gaiola', saida_dobra=:dt WHERE id=:id",
                            {"dt": dt_fim_dob, "id": id_lote_dob}
                        )
                        st.success("✅ Contagem consolidada! Lote enviado para ensacamento e gaiolas.")
                        st.rerun()
                else:
                    st.info("Nenhuma peça lançada neste lote ainda.")
        else:
            st.info("Nenhum lote aguardando dobra ou passadeira no momento.")

       # --- 4. ENSACAMENTO, GAIOLAS E EXPEDIÇÃO MOTORISTA (COM MODO ADMIN) ---
    elif menu_h == "4. Gaiolas e Expedição":
        st.header("🚚 4. Ensacamento, Gaiolas e Saída Motorista")
        
        tab_gaiola, tab_motorista = st.tabs(["📦 Montar Gaiola por Hospital", "🚛 Despacho para Motorista"])
        
        with tab_gaiola:
            df_prontos = consultar_sqlite("SELECT id, hospital, peso_entrada FROM lotes_hosp WHERE status='Pronto p/ Gaiola'")
            
            if not df_prontos.empty:
                opcoes_gai = {f"Lote #{r['id']} | {r['hospital']} (Entrada: {r['peso_entrada']}kg)": (r['id'], r['hospital'], r['peso_entrada']) for _, r in df_prontos.iterrows()}
                lote_gai_sel = st.selectbox("Selecione o Lote Ensacado:", list(opcoes_gai.keys()), key="sel_lote_gaiola")
                id_lote_gai, hosp_lote_gai, peso_ent_ref = opcoes_gai[lote_gai_sel]
                
                df_itens_gai = consultar_sqlite("SELECT categoria, SUM(quantidade) as total FROM contagem_dobra WHERE lote_id=:lid GROUP BY categoria", {"lid": id_lote_gai})
                if not df_itens_gai.empty:
                    st.markdown(f"**Conteúdo Conferido para {hosp_lote_gai}:**")
                    st.dataframe(df_itens_gai, use_container_width=True, hide_index=True)
                
                with st.form("form_fechar_gaiola"):
                    c_g1, c_g2 = st.columns(2)
                    with c_g1:
                        num_gaiola = st.text_input("Identificação / N° da Gaiola:", placeholder="Ex: GAIOLA-04")
                    with c_g2:
                        peso_final = st.number_input(
                            "Peso Líquido Final (kg):", 
                            min_value=0.1, 
                            value=float(peso_ent_ref) if peso_ent_ref else 10.0, 
                            step=0.1, 
                            format="%.2f"
                        )
                        
                    if st.form_submit_button("🔒 Lacrar Gaiola para Transporte", use_container_width=True):
                        if num_gaiola.strip():
                            etiqueta_gaiola = f"{hosp_lote_gai.upper()} - {num_gaiola.strip().upper()}"
                            executar_sqlite(
                                "UPDATE lotes_hosp SET status='Na Gaiola', gaiola_num=:g, peso_saida=:ps WHERE id=:id",
                                {"g": etiqueta_gaiola, "ps": float(peso_final), "id": id_lote_gai}
                            )
                            st.success(f"✅ Gaiola **{etiqueta_gaiola}** fechada e pronta na doca de expedição!")
                            st.rerun()
                        else:
                            st.error("Digite o número ou identificação da gaiola.")
            else:
                st.info("Não há lotes aguardando ensacamento/gaiola.")

        with tab_motorista:
            df_doca = consultar_sqlite("SELECT id, hospital, gaiola_num, peso_saida FROM lotes_hosp WHERE status='Na Gaiola'")
            
            if not df_doca.empty:
                st.markdown("### 📋 Gaiolas Prontas na Doca de Saída")
                st.dataframe(df_doca, use_container_width=True, hide_index=True)
                
                opcoes_doca = {f"{r['gaiola_num']} (Lote #{r['id']} - {r['peso_saida']}kg)": r['id'] for _, r in df_doca.iterrows()}
                gaiola_entrega = st.selectbox("Selecione a Gaiola para Embarque:", list(opcoes_doca.keys()))
                id_entrega = opcoes_doca[gaiola_entrega]
                
                motorista, dt_saida_mot = obter_operador_e_horario("Motorista / Saída da Doca", "mot_saida")
                
                if st.button("🚚 Registrar Saída do Motorista (Entrega)", type="primary", use_container_width=True):
                    if motorista.strip():
                        executar_sqlite(
                            "UPDATE lotes_hosp SET status='Entregue', motorista_nome=:mot, saida_motorista=:dt WHERE id=:id",
                            {"mot": motorista.strip(), "dt": dt_saida_mot, "id": id_entrega}
                        )
                        st.success(f"🚛 Saída registrada! Motorista **{motorista}** em rota de entrega.")
                        st.rerun()
                    else:
                        st.error("Informe o nome do motorista antes de liberar a saída.")
            else:
                st.info("Nenhuma gaiola aguardando transporte na doca.")

    # --- 5. RELATÓRIOS DE PRODUTIVIDADE + FINANCEIRO ---
    elif menu_h == "5. Relatórios e Produtividade":
            c_exp_h1, c_exp_h2 = st.columns(2)
            with c_exp_h1:
                st.download_button(
                    label="📥 Baixar Relatório Completo em Excel (.xlsx)",
                    data=buf_rel.getvalue(),
                    file_name=f"Relatorio_Produtividade_{dt_internal.now().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
            with c_exp_h2:
                pdf_hosp = gerar_pdf_gerencial(res_fin, "BALANCO FINANCEIRO E PESO POR HOSPITAL", f"Hospital: {hosp_filtro}")
                st.download_button(
                    label="📄 Baixar Resumo Executivo em PDF (.pdf)",
                    data=pdf_hosp,
                    file_name=f"Relatorio_Gerencial_Hospitais_{dt_internal.now().strftime('%Y%m%d')}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
       
    # --- 5. RELATÓRIOS DE PRODUTIVIDADE + FINANCEIRO ---
    elif menu_h == "5. Relatórios e Produtividade":
        st.header("📊 5. Relatórios de Produtividade e Desempenho")
        
        if str(st.session_state.get('usuario_funcao', '')).strip().lower() in ['administrador', 'diretoria', 'admin']:
            with st.expander("🧪 Simulador de Dados para Visualizar o Relatório (Modo Admin)"):

                c_sim1, c_sim2 = st.columns(2)
                if c_sim1.button("📥 Gerar 3 Lotes de Exemplo Completos", use_container_width=True):
                    # Lote 1: Hospital A (Entregue)
                    executar_sqlite("""
                        INSERT INTO lotes_hosp 
                        (hospital, peso_entrada, maquina_lavar, sujidade, nivel_lavagem, status, 
                         entrada_lavagem, saida_lavagem, op_area_suja, secadora, entrada_secagem, 
                         saida_secagem, op_area_limpa, entrada_dobra, saida_dobra, peso_saida, 
                         gaiola_num, motorista_nome, saida_motorista)
                        VALUES 
                        ('Hospital A', 85.0, 'Lavadora 01 (120kg)', 'Muita Sujidade', 'Nível Máximo de Lavagem', 'Entregue',
                         '2026-12-01 07:00:00', '2026-12-01 07:50:00', 'Carlos Silva', 'Secadora 01 (100kg)',
                         '2026-12-01 07:55:00', '2026-12-01 08:40:00', 'Mariana Costa', '2026-12-01 08:45:00',
                         '2026-12-01 09:30:00', 81.5, 'HOSPITAL A - GAIOLA-01', 'Roberto Mota', '2026-12-01 10:00:00')
                    """)
                    id_sim1 = consultar_sqlite("SELECT MAX(id) as mid FROM lotes_hosp").iloc[0]['mid']
                    executar_sqlite("INSERT INTO contagem_dobra (lote_id, hospital, colaborador, categoria, quantidade, data_hora) VALUES (:id, 'Hospital A', 'Ana Paula', 'Lençol', 45, '2026-12-01 09:10:00')", {"id": int(id_sim1)})
                    executar_sqlite("INSERT INTO contagem_dobra (lote_id, hospital, colaborador, categoria, quantidade, data_hora) VALUES (:id, 'Hospital A', 'Juliana Reis', 'Fronha', 60, '2026-12-01 09:20:00')", {"id": int(id_sim1)})

                    # Lote 2: Hospital B (Entregue)
                    executar_sqlite("""
                        INSERT INTO lotes_hosp 
                        (hospital, peso_entrada, maquina_lavar, sujidade, nivel_lavagem, status, 
                         entrada_lavagem, saida_lavagem, op_area_suja, secadora, entrada_secagem, 
                         saida_secagem, op_area_limpa, entrada_dobra, saida_dobra, peso_saida, 
                         gaiola_num, motorista_nome, saida_motorista)
                        VALUES 
                        ('Hospital B', 60.0, 'Lavadora 04 (60kg)', 'Pouca Sujidade', 'Nível Médio de Lavagem', 'Entregue',
                         '2026-12-01 08:00:00', '2026-12-01 08:35:00', 'Carlos Silva', 'Secadora 03 (60kg)',
                         '2026-12-01 08:40:00', '2026-12-01 09:15:00', 'Mariana Costa', '2026-12-01 09:20:00',
                         '2026-12-01 10:00:00', 58.0, 'HOSPITAL B - GAIOLA-02', 'Roberto Mota', '2026-12-01 10:30:00')
                    """)
                    id_sim2 = consultar_sqlite("SELECT MAX(id) as mid FROM lotes_hosp").iloc[0]['mid']
                    executar_sqlite("INSERT INTO contagem_dobra (lote_id, hospital, colaborador, categoria, quantidade, data_hora) VALUES (:id, 'Hospital B', 'Ana Paula', 'Capote', 30, '2026-12-01 09:45:00')", {"id": int(id_sim2)})
                    executar_sqlite("INSERT INTO contagem_dobra (lote_id, hospital, colaborador, categoria, quantidade, data_hora) VALUES (:id, 'Hospital B', 'Juliana Reis', 'Toalha', 50, '2026-12-01 09:55:00')", {"id": int(id_sim2)})

                    # Lote 3: Hospital C (Na Gaiola)
                    executar_sqlite("""
                        INSERT INTO lotes_hosp 
                        (hospital, peso_entrada, maquina_lavar, sujidade, nivel_lavagem, status, 
                         entrada_lavagem, saida_lavagem, op_area_suja, secadora, entrada_secagem, 
                         saida_secagem, op_area_limpa, entrada_dobra, saida_dobra, peso_saida, gaiola_num)
                        VALUES 
                        ('Hospital C', 45.0, 'Lavadora 05 (50kg)', 'Quase Nenhuma Sujidade', 'Nível Baixo de Lavagem', 'Na Gaiola',
                         '2026-12-01 09:00:00', '2026-12-01 09:25:00', 'Marcos Lima', 'Secadora 04 (50kg)',
                         '2026-12-01 09:30:00', '2026-12-01 10:00:00', 'Fernanda Alves', '2026-12-01 10:05:00',
                         '2026-12-01 10:40:00', 43.5, 'HOSPITAL C - GAIOLA-03')
                    """)
                    id_sim3 = consultar_sqlite("SELECT MAX(id) as mid FROM lotes_hosp").iloc[0]['mid']
                    executar_sqlite("INSERT INTO contagem_dobra (lote_id, hospital, colaborador, categoria, quantidade, data_hora) VALUES (:id, 'Hospital C', 'Ana Paula', 'Lençol', 25, '2026-12-01 10:30:00')", {"id": int(id_sim3)})

                    st.success("✅ Dados fictícios gerados! Veja as tabelas abaixo.")
                    st.rerun()

                if c_sim2.button("🗑️ Limpar Todos os Dados de Teste", use_container_width=True):
                    executar_sqlite("DELETE FROM contagem_dobra")
                    executar_sqlite("DELETE FROM lotes_hosp")
                    st.warning("🧹 Banco de lotes zerado para início da operação real!")
                    st.rerun()
      
        if df_lotes.empty:
            st.info("Ainda não existem lotes registrados para gerar indicadores.")
        else:
            col_f1, col_f2 = st.columns(2)
            with col_f1:
                hospitais_disp = ["Todos"] + sorted(df_lotes['hospital'].dropna().unique().tolist())
                hosp_filtro = st.selectbox("Filtrar por Hospital:", hospitais_disp)
            with col_f2:
                apenas_finalizados = st.checkbox("Considerar apenas lotes já entregues/finalizados", value=False)

            if hosp_filtro != "Todos":
                df_lotes = df_lotes[df_lotes['hospital'] == hosp_filtro]
                if not df_dobras.empty:
                    df_dobras = df_dobras[df_dobras['hospital'] == hosp_filtro]

            if apenas_finalizados:
                df_lotes = df_lotes[df_lotes['status'].isin(['Pronto p/ Gaiola', 'Na Gaiola', 'Entregue'])]

            for col_dt in ['entrada_lavagem', 'saida_lavagem', 'entrada_secagem', 'saida_secagem', 'entrada_dobra', 'saida_dobra']:
                df_lotes[col_dt + '_dt'] = pd.to_datetime(df_lotes[col_dt], errors='coerce')

            df_lotes['min_lavagem'] = (df_lotes['saida_lavagem_dt'] - df_lotes['entrada_lavagem_dt']).dt.total_seconds() / 60.0
            df_lotes['min_secagem'] = (df_lotes['saida_secagem_dt'] - df_lotes['entrada_secagem_dt']).dt.total_seconds() / 60.0
            df_lotes['min_dobra'] = (df_lotes['saida_dobra_dt'] - df_lotes['entrada_dobra_dt']).dt.total_seconds() / 60.0

            st.markdown("---")
            
            # 1. PESO POR HOSPITAL
            st.subheader("🏥 1. Balanço de Peso por Hospital")
            res_hosp = df_lotes.groupby('hospital').agg(
                Qtd_Lotes=('id', 'count'),
                Peso_Entrada_Total_kg=('peso_entrada', 'sum'),
                Peso_Saida_Total_kg=('peso_saida', 'sum'),
                Tempo_Medio_Lavagem_min=('min_lavagem', 'mean'),
                Tempo_Medio_Secagem_min=('min_secagem', 'mean')
            ).reset_index().round(1)
            st.dataframe(res_hosp, use_container_width=True, hide_index=True)

            st.markdown("---")
            
            # 1.5 FINANCEIRO POR QUILO
            st.subheader("💰 1.5 Análise de Custo e Faturamento por Quilo")
            col_fin1, col_fin2 = st.columns(2)
            with col_fin1:
                custo_kg = st.number_input("Custo Operacional Estimado por Kg (R$):", min_value=0.0, value=2.50, step=0.10, key="fin_custo_kg")
            with col_fin2:
                preco_venda_kg = st.number_input("Valor Cobrado por Kg Limpo/Lavado (R$):", min_value=0.0, value=6.80, step=0.10, key="fin_preco_kg")

            res_fin = res_hosp[['hospital', 'Peso_Entrada_Total_kg', 'Peso_Saida_Total_kg']].copy()
            peso_base = res_fin['Peso_Saida_Total_kg'].fillna(res_fin['Peso_Entrada_Total_kg'])
            res_fin['Custo_Total_R$'] = (res_fin['Peso_Entrada_Total_kg'] * custo_kg).round(2)
            res_fin['Faturamento_Bruto_R$'] = (peso_base * preco_venda_kg).round(2)
            res_fin['Margem_Operacional_R$'] = (res_fin['Faturamento_Bruto_R$'] - res_fin['Custo_Total_R$']).round(2)
            res_fin.columns = ["Hospital", "Peso Sujo (kg)", "Peso Limpo (kg)", "Custo Operacional (R$)", "Faturamento Bruto (R$)", "Margem Líquida (R$)"]
            st.dataframe(res_fin, use_container_width=True, hide_index=True)

            m_f1, m_f2, m_f3 = st.columns(3)
            m_f1.metric("Custo Total do Período", f"R$ {res_fin['Custo Operacional (R$)'].sum():,.2f}")
            m_f2.metric("Faturamento Total", f"R$ {res_fin['Faturamento Bruto (R$)'].sum():,.2f}")
            m_f3.metric("Saldo Operacional", f"R$ {res_fin['Margem Líquida (R$)'].sum():,.2f}")

            st.markdown("---")

            # 2. PRODUTIVIDADE POR COLABORADOR
            st.subheader("👷 2. Produtividade Individual por Colaborador")
            tab_p_lav, tab_p_sec, tab_p_dob = st.tabs(["🧼 Área Suja (Lavagem)", "🔥 Área Limpa (Secagem)", "🧺 Dobra Finalizada (Peças)"])

            with tab_p_lav:
                df_lav_op = df_lotes.dropna(subset=['op_area_suja'])
                if not df_lav_op.empty:
                    prod_lav = df_lav_op.groupby('op_area_suja').agg(
                        Cargas_Lavadas=('id', 'count'),
                        Peso_Total_Lavado_kg=('peso_entrada', 'sum'),
                        Tempo_Medio_Ciclo_min=('min_lavagem', 'mean')
                    ).reset_index().sort_values(by='Peso_Total_Lavado_kg', ascending=False).round(1)
                    prod_lav.columns = ["Colaborador", "Cargas Lavadas", "Peso Total (kg)", "Tempo Médio Lavagem (min)"]
                    st.dataframe(prod_lav, use_container_width=True, hide_index=True)
                else:
                    st.info("Sem dados de operadores na lavagem.")

            with tab_p_sec:
                df_sec_op = df_lotes.dropna(subset=['op_area_limpa'])
                if not df_sec_op.empty:
                    prod_sec = df_sec_op.groupby('op_area_limpa').agg(
                        Cargas_Secas=('id', 'count'),
                        Peso_Total_Seco_kg=('peso_entrada', 'sum'),
                        Tempo_Medio_Secagem_min=('min_secagem', 'mean')
                    ).reset_index().sort_values(by='Peso_Total_Seco_kg', ascending=False).round(1)
                    prod_sec.columns = ["Colaborador", "Cargas Secas", "Peso Total (kg)", "Tempo Médio Secagem (min)"]
                    st.dataframe(prod_sec, use_container_width=True, hide_index=True)
                else:
                    st.info("Sem dados de operadores na secagem.")

            with tab_p_dob:
                lotes_dob_finalizados = df_lotes[df_lotes['status'].isin(['Pronto p/ Gaiola', 'Na Gaiola', 'Entregue'])]['id'].tolist()
                if not df_dobras.empty and lotes_dob_finalizados:
                    df_dob_fin = df_dobras[df_dobras['lote_id'].isin(lotes_dob_finalizados)]
                    if not df_dob_fin.empty:
                        prod_dob = df_dob_fin.groupby('colaborador').agg(
                            Lotes_Atendidos=('lote_id', 'nunique'),
                            Total_Pecas_Dobradas=('quantidade', 'sum')
                        ).reset_index().sort_values(by='Total_Pecas_Dobradas', ascending=False)
                        prod_dob.columns = ["Colaborador", "Lotes Atendidos", "Total de Peças Finalizadas"]
                        st.dataframe(prod_dob, use_container_width=True, hide_index=True)
                        
                        st.markdown("#### Detalhamento de Peças por Colaborador e Categoria")
                        matriz_dob = df_dob_fin.pivot_table(index='colaborador', columns='categoria', values='quantidade', aggfunc='sum', fill_value=0)
                        matriz_dob['TOTAL GERAL'] = matriz_dob.sum(axis=1)
                        st.dataframe(matriz_dob, use_container_width=True)
                    else:
                        st.info("Nenhuma contagem pertence a lotes com dobra já finalizada.")
                else:
                    st.info("Nenhum lote com dobra finalizada até o momento.")

            # Exportação Excel
            st.markdown("---")
            buf_rel = io.BytesIO()
            with pd.ExcelWriter(buf_rel, engine='xlsxwriter') as writer:
                res_hosp.to_excel(writer, sheet_name='Peso_Por_Hospital', index=False)
                res_fin.to_excel(writer, sheet_name='Financeiro_Por_Hospital', index=False)
                df_lotes.drop(columns=[c for c in df_lotes.columns if c.endswith('_dt')]).to_excel(writer, sheet_name='Historico_Lotes', index=False)
                if not df_dobras.empty:
                    df_dobras.to_excel(writer, sheet_name='Producao_Dobra', index=False)
            st.download_button(
                label="📥 Baixar Relatório Completo em Excel (.xlsx)",
                data=buf_rel.getvalue(),
                file_name=f"Relatorio_Produtividade_{dt_internal.now().strftime('%Y%m%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )

    # --- GESTÃO INTERNA (OPERADORES E HOSPITAIS) ---
    elif menu_h == "⚙️ Gestão Interna":
        st.header("⚙️ Gestão Administrativa Local")
        
        col_adm1, col_adm2 = st.columns(2)
        
        with col_adm1:
            st.subheader("🏥 Cadastro e Edição de Hospitais")
            with st.form("form_novo_hosp", clear_on_submit=True):
                novo_h = st.text_input("Novo Hospital:")
                if st.form_submit_button("➕ Adicionar Hospital", use_container_width=True):
                    if novo_h.strip():
                        try:
                            executar_sqlite("INSERT INTO hospitais (nome) VALUES (:n)", {"n": novo_h.strip()})
                            st.success(f"Hospital '{novo_h}' cadastrado!")
                            st.rerun()
                        except Exception:
                            st.error("Este hospital já está cadastrado.")
            
            st.markdown("---")
            lista_h = listar_hospitais()
            if lista_h:
                hosp_editar = st.selectbox("Selecione um Hospital para Editar:", lista_h, key="sel_edit_hosp")
                novo_nome_h = st.text_input("Novo Nome para o Hospital:", value=hosp_editar, key="inp_edit_hosp")
                
                c_eh1, c_eh2 = st.columns(2)
                if c_eh1.button("✏️ Salvar Novo Nome", use_container_width=True):
                    if novo_nome_h.strip() and novo_nome_h.strip() != hosp_editar:
                        try:
                            executar_sqlite("UPDATE hospitais SET nome=:novo WHERE nome=:antigo", {"novo": novo_nome_h.strip(), "antigo": hosp_editar})
                            executar_sqlite("UPDATE lotes_hosp SET hospital=:novo WHERE hospital=:antigo", {"novo": novo_nome_h.strip(), "antigo": hosp_editar})
                            executar_sqlite("UPDATE contagem_dobra SET hospital=:novo WHERE hospital=:antigo", {"novo": novo_nome_h.strip(), "antigo": hosp_editar})
                            st.success("Nome atualizado em todo o sistema!")
                            st.rerun()
                        except Exception:
                            st.error("Já existe um hospital com este nome.")
                            
                if c_eh2.button("🗑️ Excluir Hospital", use_container_width=True):
                    if len(lista_h) > 1:
                        executar_sqlite("DELETE FROM hospitais WHERE nome=:n", {"n": hosp_editar})
                        st.warning(f"Hospital '{hosp_editar}' removido!")
                        st.rerun()
                    else:
                        st.error("Deve haver pelo menos 1 hospital cadastrado.")

        with col_adm2:
            st.subheader("👷 Cadastro de Operadores")
            with st.form("form_novo_op_h", clear_on_submit=True):
                n = st.text_input("Nome do Operador (Login):")
                s = st.text_input("Senha de Acesso:", type="password")
                f = st.selectbox("Função Designada:", ["Operador", "Motorista", "Administrador"])
                if st.form_submit_button("💾 Salvar Operador", use_container_width=True):
                    if n and s:
                        try:
                            executar_sqlite("INSERT INTO operadores (nome, senha, funcao) VALUES (:n, :s, :f)", {"n": n, "s": s, "f": f})
                            st.success(f"Operador '{n}' registrado!")
                        except Exception:
                            st.error("Este usuário já existe.")

# ==============================================================================
# APP 2: PLANO DE AÇÃO 5W2H (SUPABASE NUVEM)
# ==============================================================================
with aba_5w2h:
    st.title("📊 Gestão Estratégica 5W2H - Lavo e Levo")
    
    status_contagem = {"Não Iniciado": 0, "Em Andamento": 0, "Concluído": 0}
    acoes_data = buscar_supabase("Acoes") or buscar_supabase("acoes")
    
    if acoes_data:
        for a in acoes_data:
            status_atual = str(a.get('status', 'Não Iniciado')).strip().lower()
            if "andamento" in status_atual: status_contagem["Em Andamento"] += 1
            elif "concluido" in status_atual or "concluído" in status_atual: status_contagem["Concluído"] += 1
            else: status_contagem["Não Iniciado"] += 1

    df_pizza = pd.DataFrame(list(status_contagem.items()), columns=["Status", "Quantidade"])
    if df_pizza["Quantidade"].sum() > 0:
        with st.container(border=True):
            fig = px.pie(
                df_pizza, values='Quantidade', names='Status', hole=0.4, 
                title="Distribuição Atual de Status",
                color='Status', 
                color_discrete_map={'Não Iniciado': '#ff9999', 'Em Andamento': '#66b3ff', 'Concluído': '#99ff99'}
            )
            fig.update_layout(width=450, height=350, margin=dict(l=20, r=20, t=30, b=20))
            st.plotly_chart(fig, use_container_width=True)

    st.subheader("➕ Registrar Nova Ação Estratégica (5W2H)")
    with st.form("form_5w2h_novo", clear_on_submit=True):
        col_a, col_b = st.columns(2)
        with col_a:
            desc = st.text_input("O que fazer? *")
            porque = st.text_input("Por que fazer?")
            onde = st.text_input("Onde será feito?")
            resp = st.text_input("Quem vai fazer? *")
        with col_b:
            prazo = st.date_input("Até quando?", datetime.date.today())
            como = st.text_area("Como será feito?")
            quando_det = st.text_input("Quando detalhado?")
            st_atual = st.selectbox("Status inicial:", ["Não Iniciado", "Em Andamento", "Concluído"])
        
        if st.form_submit_button("💾 Gravar Plano Estratégico"):
            if desc and resp:
                payload = {
                    "descricao_acao": desc, "porque": porque, "onde": onde, "id_responsavel": resp,
                    "prazo": prazo.strftime('%Y-%m-%d'), "como": como, "quando_detalhe": quando_det, "status": st_atual
                }
                if inserir_supabase("Acoes", payload) or inserir_supabase("acoes", payload):
                    st.success("🎉 Ação adicionada!")
                    st.rerun()
            else: 
                st.error("⚠️ 'O que fazer' e 'Responsável' são obrigatórios.")

    if acoes_data:
        st.subheader("📋 Ações Registradas")
        df_acoes = pd.DataFrame(acoes_data)
        st.dataframe(df_acoes, use_container_width=True, hide_index=True)
        
        col_sel, col_btn_ex = st.columns()
        with col_sel:
            lista_ids = [a.get('id_acao') if a.get('id_acao') is not None else a.get('id') for a in acoes_data]
            id_selecionado = st.selectbox("ID para remover:", lista_ids, key="sel_id_rem_5w2h")
        with col_btn_ex:
            st.write("<br>", unsafe_allow_html=True)
            if st.button("🗑️ Remover Ação", use_container_width=True):
                if excluir_supabase("Acoes", "id_acao", id_selecionado) or excluir_supabase("acoes", "id", id_selecionado):
                    st.rerun()

# ==============================================================================
# APP 3: CONTROLE OPERACIONAL DA LAVANDERIA (POSTGRESQL)
# ==============================================================================
with aba_operacional:
    st.title("🧼 Controle Operacional (PostgreSQL)")
    
    if not db_postgres:
        st.warning("⚠️ Configure a chave 'banco_dados -> uri' nos Secrets do Streamlit.")
    else:
        col_e1, col_e2 = st.columns(2)
        with col_e1:
            menu_op = st.selectbox("Estação:", ["Lavagem", "Lavados", "Secagem", "Pesagem", "Dobragem", "📊 Resumos", "🛠️ Histórico"], key="op_set")
        with col_e2:
            dt_op = st.date_input("Data:", datetime.date.today(), key="dt_op_s")
            dt_str = dt_op.strftime('%Y-%m-%d')
        
        cursor_pg = db_postgres.cursor()

        if menu_op == "Lavagem":
            c = st.text_input("Cliente", key="pg_lc")
            m = st.text_input("Máquina", key="pg_lm")
            p = st.text_input("Peso", key="pg_lp")
            i = st.text_input("Início", key="pg_li")
            t = st.text_input("Término", key="pg_lt")
            if st.button("Gravar Lavagem", use_container_width=True):
                cursor_pg.execute("INSERT INTO lavagem (cliente, data, maquina, peso, horario_inicio, horario_termino, executante) VALUES (%s, %s, %s, %s, %s, %s, %s)", (c, dt_str, m, p, i, t, st.session_state['usuario_nome']))
                db_postgres.commit(); st.success("✅ Gravado!")

        elif menu_op == "Dobragem":
            c = st.text_input("Cliente", key="pg_dc")
            qtds_pg = {it: st.number_input(f"{it}:", min_value=0, step=1, key=f"pg_d_{it}") for it in ITENS_DOBRAGEM}
            if st.button("Gravar Dobragem", use_container_width=True):
                cols_sql = [it.lower().replace("ç", "c").replace("ã", "a") for it in ITENS_DOBRAGEM]
                colunas_str = ", ".join(["cliente", "data", "executante"] + cols_sql)
                placeholders = ", ".join(["%s"] * (3 + len(ITENS_DOBRAGEM)))
                valores = [c, dt_str, st.session_state['usuario_nome']] + [int(qtds_pg[it]) for it in ITENS_DOBRAGEM]
                cursor_pg.execute(f"INSERT INTO dobragem ({colunas_str}) VALUES ({placeholders})", valores)
                db_postgres.commit(); st.success("✅ Dobragem salva!")

        elif menu_op == "📊 Resumos":
            filtro_cl = st.text_input("Filtrar Cliente:", key="pg_an_filtro")
            setores = ["lavagem", "lavados", "secagem", "pesagem", "dobragem"]
            df_geral = []
            for s in setores:
                q = f"SELECT executante, '{s}' as sector FROM {s}" + (f" WHERE cliente ILIKE '%{filtro_cl}%'" if filtro_cl else "")
                df_sec = pd.read_sql_query(q, db_postgres)
                if not df_sec.empty: df_geral.append(df_sec)
            if df_geral:
                res = pd.concat(df_geral, ignore_index=True).groupby(["executante", "sector"]).size().unstack(fill_value=0)
                st.dataframe(res, use_container_width=True)

        elif menu_op == "🛠️ Histórico":
            s = st.selectbox("Tabela:", ["lavagem", "lavados", "secagem", "pesagem", "dobragem"], key="sel_s_hist_pg")
            df_dados = pd.read_sql_query(f"SELECT * FROM {s} ORDER BY id DESC LIMIT 50", db_postgres)
            st.dataframe(df_dados, use_container_width=True, hide_index=True)
# ==============================================================================
# APP 4: GESTÃO DE MANUTENÇÃO INDUSTRIAL & PT (SUPABASE NUVEM)
# ==============================================================================
with aba_manutencao:
    st.title("⚙️ Sistema União de Manutenção e Permissões de Trabalho")
    
    menu_m = st.selectbox(
        "Ação de Engenharia/Manutenção:", 
        ["🔍 Gerenciar Parque de Máquinas", "📅 Ordens de Serviço (OS)", "⚠️ Emissão de Permissão de Trabalho (PT)"],
        key="nav_manutencao_mestre"
    )
    
    st.write("---")
    
    equipamentos = buscar_supabase("maquinas")
    todos_agendamentos = buscar_supabase("planejamento")

    # --- SUBMÓDULO: GERENCIAR PARQUE DE MÁQUINAS ---
    if menu_m == "🔍 Gerenciar Parque de Máquinas":
        st.subheader("➕ Cadastrar Nova Máquina Industrial")
        with st.form("form_nova_maq_mestre", clear_on_submit=True):
            id_eq = st.text_input("Tag do Equipamento (Ex: MQ-99):").strip()
            nome_eq = st.text_input("Nome do Equipamento:").strip()
            local_eq = st.text_input("Setor / Localização:")
            crit_eq = st.selectbox("Criticidade Operacional:", ["Baixa", "Média", "Alta"])
            if st.form_submit_button("Salvar Equipamento na Nuvem"):
                if id_eq and nome_eq:
                    payload = {"id": id_eq, "nome": nome_eq, "localizacao": local_eq, "criticidade": crit_eq}
                    if inserir_supabase("maquinas", payload):
                        st.success("🎉 Máquina incluída com sucesso na base corporativa!")
                        st.rerun()
                else:
                    st.error("⚠️ Tag e Nome do Equipamento são obrigatórios.")

        st.markdown("---")
        st.subheader("📋 Equipamentos Monitorados Ativos (Supabase)")
        if equipamentos:
            df_maquinas = pd.DataFrame(equipamentos)
            st.dataframe(df_maquinas[["id", "nome", "localizacao", "criticidade"]], use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum equipamento cadastrado na tabela 'maquinas'.")

    # --- SUBMÓDULO: ORDENS DE SERVIÇO (OS) ---
    elif menu_m == "📅 Ordens de Serviço (OS)":
        st.subheader("📅 Abrir Nova Ordem de Serviço Preventiva/Corretiva")
        with st.form("form_gerar_os_mestre", clear_on_submit=True):
            lista_maquinas = [m["nome"] for m in equipamentos] if equipamentos else []
            if not lista_maquinas:
                st.warning("Cadastre uma máquina no submódulo anterior antes de gerar uma OS.")
                st.stop()
                
            eq_alvo = st.selectbox("Selecione o Equipamento Alvo:", lista_maquinas)
            periodo = st.selectbox("Frequência Planejada:", ["Semanal", "Mensal", "Anual"])
            prazo_manut = st.date_input("Data Limite Estimada:", datetime.date.today())
            escopo = st.text_area("Escopo / Descrição Detalhada do Serviço:")
            seg_obs = st.text_area("Observações Iniciais de Segurança:", "Seguir os procedimentos padrão de Lockout/Tagout (LOTO).")
            
            if st.form_submit_button("💾 Despachar OS Ativa"):
                payload = {
                    "equipamento": eq_alvo, 
                    "periodo": periodo, 
                    "data_prevista": prazo_manut.strftime("%d/%m/%Y"), 
                    "pecas": escopo, 
                    "status": "Pendente",
                    "seguranca": seg_obs
                }
                if inserir_supabase("planejamento", payload):
                    st.success("🎉 Ordem de Serviço pendente publicada com sucesso!")
                    st.rerun()

        st.markdown("---")
        st.subheader("📋 Painel Unificado de Planejamentos e OS")
        if todos_agendamentos:
            df_os = pd.DataFrame(todos_agendamentos)
            st.dataframe(df_os, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhuma Ordem de Serviço (OS) ativa gravada na base.")

    # --- SUBMÓDULO: EMISSÃO DE PERMISSÃO DE TRABALHO (PT) ---
    elif menu_m == "⚠️ Emissão de Permissão de Trabalho (PT)":
        st.subheader("⚠️ Emissão Corporativa de Permissão de Trabalho (PT)")
        ordens_pendentes = [p for p in todos_agendamentos if p.get('status') == "Pendente"]
        
        if not ordens_pendentes:
            st.info("Não existem ordens de serviço pendentes no sistema para requerer uma PT.")
        else:
            opcoes_os = {f"OS #{p['id']} - {p['equipamento']} ({p.get('periodo')})": p for p in ordens_pendentes}
            os_sel = st.selectbox("Selecione a OS para Liberação e Análise de Risco:", list(opcoes_os.keys()))
            os_dados = opcoes_os[os_sel]
            
            with st.form("form_pt_mestre_remoto"):
                emitente = st.text_input("Supervisor / Emitente da PT:", value=st.session_state['usuario_nome'])
                executante = st.text_input("Técnico Executante / Mecânico Responsável:")
                empresa_exec = st.selectbox("Vínculo do Técnico:", ["Própria (Interna)", "Terceirizada / Contratada"])
                
                st.markdown("##### 🚨 Análise Preventiva de Riscos:")
                col_r1, col_r2 = st.columns(2)
                with col_r1:
                    r_altura = st.checkbox("Trabalho em Altura (NR-35)")
                    r_eletrico = st.checkbox("Risco Elétrico (NR-10)")
                with col_r2:
                    r_confinado = st.checkbox("Espaço Confinado (NR-33)")
                    r_quente = st.checkbox("Trabalho a Quente (Solda/Esmeril)")
                    
                st.markdown("##### 🛡️ Medidas Protetivas de Controle:")
                c_loto = st.checkbox("Bloqueio e Etiquetagem Físicos Ativos (Lockout/Tagout)", value=True)
                c_delim = st.checkbox("Isolamento e Sinalização da Área Concluídos", value=True)
                
                observacoes_seg = st.text_area("Observações Adicionais de Campo:", value=str(os_dados.get('seguranca', '')))
                
                if st.form_submit_button("Validar e Emitir Laudo de PT"):
                    if not executante:
                        st.error("Por favor, preencha o nome do técnico executante antes de emitir.")
                    else:
                        conteudo_pt = f"""
                        <div class="pt-box">
                            <h2 class="pt-title">⚠️ PERMISSÃO DE TRABALHO (PT) - REGISTRO INDUSTRIAL</h2>
                            <p><b>VINCULADO À:</b> OS #{os_dados.get('id')} | <b>EQUIPAMENTO:</b> {os_dados.get('equipamento')}</p>
                            <p><b>SERVIÇO ESCALAR:</b> {os_dados.get('pecas')}</p>
                            <hr style='border-top: 1px dashed #FF0000;'>
                            <p><b>EMITENTE/SUPERVISOR:</b> {emitente} | <b>EXECUTANTE:</b> {executante} ({empresa_exec})</p>
                            <p><b>DATA DA EMISSÃO:</b> {datetime.date.today().strftime('%d/%m/%Y')}</p>
                            <hr style='border-top: 1px dashed #FF0000;'>
                            <p><b>RISCOS DETECTADOS:</b><br>
                            {"- Trabalho em Altura (NR-35)<br>" if r_altura else ""}
                            {"- Risco Elétrico / Energias Vivas (NR-10)<br>" if r_eletrico else ""}
                            {"- Espaço Confinado (NR-33)<br>" if r_confinado else ""}
                            {"- Trabalho a Quente / Centelhas<br>" if r_quente else ""}
                            </p>
                            <p><b>CONTROLES EXECUTADOS:</b><br>
                            {"[X] Lockout / Tagout Ativo<br>" if c_loto else ""}
                            {"[X] Área Isolada e Delimitada<br>" if c_delim else ""}
                            </p>
                            <p><b>OBSERVAÇÕES:</b> {observacoes_seg}</p>
                            <br><br>
                            <p style='text-align: center;'>________________________________________<br>Assinatura Digital do Supervisor (Liberado)</p>
                        </div>
                        """
                        texto_limpo = (
                            conteudo_pt.replace("<br>", "\n")
                            .replace("<p>", "").replace("</p>", "\n")
                            .replace("<div>", "").replace("</div>", "")
                            .replace('<div class="pt-box">', "")
                            .replace('<h2 class="pt-title">', "").replace("</h2>", "\n")
                            .replace("<b>", "").replace("</b>", "")
                            .replace("<hr style='border-top: 1px dashed #FF0000;'>", "-----------------------")
                        )
                        st.session_state['pt_gerada_html'] = conteudo_pt
                        st.session_state['pt_gerada_txt'] = texto_limpo
                        st.session_state['pt_os_id'] = os_dados.get('id')
                        st.success("✅ Permissão de Trabalho gerada com sucesso!")

            # Exibição e Download fora do st.form
            if st.session_state.get('pt_gerada_html'):
                st.markdown(st.session_state['pt_gerada_html'], unsafe_allow_html=True)
                st.download_button(
                    label="🖨️ Baixar Arquivo de Texto para Impressão",
                    data=st.session_state['pt_gerada_txt'],
                    file_name=f"Permissao_Trabalho_OS_{st.session_state['pt_os_id']}.txt",
                    mime="text/plain",
                    use_container_width=True
                )
# ==============================================================================
# APP 5: CONTROLE DE INSUMOS, ÁGUA, ESTOQUE E PRODUTIVIDADE (SUBSTITUI PLANILHAS)
# ==============================================================================
with aba_insumos:
    st.title("⛽ Controle de Insumos, Água, Estoque & Produtividade")
    
    sub_ins = st.radio(
        "Selecione o Controle Operacional:",
        [
            "📊 Produtividade (Semanal / Mensal / Anual)",
            "🔥 Gás Copagás (7 Cilindros)",
            "💧 Água (3 Hidrômetros)",
            "🧪 Estoque Químicos & Consumíveis"
        ],
        horizontal=True,
        key="nav_insumos_mestre"
    )
    st.markdown("---")

    # --------------------------------------------------------------------------
    # 1. PAINEL DE PRODUTIVIDADE CRUZADA (SEMANAL, MENSAL E ANUAL)
    # --------------------------------------------------------------------------
    if sub_ins == "📊 Produtividade (Semanal / Mensal / Anual)":
        st.subheader("📊 Fechamento Automático de Produtividade (Roupa Lavada vs. Insumos)")
        
        visao = st.selectbox("Agrupar Indicadores por Período:", ["Semanal", "Mensal", "Anual"], key="visao_prod_ins")
        
        df_l = consultar_sqlite("SELECT entrada_lavagem, peso_entrada, peso_saida FROM lotes_hosp")
        df_g = consultar_sqlite("SELECT data, consumo_kg FROM consumo_gas")
        df_a = consultar_sqlite("SELECT data, consumo_m3 FROM consumo_agua")
        
        if df_l.empty and df_g.empty and df_a.empty:
            st.info("💡 Registre lotes de lavagem e leituras diárias de gás/água para visualizar o fechamento automático.")
        else:
            def formatar_periodo(serie_dt, tipo):
                dt = pd.to_datetime(serie_dt, errors='coerce')
                if tipo == "Semanal":
                    return dt.dt.strftime('%Y - Sem %W')
                elif tipo == "Mensal":
                    return dt.dt.strftime('%Y-%m')
                else:
                    return dt.dt.strftime('%Y')

            if not df_l.empty:
                df_l['Periodo'] = formatar_periodo(df_l['entrada_lavagem'], visao)
                prod_p = df_l.groupby('Periodo').agg(Kg_Suja=('peso_entrada', 'sum'), Kg_Limpa=('peso_saida', 'sum')).reset_index()
            else:
                prod_p = pd.DataFrame(columns=['Periodo', 'Kg_Suja', 'Kg_Limpa'])

            if not df_g.empty:
                df_g['Periodo'] = formatar_periodo(df_g['data'], visao)
                gas_p = df_g.groupby('Periodo')['consumo_kg'].sum().reset_index().rename(columns={'consumo_kg': 'Gas_Kg'})
            else:
                gas_p = pd.DataFrame(columns=['Periodo', 'Gas_Kg'])

            if not df_a.empty:
                df_a['Periodo'] = formatar_periodo(df_a['data'], visao)
                agua_p = df_a.groupby('Periodo')['consumo_m3'].sum().reset_index().rename(columns={'consumo_m3': 'Agua_m3'})
            else:
                agua_p = pd.DataFrame(columns=['Periodo', 'Agua_m3'])

            df_mestre = pd.merge(prod_p, gas_p, on='Periodo', how='outer')
            df_mestre = pd.merge(df_mestre, agua_p, on='Periodo', how='outer').fillna(0).sort_values('Periodo', ascending=False)

            kg_base = df_mestre['Kg_Suja'].replace(0, pd.NA)
            df_mestre['Gas_por_Kg_Roupa'] = (df_mestre['Gas_Kg'] / kg_base).fillna(0).round(3)
            df_mestre['Agua_m3_por_Kg'] = (df_mestre['Agua_m3'] / kg_base).fillna(0).round(3)

            df_mestre.columns = [
                f"Período ({visao})", "Roupa Suja (kg)", "Roupa Limpa (kg)", 
                "Gás Consumido (kg)", "Água Consumida (m³)", 
                "Índice Gás (kg/kg roupa)", "Índice Água (m³/kg roupa)"
            ]
            st.dataframe(df_mestre, use_container_width=True, hide_index=True)

            c_exp_i1, c_exp_i2 = st.columns(2)
            with c_exp_i1:
                buf_p = io.BytesIO()
                with pd.ExcelWriter(buf_p, engine='xlsxwriter') as wr:
                    df_mestre.to_excel(wr, index=False, sheet_name=f"Produtividade_{visao}")
                st.download_button(f"📥 Baixar Excel ({visao})", buf_p.getvalue(), f"Produtividade_{visao}.xlsx", use_container_width=True)
            with c_exp_i2:
                pdf_ins = gerar_pdf_gerencial(df_mestre, f"PRODUTIVIDADE DE INSUMOS - GAS E AGUA ({visao.upper()})")
                st.download_button(f"📄 Baixar PDF Gerência ({visao})", pdf_ins, f"Produtividade_Insumos_{visao}.pdf", mime="application/pdf", use_container_width=True)
               
        # --------------------------------------------------------------------------
    # 1. COLETA DIÁRIA & % RELAVE (SUBSTITUI PDF 1)
    # --------------------------------------------------------------------------
    if sub_cd == "⚖️ Coleta Diária & % Relave":
        st.subheader("⚖️ Registro de Coleta Diária e Índice de Relave")
        
        hospitais_coleta = sorted(list(set(listar_hospitais() + [
            "PORFHIRIO", "HELAGOS", "HC UNIMED", "ARRAIAL DO CABO", 
            "FIGUEIRA", "SÃO JOÃO DA BARRA", "SÃO PEDRO", "UPA PEDIATRIA", "NAZARETH"
        ])))

        with st.form("form_coleta_relave", clear_on_submit=True):
            c_cr1, c_cr2, c_cr3, c_cr4 = st.columns(4)
            dt_cr = c_cr1.date_input("Data da Coleta:", datetime.date.today())
            hosp_cr = c_cr2.selectbox("Hospital / Unidade:", hospitais_coleta)
            kg_col = c_cr3.number_input("Coleta Diária (kg):", min_value=0.0, value=0.0, step=0.1, format="%.2f")
            kg_rel = c_cr4.number_input("Relave (kg):", min_value=0.0, value=0.0, step=0.1, format="%.2f")
            
            if st.form_submit_button("💾 Salvar Registro de Coleta", use_container_width=True):
                perc_calc = round((kg_rel / kg_col) * 100, 2) if kg_col > 0 else 0.0
                executar_sqlite(
                    """INSERT INTO coleta_relave (data, hospital, coleta_kg, relave_kg, perc_relave)
                    VALUES (:dt, :h, :col, :rel, :perc)""",
                    {"dt": dt_cr.strftime('%Y-%m-%d'), "h": hosp_cr, "col": kg_col, "rel": kg_rel, "perc": perc_calc}
                )
                st.success(f"✅ Salvo! {hosp_cr}: Coleta **{kg_col:.2f} kg** | Relave **{kg_rel:.2f} kg** (**{perc_calc:.2f}%**)")
                st.rerun()

        df_cr = consultar_sqlite("SELECT id, data, hospital, coleta_kg, relave_kg, perc_relave FROM coleta_relave ORDER BY data DESC, id DESC")
        
        if not df_cr.empty:
            st.markdown("### 📊 Relatório Consolidado de Coleta e Relave")
            c_f1, c_f2 = st.columns(2)
            visao_cr = c_f1.selectbox("Agrupar Relatório por:", ["Diário", "Semanal", "Mensal", "Anual"], index=2, key="visao_cr")
            filtro_h_cr = c_f2.selectbox("Filtrar Hospital:", ["Todos"] + sorted(df_cr['hospital'].unique().tolist()), key="fh_cr")
            
            df_filtrado = df_cr.copy()
            if filtro_h_cr != "Todos":
                df_filtrado = df_filtrado[df_filtrado['hospital'] == filtro_h_cr]
                
            df_filtrado['Periodo'] = agrupar_periodo_cd(df_filtrado, 'data', visao_cr)
            
            res_cr = df_filtrado.groupby(['Periodo', 'hospital']).agg(
                Total_Coleta_kg=('coleta_kg', 'sum'),
                Total_Relave_kg=('relave_kg', 'sum')
            ).reset_index()
            
            res_cr['Perc_Relave_%'] = res_cr.apply(
                lambda r: round((r['Total_Relave_kg'] / r['Total_Coleta_kg']) * 100, 2) if r['Total_Coleta_kg'] > 0 else 0.0, axis=1
            )
            res_cr = res_cr.sort_values(by=['Periodo', 'Total_Coleta_kg'], ascending=[False, False])
            res_cr.columns = [f"Período ({visao_cr})", "Hospital", "Coleta Total (kg)", "Relave Total (kg)", "% Relave"]
            
            st.dataframe(res_cr, use_container_width=True, hide_index=True)
            
            c_exp1, c_exp2 = st.columns(2)
            with c_exp1:
                buf_cr = io.BytesIO()
                with pd.ExcelWriter(buf_cr, engine='xlsxwriter') as wr:
                    res_cr.to_excel(wr, index=False, sheet_name=f"Relave_{visao_cr}")
                    df_cr.to_excel(wr, index=False, sheet_name="Lancamentos_Diarios")
                st.download_button(f"📥 Baixar Excel ({visao_cr})", buf_cr.getvalue(), f"Coleta_Relave_{visao_cr}.xlsx", use_container_width=True)
            with c_exp2:
                pdf_cr = gerar_pdf_gerencial(res_cr, f"RELATORIO GERENCIAL DE COLETA E RELAVE ({visao_cr.upper()})", f"Filtro: {filtro_h_cr}")
                st.download_button(f"📄 Baixar PDF Gerência ({visao_cr})", pdf_cr, f"Relatorio_Coleta_Relave_{visao_cr}.pdf", mime="application/pdf", use_container_width=True)

    # --------------------------------------------------------------------------
    # 2. CONTROLE DE GÁS COPAGÁS (LEITURA DOS 7 CILINDROS)
    # --------------------------------------------------------------------------
    elif sub_ins == "🔥 Gás Copagás (7 Cilindros)":
        st.subheader("🔥 Leitura Diária dos 7 Cilindros de Gás (Copagás)")
        
        with st.form("form_gas_7cil", clear_on_submit=True):
            c_g1, c_g2 = st.columns(2)
            dt_gas = c_g1.date_input("Data da Leitura:", datetime.date.today())
            obs_gas = c_g2.text_input("Observação / Abastecimento:", placeholder="Ex: Leitura normal ou Abastecimento 1500kg")
            
            st.markdown("##### Leitura dos Manômetros (0.00 a 1.00):")
            cols_cil = st.columns(7)
            leituras = []
            for idx in range(7):
                val = cols_cil[idx].number_input(f"Cilindro 0{idx+1}", min_value=0.0, max_value=1.0, value=0.0, step=0.01, format="%.2f", key=f"cil_{idx}")
                leituras.append(val)
                
            c_kg1, c_kg2 = st.columns(2)
            # Cálculo automático sugerido (baseado no fator 2.5 da sua planilha por cilindro) ou ajuste manual
            consumo_manual = c_kg1.number_input("Consumo Total do Dia (Kg) - [Deixe 0 para cálculo auto]:", min_value=0.0, value=0.0, step=0.5)
            abastecimento_kg = c_kg2.number_input("Abastecimento Recebido no Dia (Kg):", min_value=0.0, value=0.0, step=10.0)
            
            if st.form_submit_button("💾 Gravar Leitura do Gás", use_container_width=True):
                calc_auto = sum(x * 2.5 for x in leituras)
                consumo_final = consumo_manual if consumo_manual > 0 else round(calc_auto, 3)
                
                executar_sqlite(
                    """INSERT INTO consumo_gas (data, turno_obs, c1, c2, c3, c4, c5, c6, c7, consumo_kg, abastecimento_kg)
                    VALUES (:dt, :obs, :c1, :c2, :c3, :c4, :c5, :c6, :c7, :cons, :abast)""",
                    {
                        "dt": dt_gas.strftime('%Y-%m-%d'), "obs": obs_gas,
                        "c1": leituras[0], "c2": leituras[1], "c3": leituras[2], "c4": leituras[3],
                        "c5": leituras[4], "c6": leituras[5], "c7": leituras[6],
                        "cons": consumo_final, "abast": abastecimento_kg
                    }
                )
                st.success(f"✅ Leitura salva! Consumo registrado: **{consumo_final:.2f} kg**.")
                st.rerun()

        df_gas_hist = consultar_sqlite("SELECT id, data, turno_obs, c1, c2, c3, c4, c5, c6, c7, consumo_kg, abastecimento_kg FROM consumo_gas ORDER BY data DESC, id DESC LIMIT 30")
        if not df_gas_hist.empty:
            st.markdown("#### 📋 Últimas Leituras de Gás")
            st.dataframe(df_gas_hist, use_container_width=True, hide_index=True)

    # --------------------------------------------------------------------------
    # 3. CONTROLE DE ÁGUA (3 HIDRÔMETROS: MED 01, MED 02, MED 03)
    # --------------------------------------------------------------------------
    elif sub_ins == "💧 Água (3 Hidrômetros)":
        st.subheader("💧 Leitura Diária dos 3 Hidrômetros (m³)")
        
        # Busca a última leitura salva para calcular a diferença automaticamente
        ult_agua = consultar_sqlite("SELECT med01, med02, med03 FROM consumo_agua ORDER BY data DESC, id DESC LIMIT 1")
        u_m1 = float(ult_agua.iloc[0]['med01']) if not ult_agua.empty else 0.0
        u_m2 = float(ult_agua.iloc[0]['med02']) if not ult_agua.empty else 0.0
        u_m3 = float(ult_agua.iloc[0]['med03']) if not ult_agua.empty else 0.0

        with st.form("form_agua_3med", clear_on_submit=True):
            dt_agua = st.date_input("Data da Leitura:", datetime.date.today())
            c_a1, c_a2, c_a3 = st.columns(3)
            m1 = c_a1.number_input(f"MED 01 (Anterior: {u_m1:.0f}):", min_value=0.0, value=u_m1, step=1.0)
            m2 = c_a2.number_input(f"MED 02 (Anterior: {u_m2:.0f}):", min_value=0.0, value=u_m2, step=1.0)
            m3 = c_a3.number_input(f"MED 03 (Anterior: {u_m3:.0f}):", min_value=0.0, value=u_m3, step=1.0)
            
            if st.form_submit_button("💾 Registrar Leitura dos Relógios", use_container_width=True):
                diff1 = max(m1 - u_m1, 0.0) if u_m1 > 0 else 0.0
                diff2 = max(m2 - u_m2, 0.0) if u_m2 > 0 else 0.0
                diff3 = max(m3 - u_m3, 0.0) if u_m3 > 0 else 0.0
                consumo_total_dia = diff1 + diff2 + diff3
                
                executar_sqlite(
                    "INSERT INTO consumo_agua (data, med01, med02, med03, consumo_m3) VALUES (:dt, :m1, :m2, :m3, :cons)",
                    {"dt": dt_agua.strftime('%Y-%m-%d'), "m1": m1, "m2": m2, "m3": m3, "cons": consumo_total_dia}
                )
                st.success(f"✅ Leituras registradas! Consumo calculado do dia: **{consumo_total_dia:.1f} m³**.")
                st.rerun()

        df_agua_hist = consultar_sqlite("SELECT data, med01, med02, med03, consumo_m3 FROM consumo_agua ORDER BY data DESC, id DESC LIMIT 30")
        if not df_agua_hist.empty:
            st.markdown("#### 📋 Histórico de Consumo de Água")
            st.dataframe(df_agua_hist, use_container_width=True, hide_index=True)

    # --------------------------------------------------------------------------
    # 4. ESTOQUE DE QUÍMICOS (LOJA 104) & CONSUMÍVEIS (SALA MATERIAIS)
    elif sub_ins == "🧪 Estoque Químicos & Consumíveis":
        st.subheader("🧪 Controle de Estoque - Loja 104 & Sala de Materiais")
        
        df_est = consultar_sqlite("SELECT id, local, fabricante, item, categoria, unidade, estoque_minimo, saldo_atual, ultima_atualizacao FROM estoque_insumos ORDER BY local, item")
        
        # Alerta automático de itens abaixo do mínimo
        if not df_est.empty:
            criticos = df_est[df_est['saldo_atual'] <= df_est['estoque_minimo']]
            if not criticos.empty:
                st.error(f"🚨 **ALERTA DE REPOSIÇÃO:** {len(criticos)} item(ns) atingiram ou estão abaixo do estoque mínimo!")
                st.dataframe(criticos[['local', 'item', 'saldo_atual', 'estoque_minimo', 'unidade']], use_container_width=True, hide_index=True)

        col_e1, col_e2 = st.columns([1.2, 1])
        with col_e1:
            st.markdown("#### 🔄 Movimentar Entrada / Saída")
            if not df_est.empty:
                with st.form("form_mov_est", clear_on_submit=True):
                    item_sel = st.selectbox("Produto / Material:", df_est['item'].tolist())
                    c_m1, c_m2 = st.columns(2)
                    tipo_mov = c_m1.radio("Operação:", ["Saída (Consumo)", "Entrada (Compra)"], horizontal=True)
                    qtd_mov = c_m2.number_input("Quantidade:", min_value=0.1, value=1.0, step=0.5)
                    dt_mov = st.date_input("Data:", datetime.date.today())
                    
                    if st.form_submit_button("✅ Atualizar Saldo", use_container_width=True):
                        saldo_ant = float(df_est[df_est['item'] == item_sel].iloc[0]['saldo_atual'])
                        novo_saldo = (saldo_ant + qtd_mov) if "Entrada" in tipo_mov else max(saldo_ant - qtd_mov, 0.0)
                        
                        executar_sqlite("UPDATE estoque_insumos SET saldo_atual=:ns, ultima_atualizacao=:dt WHERE item=:it", {"ns": novo_saldo, "dt": dt_mov.strftime('%Y-%m-%d'), "it": item_sel})
                        executar_sqlite("INSERT INTO mov_estoque (data, item, tipo, quantidade, responsavel) VALUES (:dt, :it, :tp, :q, :resp)", {"dt": dt_mov.strftime('%Y-%m-%d'), "it": item_sel, "tp": tipo_mov, "q": qtd_mov, "resp": st.session_state['usuario_nome']})
                        st.success(f"Saldo de **{item_sel}** atualizado para **{novo_saldo}**!")
                        st.rerun()

        with col_e2:
            st.markdown("#### ➕ Cadastrar Novo Produto/Consumível")
            with st.form("form_cad_insumo", clear_on_submit=True):
                loc_n = st.selectbox("Localização:", ["LOJA 104", "Sala Materiais"])
                fab_n = st.text_input("Fabricante (Ex: INFINITY, HMTEX, URCA):")
                nome_n = st.text_input("Nome do Produto:")
                c_u1, c_u2 = st.columns(2)
                un_n = c_u1.text_input("Unidade (Bombona, Galão, L):", value="Bombona")
                min_n = c_u2.number_input("Estoque Mínimo:", min_value=0.0, value=3.0, step=1.0)
                sal_n = st.number_input("Saldo Inicial:", min_value=0.0, value=5.0, step=1.0)
                
                if st.form_submit_button("💾 Cadastrar Item", use_container_width=True):
                    if nome_n.strip():
                        try:
                            executar_sqlite("INSERT INTO estoque_insumos (local, fabricante, item, categoria, unidade, estoque_minimo, saldo_atual, ultima_atualizacao) VALUES (:l, :f, :i, 'Geral', :u, :m, :s, :dt)", {"l": loc_n, "f": fab_n, "i": nome_n.strip(), "u": un_n, "m": min_n, "s": sal_n, "dt": datetime.date.today().strftime('%Y-%m-%d')})
                            st.success("Produto cadastrado!")
                            st.rerun()
                        except Exception:
                            st.error("Este item já existe no estoque.")

        st.markdown("#### 📋 Posição Atual do Almoxarifado")
        if not df_est.empty:
            st.dataframe(df_est.drop(columns=['id']), use_container_width=True, hide_index=True)

# ==============================================================================
# APP 6: CONTROLE DE COSTURA (REPAROS) & CHECKLIST DE FROTA
# ==============================================================================
with aba_costura_frota:
    st.title("🧵 Reparos de Costura & 🚚 Inspeção de Frota")
    
    sub_cf = st.radio(
        "Selecione o Módulo:",
        ["🧵 Controle de Reparo de Costura", "🚚 Checklist Semanal de Veículos"],
        horizontal=True,
        key="nav_costura_frota"
    )
    st.markdown("---")

    # --------------------------------------------------------------------------
    # 1. REPAROS DE COSTURA (ENVIO E RETORNO POR COSTUREIRA E CLIENTE)
    # --------------------------------------------------------------------------
    if sub_cf == "🧵 Controle de Reparo de Costura":
        col_c1, col_c2 = st.columns(2)
        
        with col_c1:
            st.subheader("📤 Registrar Envio para Costureira")
            with st.form("form_envio_costura", clear_on_submit=True):
                dt_env = st.date_input("Data de Envio:", datetime.date.today())
                costureira = st.selectbox("Costureira:", ["Edna", "Janice", "Marcelia", "Solange", "Outra"])
                cliente_cost = st.selectbox("Cliente / Hospital:", listar_hospitais())
                c_q1, c_q2 = st.columns(2)
                qtd_env = c_q1.number_input("Qtd. Peças Enviadas:", min_value=1, value=10, step=1)
                peso_cost = c_q2.number_input("Peso (kg - Opcional):", min_value=0.0, value=0.0, step=0.5)
                mot_cost = st.text_input("Motorista do Transporte:", placeholder="Ex: Lucas, Leandro, Marciliano")
                
                if st.form_submit_button("💾 Registrar Envio", use_container_width=True):
                    executar_sqlite(
                        """INSERT INTO reparo_costura (data_envio, costureira, cliente, qtd_enviada, peso_kg, motorista, qtd_retorno, status)
                        VALUES (:dt, :cost, :cli, :qtd, :p, :mot, 0, 'Em Reparo')""",
                        {"dt": dt_env.strftime('%Y-%m-%d'), "cost": costureira, "cli": cliente_cost, "qtd": int(qtd_env), "p": peso_cost, "mot": mot_cost}
                    )
                    st.success("✅ Envio para costura registrado!")
                    st.rerun()

        with col_c2:
            st.subheader("📥 Dar Baixa no Retorno")
            df_pendentes_cost = consultar_sqlite("SELECT id, data_envio, costureira, cliente, qtd_enviada, qtd_retorno FROM reparo_costura WHERE status='Em Reparo'")
            
            if not df_pendentes_cost.empty:
                opcoes_c = {f"#{r['id']} | {r['costureira']} - {r['cliente']} (Enviado: {r['qtd_enviada']} | Já voltou: {r['qtd_retorno']})": r for _, r in df_pendentes_cost.iterrows()}
                sel_c = st.selectbox("Selecione o Lote em Costura:", list(opcoes_c.keys()))
                dados_c = opcoes_c[sel_c]
                saldo_rest = int(dados_c['qtd_enviada']) - int(dados_c['qtd_retorno'])
                
                dt_ret = st.date_input("Data de Retorno:", datetime.date.today(), key="dt_ret_cost")
                qtd_ret = st.number_input(f"Quantidade Retornando (Faltam {saldo_rest}):", min_value=1, max_value=max(saldo_rest, 1), value=max(saldo_rest, 1), step=1)
                
                if st.button("✅ Confirmar Retorno de Peças", use_container_width=True):
                    novo_ret = int(dados_c['qtd_retorno']) + int(qtd_ret)
                    novo_status = "Concluído" if novo_ret >= int(dados_c['qtd_enviada']) else "Em Reparo"
                    executar_sqlite(
                        "UPDATE reparo_costura SET data_retorno=:dt, qtd_retorno=:qr, status=:st WHERE id=:id",
                        {"dt": dt_ret.strftime('%Y-%m-%d'), "qr": novo_ret, "st": novo_status, "id": int(dados_c['id'])}
                    )
                    st.success("✅ Retorno atualizado!")
                    st.rerun()
            else:
                st.info("Nenhuma remessa pendente com costureiras no momento.")

        st.markdown("---")
        st.subheader("📋 Histórico Geral de Costura")
        df_hist_cost = consultar_sqlite("SELECT id, data_envio, costureira, cliente, qtd_enviada, peso_kg, motorista, data_retorno, qtd_retorno, status FROM reparo_costura ORDER BY id DESC LIMIT 50")
        if not df_hist_cost.empty:
            df_hist_cost['Saldo Pendente'] = df_hist_cost['qtd_enviada'] - df_hist_cost['qtd_retorno']
            st.dataframe(df_hist_cost, use_container_width=True, hide_index=True)

    # --------------------------------------------------------------------------
    # 2. CHECKLIST SEMANAL DE INSPEÇÃO VEICULAR
    # --------------------------------------------------------------------------
    elif sub_cf == "🚚 Checklist Semanal de Veículos":
        st.subheader("🚚 Inspeção Diária / Semanal da Frota")
        
        frota_veiculos = {
            "DUCATO FIAT (Placa: MVY 3458)": ("DUCATO FIAT", "MVY 3458"),
            "BONGO (Placa: LLM 8J50)": ("BONGO", "LLM 8J50"),
            "BOXER (Placa: LOT 3I70)": ("BOXER", "LOT 3I70"),
            "FURGÃO (Placa: HMP 7541)": ("FURGÃO", "HMP 7541")
        }
        
        with st.form("form_checklist_frota", clear_on_submit=True):
            c_v1, c_v2, c_v3 = st.columns(3)
            veic_sel = c_v1.selectbox("Veículo / Modelo:", list(frota_veiculos.keys()))
            dt_chk = c_v2.date_input("Data da Inspeção:", datetime.date.today())
            mot_chk = c_v3.text_input("Motorista Responsável:", value=st.session_state['usuario_nome'])
            
            c_km1, c_km2 = st.columns(2)
            km_ini = c_km1.number_input("Km Saída:", min_value=0.0, value=0.0, step=1.0)
            km_fim = c_km2.number_input("Km Retorno:", min_value=0.0, value=0.0, step=1.0)
            
            st.markdown("##### Itens de Verificação:")
            c_i1, c_i2, c_i3, c_i4 = st.columns(4)
            pneus = c_i1.selectbox("Pneus e Calibragem:", ["OK", "Completar / Atenção", "Trocar"])
            oleo = c_i2.selectbox("Nível de Óleo:", ["OK", "Baixo - Completar"])
            agua = c_i3.selectbox("Água do Reservatório:", ["OK", "Baixo - Completar"])
            limpeza = c_i4.selectbox("Limpeza Compartimento:", ["Limpo", "Necessita Lavagem"])
            
            obs_veic = st.text_area("Observações de Manutenção (Ex: Buzina, Homocinética, Vazamentos):")
            
            if st.form_submit_button("💾 Salvar Inspeção do Veículo", use_container_width=True):
                modelo_v, placa_v = frota_veiculos[veic_sel]
                km_perc = max(km_fim - km_ini, 0.0) if km_fim >= km_ini else 0.0
                executar_sqlite(
                    """INSERT INTO checklist_frota 
                    (data, veiculo, placa, motorista, km_saida, km_retorno, km_percorrido, pneus, oleo, agua, limpeza_carga, observacoes)
                    VALUES (:dt, :v, :pl, :mot, :ki, :kf, :kp, :pn, :ol, :ag, :lp, :obs)""",
                    {
                        "dt": dt_chk.strftime('%Y-%m-%d'), "v": modelo_v, "pl": placa_v,
                        "mot": mot_chk.strip(), "ki": km_ini, "kf": km_fim, "kp": km_perc,
                        "pn": pneus, "ol": oleo, "ag": agua, "lp": limpeza, "obs": obs_veic
                    }
                )
                st.success(f"✅ Checklist de **{modelo_v}** registrado! Km percorrido: **{km_perc:.0f} km**.")
                st.rerun()

        st.markdown("---")
        st.subheader("📋 Últimas Inspeções Registradas")
        df_frota_hist = consultar_sqlite("SELECT data, veiculo, placa, motorista, km_saida, km_retorno, km_percorrido, pneus, oleo, agua, limpeza_carga, observacoes FROM checklist_frota ORDER BY data DESC, id DESC LIMIT 30")
        if not df_frota_hist.empty:
            st.dataframe(df_frota_hist, use_container_width=True, hide_index=True)
# ==============================================================================
# APP 7: COLETA DE DADOS, RELAVE, SALA 101 & CONFECÇÃO (SEMANAL/MENSAL/ANUAL)
# ==============================================================================
with aba_coleta_dados:
    st.title("📥 Coleta de Dados, Relave, Sala 101 & Tecidos")
    
    sub_cd = st.radio(
        "Selecione a Planilha Digitalizada:",
        [
            "⚖️ Coleta Diária & % Relave",
            "🧺 Estoque Enxoval (Sala 101)",
            "🧵 Tecidos & Corte (Confecção)",
            "📊 Suja vs. Limpa (R/C) & Manchados"
        ],
        horizontal=True,
        key="nav_coleta_dados_mestre"
    )
    st.markdown("---")

    # Função auxiliar para agrupar qualquer tabela por Diário, Semanal, Mensal ou Anual
    def agrupar_periodo_cd(df_in, col_data, tipo_visao):
        dt = pd.to_datetime(df_in[col_data], errors='coerce')
        if tipo_visao == "Diário":
            return dt.dt.strftime('%Y-%m-%d')
        elif tipo_visao == "Semanal":
            return dt.dt.strftime('%Y - Sem %W')
        elif tipo_visao == "Mensal":
            return dt.dt.strftime('%Y-%m')
        else:
            return dt.dt.strftime('%Y')

    # --------------------------------------------------------------------------
    # 1. COLETA DIÁRIA & % RELAVE (SUBSTITUI PDF 1)
    # --------------------------------------------------------------------------
    if sub_cd == "⚖️ Coleta Diária & % Relave":
            c_exp1, c_exp2 = st.columns(2)
            with c_exp1:
                buf_cr = io.BytesIO()
                with pd.ExcelWriter(buf_cr, engine='xlsxwriter') as wr:
                    res_cr.to_excel(wr, index=False, sheet_name=f"Relave_{visao_cr}")
                    df_cr.to_excel(wr, index=False, sheet_name="Lancamentos_Diarios")
                st.download_button(f"📥 Baixar Excel ({visao_cr})", buf_cr.getvalue(), f"Coleta_Relave_{visao_cr}.xlsx", use_container_width=True)
            with c_exp2:
                pdf_cr = gerar_pdf_gerencial(res_cr, f"RELATORIO GERENCIAL DE COLETA E RELAVE ({visao_cr.upper()})", f"Filtro: {filtro_h_cr}")
                st.download_button(f"📄 Baixar PDF Gerência ({visao_cr})", pdf_cr, f"Relatorio_Coleta_Relave_{visao_cr}.pdf", mime="application/pdf", use_container_width=True)

        st.subheader("⚖️ Registro de Coleta Diária e Índice de Relave")
        
        hospitais_coleta = sorted(list(set(listar_hospitais() + [
            "PORFHIRIO", "HELAGOS", "HC UNIMED", "ARRAIAL DO CABO", 
            "FIGUEIRA", "SÃO JOÃO DA BARRA", "SÃO PEDRO", "UPA PEDIATRIA", "NAZARETH"
        ])))

        with st.form("form_coleta_relave", clear_on_submit=True):
            c_cr1, c_cr2, c_cr3, c_cr4 = st.columns(4)
            dt_cr = c_cr1.date_input("Data da Coleta:", datetime.date.today())
            hosp_cr = c_cr2.selectbox("Hospital / Unidade:", hospitais_coleta)
            kg_col = c_cr3.number_input("Coleta Diária (kg):", min_value=0.0, value=0.0, step=0.1, format="%.2f")
            kg_rel = c_cr4.number_input("Relave (kg):", min_value=0.0, value=0.0, step=0.1, format="%.2f")
            
            if st.form_submit_button("💾 Salvar Registro de Coleta", use_container_width=True):
                perc_calc = round((kg_rel / kg_col) * 100, 2) if kg_col > 0 else 0.0
                executar_sqlite(
                    """INSERT INTO coleta_relave (data, hospital, coleta_kg, relave_kg, perc_relave)
                    VALUES (:dt, :h, :col, :rel, :perc)""",
                    {"dt": dt_cr.strftime('%Y-%m-%d'), "h": hosp_cr, "col": kg_col, "rel": kg_rel, "perc": perc_calc}
                )
                st.success(f"✅ Salvo! {hosp_cr}: Coleta **{kg_col:.2f} kg** | Relave **{kg_rel:.2f} kg** (**{perc_calc:.2f}%**)")
                st.rerun()

        df_cr = consultar_sqlite("SELECT id, data, hospital, coleta_kg, relave_kg, perc_relave FROM coleta_relave ORDER BY data DESC, id DESC")
        
        if not df_cr.empty:
            st.markdown("### 📊 Relatório Consolidado de Coleta e Relave")
            c_f1, c_f2 = st.columns(2)
            visao_cr = c_f1.selectbox("Agrupar Relatório por:", ["Diário", "Semanal", "Mensal", "Anual"], index=2, key="visao_cr")
            filtro_h_cr = c_f2.selectbox("Filtrar Hospital:", ["Todos"] + sorted(df_cr['hospital'].unique().tolist()), key="fh_cr")
            
            df_filtrado = df_cr.copy()
            if filtro_h_cr != "Todos":
                df_filtrado = df_filtrado[df_filtrado['hospital'] == filtro_h_cr]
                
            df_filtrado['Periodo'] = agrupar_periodo_cd(df_filtrado, 'data', visao_cr)
            
            res_cr = df_filtrado.groupby(['Periodo', 'hospital']).agg(
                Total_Coleta_kg=('coleta_kg', 'sum'),
                Total_Relave_kg=('relave_kg', 'sum')
            ).reset_index()
            
            # Recalcula o % real ponderado do período sem erro de divisão por zero
            res_cr['Perc_Relave_%'] = res_cr.apply(
                lambda r: round((r['Total_Relave_kg'] / r['Total_Coleta_kg']) * 100, 2) if r['Total_Coleta_kg'] > 0 else 0.0, axis=1
            )
            res_cr = res_cr.sort_values(by=['Periodo', 'Total_Coleta_kg'], ascending=[False, False])
            res_cr.columns = [f"Período ({visao_cr})", "Hospital", "Coleta Total (kg)", "Relave Total (kg)", "% Relave"]
            
            st.dataframe(res_cr, use_container_width=True, hide_index=True)
            
            buf_cr = io.BytesIO()
            with pd.ExcelWriter(buf_cr, engine='xlsxwriter') as wr:
                res_cr.to_excel(wr, index=False, sheet_name=f"Relave_{visao_cr}")
                df_cr.to_excel(wr, index=False, sheet_name="Lancamentos_Diarios")
            st.download_button(f"📥 Baixar Relatório {visao_cr} de Coleta/Relave (.xlsx)", buf_cr.getvalue(), f"Coleta_Relave_{visao_cr}.xlsx", use_container_width=True)

    # --------------------------------------------------------------------------
    # 2. ESTOQUE ENXOVAL - SALA 101 (SUBSTITUI PDF 2)
    # --------------------------------------------------------------------------
    elif sub_cd == "🧺 Estoque Enxoval (Sala 101)":
        st.subheader("🧺 Controle de Enxoval Novo / Reposição - Sala 101")
        
        df_s101 = consultar_sqlite("SELECT id, localizacao, descritivo, cor, silkado, medida, minimo, saldo, ultima_mov FROM estoque_sala101 ORDER BY descritivo")
        
        if not df_s101.empty:
            baixos = df_s101[df_s101['saldo'] <= df_s101['minimo']]
            if not baixos.empty:
                st.error(f"🚨 **ATENÇÃO SALA 101:** {len(baixos)} item(ns) estão abaixo ou no limite do estoque mínimo!")
                st.dataframe(baixos[['descritivo', 'cor', 'medida', 'saldo', 'minimo']], use_container_width=True, hide_index=True)

        col_s1, col_s2 = st.columns([1.2, 1])
        
        with col_s1:
            st.markdown("#### 🔄 Registrar Entrada ou Saída de Enxoval")
            if not df_s101.empty:
                with st.form("form_mov_s101", clear_on_submit=True):
                    opcoes_s101 = {f"{r['descritivo']} | {r['cor']} ({r['medida']}) - Saldo: {r['saldo']}": r for _, r in df_s101.iterrows()}
                    sel_item_101 = st.selectbox("Selecione o Item da Sala 101:", list(opcoes_s101.keys()))
                    dados_101 = opcoes_s101[sel_item_101]
                    
                    c_m1, c_m2, c_m3 = st.columns(3)
                    tipo_101 = c_m1.radio("Tipo:", ["Saída", "Entrada"], horizontal=True)
                    qtd_101 = c_m2.number_input("Quantidade:", min_value=1, value=1, step=1)
                    dt_101 = c_m3.date_input("Data:", datetime.date.today())
                    
                    if st.form_submit_button("✅ Atualizar Saldo Sala 101", use_container_width=True):
                        saldo_atual_101 = int(dados_101['saldo'])
                        novo_saldo_101 = (saldo_atual_101 + int(qtd_101)) if tipo_101 == "Entrada" else max(saldo_atual_101 - int(qtd_101), 0)
                        
                        executar_sqlite(
                            "UPDATE estoque_sala101 SET saldo=:s, ultima_mov=:dt WHERE id=:id",
                            {"s": novo_saldo_101, "dt": dt_101.strftime('%Y-%m-%d'), "id": int(dados_101['id'])}
                        )
                        executar_sqlite(
                            "INSERT INTO mov_estoque (data, item, tipo, quantidade, responsavel) VALUES (:dt, :it, :tp, :q, :resp)",
                            {"dt": dt_101.strftime('%Y-%m-%d'), "it": f"[SALA 101] {dados_101['descritivo']}", "tp": tipo_101, "q": int(qtd_101), "resp": st.session_state['usuario_nome']}
                        )
                        st.success(f"✅ Saldo atualizado para **{novo_saldo_101}** peças!")
                        st.rerun()
            else:
                st.info("Cadastre o primeiro item da Sala 101 ao lado.")

        with col_s2:
            st.markdown("#### ➕ Cadastrar Novo Enxoval na Sala 101")
            with st.form("form_cad_s101", clear_on_submit=True):
                desc_n = st.text_input("Descritivo (Ex: Camisola tam. Único, Campo 80x60):")
                c_c1, c_c2 = st.columns(2)
                cor_n = c_c1.text_input("Cor:", value="Branco")
                med_n = c_c2.text_input("Medida:", value="Padrão")
                silk_n = st.text_input("Silkado / Hospital:", value="Padrão")
                c_q1, c_q2 = st.columns(2)
                min_n = c_q1.number_input("Estoque Mínimo:", min_value=0, value=50, step=10)
                sal_n = c_q2.number_input("Saldo Inicial:", min_value=0, value=100, step=10)
                
                if st.form_submit_button("💾 Cadastrar na Sala 101", use_container_width=True):
                    if desc_n.strip():
                        executar_sqlite(
                            """INSERT INTO estoque_sala101 (localizacao, descritivo, cor, silkado, medida, minimo, saldo, ultima_mov)
                            VALUES ('sala 101', :d, :c, :sk, :m, :min, :sal, :dt)""",
                            {"d": desc_n.strip(), "c": cor_n, "sk": silk_n, "m": med_n, "min": int(min_n), "sal": int(sal_n), "dt": datetime.date.today().strftime('%Y-%m-%d')}
                        )
                        st.success("Item adicionado à Sala 101!")
                        st.rerun()

        st.markdown("#### 📋 Inventário Atual - Sala 101")
        if not df_s101.empty:
            st.dataframe(df_s101.drop(columns=['id']), use_container_width=True, hide_index=True)
            
        # Relatório de Movimentações da Sala 101 (Semanal / Mensal / Anual)
        df_movs = consultar_sqlite("SELECT data, item, tipo, quantidade, responsavel FROM mov_estoque ORDER BY data DESC")
        if not df_movs.empty:
            df_movs_101 = df_movs[df_movs['item'].str.contains(r'\[SALA 101\]', na=False)].copy()
            if not df_movs_101.empty:
                st.markdown("#### 📊 Relatório de Entradas e Saídas (Sala 101)")
                visao_101 = st.selectbox("Agrupar Movimentação por:", ["Semanal", "Mensal", "Anual"], key="visao_s101")
                df_movs_101['Periodo'] = agrupar_periodo_cd(df_movs_101, 'data', visao_101)
                res_101 = df_movs_101.groupby(['Periodo', 'item', 'tipo'])['quantidade'].sum().unstack(fill_value=0).reset_index()
                st.dataframe(res_101, use_container_width=True, hide_index=True)

    # --------------------------------------------------------------------------
    # 3. TECIDOS & PEÇAS CORTADAS / CONFECÇÃO (SUBSTITUI PDFs 3 E 4)
    # --------------------------------------------------------------------------
    elif sub_cd == "🧵 Tecidos & Corte (Confecção)":
        st.subheader("🧵 Controle de Rolos de Tecido e Peças Cortadas")
        
        col_t1, col_t2 = st.columns([1.2, 1])
        
        with col_t1:
            st.markdown("#### ✂️ Registrar Entrada de Rolo / Ordem de Corte")
            with st.form("form_tecidos_corte", clear_on_submit=True):
                c_tc1, c_tc2 = st.columns(2)
                dt_tec = c_tc1.date_input("Data de Entrada / Entrega:", datetime.date.today())
                tipo_tec = c_tc2.selectbox("Tipo de Tecido:", [
                    "LOGAN CRU",
                    "LOGAN ALVEJADO",
                    "PERCALE ALVEJADO",
                    "Tecido 100% algodão CFM EVOX LIGHT SARJA 3x1 260g/m2",
                    "Tecido 100% algodão CFM EVOX MAX SARJA 3x1 260g/m2",
                    "Outro Tecido"
                ])
                
                c_tc3, c_tc4, c_tc5 = st.columns(3)
                qtd_rolos = c_tc3.number_input("Qtd. Rolos:", min_value=0.5, value=1.0, step=0.5)
                metragem = c_tc4.number_input("Metragem Total (m):", min_value=0.0, value=0.0, step=1.0)
                resp_corte = c_tc5.text_input("Responsável Corte:", value="SERGIO")
                
                c_tc6, c_tc7 = st.columns(2)
                peca_fab = c_tc6.text_input("Peça a Fabricar:", placeholder="Ex: Pijamas, Lençol, Campo...")
                prev_pecas = c_tc7.number_input("Previsão de Peças:", min_value=0, value=0, step=1)
                
                if st.form_submit_button("💾 Gravar Ordem de Corte / Tecido", use_container_width=True):
                    executar_sqlite(
                        """INSERT INTO controle_tecidos 
                        (data, tecido, qtd_rolos, metragem, responsavel_corte, peca_fabricar, previsao_pecas, pecas_recebidas, status)
                        VALUES (:dt, :tec, :rol, :met, :resp, :peca, :prev, 0, 'EM ANDAMENTO')""",
                        {
                            "dt": dt_tec.strftime('%Y-%m-%d'), "tec": tipo_tec, "rol": qtd_rolos,
                            "met": metragem, "resp": resp_corte.strip(), "peca": peca_fab.strip(), "prev": int(prev_pecas)
                        }
                    )
                    st.success("✅ Registro de tecido/corte salvo!")
                    st.rerun()

        with col_t2:
            st.markdown("#### 📥 Dar Baixa em Peças Cortadas Recebidas")
            df_tec_and = consultar_sqlite("SELECT id, data, tecido, peca_fabricar, previsao_pecas, pecas_recebidas FROM controle_tecidos WHERE status='EM ANDAMENTO'")
            
            if not df_tec_and.empty:
                opcoes_tec = {f"#{r['id']} | {r['peca_fabricar'] or r['tecido']} (Prev: {r['previsao_pecas']} | Rec: {r['pecas_recebidas']})": r for _, r in df_tec_and.iterrows()}
                sel_tec = st.selectbox("Selecione a Ordem em Andamento:", list(opcoes_tec.keys()))
                dados_tec = opcoes_tec[sel_tec]
                
                qtd_rec_tec = st.number_input("Qtd. Peças Recebidas Agora:", min_value=1, value=1, step=1)
                concluir_tec = st.checkbox("Marcar ordem como CONCLUÍDA", value=False)
                
                if st.button("✅ Registrar Recebimento de Peças", use_container_width=True):
                    novo_rec = int(dados_tec['pecas_recebidas']) + int(qtd_rec_tec)
                    novo_st = "CONCLUÍDO" if (concluir_tec or (int(dados_tec['previsao_pecas']) > 0 and novo_rec >= int(dados_tec['previsao_pecas']))) else "EM ANDAMENTO"
                    executar_sqlite(
                        "UPDATE controle_tecidos SET pecas_recebidas=:rec, status=:st WHERE id=:id",
                        {"rec": novo_rec, "st": novo_st, "id": int(dados_tec['id'])}
                    )
                    st.success("✅ Recebimento de corte atualizado!")
                    st.rerun()
            else:
                st.info("Nenhuma ordem de corte em andamento no momento.")

        st.markdown("---")
        df_tec_all = consultar_sqlite("SELECT id, data, tecido, qtd_rolos, metragem, responsavel_corte, peca_fabricar, previsao_pecas, pecas_recebidas, status FROM controle_tecidos ORDER BY data DESC, id DESC")
        if not df_tec_all.empty:
            df_tec_all['Saldo_Pecas'] = df_tec_all['pecas_recebidas'] - df_tec_all['previsao_pecas']
            
            st.markdown("#### 📊 Resumo de Confecção (Semanal / Mensal / Anual)")
            visao_tec = st.selectbox("Agrupar Produção de Corte por:", ["Semanal", "Mensal", "Anual"], index=1, key="visao_tec")
            df_tec_all['Periodo'] = agrupar_periodo_cd(df_tec_all, 'data', visao_tec)
            res_tec = df_tec_all.groupby(['Periodo', 'tecido', 'peca_fabricar']).agg(
                Rolos_Usados=('qtd_rolos', 'sum'),
                Previsao_Total=('previsao_pecas', 'sum'),
                Pecas_Recebidas=('pecas_recebidas', 'sum')
            ).reset_index()
            st.dataframe(res_tec, use_container_width=True, hide_index=True)
            
            with st.expander("Ver Tabela Detalhada de Todas as Ordens"):
                st.dataframe(df_tec_all.drop(columns=['id', 'Periodo']), use_container_width=True, hide_index=True)

    # --------------------------------------------------------------------------
    # 4. BALANÇO SUJA VS. LIMPA (R/C) & PEÇAS MANCHADAS (SUBSTITUI PDFs 5 E 6)
    # --------------------------------------------------------------------------
    elif sub_cd == "📊 Suja vs. Limpa (R/C) & Manchados":
        st.subheader("📊 Balanço Roupa Suja vs. Roupa Limpa (Diferença R/C) & Manchados")
        
        tab_rc, tab_manch = st.tabs(["⚖️ Comparativo Suja x Limpa (R/C)", "⚠️ Controle de Enxoval Manchado"])
        
        # Aba 1: Cruzamento automático Suja x Limpa
        with tab_rc:
            df_lotes_rc = consultar_sqlite("SELECT entrada_lavagem, hospital, peso_entrada, peso_saida FROM lotes_hosp")
            df_col_rc = consultar_sqlite("SELECT data, hospital, coleta_kg FROM coleta_relave")
            
            visao_rc = st.selectbox("Visão do Balanço (R/C):", ["Diário", "Semanal", "Mensal", "Anual"], index=2, key="visao_rc")
            
            if not df_lotes_rc.empty:
                df_lotes_rc['Periodo'] = agrupar_periodo_cd(df_lotes_rc, 'entrada_lavagem', visao_rc)
                balanco = df_lotes_rc.groupby('Periodo').agg(
                    Suja_kg=('peso_entrada', 'sum'),
                    Limpa_kg=('peso_saida', 'sum')
                ).reset_index()
                balanco['Diferenca_RC_kg'] = (balanco['Limpa_kg'] - balanco['Suja_kg']).round(2)
                balanco = balanco.sort_values('Periodo', ascending=False)
                balanco.columns = [f"Período ({visao_rc})", "Roupa Suja (kg)", "Roupa Limpa (kg)", "Diferença (R/C)"]
                st.dataframe(balanco, use_container_width=True, hide_index=True)
                
                buf_rc = io.BytesIO()
                with pd.ExcelWriter(buf_rc, engine='xlsxwriter') as wr:
                    balanco.to_excel(wr, index=False, sheet_name=f"Balanco_RC_{visao_rc}")
                st.download_button(f"📥 Baixar Balanço {visao_rc} R/C (.xlsx)", buf_rc.getvalue(), f"Balanco_RC_{visao_rc}.xlsx", use_container_width=True)
            else:
                st.info("Registre lotes na lavanderia para gerar o comparativo automático entre Roupa Suja e Limpa.")

        # Aba 2: Controle de Peças Manchadas por Hospital
        with tab_manch:
            hospitais_m = sorted(list(set(listar_hospitais() + ["PORFHIRIO", "NAZARETH", "HELAGOS", "HC UNIMED"])))
            categorias_m = ["Capote", "Traçado", "Fronha", "Lençol", "Calça", "Camisa", "Camisola", "Campo", "Toalhas Banho", "Oleado", "Cobertor"]
            
            with st.form("form_manchados", clear_on_submit=True):
                c_m1, c_m2, c_m3, c_m4 = st.columns(4)
                dt_m = c_m1.date_input("Data:", datetime.date.today())
                hosp_m = c_m2.selectbox("Hospital:", hospitais_m)
                cat_m = c_m3.selectbox("Categoria da Peça:", categorias_m)
                qtd_m = c_m4.number_input("Qtd. Manchada:", min_value=1, value=1, step=1)
                
                if st.form_submit_button("💾 Registrar Peça Manchada", use_container_width=True):
                    executar_sqlite(
                        "INSERT INTO controle_manchados (data, hospital, categoria, qtd_manchada) VALUES (:dt, :h, :cat, :qtd)",
                        {"dt": dt_m.strftime('%Y-%m-%d'), "h": hosp_m, "cat": cat_m, "qtd": int(qtd_m)}
                    )
                    st.success(f"✅ +{qtd_m} {cat_m}(s) manchado(s) registrados para {hosp_m}!")
                    st.rerun()

            df_manch = consultar_sqlite("SELECT data, hospital, categoria, qtd_manchada FROM controle_manchados ORDER BY data DESC")
            if not df_manch.empty:
                visao_m = st.selectbox("Agrupar Relatório de Manchados por:", ["Diário", "Semanal", "Mensal", "Anual"], index=2, key="visao_manch")
                df_manch['Periodo'] = agrupar_periodo_cd(df_manch, 'data', visao_m)
                
                matriz_m = df_manch.pivot_table(
                    index=['Periodo', 'hospital'], 
                    columns='categoria', 
                    values='qtd_manchada', 
                    aggfunc='sum', 
                    fill_value=0
                )
                matriz_m['TOTAL MANCHADOS'] = matriz_m.sum(axis=1)
                st.dataframe(matriz_m, use_container_width=True)
                
                buf_m = io.BytesIO()
                with pd.ExcelWriter(buf_m, engine='xlsxwriter') as wr:
                    matriz_m.to_excel(wr, sheet_name=f"Manchados_{visao_m}")
                st.download_button(f"📥 Baixar Relatório {visao_m} de Manchados (.xlsx)", buf_m.getvalue(), f"Manchados_{visao_m}.xlsx", use_container_width=True)

if __name__ == "__main__":
    pass

