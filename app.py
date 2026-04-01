import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime

# ── Config (API key lives in config.py — never shown in UI) ───────────────────
try:
    from config import GEMINI_API_KEY
except ImportError:
    GEMINI_API_KEY = ""

from chatbot import RappiChatbot
from insights import InsightsEngine
from data_loader import DataLoader
from email_sender import send_insights_email

# ══════════════════════════════════════════════════════════════════════════════
# PAGE CONFIG
# ══════════════════════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="Rappi Analytics Bot",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ══════════════════════════════════════════════════════════════════════════════
# GLOBAL CSS  — Rappi brand: white bg · #FF441F orange · Inter font
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family:'Inter',sans-serif !important; }
.stApp { background:#F7F7F7; }

/* Sidebar */
[data-testid="stSidebar"] { background:#FFFFFF; border-right:1px solid #EDEDED; }
[data-testid="stSidebar"] * { color:#1A1A1A !important; }

/* Hero */
.rappi-hero {
    background:linear-gradient(120deg,#FF441F 0%,#FF6B35 55%,#FFB300 100%);
    border-radius:16px; padding:32px 36px; margin-bottom:24px; color:white;
}
.rappi-hero h1 { font-size:2rem; font-weight:800; margin:0 0 6px; }
.rappi-hero p  { font-size:1rem; opacity:0.9; margin:0; }

/* Cards */
.card {
    background:white; border-radius:12px; padding:20px 24px;
    border:1px solid #EDEDED; margin-bottom:16px;
    box-shadow:0 1px 4px rgba(0,0,0,0.06);
}
.card-title { font-size:0.78rem; font-weight:600; color:#888;
              text-transform:uppercase; letter-spacing:0.06em; margin-bottom:6px; }
.card-value { font-size:2rem; font-weight:800; color:#FF441F; line-height:1; }
.card-sub   { font-size:0.82rem; color:#888; margin-top:4px; }

/* Chat bubbles */
.chat-wrap { max-height:500px; overflow-y:auto; padding:4px 2px; }
.bubble-user {
    background:#FF441F; color:white;
    border-radius:18px 18px 4px 18px;
    padding:12px 18px; margin:10px 0 10px 15%;
    font-size:0.95rem; line-height:1.5;
    box-shadow:0 2px 8px rgba(255,68,31,0.25);
}
.bubble-bot {
    background:white; color:#1A1A1A;
    border-radius:18px 18px 18px 4px;
    padding:14px 18px; margin:10px 15% 10px 0;
    font-size:0.95rem; line-height:1.6;
    border:1px solid #EDEDED; box-shadow:0 1px 4px rgba(0,0,0,0.06);
}
.bubble-label-user { text-align:right; font-size:0.72rem; color:#888; margin-bottom:3px; padding-right:4px; }
.bubble-label-bot  { font-size:0.72rem; color:#FF441F; margin-bottom:3px; font-weight:600; }

/* Insight cards */
.ins-critical { background:#FFF5F3; border-left:4px solid #FF441F; border-radius:10px; padding:16px; margin:10px 0; }
.ins-warning  { background:#FFFBF0; border-left:4px solid #FFB300; border-radius:10px; padding:16px; margin:10px 0; }
.ins-positive { background:#F0FFF6; border-left:4px solid #00C853; border-radius:10px; padding:16px; margin:10px 0; }
.ins-info     { background:#F0F6FF; border-left:4px solid #2196F3; border-radius:10px; padding:16px; margin:10px 0; }
.ins-title { font-weight:700; font-size:0.97rem; color:#1A1A1A; margin-bottom:6px; }
.ins-desc  { font-size:0.88rem; color:#444; line-height:1.5; }
.ins-rec   { font-size:0.85rem; color:#FF441F; margin-top:8px; font-style:italic; }

/* Email panel */
.email-panel {
    background:white; border:1.5px solid #FF441F33;
    border-radius:14px; padding:24px 28px; margin-top:12px;
}
.email-panel-title { font-size:1rem; font-weight:700; color:#1A1A1A; margin-bottom:4px; }
.email-panel-sub   { font-size:0.85rem; color:#888; margin-bottom:16px; line-height:1.5; }
.email-tag {
    display:inline-block; background:#FFF5F3; border:1px solid #FF441F55;
    color:#FF441F; border-radius:20px; padding:4px 12px;
    font-size:0.82rem; margin:3px 3px 3px 0;
}

/* Buttons */
.stButton > button {
    background:#FF441F !important; color:white !important;
    border:none !important; border-radius:10px !important;
    font-weight:600 !important; font-size:0.9rem !important;
    padding:10px 20px !important; transition:opacity 0.15s !important;
}
.stButton > button:hover { opacity:0.88 !important; }

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    background:white; border-radius:12px; padding:4px; gap:4px; border:1px solid #EDEDED;
}
.stTabs [data-baseweb="tab"] {
    border-radius:8px !important; color:#666 !important;
    font-weight:500 !important; padding:8px 20px !important;
}
.stTabs [aria-selected="true"] { background:#FF441F !important; color:white !important; }
.stTabs [data-baseweb="tab-border"] { display:none !important; }

/* Inputs */
.stTextInput > div > div > input {
    border-radius:10px !important; border:1.5px solid #EDEDED !important;
    font-size:0.95rem !important; background:white !important; color:#1A1A1A !important;
}
.stTextInput > div > div > input:focus {
    border-color:#FF441F !important; box-shadow:0 0 0 3px rgba(255,68,31,0.12) !important;
}
.stSelectbox > div > div { border-radius:10px !important; border:1.5px solid #EDEDED !important; }

/* Section header divider */
.section-header {
    font-size:1.05rem; font-weight:700; color:#1A1A1A;
    margin:24px 0 12px; display:flex; align-items:center; gap:8px;
}
.section-header::after { content:''; flex:1; height:1px; background:#EDEDED; margin-left:8px; }

/* Sidebar logo */
.sidebar-logo {
    display:flex; align-items:center; gap:10px;
    padding:4px 0 16px; border-bottom:1px solid #EDEDED; margin-bottom:16px;
}
.sidebar-logo span { font-size:1.3rem; font-weight:800; color:#FF441F; }

/* File uploader */
[data-testid="stFileUploader"] {
    border:2px dashed #FF441F55 !important;
    border-radius:12px !important; background:#FFF5F3 !important;
}

/* Empty state */
.empty-state { text-align:center; padding:60px 20px; color:#888; }
.empty-state .icon { font-size:4rem; margin-bottom:16px; }
.empty-state h3 { font-size:1.2rem; font-weight:700; color:#1A1A1A; margin-bottom:8px; }
.empty-state p  { font-size:0.9rem; line-height:1.6; }
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# SESSION STATE
# ══════════════════════════════════════════════════════════════════════════════
for k, v in [("messages", []), ("chatbot", None), ("data_loaded", False),
              ("loader", None), ("last_df", None), ("last_fig", None)]:
    if k not in st.session_state:
        st.session_state[k] = v

# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR  ── sin API key visible
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("""
    <div class="sidebar-logo">
      <span> Rappi</span>
      <span style="font-size:0.8rem;color:#888;font-weight:400">Analytics Bot</span>
    </div>""", unsafe_allow_html=True)

    st.markdown('<div class="section-header">Datos</div>', unsafe_allow_html=True)

    excel_file = st.file_uploader(
        "Sube el archivo Excel de Rappi",
        type=["xlsx", "xls"],
        help="Debe contener las hojas RAW_INPUT_METRICS y RAW_ORDERS",
    )

    load_btn = st.button(" Cargar datos", use_container_width=True)

    if load_btn:
        if not excel_file:
            st.error("Sube el archivo Excel para continuar.")
        elif not GEMINI_API_KEY or GEMINI_API_KEY == "AQUI_TU_GEMINI_API_KEY":
            st.error("Configura GEMINI_API_KEY en config.py")
        else:
            with st.spinner("Procesando datos..."):
                try:
                    loader = DataLoader(excel_file)
                    st.session_state.loader      = loader
                    st.session_state.chatbot     = RappiChatbot(GEMINI_API_KEY, loader)
                    st.session_state.data_loaded = True
                    st.session_state.messages    = []
                    st.success(f"{loader.n_zones} zonas · {loader.n_metrics} métricas · {loader.n_countries} países")
                except Exception as e:
                    st.error(f"Error: {e}")

    if st.session_state.data_loaded:
        loader = st.session_state.loader
        st.markdown('<div class="section-header">📊 Resumen</div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        for col, label, val in [(c1,"Zonas",loader.n_zones),(c2,"Países",loader.n_countries),(c3,"Métricas",loader.n_metrics)]:
            col.markdown(f"""<div class="card" style="padding:12px 10px;text-align:center;">
              <div class="card-value" style="font-size:1.5rem">{val}</div>
              <div class="card-sub">{label}</div></div>""", unsafe_allow_html=True)

        with st.expander("Ver métricas disponibles"):
            for m in loader.metric_names:
                st.markdown(f"• {m}")
        st.markdown("---")
        if st.button("🗑️ Nueva conversación", use_container_width=True):
            st.session_state.messages = []
            if st.session_state.chatbot:
                st.session_state.chatbot.clear_history()
            st.rerun()

# ══════════════════════════════════════════════════════════════════════════════
# HERO
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class="rappi-hero">
  <h1> Rappi Analytics Bot</h1>
  <p>Pregunta en lenguaje natural sobre métricas operacionales · SP&A & Operations Intelligence</p>
</div>""", unsafe_allow_html=True)

if not st.session_state.data_loaded:
    st.markdown("""
    <div class="empty-state">
      <div class="icon"></div>
      <h3>¡Bienvenido al Rappi Analytics Bot!</h3>
      <p>Sube tu archivo Excel en el panel lateral<br>para comenzar a explorar los datos operacionales.</p>
    </div>""", unsafe_allow_html=True)
    st.markdown("---")
    st.markdown("### 💬 Ejemplos de preguntas")
    cols = st.columns(2)
    examples = [
        (" Ranking","¿Cuáles son las 5 zonas con mayor Lead Penetration esta semana?"),
        (" Tendencia","Muestra la evolución de Gross Profit UE en las últimas 8 semanas"),
        (" Comparación","Compara Perfect Orders entre Wealthy y Non Wealthy en Colombia"),
        (" Agregación","¿Cuál es el promedio de Lead Penetration por país?"),
        (" Multivariable","¿Qué zonas tienen alto Lead Penetration pero bajo Perfect Order?"),
        (" Crecimiento","¿Qué zonas crecen más en órdenes las últimas 5 semanas?"),
    ]
    for i,(tag,ex) in enumerate(examples):
        with cols[i%2]:
            st.markdown(f"""<div class="card"><div class="card-title">{tag}</div>
              <div style="font-size:0.9rem;color:#1A1A1A;"><em>"{ex}"</em></div></div>""",
              unsafe_allow_html=True)
    st.stop()

# ══════════════════════════════════════════════════════════════════════════════
# TABS
# ══════════════════════════════════════════════════════════════════════════════
tab_chat, tab_insights, tab_data = st.tabs([" Chatbot","Insights Automáticos"," Explorador"])

# ─────────────────────────────────────────────────────────────────────────────
# TAB 1 — CHATBOT
# ─────────────────────────────────────────────────────────────────────────────
with tab_chat:
    suggestions = [
        "Top 5 zonas con mayor Lead Penetration",
        "Zonas problemáticas esta semana",
        "Evolución Gross Profit UE últimas 8 semanas",
        "Wealthy vs Non Wealthy en Colombia",
        "Alto Lead Penetration pero bajo Perfect Order",
        "¿Qué zonas crecen más en órdenes?",
    ]
    st.markdown('<div class="section-header"> Sugerencias rápidas</div>', unsafe_allow_html=True)
    cols_chips = st.columns(3)
    for i,sug in enumerate(suggestions):
        with cols_chips[i%3]:
            if st.button(sug, key=f"chip_{i}", use_container_width=True):
                st.session_state._pending = sug

    st.markdown('<div class="section-header"> Conversación</div>', unsafe_allow_html=True)

    if not st.session_state.messages:
        st.markdown("""<div style="text-align:center;padding:40px;color:#aaa;">
          <div style="font-size:2.5rem;margin-bottom:10px;"></div>
          <div style="font-size:0.95rem;">Hazme una pregunta sobre los datos operacionales de Rappi</div>
        </div>""", unsafe_allow_html=True)
    else:
        chat_html = '<div class="chat-wrap">'
        for msg in st.session_state.messages:
            if msg["role"] == "user":
                chat_html += (f'<div class="bubble-label-user">Tú</div>'
                              f'<div class="bubble-user">{msg["content"]}</div>')
            else:
                content = msg["content"].replace("\n","<br>")
                chat_html += (f'<div class="bubble-label-bot">Rappi Bot</div>'
                              f'<div class="bubble-bot">{content}</div>')
        chat_html += "</div>"
        st.markdown(chat_html, unsafe_allow_html=True)

    if st.session_state.last_df is not None:
        st.dataframe(st.session_state.last_df, use_container_width=True, height=260)
        csv = st.session_state.last_df.to_csv(index=False).encode()
        st.download_button("⬇ Descargar CSV", csv, "rappi_resultado.csv", "text/csv")

    if st.session_state.last_fig is not None:
        st.plotly_chart(st.session_state.last_fig, use_container_width=True)

    st.markdown('<div class="section-header"></div>', unsafe_allow_html=True)
    col_inp, col_btn = st.columns([5,1])
    with col_inp:
        user_input = st.text_input("q", label_visibility="collapsed",
                                    placeholder="Escribe tu pregunta aquí...", key="chat_input")
    with col_btn:
        send = st.button("Enviar ", use_container_width=True)

    if hasattr(st.session_state,"_pending"):
        user_input = st.session_state._pending
        del st.session_state._pending
        send = True

    if send and user_input.strip():
        st.session_state.messages.append({"role":"user","content":user_input})
        st.session_state.last_df  = None
        st.session_state.last_fig = None
        with st.spinner(" Analizando..."):
            result = st.session_state.chatbot.chat(user_input)
        st.session_state.messages.append({"role":"assistant","content":result["text"]})
        if result.get("dataframe") is not None: st.session_state.last_df  = result["dataframe"]
        if result.get("figure")    is not None: st.session_state.last_fig = result["figure"]
        st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# TAB 2 — INSIGHTS AUTOMÁTICOS
# ─────────────────────────────────────────────────────────────────────────────
with tab_insights:
    st.markdown("""<div class="card">
      <div class="card-title">Sistema de Insights Automáticos</div>
      <div style="font-size:0.92rem;color:#444;line-height:1.6;">
        Análisis automático de anomalías, tendencias bajistas, benchmarking,
        correlaciones y oportunidades de negocio — generado por IA.
      </div></div>""", unsafe_allow_html=True)

    col_gen, col_dl = st.columns([3,1])
    with col_gen:
        gen_btn = st.button("Generar Reporte de Insights", use_container_width=True)
    dl_ph = col_dl.empty()

    if gen_btn:
        with st.spinner("Analizando datos y generando insights con IA..."):
            engine = InsightsEngine(st.session_state.loader, st.session_state.chatbot.api_key)
            report = engine.generate_full_report()
            st.session_state["insights_report"] = report
            st.session_state["insights_engine"]  = engine
            st.session_state["insights_md"]      = engine.export_markdown(report)

    if "insights_report" in st.session_state:
        report = st.session_state["insights_report"]
        engine = st.session_state["insights_engine"]
        md     = st.session_state["insights_md"]

        # Executive summary
        st.markdown('<div class="section-header"> Resumen Ejecutivo</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="card">{report["executive_summary"]}</div>', unsafe_allow_html=True)

        # Insight sections
        sections = [
            (" Anomalías",               "anomalies",    "critical"),
            (" Tendencias Preocupantes",  "trends",       "warning"),
            (" Benchmarking",             "benchmarking", "info"),
            (" Correlaciones",            "correlations", "info"),
            (" Oportunidades",            "opportunities","positive"),
        ]
        for title, key, style in sections:
            st.markdown(f'<div class="section-header">{title}</div>', unsafe_allow_html=True)
            items = report.get(key,[])
            if not items:
                st.markdown('<div style="color:#aaa;font-size:0.88rem;padding:8px 0;">Sin hallazgos en esta categoría.</div>',
                            unsafe_allow_html=True)
                continue
            for item in items:
                st.markdown(f"""<div class="ins-{style}">
                  <div class="ins-title">{item['title']}</div>
                  <div class="ins-desc">{item['description']}</div>
                  <div class="ins-rec"> {item['recommendation']}</div>
                </div>""", unsafe_allow_html=True)

        # Download button
        dl_ph.download_button(
            "⬇ Descargar .MD", md.encode(),
            f"rappi_insights_{datetime.now().strftime('%Y%m%d')}.md",
            "text/markdown", use_container_width=True,
        )

        # ══ EMAIL PANEL ═══════════════════════════════════════════════════════
        st.markdown("---")

        # Botón principal que abre/cierra el panel
        if "show_email_panel" not in st.session_state:
            st.session_state.show_email_panel = False

        col_btn_email, _ = st.columns([2, 5])
        with col_btn_email:
            if st.button("Enviar reporte por correo", use_container_width=True, key="toggle_email"):
                st.session_state.show_email_panel = not st.session_state.show_email_panel

        if st.session_state.show_email_panel:
            st.markdown("""
            <div class="email-panel" style="margin-top:12px;">
              <div class="email-panel-title"> Enviar reporte por correo</div>
              <div class="email-panel-sub">
                Ingresa los datos de tu cuenta de correo y los destinatarios.<br>
                <strong>Gmail:</strong> usa un <em>App Password</em> (no tu contraseña normal).<br>
                <strong>Outlook:</strong> cambia el servidor a <code>smtp.office365.com</code>.
              </div>
            </div>""", unsafe_allow_html=True)

            col_s1, col_s2 = st.columns(2)
            with col_s1:
                email_sender_input = st.text_input(
                    " Tu correo (remitente)",
                    placeholder="tu_cuenta@gmail.com",
                    key="email_sender_input",
                )
            with col_s2:
                email_password_input = st.text_input(
                    " Contraseña / App Password",
                    placeholder="xxxx xxxx xxxx xxxx",
                    type="password",
                    key="email_password_input",
                )

            col_s3, col_s4 = st.columns([3, 1])
            with col_s3:
                smtp_input = st.text_input(
                    " Servidor SMTP",
                    value="smtp.gmail.com",
                    key="smtp_input",
                )
            with col_s4:
                port_input = st.number_input(
                    "Puerto",
                    value=587,
                    min_value=1,
                    max_value=9999,
                    key="port_input",
                )

            email_to_input = st.text_input(
                "📬 Destinatarios",
                placeholder="analista@rappi.com, gerente@rappi.com  (separar con coma)",
                key="email_to_input",
            )

            # Pills de destinatarios
            if email_to_input.strip():
                recipients_preview = [e.strip() for e in email_to_input.split(",") if e.strip()]
                tags = "".join(f'<span class="email-tag">✉️ {r}</span>' for r in recipients_preview)
                st.markdown(f'<div style="margin-bottom:8px;">{tags}</div>', unsafe_allow_html=True)

            date_str = datetime.now().strftime("%d/%m/%Y")
            st.caption(f" Asunto:  Rappi Insights Report — {date_str}  ·  Se adjuntará el archivo .md")

            col_send, col_cancel = st.columns([2, 5])
            with col_send:
                send_email_btn = st.button("📨 Enviar ahora", use_container_width=True, key="send_email")
            with col_cancel:
                if st.button(" Cancelar", key="cancel_email", use_container_width=False):
                    st.session_state.show_email_panel = False
                    st.rerun()

            if send_email_btn:
                # Validaciones
                if not email_sender_input.strip():
                    st.warning(" Ingresa tu correo remitente.")
                elif not email_password_input.strip():
                    st.warning(" Ingresa la contraseña o App Password.")
                elif not email_to_input.strip():
                    st.warning(" Ingresa al menos un destinatario.")
                else:
                    recipients = [e.strip() for e in email_to_input.split(",") if e.strip()]
                    with st.spinner(f"Enviando a {len(recipients)} destinatario(s)..."):
                        ok, msg_result = send_insights_email(
                            to_emails=recipients,
                            report=report,
                            markdown_content=md,
                            sender=email_sender_input.strip(),
                            password=email_password_input.strip(),
                            smtp_host=smtp_input.strip(),
                            smtp_port=int(port_input),
                        )
                    if ok:
                        st.success(msg_result)
                        st.balloons()
                        st.session_state.show_email_panel = False
                    else:
                        st.error(msg_result)
                        with st.expander("ℹ Ayuda para configurar Gmail"):
                            st.markdown("""
**Para Gmail necesitas un App Password:**
1. Activa verificación en 2 pasos en tu cuenta Google
2. Ve a [myaccount.google.com](https://myaccount.google.com) → Seguridad → **Contraseñas de aplicaciones**
3. Crea una para "Otra aplicación" → copia los 16 caracteres
4. Pégalos en el campo **Contraseña / App Password** de arriba

**Para Outlook / Office 365:** usa `smtp.office365.com` como servidor SMTP
                            """)

# ─────────────────────────────────────────────────────────────────────────────
# TAB 3 — EXPLORADOR
# ─────────────────────────────────────────────────────────────────────────────
with tab_data:
    loader = st.session_state.loader
    st.markdown("""<div class="card">
      <div class="card-title">Explorador de Datos</div>
      <div style="font-size:0.9rem;color:#444">Filtra y visualiza cualquier métrica por país y tipo de zona.</div>
    </div>""", unsafe_allow_html=True)

    c1,c2,c3 = st.columns(3)
    with c1: sel_metric  = st.selectbox("Métrica", loader.metric_names)
    with c2: sel_country = st.selectbox("País", ["Todos"] + loader.countries)
    with c3: sel_type    = st.selectbox("Tipo de zona", ["Todos","Wealthy","Non Wealthy"])

    df_view = loader.get_metric_df(sel_metric)
    if sel_country != "Todos": df_view = df_view[df_view["COUNTRY"] == sel_country]
    if sel_type    != "Todos": df_view = df_view[df_view["ZONE_TYPE"] == sel_type]
    lat = loader.latest_col()
    if lat and lat in df_view.columns:
        df_view = df_view.sort_values(lat, ascending=False).reset_index(drop=True)

    st.dataframe(df_view, use_container_width=True, height=320)

    if lat and lat in df_view.columns and not df_view.empty:
        top10 = df_view.nlargest(10, lat)
        fig = px.bar(top10, x="ZONE", y=lat, color="COUNTRY",
                     title=f"Top 10 Zonas — {sel_metric} (semana actual)",
                     labels={lat: sel_metric, "ZONE":"Zona"},
                     color_discrete_sequence=["#FF441F","#FF6B35","#FFB300","#00C853","#2196F3"],
                     template="plotly_white")
        fig.update_layout(paper_bgcolor="white", plot_bgcolor="white",
                          font=dict(family="Inter, Arial", color="#1A1A1A"), xaxis_tickangle=-35)
        st.plotly_chart(fig, use_container_width=True)

    csv_exp = df_view.to_csv(index=False).encode()
    st.download_button("⬇️ Exportar vista CSV", csv_exp, "rappi_explorer.csv", "text/csv")