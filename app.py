import io
import os
import sqlite3
import pandas as pd
import qrcode
import streamlit as st

# ==========================================
# CONFIGURAÇÃO DA PÁGINA
# ==========================================
st.set_page_config(
    page_title="Conferência de volumes Gaja", page_icon="📦", layout="wide"
)

ARQUIVO_EXCEL = "Programa conferencia.xlsx"
BANCO_DADOS = "conferencia.db"

if "aba_atual" not in st.session_state:
    st.session_state["aba_atual"] = "Leitura"

if "codigo_input" not in st.session_state:
    st.session_state["codigo_input"] = ""

if "ultimo_codigo_processado" not in st.session_state:
    st.session_state["ultimo_codigo_processado"] = ""

# ==========================================
# ESTILOS EM TELA CHEIA (100% ALTURA DO COLETOR)
# ==========================================
st.markdown(
    """
    <style>
    header[data-testid="stHeader"], #MainMenu, footer {
        display: none !important;
        visibility: hidden !important;
    }

    /* Trava a rolagem e força o app a ocupar exatos 100% da tela */
    html, body, [data-testid="stAppViewContainer"] {
        height: 100vh !important;
        max-height: 100vh !important;
        overflow: hidden !important;
        margin: 0 !important;
        padding: 0 !important;
    }

    .block-container {
        display: flex !important;
        flex-direction: column !important;
        justify-content: space-between !important;
        height: 100vh !important;
        max-height: 100vh !important;
        padding: 0.4rem 0.6rem !important;
        box-sizing: border-box !important;
    }

    /* Bloco interno distribui o espaço verticalmente */
    div[data-testid="stVerticalBlock"] {
        flex: 1 !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: space-between !important;
        gap: 0.3rem !important;
    }

    /* Campo de leitura */
    div[data-baseweb="input"] {
        border: 2px solid #0066cc !important;
        border-radius: 6px !important;
    }
    div[data-baseweb="input"] input {
        font-size: 18px !important;
        font-weight: bold !important;
        padding: 6px 8px !important;
        height: 38px !important;
    }
    label[data-testid="stWidgetLabel"] {
        font-size: 14px !important;
        font-weight: bold !important;
        margin-bottom: 2px !important;
    }

    /* Botões gerais */
    .stButton button {
        padding: 6px 8px !important;
        font-size: 14px !important;
        font-weight: bold !important;
        min-height: 38px !important;
    }

    /* Cartão central que ocupa o espaço livre da tela */
    .card-resultado {
        flex: 1;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        background-color: #f8f9fa;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 10px;
        text-align: center;
        margin: 4px 0;
    }
    .lbl-volumes {
        font-size: 14px;
        color: #555555;
        font-weight: bold;
    }
    .val-volumes {
        font-size: 32px;
        color: #1b5e20;
        font-weight: 900;
        line-height: 1.1;
        margin: 4px 0;
    }
    .barra-progresso-fundo {
        width: 100%;
        height: 12px;
        background-color: #e0e0e0;
        border-radius: 6px;
        overflow: hidden;
        margin: 6px 0;
    }
    .barra-progresso-preenchimento {
        height: 100%;
        background-color: #2e7d32;
        transition: width 0.2s ease;
    }
    .txt-codigo-produto {
        font-size: 15px !important;
        font-weight: bold;
        color: #0066cc;
        margin-top: 4px !important;
    }
    .txt-descricao-produto {
        font-size: 15px !important;
        font-weight: bold;
        color: #111111;
        line-height: 1.25 !important;
        margin: 4px 0 !important;
    }
    .txt-produto-encontrado {
        font-size: 13px !important;
        color: #2e7d32;
        font-weight: bold;
        margin-top: 2px !important;
    }
    .txt-aguardando {
        font-size: 16px;
        color: #888888;
        font-weight: bold;
    }

    /* Rodapé fixo */
    .titulo-rodape {
        font-size: 11px !important;
        font-weight: bold;
        color: #1b5e20 !important;
        text-align: center;
        border-top: 1px solid #d0d0d0;
        padding-top: 4px;
        margin-bottom: 2px !important;
    }
    </style>
""",
    unsafe_allow_html=True,
)


# ==========================================
# FUNÇÕES AUXILIARES E BASE DE DADOS
# ==========================================
def gerar_qrcode(url):
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def conectar_bd():
    return sqlite3.connect(BANCO_DADOS)


def inicializar_banco():
    conn = conectar_bd()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conferencia (
            cod_barras TEXT PRIMARY KEY,
            cod_produto TEXT,
            descricao_produto TEXT,
            volumes_totais INTEGER,
            volumes_conferidos INTEGER
        )
    """)

    cursor.execute("PRAGMA table_info(conferencia)")
    colunas = [info[1] for info in cursor.fetchall()]
    if "descricao_produto" not in colunas:
        cursor.execute(
            "ALTER TABLE conferencia ADD COLUMN descricao_produto TEXT DEFAULT ''"
        )
        conn.commit()

    cursor.execute("SELECT COUNT(*) FROM conferencia")
    if cursor.fetchone()[0] == 0:
        if not os.path.exists(ARQUIVO_EXCEL):
            st.error(f"Arquivo '{ARQUIVO_EXCEL}' não encontrado!")
            st.stop()

        df = pd.read_excel(ARQUIVO_EXCEL)
        df.columns = df.columns.str.strip()
        df["Cod de barras XML"] = (
            df["Cod de barras XML"]
            .astype(str)
            .str.replace(".0", "", regex=False)