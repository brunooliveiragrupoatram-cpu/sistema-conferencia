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
        if not os.path.exists(ARQUIVO_EXCEL):
            st.error(f"Arquivo '{ARQUIVO_EXCEL}' não encontrado!")
            st.stop()

        df = pd.read_excel(ARQUIVO_EXCEL)
        df.columns = df.columns.str.strip()

        col_ean = "Cod de barras XML" if "Cod de barras XML" in df.columns else "NFe.infNFe.det.prod.cEAN"
        col_prod = "Código do Produto" if "Código do Produto" in df.columns else "NFe.infNFe.det.prod.cProd"
        col_desc = "Descrição do Produto" if "Descrição do Produto" in df.columns else "NFe.infNFe.det.prod.xProd"
        col_vols = "Volumes" if "Volumes" in df.columns else "Total de Volumes"

        df[col_ean] = df[col_ean].astype(str).str.replace(".0", "", regex=False).str.strip()
        df[col_vols] = pd.to_numeric(df[col_vols], errors="coerce").fillna(1).astype(int)

        tem_descricao = col_desc in df.columns

        for _, row in df.iterrows():
            ean = row[col_ean]
            if not ean or ean.lower() == "nan":
                continue

            desc = ""
            if tem_descricao and pd.notna(row[col_desc]):
                desc = str(row[col_desc]).strip()

            vols = max(1, int(row[col_vols]))

            cursor.execute(
                """
                INSERT OR REPLACE INTO conferencia 
                (cod_barras, cod_produto, descricao_produto, volumes_totais, volumes_conferidos)
                VALUES (?, ?, ?, ?, 0)
                """,
                (
                    ean,
                    str(row[col_prod]).replace(".0", "").strip(),
                    desc,
                    vols,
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
    if os.path.exists(BANCO_DADOS):
        os.remove(BANCO_DADOS)


def processar_leitura_automatica():
    codigo_bruto = st.session_state.get("codigo_input", "").strip()
    # Limpa imediatamente o campo para o próximo bipe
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
            placeholder="PASSE O LEITOR AQUI...",
            key="codigo_input",
            on_change=processar_leitura_automatica,
        )
        st.button(
            "❌ Limpar Tela",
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

    # COMPATIBILIDADE TOTAL COM MODO "FOCUS" DO COLETOR COMPEX
    JS_COLETOR = """
    <script>
        (function() {
            var doc = window.parent.document;
            var timerEnvio = null;

            function configurarInput() {
                var input = doc.querySelector('input[placeholder="PASSE O LEITOR AQUI..."]');
                if (!input) return;

                // Garante que o atributo inputmode=none seja removido para o modo Focus do Compex funcionar
                input.removeAttribute('inputmode');
                input.removeAttribute('readonly');

                if (doc.activeElement !== input) {
                    input.focus();
                }

                if (!input.dataset.listenerFocusAdicionado) {
                    input.dataset.listenerFocusAdicionado = "true";
                    
                    // Detecta tanto digitação rápida quanto colagem direta do modo Focus
                    input.addEventListener('input', function() {
                        clearTimeout(timerEnvio);
                        var valor = input.value.trim();
                        if (valor.length >= 5) {
                            timerEnvio = setTimeout(function() {
                                // Força o React/Streamlit a reconhecer o valor e enviar Enter
                                var nativeInputValueSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
                                nativeInputValueSetter.call(input, valor);
                                input.dispatchEvent(new Event('input', { bubbles: true }));
                                
                                setTimeout(function() {
                                    var enterEvent = new KeyboardEvent('keydown', {
                                        key: 'Enter',
                                        code: 'Enter',
                                        keyCode: 13,
                                        which: 13,
                                        bubbles: true
                                    });
                                    input.dispatchEvent(enterEvent);
                                }, 30);
                            }, 120);
                        }
                    });
                }
            }

            configurarInput();
            setInterval(configurarInput, 250);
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

        if st.button("🔄 Reiniciar Toda a Conferência", use_container_width=True):
            resetar_conferencia()
            st.session_state["resultado_exibicao"] = None
            st.session_state["codigo_input"] = ""
            st.success("Conferência reiniciada!")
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