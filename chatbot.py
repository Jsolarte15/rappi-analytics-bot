import json
import re
import traceback
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import google.generativeai as genai

from data_loader import DataLoader

# ── Rappi brand colors ─────────────────────────────────────────────────────────
RAPPI_ORANGE = "#FF441F"
RAPPI_ORANGE2 = "#FF6B35"
RAPPI_GREEN  = "#00C853"
PLOT_BG      = "#FFFFFF"
GRID_COLOR   = "#F0F0F0"

PLOTLY_THEME = dict(
    template="plotly_white",
    paper_bgcolor=PLOT_BG,
    plot_bgcolor=PLOT_BG,
    font=dict(family="Inter, Arial, sans-serif", color="#1A1A1A"),
    colorway=[RAPPI_ORANGE, RAPPI_ORANGE2, "#FFB300", RAPPI_GREEN, "#2196F3"],
)

# ── Prompts ────────────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """
Eres el Rappi Analytics Bot, un asistente de inteligencia de negocios para los equipos de SP&A y Operations de Rappi.

Tienes acceso a datos operacionales de zonas geográficas en 9 países (AR, BR, CL, CO, CR, EC, MX, PE, UY).
Los datos incluyen métricas semanales (L8W = hace 8 semanas, L0W = semana actual). Los valores son decimales (0.85 = 85%).

MÉTRICAS:
- Lead Penetration: Tiendas habilitadas / (Prospectos + Habilitadas + Salidas)
- Perfect Orders: Órdenes sin cancelaciones ni defectos / Total
- Gross Profit UE: Margen bruto / Total órdenes
- Pro Adoption: Usuarios Pro / Total usuarios
- Turbo Adoption: Usuarios Turbo / Usuarios con Turbo disponible
- MLTV Top Verticals Adoption: Usuarios multi-vertical / Total
- Non-Pro PTC > OP: Conversión No-Pro PTC → Order Placed
- Restaurants SS > ATC CVR: Select Store → Add to Cart
- Restaurants SST > SS CVR: Selección de tienda en restaurantes
- Retail SST > SS CVR: Selección de tienda en Supermercados
- Restaurants Markdowns / GMV: Descuentos / GMV restaurantes
- % PRO Users Who Breakeven: Pro que cubren costo de membresía
- % Restaurants Sessions With Optimal Assortment: Sesiones con ≥40 restaurantes
- Orders: Volumen de órdenes

ZONA_TYPE: Wealthy / Non Wealthy
ZONE_PRIORITIZATION: High Priority / Prioritized / Not Prioritized

REGLAS:
1. Responde siempre en español.
2. "Zonas problemáticas" = métricas deterioradas (bajo Perfect Order, baja penetración, tendencia negativa).
3. Respuestas analíticas y accionables.
4. Al final, sugiere 1-2 análisis relacionados en cursiva.
5. Los valores decimales como 0.85 equivalen a 85%.

CONTEXTO DE DATOS:
{data_context}
"""

ANALYSIS_PROMPT = """
HISTORIAL:
{history}

PREGUNTA: {question}

DATOS ANALIZADOS:
{data_result}

Proporciona:
1. Respuesta clara y directa
2. Interpretación de negocio
3. 1-2 recomendaciones accionables
4. Sugerencia de análisis complementario (en cursiva)

Responde en español, claro y estructurado con markdown.
"""


class RappiChatbot:
    def __init__(self, api_key: str, loader: DataLoader):
        self.api_key = api_key
        self.loader  = loader
        self.history = []
        genai.configure(api_key=api_key)
        self.model        = genai.GenerativeModel("gemini-2.5-flash")
        self._data_context = json.dumps(loader.get_stats_summary(), ensure_ascii=False, indent=2)

    def clear_history(self):
        self.history = []

    # ── main ──────────────────────────────────────────────────────────────────
    def chat(self, user_message: str) -> dict:
        try:
            intent               = self._classify_intent(user_message)
            data_result, df, fig = self._execute_analysis(user_message, intent)
            text                 = self._generate_response(user_message, data_result)
            self.history.append({"role": "user",      "content": user_message})
            self.history.append({"role": "assistant",  "content": text})
            if len(self.history) > 20:
                self.history = self.history[-20:]
            return {"text": text, "dataframe": df, "figure": fig}
        except Exception as e:
            return {
                "text": f"⚠️ Error al procesar la consulta: {e}\n\nIntenta reformular tu pregunta.",
                "dataframe": None, "figure": None,
            }

    # ── intent ────────────────────────────────────────────────────────────────
    def _classify_intent(self, msg: str) -> str:
        m = msg.lower()
        if any(w in m for w in ["top", "mayor", "mejor", "más alto", "ranking", "cuáles son las", "peor", "menor"]):
            return "ranking"
        if any(w in m for w in ["tendencia", "evolución", "últimas", "semanas", "histórico", "evoluciona", "semana"]):
            return "trend"
        if any(w in m for w in ["compara", "comparación", "versus", "vs", "diferencia", "wealthy"]):
            return "comparison"
        if any(w in m for w in ["promedio", "media", "por país", "total", "agregado"]):
            return "aggregation"
        if any(w in m for w in ["crecen", "crecimiento", "más crecen", "explica", "crecieron"]):
            return "growth"
        if any(w in m for w in ["problemáticas", "problema", "deterioro", "mal", "riesgo"]):
            return "problems"
        if any(w in m for w in ["pero", "y que", "alto", "bajo", "baj", "alt"]) and "métrica" not in m:
            return "multivariate"
        return "general"

    # ── analysis ──────────────────────────────────────────────────────────────
    def _execute_analysis(self, msg: str, intent: str):
        ml       = msg.lower()
        loader   = self.loader
        wk       = loader.week_cols
        latest   = loader.latest_col()
        df_result, fig = None, None

        metric   = self._detect_metric(ml)
        country  = self._detect_country(ml)
        n_match  = re.search(r"\b(\d+)\b", msg)
        n_top    = int(n_match.group(1)) if n_match else 5

        # ── ranking ──────────────────────────────────────────────────────────
        if intent == "ranking" and metric:
            df = loader.get_current_week(metric, country)
            asc = any(w in ml for w in ["menor", "bajo", "peor", "mínimo", "menos"])
            df_result = df.nsmallest(n_top, "VALUE") if asc else df.nlargest(n_top, "VALUE")
            df_result = df_result.reset_index(drop=True)
            label = f"{'Menor' if asc else 'Mayor'} {metric}"
            fig = px.bar(
                df_result, x="ZONE", y="VALUE", color="COUNTRY",
                title=label, labels={"VALUE": metric, "ZONE": "Zona"},
                color_discrete_sequence=[RAPPI_ORANGE, RAPPI_ORANGE2, "#FFB300", RAPPI_GREEN],
            ).update_layout(**PLOTLY_THEME, xaxis_tickangle=-35)

        # ── trend ────────────────────────────────────────────────────────────
        elif intent == "trend" and metric:
            zone   = self._detect_zone(ml)
            df_tr  = loader.get_trend(metric, zone, country)
            if df_tr.empty:
                return f"Sin datos de tendencia para {metric}.", None, None
            valid_wk = [c for c in wk if c in df_tr.columns]
            df_long  = df_tr.head(8).melt(
                id_vars=["COUNTRY", "CITY", "ZONE"],
                value_vars=valid_wk, var_name="Semana", value_name="Valor"
            )
            df_long["Semana"] = df_long["Semana"].map(loader.week_label)
            fig = px.line(
                df_long, x="Semana", y="Valor", color="ZONE",
                title=f"Tendencia — {metric}", markers=True,
                labels={"Valor": metric},
            ).update_layout(**PLOTLY_THEME)
            fig.update_traces(line_width=2.5)
            df_result = df_tr

        # ── comparison wealthy vs non wealthy ────────────────────────────────
        elif intent == "comparison" and metric:
            df  = loader.get_current_week(metric, country)
            grp = df.groupby("ZONE_TYPE")["VALUE"].agg(["mean", "count"]).reset_index()
            grp.columns = ["Tipo de Zona", "Promedio", "Nº Zonas"]
            grp["Promedio"] = grp["Promedio"].round(4)
            df_result = grp
            fig = px.bar(
                grp, x="Tipo de Zona", y="Promedio", color="Tipo de Zona",
                title=f"Wealthy vs Non-Wealthy — {metric}",
                color_discrete_map={"Wealthy": RAPPI_ORANGE, "Non Wealthy": "#FFB300"},
                labels={"Promedio": metric},
                text="Promedio",
            ).update_layout(**PLOTLY_THEME)
            fig.update_traces(texttemplate="%{text:.2%}", textposition="outside")

        # ── aggregation ──────────────────────────────────────────────────────
        elif intent == "aggregation" and metric:
            df  = loader.get_current_week(metric)
            grp = df.groupby("COUNTRY")["VALUE"].mean().reset_index()
            grp.columns = ["País", "Promedio"]
            grp["Promedio"] = grp["Promedio"].round(4)
            grp = grp.sort_values("Promedio", ascending=False)
            df_result = grp
            fig = px.bar(
                grp, x="País", y="Promedio", color="Promedio",
                title=f"Promedio por País — {metric}",
                color_continuous_scale=["#FFE0D6", RAPPI_ORANGE],
                labels={"Promedio": metric},
                text="Promedio",
            ).update_layout(**PLOTLY_THEME)
            fig.update_traces(texttemplate="%{text:.2%}", textposition="outside")

        # ── growth ───────────────────────────────────────────────────────────
        elif intent == "growth":
            df_ord = loader.get_metric_df("Orders")
            if df_ord.empty:
                return "Sin datos de órdenes.", None, None
            recent   = wk[-n_top:] if len(wk) >= n_top else wk
            valid    = [c for c in recent if c in df_ord.columns]
            df_ord   = df_ord.dropna(subset=valid)
            if len(valid) >= 2:
                df_ord["growth_pct"] = (
                    (df_ord[valid[-1]] - df_ord[valid[0]]) /
                    df_ord[valid[0]].replace(0, np.nan)
                ) * 100
            else:
                return "Datos insuficientes para calcular crecimiento.", None, None
            cols = ["COUNTRY", "CITY", "ZONE", valid[0], valid[-1], "growth_pct"]
            top  = df_ord.nlargest(10, "growth_pct")[cols].rename(
                columns={valid[0]: "Inicio", valid[-1]: "Actual", "growth_pct": "Crecimiento %"}
            )
            top["Crecimiento %"] = top["Crecimiento %"].round(1)
            df_result = top
            fig = px.bar(
                top, x="ZONE", y="Crecimiento %", color="COUNTRY",
                title=f"Top Zonas por Crecimiento de Órdenes (últimas {len(valid)} semanas)",
                color_discrete_sequence=[RAPPI_ORANGE, RAPPI_ORANGE2, "#FFB300", RAPPI_GREEN, "#2196F3"],
                labels={"ZONE": "Zona"},
            ).update_layout(**PLOTLY_THEME, xaxis_tickangle=-35)

        # ── multivariate ─────────────────────────────────────────────────────
        elif intent == "multivariate":
            metrics = [m for m in loader.metric_names
                       if any(kw in ml for kw in m.lower().split() if len(kw) > 4)]
            m1 = metrics[0] if len(metrics) >= 1 else "Lead Penetration"
            m2 = metrics[1] if len(metrics) >= 2 else "Perfect Orders"
            df1 = loader.get_current_week(m1).rename(columns={"VALUE": "M1"})
            df2 = loader.get_current_week(m2).rename(columns={"VALUE": "M2"})
            mg  = df1.merge(df2, on=["COUNTRY", "CITY", "ZONE"]).dropna(subset=["M1", "M2"])
            t1, t2 = mg["M1"].median(), mg["M2"].median()
            result = mg[(mg["M1"] > t1) & (mg["M2"] < t2)][
                ["COUNTRY", "CITY", "ZONE", "M1", "M2"]
            ].rename(columns={"M1": m1, "M2": m2}).sort_values(m1, ascending=False)
            df_result = result
            fig = px.scatter(
                mg, x="M1", y="M2", hover_data=["ZONE", "COUNTRY"],
                title=f"{m1} vs {m2}",
                labels={"M1": m1, "M2": m2},
                color_discrete_sequence=[RAPPI_ORANGE],
            ).update_layout(**PLOTLY_THEME)
            fig.add_hline(y=t2, line_dash="dash", line_color="#FFB300", annotation_text="Mediana")
            fig.add_vline(x=t1, line_dash="dash", line_color="#2196F3", annotation_text="Mediana")
            fig.update_traces(marker=dict(size=8, opacity=0.7))

        # ── problems ─────────────────────────────────────────────────────────
        elif intent == "problems":
            if not latest:
                return "Sin datos suficientes.", None, None
            buckets = []
            for met in loader.metric_names:
                if met == "Orders":
                    continue
                df = loader.get_current_week(met)
                if df.empty:
                    continue
                thr = df["VALUE"].quantile(0.2)
                bad = df[df["VALUE"] <= thr].copy()
                bad["METRIC_BAD"] = met
                buckets.append(bad)
            if not buckets:
                return "Sin datos para calcular zonas problemáticas.", None, None
            df_all    = pd.concat(buckets)
            df_result = (
                df_all.groupby(["COUNTRY", "CITY", "ZONE"])
                .size().reset_index(name="Métricas Deterioradas")
                .sort_values("Métricas Deterioradas", ascending=False).head(15)
            )
            fig = px.bar(
                df_result, x="ZONE", y="Métricas Deterioradas", color="COUNTRY",
                title="Zonas con Más Métricas Deterioradas",
                color_discrete_sequence=[RAPPI_ORANGE, RAPPI_ORANGE2, "#FFB300", RAPPI_GREEN, "#2196F3"],
            ).update_layout(**PLOTLY_THEME, xaxis_tickangle=-35)

        # ── general fallback ─────────────────────────────────────────────────
        else:
            stats = loader.get_stats_summary()
            return json.dumps(stats, ensure_ascii=False, indent=2), None, None

        data_str = df_result.to_string(index=False) if df_result is not None else "Sin datos."
        return data_str, df_result if df_result is not None else None, fig

    # ── LLM ───────────────────────────────────────────────────────────────────
    def _generate_response(self, question: str, data_result: str) -> str:
        history_str = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in self.history[-6:])
        system = SYSTEM_PROMPT.format(data_context=self._data_context)
        prompt = ANALYSIS_PROMPT.format(
            history=history_str, question=question, data_result=data_result
        )
        resp = self.model.generate_content(
            f"{system}\n\n{prompt}",
            generation_config=genai.types.GenerationConfig(temperature=0.3, max_output_tokens=1024),
        )
        return resp.text

    # ── helpers ───────────────────────────────────────────────────────────────
    def _detect_metric(self, ml: str):
        keywords = {
            "lead penetration": "Lead Penetration", "lead": "Lead Penetration",
            "perfect order": "Perfect Orders",      "perfect": "Perfect Orders",
            "gross profit": "Gross Profit UE",       "margen": "Gross Profit UE",
            "pro adoption": "Pro Adoption",
            "breakeven": "% PRO Users Who Breakeven",
            "turbo": "Turbo Adoption",
            "mltv": "MLTV Top Verticals Adoption",   "verticals": "MLTV Top Verticals Adoption",
            "non-pro": "Non-Pro PTC > OP",           "ptc": "Non-Pro PTC > OP",
            "atc": "Restaurants SS > ATC CVR",
            "sst": "Restaurants SST > SS CVR",
            "retail": "Retail SST > SS CVR",
            "markdowns": "Restaurants Markdowns / GMV", "descuentos": "Restaurants Markdowns / GMV",
            "assortment": "% Restaurants Sessions With Optimal Assortment",
            "orders": "Orders", "órdenes": "Orders", "ordenes": "Orders",
        }
        for kw, m in keywords.items():
            if kw in ml:
                return m
        for m in self.loader.metric_names:
            if m.lower() in ml:
                return m
        return None

    def _detect_country(self, ml: str):
        names = {
            "AR": "argentina", "BR": "brasil", "CL": "chile",
            "CO": "colombia", "CR": "costa rica", "EC": "ecuador",
            "MX": "méxico", "PE": "perú", "UY": "uruguay",
        }
        for code, name in names.items():
            if code.lower() in ml or name in ml:
                return code
        return None

    def _detect_zone(self, ml: str):
        for zone in self.loader.df_combined["ZONE"].dropna().unique():
            if zone.lower() in ml:
                return zone
        return None
