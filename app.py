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

    div[data-testid="stVerticalBlock"] {
        flex: 1 !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: space-between !important;
        gap: 0.3rem !important;
    }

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

    .stButton button {
        padding: 6px 8px !important;
        font-size: 14px !important;
        font-weight: bold !important;
        min-height: 38px !important;
    }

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
        df["Cod de barras XML"] = df["Cod de barras XML"].astype(str).str.replace(".0", "", regex=False).str.strip()
        df["Volumes"] = pd.to_numeric(df["Volumes"], errors="coerce").fillna(0).astype(int)

        tem_descricao = "Descrição do Produto" in df.columns

        for _, row in df.iterrows():
            desc = str(row["Descrição do Produto"]).strip() if tem_descricao and pd.notna(row["Descrição do Produto"]) else ""
            cursor.execute(
                """
                INSERT OR REPLACE INTO conferencia 
                (cod_barras, cod_produto, descricao_produto, volumes_totais, volumes_conferidos)
                VALUES (?, ?, ?, ?, 0)
                """,
                (
                    row["Cod de barras XML"],
                    str(row["Código do Produto"]).strip(),
                    desc,
                    row["Volumes"],
                ),
            )
        conn.commit()
    conn.close()


def buscar_produto(cod_barras):
    conn = conectar_bd()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT cod_produto, descricao_produto, volumes_totais, volumes_conferidos FROM conferencia WHERE cod_barras = ?",
        (cod_barras,),
    )
    resultado = cursor.fetchone()
    conn.close()
    return resultado


def registrar_novo_produto_avulso(cod_barras):
    conn = conectar_bd()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT OR REPLACE INTO conferencia (cod_barras, cod_produto, descricao_produto, volumes_totais, volumes_conferidos)
        VALUES (?, ?, ?, 1, 1)
        """,
        (cod_barras, f"AVULSO-{cod_barras}", "PRODUTO AVULSO (NÃO CADASTRADO)"),
    )
    conn.commit()
    conn.close()


def baixar_volume(cod_barras):
    conn = conectar_bd()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE conferencia 
        SET volumes_conferidos = volumes_conferidos + 1 
        WHERE cod_barras = ? AND volumes_conferidos < volumes_totais
        """,
        (cod_barras,),
    )
    conn.commit()
    conn.close()


def obter_todos_produtos():
    conn = conectar_bd()
    df = pd.read_sql_query(
        """
        SELECT 
            cod_barras AS [Código de Barras],
            cod_produto AS [Código do Produto],
            descricao_produto AS [Descrição do Produto],
            volumes_conferidos || '/' || volumes_totais AS [Progresso],
            CASE 
                WHEN volumes_conferidos = 0 THEN '🔴 Pendente'
                WHEN volumes_conferidos < volumes_totais THEN '🟡 Parcial'
                ELSE '🟢 OK'
            END AS [Status],
            volumes_conferidos,
            volumes_totais
        FROM conferencia
        """,
        conn,
    )
    conn.close()
    return df


def resetar_conferencia():
    if os.path.exists(BANCO_DADOS):
        os.remove(BANCO_DADOS)


def ao_limpar_clicado():
    st.session_state["codigo_input"] = ""
    st.session_state["ultimo_codigo_processado"] = ""


# ==========================================
# INICIALIZAÇÃO
# ==========================================
try:
    inicializar_banco()
except Exception as e:
    st.error(f"Erro ao inicializar o banco de dados: {e}")
    st.stop()

# ==========================================
# CONTEÚDO PRINCIPAL
# ==========================================
if st.session_state["aba_atual"] == "Leitura":

    with st.container():
        codigo_lido = st.text_input(
            "🔍 Leitura de Código de Barras:",
            placeholder="PASSE O LEITOR AQUI...",
            key="codigo_input",
        )
        st.button(
            "❌ Limpar",
            use_container_width=True,
            on_click=ao_limpar_clicado,
        )

    if codigo_lido:
        codigo_limpo = codigo_lido.strip()

        if st.session_state["ultimo_codigo_processado"] != codigo_limpo:
            produto = buscar_produto(codigo_limpo)
            if produto:
                baixar_volume(codigo_limpo)
            elif codigo_limpo.isdigit() and (5 <= len(codigo_limpo) <= 14):
                registrar_novo_produto_avulso(codigo_limpo)
            st.session_state["ultimo_codigo_processado"] = codigo_limpo

        produto_atualizado = buscar_produto(codigo_limpo)

        if produto_atualizado:
            cod_produto, desc_produto, vol_totais, vol_conferidos = produto_atualizado
            pct = int((vol_conferidos / vol_totais) * 100) if vol_totais > 0 else 0
            desc_html = f'<div class="txt-descricao-produto">{desc_produto}</div>' if desc_produto else ""

            st.markdown(
                f"""
                <div class="card-resultado">
                    <div class="lbl-volumes">Quantidade de Volumes</div>
                    <div class="val-volumes">{vol