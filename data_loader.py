import pandas as pd
import numpy as np
import io


# Canonical week columns as they appear in RAW_INPUT_METRICS
WEEK_COLS_METRICS = ["L8W_ROLL", "L7W_ROLL", "L6W_ROLL", "L5W_ROLL",
                     "L4W_ROLL", "L3W_ROLL", "L2W_ROLL", "L1W_ROLL", "L0W_ROLL"]

# Week columns as they appear in RAW_ORDERS
WEEK_COLS_ORDERS  = ["L8W", "L7W", "L6W", "L5W", "L4W", "L3W", "L2W", "L1W", "L0W"]

WEEK_LABELS = {
    "L8W_ROLL": "Hace 8 sem", "L7W_ROLL": "Hace 7 sem",
    "L6W_ROLL": "Hace 6 sem", "L5W_ROLL": "Hace 5 sem",
    "L4W_ROLL": "Hace 4 sem", "L3W_ROLL": "Hace 3 sem",
    "L2W_ROLL": "Hace 2 sem", "L1W_ROLL": "Hace 1 sem",
    "L0W_ROLL": "Semana actual",
    # orders aliases
    "L8W": "Hace 8 sem", "L7W": "Hace 7 sem",
    "L6W": "Hace 6 sem", "L5W": "Hace 5 sem",
    "L4W": "Hace 4 sem", "L3W": "Hace 3 sem",
    "L2W": "Hace 2 sem", "L1W": "Hace 1 sem",
    "L0W": "Semana actual",
}

METRIC_DESCRIPTIONS = {
    "% PRO Users Who Breakeven": "Usuarios Pro cuyo valor cubre el costo de membresía / Total Pro",
    "% Restaurants Sessions With Optimal Assortment": "Sesiones con ≥40 restaurantes / Total sesiones",
    "Gross Profit UE": "Margen bruto / Total órdenes",
    "Lead Penetration": "Tiendas habilitadas / (Prospectos + Habilitadas + Salidas)",
    "MLTV Top Verticals Adoption": "Usuarios multi-vertical / Total usuarios",
    "Non-Pro PTC > OP": "Conversión No-Pro de Proceed to Checkout a Order Placed",
    "Perfect Orders": "Órdenes sin cancelaciones ni defectos / Total órdenes",
    "Pro Adoption": "Usuarios Pro / Total usuarios",
    "Restaurants Markdowns / GMV": "Descuentos restaurantes / GMV restaurantes",
    "Restaurants SS > ATC CVR": "Conversión Select Store → Add to Cart en restaurantes",
    "Restaurants SST > SS CVR": "Usuarios que seleccionan tienda tras elegir categoría restaurante",
    "Retail SST > SS CVR": "Usuarios que seleccionan tienda tras elegir Supermercados",
    "Turbo Adoption": "Usuarios Turbo / Usuarios con Turbo disponible",
    "Orders": "Número de órdenes",
}


class DataLoader:
    """
    Loads the single Rappi Excel file with sheets:
      - RAW_INPUT_METRICS  (metrics, week cols = L8W_ROLL … L0W_ROLL)
      - RAW_ORDERS         (orders,  week cols = L8W … L0W)
    Normalises everything into a single tidy DataFrame for analysis.
    """

    def __init__(self, excel_file):
        self._load_excel(excel_file)
        self._normalise()

    # ── load ──────────────────────────────────────────────────────────────────
    def _load_excel(self, f):
        if hasattr(f, "read"):
            content = f.read()
            f.seek(0)
            buf = io.BytesIO(content)
        else:
            buf = f

        sheets = pd.read_excel(buf, sheet_name=None)

        # Normalise sheet names to uppercase for robust matching
        sheets_upper = {k.upper(): v for k, v in sheets.items()}

        metrics_key = next((k for k in sheets_upper if "INPUT" in k or "METRIC" in k), None)
        orders_key  = next((k for k in sheets_upper if "ORDER" in k), None)

        if not metrics_key:
            raise ValueError("No se encontró la hoja de métricas en el Excel.")
        if not orders_key:
            raise ValueError("No se encontró la hoja de órdenes en el Excel.")

        self.df_metrics = sheets_upper[metrics_key].copy()
        self.df_orders  = sheets_upper[orders_key].copy()

    # ── normalise ─────────────────────────────────────────────────────────────
    def _normalise(self):
        # --- Metrics sheet ---
        dm = self.df_metrics
        dm.columns = [c.strip() for c in dm.columns]
        # rename _ROLL week cols to canonical names used internally
        self.week_cols = [c for c in WEEK_COLS_METRICS if c in dm.columns]
        for c in self.week_cols:
            dm[c] = pd.to_numeric(dm[c], errors="coerce")
        for col in ["COUNTRY", "CITY", "ZONE", "METRIC"]:
            if col not in dm.columns:
                dm[col] = "N/A"
        if "ZONE_TYPE" not in dm.columns:
            dm["ZONE_TYPE"] = "Unknown"
        if "ZONE_PRIORITIZATION" not in dm.columns:
            dm["ZONE_PRIORITIZATION"] = "Unknown"
        dm["COUNTRY"] = dm["COUNTRY"].astype(str).str.strip().str.upper()
        dm["METRIC"]  = dm["METRIC"].astype(str).str.strip()

        # --- Orders sheet ---
        do = self.df_orders
        do.columns = [c.strip() for c in do.columns]
        self.order_week_cols = [c for c in WEEK_COLS_ORDERS if c in do.columns]
        # Rename orders week cols to _ROLL so they match metrics canonical form
        rename_map = {s: s + "_ROLL" for s in self.order_week_cols}
        do.rename(columns=rename_map, inplace=True)
        self.order_week_cols_norm = [rename_map[c] for c in self.order_week_cols]
        for c in self.order_week_cols_norm:
            do[c] = pd.to_numeric(do[c], errors="coerce")
        if "ZONE_TYPE" not in do.columns:
            do["ZONE_TYPE"] = "N/A"
        if "ZONE_PRIORITIZATION" not in do.columns:
            do["ZONE_PRIORITIZATION"] = "N/A"
        if "METRIC" not in do.columns:
            do["METRIC"] = "Orders"
        do["COUNTRY"] = do["COUNTRY"].astype(str).str.strip().str.upper()

        # --- Combine ---
        # Align columns before concat
        all_week = list(dict.fromkeys(self.week_cols + self.order_week_cols_norm))
        for c in all_week:
            if c not in dm.columns:
                dm[c] = np.nan
            if c not in do.columns:
                do[c] = np.nan

        self.df_combined = pd.concat([dm, do], ignore_index=True)
        self.week_cols   = all_week  # unified

    # ── properties ────────────────────────────────────────────────────────────
    @property
    def n_zones(self):    return self.df_combined["ZONE"].nunique()
    @property
    def n_countries(self): return self.df_combined["COUNTRY"].nunique()
    @property
    def n_metrics(self):  return self.df_combined["METRIC"].nunique()
    @property
    def countries(self):  return sorted(self.df_combined["COUNTRY"].dropna().unique())
    @property
    def metric_names(self): return sorted(self.df_combined["METRIC"].dropna().unique())

    # ── helpers ───────────────────────────────────────────────────────────────
    def latest_col(self):
        return self.week_cols[-1] if self.week_cols else None

    def get_metric_df(self, metric: str) -> pd.DataFrame:
        return self.df_combined[
            self.df_combined["METRIC"].str.lower() == metric.lower()
        ].copy()

    def get_current_week(self, metric: str, country: str = None) -> pd.DataFrame:
        df  = self.get_metric_df(metric)
        lat = self.latest_col()
        if country:
            df = df[df["COUNTRY"] == country.upper()]
        if lat:
            out = df[["COUNTRY", "CITY", "ZONE", "ZONE_TYPE", "ZONE_PRIORITIZATION", lat]].rename(
                columns={lat: "VALUE"}
            ).dropna(subset=["VALUE"])
            return out
        return df

    def get_trend(self, metric: str, zone: str = None, country: str = None) -> pd.DataFrame:
        df = self.get_metric_df(metric)
        if zone:
            df = df[df["ZONE"].str.lower().str.contains(zone.lower(), na=False)]
        if country:
            df = df[df["COUNTRY"] == country.upper()]
        valid_week = [c for c in self.week_cols if c in df.columns]
        return df[["COUNTRY", "CITY", "ZONE"] + valid_week].dropna(subset=valid_week, how="all")

    def get_stats_summary(self) -> dict:
        lat  = self.latest_col()
        rows = []
        for metric in self.metric_names:
            df   = self.get_metric_df(metric)
            vals = df[lat].dropna() if (lat and lat in df.columns) else pd.Series(dtype=float)
            if len(vals):
                rows.append({
                    "metric": metric,
                    "mean": round(float(vals.mean()), 4),
                    "min":  round(float(vals.min()),  4),
                    "max":  round(float(vals.max()),  4),
                    "zones_count": int(len(vals)),
                })
        return {
            "countries": list(self.countries),
            "n_zones": self.n_zones,
            "n_metrics": self.n_metrics,
            "week_cols": self.week_cols,
            "latest_week": lat,
            "metrics_summary": rows,
        }

    def week_label(self, col: str) -> str:
        return WEEK_LABELS.get(col, col)
