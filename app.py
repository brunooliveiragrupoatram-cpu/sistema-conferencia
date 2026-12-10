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
# ESTILOS COMPACTOS PARA TELA DE COLETOR
# ==========================================
st.markdown(
    """
    <style>
    header[data-testid="stHeader"] { display: none !important; }
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    
    /* Reduz ao máximo as margens superiores e inferiores */
    .block-container {
        padding-top: 0.3rem !important;
        padding-bottom: 4.5rem !important;
        padding-left: 0.6rem !important;
        padding-right: 0.6rem !important;
    }

    /* Compacta o espaço entre elementos do Streamlit */
    div[data-testid="stVerticalBlock"] {
        gap: 0.35rem !important;
    }

    div[data-baseweb="input"] {
        border: 2px solid #0066cc !important;
        border-radius: 6px !important;
    }
    div[data-baseweb="input"] input {
        font-size: 16px !important;
        font-weight: bold !important;
        padding: 5px 8px !important;
        height: 36px !important;
    }
    label[data-testid="stWidgetLabel"] {
        font-size: 13px !important;
        font-weight: bold !important;
        margin-bottom: 0px !important;
    }

    .txt-produto-encontrado {
        font-size: 12px !important;
        color: #2e7d32;
        font-weight: bold;
        margin: 0px !important;
    }
    .txt-codigo-produto {
        font-size: 13px !important;
        font-weight: bold;
        color: #0066cc;
        margin: 0px !important;
    }
    .txt-descricao-produto {
        font-size: 13px !important;
        font-weight: bold;
        color: #222222;
        line-height: 1.2 !important;
        margin: 0px !important;
    }
    
    div[data-testid="stMetric"] { padding: 0px !important; }
    div[data-testid="stMetricValue"] {
        font-size: 20px !important;
        color: #1b5e20 !important;
        font-weight: bold !important;
        line-height: 1.1 !important;
    }
    div[data-testid="stMetricLabel"] { 
        font-size: 12px !important; 
        margin-bottom: 0px !important;
    }
    .stButton button {
        padding: 4px 8px !important;
        font-size: 13px !important;
        font-weight: bold !important;
        min-height: 34px !important;
    }

    /* Barra de navegação fixa no fundo da tela do coletor */
    .nav-rodape-container {
        position: fixed;
        bottom: 0;
        left: 0;
        width: 100%;
        background-color: #ffffff;
        border-top: 1px solid #d0d0d0;
        padding: 4px 6px;
        z-index: 9999;
    }
    .titulo-rodape {
        font-size: 11px !important;
        font-weight: bold;
        color: #1b5e20 !important;
        text-align: center;
        margin-bottom: 3px !important;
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
            .str.strip()
        )
        df["Volumes"] = (
            pd.to_numeric(df["Volumes"], errors="coerce").fillna(0).astype(int)
        )

        tem_descricao = "Descrição do Produto" in df.columns

        for _, row in df.iterrows():
            desc = (
                str(row["Descrição do Produto"]).strip()
                if tem_descricao and pd.notna(row["Descrição do Produto"])
                else ""
            )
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
            volumes_conferidos || '/' || volumes_totais AS [Progresso (Conferido/Total)],
            CASE 
                WHEN volumes_conferidos = 0 THEN '🔴 Não iniciado'
                WHEN volumes_conferidos < volumes_totais THEN '🟡 Em andamento'
                ELSE '🟢 Concluído'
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
            cod_produto, desc_produto, vol_totais, vol_conferidos = (
                produto_atualizado
            )

            st.metric(
                label="Quantidade de Volumes",
                value=f"{vol_conferidos} de {vol_totais} Volumes",
            )
            porcentagem = (
                (vol_conferidos / vol_totais) if vol_totais > 0 else 0.0
            )
            st.progress(porcentagem)

            st.markdown(
                f'<div class="txt-codigo-produto">Cód: {cod_produto}</div>',
                unsafe_allow_html=True,
            )
            if desc_produto:
                st.markdown(
                    f'<div class="txt-descricao-produto">{desc_produto}</div>',
                    unsafe_allow_html=True,
                )
            st.markdown(
                '<div class="txt-produto-encontrado">✅ Produto Encontrado</div>',
                unsafe_allow_html=True,
            )
        else:
            if codigo_limpo.isdigit() and (5 <= len(codigo_limpo) <= 14):
                st.metric(label="Quantidade de Volumes", value="1 Volume")
                st.progress(1.0)
                st.markdown(
                    f'<div class="txt-codigo-produto">Cód: AVULSO-{codigo_limpo}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    '<div class="txt-descricao-produto">PRODUTO AVULSO (NÃO CADASTRADO)</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.error("❌ Código inválido!")

    # BLOQUEIA TECLADO VIRTUAL (inputmode="none") E MANTÉM FOCO NO LEITOR
    st.components.v1.html(
        """
        <script>
            function configurarInputColetor() {
                var doc = window.parent.document;
                var input = doc.querySelector('input[placeholder="PASSE O LEITOR AQUI..."]');
                if (input) {
                    // Impede o teclado virtual do Android de abrir, mas aceita leitor óptico e teclas físicas
                    input.setAttribute('inputmode', 'none');
                    input.focus();
                }
            }

            setTimeout(configurarInputColetor, 50);
            setTimeout(configurarInputColetor, 200);
            setTimeout(configurarInputColetor, 500);
        </script>
        """,
        height=0,
    )

elif st.session_state["aba_atual"] == "Status":
    st.markdown("**📋 Status dos Produtos**")

    df_produtos = obter_todos_produtos()

    filtro_status = st.radio(
        "Status:",
        options=["Todos", "Pendentes 🟡🔴", "Concluídos 🟢"],
        horizontal=True,
        label_visibility="collapsed",
    )

    busca_filtro = st.text_input(
        "Pesquisar:",
        placeholder="🔎 Buscar código, descrição ou EAN...",
        key="busca_filtro_key",
        label_visibility="collapsed",
    )

    if filtro_status == "Pendentes 🟡🔴":
        df_produtos = df_produtos[
            df_produtos["volumes_conferidos"] < df_produtos["volumes_totais"]
        ]
    elif filtro_status == "Concluídos 🟢":
        df_produtos = df_produtos[
            df_produtos["volumes_conferidos"] == df_produtos["volumes_totais"]
        ]

    if busca_filtro:
        df_produtos = df_produtos[
            df_produtos["Código do Produto"]
            .astype(str)
            .str.contains(busca_filtro, case=False)
            | df_produtos["Descrição do Produto"]
            .astype(str)
            .str.contains(busca_filtro, case=False)
            | df_produtos["Código de Barras"]
            .astype(str)
            .str.contains(busca_filtro, case=False)
        ]

    df_exibicao = df_produtos.drop(
        columns=["volumes_conferidos", "volumes_totais"]
    )
    st.dataframe(
        df_exibicao, use_container_width=True, hide_index=True, height=260
    )

elif st.session_state["aba_atual"] == "Opcoes":
    st.markdown("**⚙️ Configurações**")

    if st.button("🔄 Reiniciar Toda a Conferência", use_container_width=True):
        resetar_conferencia()
        st.session_state["ultimo_codigo_processado"] = ""
        st.session_state["codigo_input"] = ""
        st.success("Conferência reiniciada!")
        st.rerun()

    st.markdown("---")
    url_app = st.text_input(
        "Link do sistema (QR Code):",
        placeholder="https://seu-sistema.streamlit.app",
        key="url_app_key",
    )

    if url_app:
        qr_img = gerar_qrcode(url_app)
        st.image(qr_img, width=180)

# ==========================================
# RODAPÉ DE NAVEGAÇÃO COMPACTO
# ==========================================
st.markdown(
    '<div class="titulo-rodape">📦 Conferência de volumes Gaja</div>',
    unsafe_allow_html=True,
)

col_nav1, col_nav2, col_nav3 = st.columns(3)

with col_nav1:
    btn_tipo1 = (
        "primary" if st.session_state["aba_atual"] == "Leitura" else "secondary"
    )
    if st.button("🔍 Leitura", use_container_width=True, type=btn_tipo1):
        st.session_state["aba_atual"] = "Leitura"
        st.rerun()

with col_nav2:
    btn_tipo2 = (
        "primary" if st.session_state["aba_atual"] == "Status" else "secondary"
    )
    if st.button("📋 Status", use_container_width=True, type=btn_tipo2):
        st.session_state["aba_atual"] = "Status"
        st.rerun()

with col_nav3:
    btn_tipo3 = (
        "primary" if st.session_state["aba_atual"] == "Opcoes" else "secondary"
    )
    if st.button("⚙️ Opções", use_container_width=True, type=btn_tipo3):
        st.session_state["aba_atual"] = "Opcoes"
        st.rerun()