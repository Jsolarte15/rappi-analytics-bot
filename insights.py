import json
import numpy as np
import pandas as pd
from datetime import datetime
import google.generativeai as genai

from data_loader import DataLoader


class InsightsEngine:
    def __init__(self, loader: DataLoader, api_key: str):
        self.loader   = loader
        self.api_key  = api_key
        self.wk       = loader.week_cols
        self.latest   = loader.latest_col()
        genai.configure(api_key=api_key)
        self.model    = genai.GenerativeModel("gemini-2.5-flash")

    def generate_full_report(self) -> dict:
        a = self._detect_anomalies()
        t = self._detect_trends()
        b = self._detect_benchmarking()
        c = self._detect_correlations()
        o = self._detect_opportunities()
        return {
            "generated_at":      datetime.now().strftime("%Y-%m-%d %H:%M"),
            "executive_summary": self._exec_summary(a, t, b, c, o),
            "anomalies":         a,
            "trends":            t,
            "benchmarking":      b,
            "correlations":      c,
            "opportunities":     o,
        }

    def export_markdown(self, report: dict) -> str:
        lines = [f"# 📊 Rappi Insights Report\n**Generado:** {report['generated_at']}\n",
                 "---\n## 🔑 Resumen Ejecutivo\n", report["executive_summary"]]
        sections = [
            ("🚨 Anomalías", "anomalies"),
            ("📉 Tendencias Preocupantes", "trends"),
            ("🏆 Benchmarking", "benchmarking"),
            ("🔗 Correlaciones", "correlations"),
            ("🚀 Oportunidades", "opportunities"),
        ]
        for title, key in sections:
            lines.append(f"\n---\n## {title}\n")
            for item in report.get(key, []):
                lines.append(f"### {item['title']}\n{item['description']}\n\n> 💡 {item['recommendation']}\n")
        return "\n".join(lines)

    # ── anomalías ─────────────────────────────────────────────────────────────
    def _detect_anomalies(self):
        results = []
        if len(self.wk) < 2:
            return results
        prev, lat = self.wk[-2], self.wk[-1]
        for metric in self.loader.metric_names:
            df = self.loader.get_metric_df(metric).dropna(subset=[prev, lat])
            if df.empty:
                continue
            df = df.copy()
            df["chg"] = (df[lat] - df[prev]) / df[prev].replace(0, np.nan)
            for _, row in df[df["chg"] < -0.10].nsmallest(2, "chg").iterrows():
                pct = abs(row["chg"]) * 100
                results.append({"title": f"⚠️ Deterioro: {row['ZONE']} ({row['COUNTRY']}) — {metric}",
                    "description": f"**{row['ZONE']}** cayó **{pct:.1f}%** en **{metric}** "
                                   f"({row[prev]:.4f} → {row[lat]:.4f}) semana a semana.",
                    "recommendation": f"Revisar operaciones en {row['ZONE']}. Investigar supply, cancelaciones o caída de demanda."})
            for _, row in df[df["chg"] > 0.10].nlargest(1, "chg").iterrows():
                pct = row["chg"] * 100
                results.append({"title": f"✅ Mejora: {row['ZONE']} ({row['COUNTRY']}) — {metric}",
                    "description": f"**{row['ZONE']}** mejoró **{pct:.1f}%** en **{metric}** "
                                   f"({row[prev]:.4f} → {row[lat]:.4f}).",
                    "recommendation": f"Identificar y replicar las acciones en zonas similares."})
            if len(results) >= 12:
                break
        return results[:12]

    # ── tendencias ────────────────────────────────────────────────────────────
    def _detect_trends(self):
        results = []
        if len(self.wk) < 3:
            return results
        recent = self.wk[-4:]
        for metric in self.loader.metric_names:
            df = self.loader.get_metric_df(metric).dropna(subset=recent)
            if df.empty:
                continue
            for _, row in df.iterrows():
                vals = [row[c] for c in recent if not pd.isna(row.get(c))]
                if len(vals) < 3:
                    continue
                dec = sum(1 for i in range(1, len(vals)) if vals[i] < vals[i - 1])
                if dec >= 3:
                    drop = (vals[-1] - vals[0]) / abs(vals[0]) * 100 if vals[0] else 0
                    results.append({"title": f"📉 {row['ZONE']} ({row['COUNTRY']}) — {metric}",
                        "description": f"**{dec}** semanas consecutivas en deterioro. Caída acumulada: **{drop:.1f}%**.",
                        "recommendation": f"Priorizar intervención en {row['ZONE']} antes de que el deterioro se consolide."})
            if len(results) >= 10:
                break
        return results[:10]

    # ── benchmarking ─────────────────────────────────────────────────────────
    def _detect_benchmarking(self):
        results = []
        if not self.latest:
            return results
        for metric in self.loader.metric_names[:7]:
            df = self.loader.get_metric_df(metric)
            if self.latest not in df.columns:
                continue
            df = df.dropna(subset=[self.latest, "COUNTRY", "ZONE_TYPE"])
            for country in df["COUNTRY"].unique():
                sub = df[df["COUNTRY"] == country]
                w   = sub[sub["ZONE_TYPE"] == "Wealthy"][self.latest]
                nw  = sub[sub["ZONE_TYPE"] == "Non Wealthy"][self.latest]
                if w.empty or nw.empty:
                    continue
                gap = abs(w.mean() - nw.mean()) / (w.mean() + 1e-9) * 100
                if gap > 15:
                    results.append({"title": f"🏆 Brecha {country}: {metric}",
                        "description": f"Wealthy: **{w.mean():.4f}** vs Non-Wealthy: **{nw.mean():.4f}** — brecha del **{gap:.1f}%**.",
                        "recommendation": f"Analizar si hay oportunidades de mejora en zonas Non-Wealthy de {country}."})
        return results[:8]

    # ── correlaciones ─────────────────────────────────────────────────────────
    def _detect_correlations(self):
        results = []
        if not self.latest:
            return results
        pairs = [("Lead Penetration", "Perfect Orders"),
                 ("Pro Adoption", "MLTV Top Verticals Adoption"),
                 ("Turbo Adoption", "Gross Profit UE")]
        names = self.loader.metric_names
        for m1, m2 in pairs:
            if m1 not in names or m2 not in names:
                continue
            d1 = self.loader.get_metric_df(m1).rename(columns={self.latest: "V1"})[["ZONE", "COUNTRY", "V1"]]
            d2 = self.loader.get_metric_df(m2).rename(columns={self.latest: "V2"})[["ZONE", "COUNTRY", "V2"]]
            mg = d1.merge(d2, on=["ZONE", "COUNTRY"]).dropna()
            if len(mg) < 10:
                continue
            r = mg["V1"].corr(mg["V2"])
            if abs(r) > 0.4:
                direction = "positiva" if r > 0 else "negativa"
                strength  = "fuerte" if abs(r) > 0.7 else "moderada"
                results.append({"title": f"🔗 Correlación {strength}: {m1} ↔ {m2}",
                    "description": f"r = **{r:.2f}** ({direction} {strength}) en {len(mg)} zonas.",
                    "recommendation": f"Mejorar {m1} podría impactar {'positivamente' if r>0 else 'negativamente'} {m2}. Validar causalidad."})
        return results

    # ── oportunidades ─────────────────────────────────────────────────────────
    def _detect_opportunities(self):
        results = []
        if not self.latest:
            return results
        names = self.loader.metric_names

        # Low lead + high orders
        if "Lead Penetration" in names and "Orders" in names:
            dl = self.loader.get_metric_df("Lead Penetration").rename(columns={self.latest: "LEAD"})
            do = self.loader.get_metric_df("Orders").rename(columns={self.latest: "ORD"})
            mg = dl[["ZONE", "COUNTRY", "LEAD"]].merge(do[["ZONE", "COUNTRY", "ORD"]], on=["ZONE", "COUNTRY"]).dropna()
            if not mg.empty:
                opps = mg[(mg["LEAD"] < mg["LEAD"].quantile(0.35)) & (mg["ORD"] > mg["ORD"].quantile(0.65))]
                if not opps.empty:
                    zones = ", ".join(opps.nlargest(3, "ORD")["ZONE"].tolist())
                    results.append({"title": "🚀 Alta Demanda + Baja Penetración",
                        "description": f"Zonas **{zones}** tienen alto volumen de órdenes pero baja Lead Penetration.",
                        "recommendation": "Activar campaña de prospección de nuevas tiendas en estas zonas."})

        # High pro + low perfect
        if "Pro Adoption" in names and "Perfect Orders" in names:
            dp = self.loader.get_metric_df("Pro Adoption").rename(columns={self.latest: "PRO"})
            dq = self.loader.get_metric_df("Perfect Orders").rename(columns={self.latest: "PERF"})
            mg = dp[["ZONE", "COUNTRY", "PRO"]].merge(dq[["ZONE", "COUNTRY", "PERF"]], on=["ZONE", "COUNTRY"]).dropna()
            if not mg.empty:
                risk = mg[(mg["PRO"] > mg["PRO"].quantile(0.65)) & (mg["PERF"] < mg["PERF"].quantile(0.35))]
                if not risk.empty:
                    zones = ", ".join(risk.nlargest(3, "PRO")["ZONE"].tolist())
                    results.append({"title": "⚠️ Alto Pro + Baja Calidad de Servicio",
                        "description": f"Zonas **{zones}** tienen alta adopción Pro pero bajo Perfect Order — riesgo de churn Premium.",
                        "recommendation": "Investigar causa raíz de órdenes imperfectas. Pueden ser cancelaciones, fraude o logística."})

        # Top growth
        if "Orders" in names and len(self.wk) >= 4:
            do  = self.loader.get_metric_df("Orders")
            rec = self.wk[-4:]
            val = [c for c in rec if c in do.columns]
            do  = do.dropna(subset=val)
            if len(val) >= 2:
                do = do.copy()
                do["growth"] = (do[val[-1]] - do[val[0]]) / do[val[0]].replace(0, np.nan)
                top = do.nlargest(5, "growth")
                zones = ", ".join(top["ZONE"].tolist())
                avg_g = top["growth"].mean() * 100
                results.append({"title": "📈 Zonas de Mayor Crecimiento",
                    "description": f"**{zones}** lideran el crecimiento (promedio **{avg_g:.1f}%** en 4 semanas).",
                    "recommendation": "Asegurar capacidad operacional (supply, repartidores) para no perder demanda en el pico."})
        return results

    # ── executive summary ─────────────────────────────────────────────────────
    def _exec_summary(self, a, t, b, c, o) -> str:
        total    = len(a) + len(t) + len(b) + len(c) + len(o)
        findings = []
        for cat, items in [("Anomalía", a), ("Tendencia", t), ("Benchmark", b),
                           ("Correlación", c), ("Oportunidad", o)]:
            for item in items[:2]:
                findings.append(f"[{cat}] {item['title']}: {item['description'][:100]}...")
        prompt = f"""
Eres analista senior de Rappi. Con base en {total} hallazgos:

{chr(10).join(findings)}

Redacta un resumen ejecutivo en español (máx 200 palabras) con:
1. Situación general del negocio
2. Top 3-5 hallazgos críticos
3. Acciones prioritarias

Usa lenguaje ejecutivo, claro. Usa markdown con bullets y negritas.
"""
        try:
            r = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(temperature=0.3, max_output_tokens=512),
            )
            return r.text
        except Exception:
            return f"Se encontraron **{total} hallazgos**. Revisa las secciones a continuación."
