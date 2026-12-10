import io
import os
import sqlite3
import pandas as pd
import qrcode
import streamlit as st

st.set_page_config(
    page_title="Conferência de volumes Gaja",
    page_icon="📦",
    layout="wide",
)

ARQUIVO_EXCEL = "Programa conferencia.xlsx"
BANCO_DADOS = "conferencia.db"

if "aba_atual" not in st.session_state:
    st.session_state["aba_atual"] = "Leitura"

if "codigo_input" not in st.session_state:
    st.session_state["codigo_input"] = ""

if "resultado_exibicao" not in st.session_state:
    st.session_state["resultado_exibicao"] = None

CSS_ESTILOS = """
<style>
header[data-testid="stHeader"], #MainMenu, footer {
    display: none !important;
    visibility: hidden !important;
}
html, body, [data-testid="stAppViewContainer"] {
    height: 100dvh !important;
    max-height: 100dvh !important;
    overflow: hidden !important;
    margin: 0 !important;
    padding: 0 !important;
    overscroll-behavior: none !important;
}
.block-container {
    display: flex !important;
    flex-direction: column !important;
    justify-content: space-between !important;
    height: 100dvh !important;
    max-height: 100dvh !important;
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
"""
st.markdown(CSS_ESTILOS, unsafe_allow_html=True)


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


def limpar_codigo_barra(valor):
    if pd.isna(valor):
        return ""
    s = str(valor).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s.strip()


def encontrar_coluna(df, candidatos):
    mapa_lower = {str(col).strip().lower(): col for col in df.columns}
    for cand in candidatos:
        chave = cand.strip().lower()
        if chave in mapa_lower:
            return mapa_lower[chave]
    return None


def carregar_excel_no_banco(conn):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM conferencia")

    if not os.path.exists(ARQUIVO_EXCEL):
        st.error(f"Arquivo '{ARQUIVO_EXCEL}' não encontrado!")
        st.stop()

    df = pd.read_excel(ARQUIVO_EXCEL)
    df.columns = [str(c).strip() for c in df.columns]

    col_ean = encontrar_coluna(
        df,
        [
            "Cod de barras XML",
            "Codigo de barras XML",
            "Código de Barras",
            "EAN",
            "cEAN",
            "NFe.infNFe.det.prod.cEAN",
        ],
    )
    col_prod = encontrar_coluna(
        df,
        [
            "Código do Produto",
            "Codigo do Produto",
            "Cod Produto",
            "cProd",
            "NFe.infNFe.det.prod.cProd",
        ],
    )
    col_desc = encontrar_coluna(
        df,
        [
            "Descrição do Produto",
            "Descricao do Produto",
            "Descricao",
            "Descrição",
            "xProd",
            "NFe.infNFe.det.prod.xProd",
        ],
    )
    col_vols = encontrar_coluna(
        df,
        [
            "Volumes",
            "Total de Volumes",
            "Qtde Volumes",
            "Qtd Volumes",
            "Quantidade de Volumes",
        ],
    )

    if not col_ean or not col_vols:
        st.error(
            f"Colunas obrigatórias não encontradas na planilha. Colunas disponíveis: {list(df.columns)}"
        )
        st.stop()

    for _, row in df.iterrows():
        ean = limpar_codigo_barra(row[col_ean])
        if not ean or ean.lower() == "nan":
            continue

        cod_prod = limpar_codigo_barra(row[col_prod]) if col_prod else ean
        desc = ""
        if col_desc and pd.notna(row[col_desc]):
            desc = str(row[col_desc]).strip()

        vol_num = pd.to_numeric(row[col_vols], errors="coerce")
        vols = int(vol_num) if pd.notna(vol_num) and int(vol_num) > 0 else 1

        # Se o mesmo EAN aparecer mais de uma vez na planilha, soma os volumes totais
        cursor.execute(
            "SELECT volumes_totais, descricao_produto FROM conferencia WHERE cod_barras = ?",
            (ean,),
        )
        existente = cursor.fetchone()
        if existente:
            novo_total = int(existente[0]) + vols
            desc_final = existente[1] if existente[1] else desc
            cursor.execute(
                """
                UPDATE conferencia
                SET volumes_totais = ?, descricao_produto = ?
                WHERE cod_barras = ?
                """,
                (novo_total, desc_final, ean),
            )
        else:
            cursor.execute(
                """
                INSERT INTO conferencia 
                (cod_barras, cod_produto, descricao_produto, volumes_totais, volumes_conferidos)
                VALUES (?, ?, ?, ?, 0)
                """,
                (ean, cod_prod, desc, vols),
            )

    conn.commit()


def inicializar_banco():
    conn = conectar_bd()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS conferencia (
            cod_barras TEXT PRIMARY KEY,
            cod_produto TEXT,
            descricao_produto TEXT,
            volumes_totais INTEGER,
            volumes_conferidos INTEGER
        )
        """
    )

    cursor.execute("PRAGMA table_info(conferencia)")
    colunas = [info[1] for info in cursor.fetchall()]
    if "descricao_produto" not in colunas:
        cursor.execute(
            "ALTER TABLE conferencia ADD COLUMN descricao_produto TEXT DEFAULT ''"
        )
        conn.commit()

    cursor.execute("SELECT COUNT(*) FROM conferencia")
    if cursor.fetchone()[0] == 0:
        carregar_excel_no_banco(conn)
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
        INSERT OR REPLACE INTO conferencia 
        (cod_barras, cod_produto, descricao_produto, volumes_totais, volumes_conferidos)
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
    conn = conectar_bd()
    carregar_excel_no_banco(conn)
    conn.close()


def processar_leitura_automatica():
    codigo_bruto = limpar_codigo_barra(st.session_state.get("codigo_input", ""))
    st.session_state["codigo_input"] = ""

    if not codigo_bruto:
        return

    produto = buscar_produto(codigo_bruto)
    if produto:
        baixar_volume(codigo_bruto)
        produto_atualizado = buscar_produto(codigo_bruto)
        cod_produto, desc_produto, vol_totais, vol_conferidos = produto_atualizado
        st.session_state["resultado_exibicao"] = {
            "tipo": "cadastrado",
            "cod_barras": codigo_bruto,
            "cod_produto": cod_produto,
            "desc_produto": desc_produto,
            "vol_totais": vol_totais,
            "vol_conferidos": vol_conferidos,
        }
    elif codigo_bruto.isdigit() and (5 <= len(codigo_bruto) <= 14):
        registrar_novo_produto_avulso(codigo_bruto)
        st.session_state["resultado_exibicao"] = {
            "tipo": "avulso",
            "cod_barras": codigo_bruto,
        }
    else:
        st.session_state["resultado_exibicao"] = {
            "tipo": "invalido",
            "cod_barras": codigo_bruto,
        }


def ao_limpar_clicado():
    st.session_state["codigo_input"] = ""
    st.session_state["resultado_exibicao"] = None


try:
    inicializar_banco()
except Exception as e:
    st.error(f"Erro ao inicializar o banco de dados: {e}")
    st.stop()

if st.session_state["aba_atual"] == "Leitura":

    with st.container():
        st.text_input(
            "🔍 Leitura de Código de Barras:",
            placeholder="PASSE O LEITOR OU DIGITE + ENTER...",
            key="codigo_input",
            on_change=processar_leitura_automatica,
        )
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("✅ Confirmar", use_container_width=True):
                processar_leitura_automatica()
                st.rerun()
        with col_b:
            st.button(
                "❌ Limpar",
                use_container_width=True,
                on_click=ao_limpar_clicado,
            )

    res = st.session_state.get("resultado_exibicao")

    if res:
        if res["tipo"] == "cadastrado":
            cod_produto = res["cod_produto"]
            desc_produto = res["desc_produto"]
            vol_totais = res["vol_totais"]
            vol_conferidos = res["vol_conferidos"]
            pct = int((vol_conferidos / vol_totais) * 100) if vol_totais > 0 else 0

            if vol_totais == 1:
                texto_volume = "1 Volume"
                texto_status = "✅ Código Encontrado (1 Volume)"
            else:
                texto_volume = f"{vol_conferidos} de {vol_totais}"
                texto_status = "✅ Produto Encontrado"

            desc_html = ""
            if desc_produto:
                desc_html = f'<div class="txt-descricao-produto">{desc_produto}</div>'

            html_card = (
                '<div class="card-resultado">'
                '<div class="lbl-volumes">Quantidade de Volumes</div>'
                f'<div class="val-volumes">{texto_volume}</div>'
                '<div class="barra-progresso-fundo">'
                f'<div class="barra-progresso-preenchimento" style="width: {pct}%;"></div>'
                '</div>'
                f'<div class="txt-codigo-produto">Cód: {cod_produto} | EAN: {res["cod_barras"]}</div>'
                f'{desc_html}'
                f'<div class="txt-produto-encontrado">{texto_status}</div>'
                '</div>'
            )
            st.markdown(html_card, unsafe_allow_html=True)

        elif res["tipo"] == "avulso":
            html_avulso = (
                '<div class="card-resultado">'
                '<div class="lbl-volumes">Quantidade de Volumes</div>'
                '<div class="val-volumes">1 Volume</div>'
                '<div class="barra-progresso-fundo">'
                '<div class="barra-progresso-preenchimento" style="width: 100%;"></div>'
                '</div>'
                f'<div class="txt-codigo-produto">Cód: AVULSO-{res["cod_barras"]}</div>'
                '<div class="txt-descricao-produto">PRODUTO AVULSO (NÃO CADASTRADO)</div>'
                '</div>'
            )
            st.markdown(html_avulso, unsafe_allow_html=True)

        else:
            html_erro = (
                '<div class="card-resultado" style="border-color: #d32f2f; background-color: #ffebee;">'
                f'<div style="font-size: 18px; color: #c62828; font-weight: bold;">❌ Código inválido: {res["cod_barras"]}</div>'
                '</div>'
            )
            st.markdown(html_erro, unsafe_allow_html=True)
    else:
        html_aguardando = (
            '<div class="card-resultado">'
            '<div class="txt-aguardando">📦 Aguardando leitura...</div>'
            '</div>'
        )
        st.markdown(html_aguardando, unsafe_allow_html=True)

    # PERMITE DIGITAR LIVREMENTE SEM APAGAR CEDO + AUTO-ENVIA APENAS LEITURA RÁPIDA DE LEITOR
    JS_COLETOR = """
    <script>
        (function() {
            var doc = window.parent.document;
            var timerLeitor = null;
            var ultimoTempoTecla = 0;

            function inicializarInputLivre() {
                var input = doc.querySelector('input[placeholder="PASSE O LEITOR OU DIGITE + ENTER..."]');
                if (!input) return;

                if (doc.activeElement !== input) {
                    input.focus({ preventScroll: true });
                }

                if (!input.dataset.livreConfigurado) {
                    input.dataset.livreConfigurado = "true";

                    input.addEventListener('keydown', function(e) {
                        var agora = Date.now();
                        var intervalo = agora - ultimoTempoTecla;
                        ultimoTempoTecla = agora;

                        // Se for leitura rápida de leitor (intervalo curto < 45ms entre teclas)
                        clearTimeout(timerLeitor);
                        if (intervalo < 45 && input.value.trim().length >= 6) {
                            timerLeitor = setTimeout(function() {
                                var enterEvent = new KeyboardEvent('keydown', {
                                    key: 'Enter',
                                    code: 'Enter',
                                    keyCode: 13,
                                    which: 13,
                                    bubbles: true
                                });
                                input.dispatchEvent(enterEvent);
                            }, 160);
                        }
                    });
                }
            }

            setTimeout(inicializarInputLivre, 150);
        })();
    </script>
    """
    st.components.v1.html(JS_COLETOR, height=0)

elif st.session_state["aba_atual"] == "Status":
    with st.container():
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
            c1 = df_produtos["Código do Produto"].astype(str).str.contains(busca_filtro, case=False)
            c2 = df_produtos["Descrição do Produto"].astype(str).str.contains(busca_filtro, case=False)
            c3 = df_produtos["Código de Barras"].astype(str).str.contains(busca_filtro, case=False)
            df_produtos = df_produtos[c1 | c2 | c3]

        df_exibicao = df_produtos.drop(
            columns=["volumes_conferidos", "volumes_totais"]
        )
        st.dataframe(
            df_exibicao,
            use_container_width=True,
            hide_index=True,
            height=220,
        )

elif st.session_state["aba_atual"] == "Opcoes":
    with st.container():
        st.markdown("**⚙️ Configurações**")

        if st.button("🔄 Reiniciar e Reimportar Planilha", use_container_width=True):
            resetar_conferencia()
            st.session_state["resultado_exibicao"] = None
            st.session_state["codigo_input"] = ""
            st.success("Planilha reimportada e conferência reiniciada!")
            st.rerun()

        url_app = st.text_input(
            "Link do sistema (QR Code):",
            placeholder="https://seu-sistema.streamlit.app",
            key="url_app_key",
        )

        if url_app:
            qr_img = gerar_qrcode(url_app)
            st.image(qr_img, width=150)

with st.container():
    st.markdown(
        '<div class="titulo-rodape">📦 Conferência de volumes Gaja</div>',
        unsafe_allow_html=True,
    )

    col_nav1, col_nav2, col_nav3 = st.columns(3)

    with col_nav1:
        btn_tipo1 = "primary" if st.session_state["aba_atual"] == "Leitura" else "secondary"
        if st.button("🔍 Leitura", use_container_width=True, type=btn_tipo1):
            st.session_state["aba_atual"] = "Leitura"
            st.rerun()

    with col_nav2:
        btn_tipo2 = "primary" if st.session_state["aba_atual"] == "Status" else "secondary"
        if st.button("📋 Status", use_container_width=True, type=btn_tipo2):
            st.session_state["aba_atual"] = "Status"
            st.rerun()

    with col_nav3:
        btn_tipo3 = "primary" if st.session_state["aba_atual"] == "Opcoes" else "secondary"
        if st.button("⚙️ Opções", use_container_width=True, type=btn_tipo3):
            st.session_state["aba_atual"] = "Opcoes"
            st.rerun()