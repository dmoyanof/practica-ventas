"""
Tablero ejecutivo de ventas 2025 (Streamlit).

Ejecutar localmente:
    streamlit run app.py

Lee ventas_limpias.csv (generado por limpieza.py) y responde las preguntas
clave de la junta: cuánto vendimos, de dónde viene el ingreso, cómo va la
tendencia, dónde están las caídas y qué ventas son atípicas.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ------------------------------------------------------------------ config
st.set_page_config(
    page_title="Ventas 2025 · Tablero ejecutivo",
    page_icon="📊",
    layout="wide",
)

RUTA_DATOS = Path(__file__).parent / "ventas_limpias.csv"

MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
         "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
MESES_LARGOS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
                "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# Paleta categórica validada (orden fijo: el color sigue a la categoría)
COLORES_CAT = {
    "Electrónica": "#257de0",
    "Hogar": "#f47230",
    "Ropa": "#00b894",
    "Deportes": "#f2a600",
}
ORDEN_CAT = list(COLORES_CAT)
AZUL = "#257de0"
AZUL_CLARO = "#cfe1f7"
ROJO = "#d64545"
GRIS = "#a3a3a3"
GRIS_CLARO = "#d9d9d9"
TEXTO = "#191919"
TEXTO_2 = "#666666"
REJILLA = "#ececec"

st.markdown(
    f"""
    <style>
      .block-container {{ padding-top: 2.2rem; max-width: 1400px; }}
      h1 {{ font-weight: 800; letter-spacing: -0.02em; margin-bottom: 0; }}
      .subtitulo {{ color: {TEXTO_2}; font-size: 0.95rem; margin: 0.2rem 0 1.4rem 0; }}
      .seccion {{ font-size: 1.15rem; font-weight: 700; color: {TEXTO};
                  margin: 1.6rem 0 0.6rem 0; }}
      .insight {{ background: #f5f8fd; border-left: 4px solid {AZUL};
                  border-radius: 8px; padding: 0.9rem 1.1rem; height: 100%;
                  color: {TEXTO}; font-size: 0.93rem; line-height: 1.45; }}
      .insight .pregunta {{ font-size: 0.78rem; font-weight: 700; color: {AZUL};
                            text-transform: uppercase; letter-spacing: 0.04em;
                            margin-bottom: 0.35rem; }}
      .insight.alerta {{ border-left-color: {ROJO}; background: #fdf5f5; }}
      .insight.alerta .pregunta {{ color: {ROJO}; }}
      div[data-testid="stMetricValue"] {{ font-weight: 700; }}
      .stTabs [data-baseweb="tab"] {{ font-weight: 600; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------ formato
def fmt_cop(v: float, decimales: int = 0) -> str:
    """$1.234 M (formato colombiano, en millones)."""
    s = f"{abs(v) / 1e6:,.{decimales}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    return f"{'-' if v < 0 else ''}${s} M"


def fmt_pesos(v: float) -> str:
    return f"${v:,.0f}".replace(",", ".")


def fmt_int(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def fmt_pct(v: float, signo: bool = False, decimales: int = 1) -> str:
    s = f"{v * 100:+.{decimales}f}" if signo else f"{v * 100:.{decimales}f}"
    return s.replace(".", ",") + "%"


def estilo(fig: go.Figure, alto: int = 380) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=alto,
        margin=dict(l=8, r=8, t=72, b=8),
        font=dict(family="Inter, -apple-system, Segoe UI, Roboto, sans-serif",
                  color=TEXTO_2, size=13),
        separators=",.",
        hoverlabel=dict(bgcolor="white", font_size=13, font_color=TEXTO,
                        bordercolor=REJILLA),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
        title=dict(font=dict(size=15, color=TEXTO), x=0, xanchor="left",
                   yref="container", y=1, yanchor="top", pad=dict(t=10)),
    )
    fig.update_xaxes(showgrid=False, linecolor=REJILLA, title_text="")
    fig.update_yaxes(gridcolor=REJILLA, zeroline=False, title_text="")
    return fig


def eje_cop(fig: go.Figure, maximo: float, eje: str = "y", holgura: float = 1.08) -> go.Figure:
    """Ejes monetarios con etiquetas en millones de pesos ($200 M) en lugar de 200M/0,2B."""
    tope = max(maximo, 1) * holgura
    bruto = tope / 5
    mag = 10 ** np.floor(np.log10(bruto))
    paso = mag * min(m for m in (1, 2, 2.5, 5, 10) if m * mag >= bruto)
    valores = np.arange(0, tope + 1, paso)
    dec = 0 if paso >= 1e6 else (1 if paso >= 1e5 else 2)
    eje_cfg = dict(range=[0, tope], tickvals=valores,
                   ticktext=["$0"] + [fmt_cop(v, dec) for v in valores[1:]])
    (fig.update_yaxes if eje == "y" else fig.update_xaxes)(**eje_cfg)
    return fig


def tarjeta(pregunta: str, cuerpo: str, alerta: bool = False) -> None:
    clase = "insight alerta" if alerta else "insight"
    st.markdown(f"<div class='{clase}'><div class='pregunta'>{pregunta}</div>{cuerpo}</div>",
                unsafe_allow_html=True)


# ------------------------------------------------------------------ datos
@st.cache_data
def cargar() -> pd.DataFrame:
    df = pd.read_csv(RUTA_DATOS, parse_dates=["fecha"])
    df["ingreso_bruto"] = df["cantidad"] * df["precio_unitario"]
    df["margen"] = df["ingreso_neto"] / df["ingreso_bruto"]
    df["mes"] = df["fecha"].dt.month
    return df


def marcar_atipicas(df: pd.DataFrame, por_categoria: bool) -> pd.DataFrame:
    """Regla IQR (Tukey): atípica si ingreso_neto < Q1-1.5·IQR o > Q3+1.5·IQR."""
    if por_categoria:
        g = df.groupby("categoria")["ingreso_neto"]
        q1, q3 = g.transform(lambda s: s.quantile(0.25)), g.transform(lambda s: s.quantile(0.75))
    else:
        q1 = pd.Series(df["ingreso_neto"].quantile(0.25), index=df.index)
        q3 = pd.Series(df["ingreso_neto"].quantile(0.75), index=df.index)
    iqr = q3 - q1
    out = df.assign(limite_inferior=(q1 - 1.5 * iqr).round(0),
                    limite_superior=(q3 + 1.5 * iqr).round(0))
    out["tipo"] = np.select(
        [out["ingreso_neto"] > out["limite_superior"], out["ingreso_neto"] < out["limite_inferior"]],
        ["Alta", "Baja"], default="")
    out["atipica"] = out["tipo"] != ""
    return out


def mayor_caida(df: pd.DataFrame) -> dict | None:
    mensual = df.groupby("mes")["ingreso_neto"].sum().sort_index()
    if len(mensual) < 2:
        return None
    var = mensual.pct_change()
    mes = int(var.idxmin())
    if var[mes] >= 0:
        return None
    previo = int(mensual.index[mensual.index.get_loc(mes) - 1])
    cambio = (df[df["mes"] == mes].groupby("ciudad")["ingreso_neto"].sum()
              .sub(df[df["mes"] == previo].groupby("ciudad")["ingreso_neto"].sum(), fill_value=0)
              .sort_values())
    monto = mensual[mes] - mensual[previo]
    return dict(mes=mes, previo=previo, var=var[mes], monto=monto,
                ciudad=cambio.index[0], ciudad_monto=cambio.iloc[0],
                ciudad_peso=cambio.iloc[0] / monto if monto else 0, cambio=cambio)


# ------------------------------------------------------------------ filtros
df_total = cargar()
fmin, fmax = df_total["fecha"].min().date(), df_total["fecha"].max().date()
ciudades_todas = sorted(df_total["ciudad"].unique(), key=lambda c: (c == "Desconocida", c))

with st.sidebar:
    st.markdown("### Filtros")
    rango = st.date_input("Periodo", (fmin, fmax), min_value=fmin, max_value=fmax,
                          format="DD/MM/YYYY")
    categorias = st.multiselect("Categorías", ORDEN_CAT, default=ORDEN_CAT)
    ciudades = st.multiselect("Ciudades", ciudades_todas, default=ciudades_todas)
    st.divider()
    st.caption("**Ingreso neto** = cantidad × precio unitario − costo de envío. "
               "Cifras en pesos colombianos (COP).")
    st.caption("**Desconocida**: ventas registradas sin ciudad en el sistema de origen.")

# Mientras el usuario elige el rango, date_input devuelve solo la fecha inicial.
rango = tuple(rango) if isinstance(rango, (list, tuple)) else (rango,)
inicio = rango[0] if rango else fmin
fin = rango[1] if len(rango) > 1 else fmax
df = df_total[
    df_total["fecha"].dt.date.between(inicio, fin)
    & df_total["categoria"].isin(categorias)
    & df_total["ciudad"].isin(ciudades)
]

# ------------------------------------------------------------------ encabezado
st.title("Ventas 2025 · Tablero ejecutivo")
periodo_txt = (f"{inicio.day} {MESES[inicio.month - 1].lower()} – "
               f"{fin.day} {MESES[fin.month - 1].lower()} {fin.year}")
st.markdown(f"<p class='subtitulo'>{periodo_txt} · {fmt_int(len(df))} ventas · "
            f"{len(categorias)} categorías · {len(ciudades)} ciudades</p>",
            unsafe_allow_html=True)

if df.empty:
    st.warning("No hay ventas con los filtros seleccionados. Ajusta los filtros de la izquierda.")
    st.stop()

mensual = df.groupby("mes")["ingreso_neto"].sum().sort_index()
total = df["ingreso_neto"].sum()
caida = mayor_caida(df)
atipicas = marcar_atipicas(df, por_categoria=True)

# ------------------------------------------------------------------ KPIs
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Ingreso neto", fmt_cop(total), border=True,
          help="Suma del ingreso neto en el periodo y filtros seleccionados.")
k2.metric("Ventas", fmt_int(len(df)), border=True, help="Número de transacciones.")
k3.metric("Ticket promedio", fmt_cop(total / len(df), decimales=2), border=True,
          help="Ingreso neto promedio por venta.")
k4.metric("Unidades vendidas", fmt_int(df["cantidad"].sum()), border=True)
if len(mensual) >= 2:
    ult, ant = mensual.index[-1], mensual.index[-2]
    k5.metric(f"Último mes ({MESES[ult - 1]})", fmt_cop(mensual[ult]),
              delta=f"{fmt_pct(mensual[ult] / mensual[ant] - 1, signo=True)} vs {MESES[ant - 1]}",
              border=True)
else:
    k5.metric("Meses en el periodo", len(mensual), border=True)

# ------------------------------------------------------------------ respuestas clave
st.markdown("<div class='seccion'>Respuestas clave</div>", unsafe_allow_html=True)

por_cat = df.groupby("categoria")["ingreso_neto"].sum().sort_values(ascending=False)
por_ciudad = df.groupby("ciudad")["ingreso_neto"].sum().sort_values(ascending=False)
top_prod = df.groupby("producto")["ingreso_neto"].sum().sort_values(ascending=False)
ciudades_reales = por_ciudad.drop("Desconocida", errors="ignore")
pct_sin_ciudad = (df["ciudad"] == "Desconocida").mean()

c1, c2, c3, c4 = st.columns(4)
with c1:
    tarjeta("¿De dónde viene el ingreso?",
            f"<b>{por_cat.index[0]}</b> aporta <b>{fmt_pct(por_cat.iloc[0] / total, decimales=0)}</b> "
            f"del ingreso neto ({fmt_cop(por_cat.iloc[0])}). Los productos más rentables son "
            f"<b>{', '.join(top_prod.index[:3])}</b>.")
with c2:
    if not ciudades_reales.empty:
        cuerpo = (f"<b>{ciudades_reales.index[0]}</b> lidera con {fmt_cop(ciudades_reales.iloc[0])} "
                  f"({fmt_pct(ciudades_reales.iloc[0] / total, decimales=0)} del total)")
        if len(ciudades_reales) > 1:
            brecha = ciudades_reales.iloc[0] / ciudades_reales.iloc[-1] - 1
            cuerpo += (f"; <b>{ciudades_reales.index[-1]}</b> es la más baja, "
                       f"{fmt_pct(brecha, decimales=0)} por debajo del líder.")
        else:
            cuerpo += "."
    else:
        cuerpo = "Solo hay ventas sin ciudad registrada con estos filtros."
    tarjeta("¿Dónde vendemos más?", cuerpo)
with c3:
    if len(mensual) >= 2:
        mejor, peor = mensual.idxmax(), mensual.idxmin()
        cuerpo = (f"Mejor mes: <b>{MESES_LARGOS[mejor - 1]}</b> ({fmt_cop(mensual[mejor])}). "
                  f"Mes más débil: <b>{MESES_LARGOS[peor - 1]}</b> ({fmt_cop(mensual[peor])}).")
        if caida:
            cuerpo += (f" La caída más fuerte fue de {MESES_LARGOS[caida['previo'] - 1]} a "
                       f"<b>{MESES_LARGOS[caida['mes'] - 1]}</b> ({fmt_pct(caida['var'], signo=True)}).")
    else:
        cuerpo = "Selecciona al menos dos meses para ver la tendencia."
    tarjeta("¿Cómo va la tendencia?", cuerpo)
with c4:
    n_atip = int(atipicas["atipica"].sum())
    cuerpo = (f"El ingreso depende en <b>{fmt_pct(por_cat.iloc[0] / total, decimales=0)}</b> de una sola "
              f"categoría. Hay <b>{n_atip}</b> ventas atípicas para revisar y "
              f"<b>{fmt_pct(pct_sin_ciudad)}</b> de las ventas no tienen ciudad registrada.")
    tarjeta("¿Qué riesgos vemos?", cuerpo, alerta=True)

# ------------------------------------------------------------------ pestañas
st.markdown("<div class='seccion'>Detalle</div>", unsafe_allow_html=True)
tab_tend, tab_cat, tab_ciu, tab_atip, tab_datos = st.tabs(
    ["Tendencia mensual", "Categorías y productos", "Ciudades", "Ventas atípicas", "Datos"])

# ---- Tendencia
with tab_tend:
    vista = st.segmented_control("Ver", ["Total", "Por categoría"], default="Total",
                                 label_visibility="collapsed")
    x_meses = [MESES[m - 1] for m in mensual.index]

    if vista == "Por categoría":
        piv = (df.pivot_table(index="mes", columns="categoria", values="ingreso_neto",
                              aggfunc="sum", fill_value=0).reindex(mensual.index, fill_value=0))
        fig = go.Figure()
        for cat in [c for c in ORDEN_CAT if c in piv.columns]:
            fig.add_scatter(
                x=x_meses, y=piv[cat], name=cat, mode="lines+markers",
                line=dict(color=COLORES_CAT[cat], width=2.5), marker=dict(size=8),
                hovertemplate=f"<b>{cat}</b><br>%{{x}}: $%{{y:,.0f}}<extra></extra>")
        fig.update_layout(title="Ingreso neto mensual por categoría", hovermode="x unified")
    else:
        fig = go.Figure()
        fig.add_scatter(
            x=x_meses, y=mensual.values, name="Ingreso neto", mode="lines+markers",
            line=dict(color=AZUL, width=2.5), marker=dict(size=8),
            fill="tozeroy", fillcolor="rgba(37,125,224,0.08)",
            hovertemplate="%{x}: <b>$%{y:,.0f}</b><extra></extra>")
        promedio = mensual.mean()
        fig.add_hline(y=promedio, line=dict(color=GRIS, dash="dot", width=1),
                      annotation_text=f"Promedio {fmt_cop(promedio)}",
                      annotation_position="top left", annotation_font_color=TEXTO_2)
        if caida:
            fig.add_annotation(
                x=MESES[caida["mes"] - 1], y=mensual[caida["mes"]],
                text=f"Mayor caída: {fmt_pct(caida['var'], signo=True)}",
                showarrow=True, arrowhead=0, arrowcolor=ROJO, ay=45,
                font=dict(color=ROJO, size=12), bgcolor="white")
        fig.update_layout(title="Ingreso neto mensual", showlegend=False)
    tope = piv.values.max() if vista == "Por categoría" else mensual.max()
    st.plotly_chart(eje_cop(estilo(fig, 440), tope, "y", 1.12))

    col_a, col_b = st.columns([3, 2])
    with col_a:
        var = mensual.pct_change().dropna()
        if not var.empty:
            fig_v = go.Figure(go.Bar(
                x=[MESES[m - 1] for m in var.index], y=var.values,
                marker_color=[AZUL if v >= 0 else ROJO for v in var.values],
                text=[fmt_pct(v, signo=True, decimales=0) for v in var.values],
                textposition="outside", cliponaxis=False,
                hovertemplate="%{x}: %{y:+.1%} vs mes anterior<extra></extra>"))
            fig_v.update_layout(title="Variación frente al mes anterior")
            fig_v.update_yaxes(tickformat="+.0%")
            st.plotly_chart(estilo(fig_v, 320))
    with col_b:
        if caida:
            st.markdown(f"**¿Qué pasó en {MESES_LARGOS[caida['mes'] - 1]}?**")
            st.markdown(
                f"El ingreso cayó **{fmt_cop(-caida['monto'])}** "
                f"({fmt_pct(caida['var'], signo=True)}) frente a {MESES_LARGOS[caida['previo'] - 1]}. "
                f"**{caida['ciudad']}** explica el **{fmt_pct(caida['ciudad_peso'], decimales=0)}** de la caída.")
            tabla = caida["cambio"].rename("Cambio").to_frame()
            tabla["Cambio"] = tabla["Cambio"].map(fmt_cop)
            st.dataframe(tabla, width="stretch")
        else:
            st.info("No hay caídas mes a mes en el periodo seleccionado.")

# ---- Categorías y productos
with tab_cat:
    col_a, col_b = st.columns(2)
    with col_a:
        datos = por_cat.reindex([c for c in ORDEN_CAT if c in por_cat.index]).sort_values()
        fig = go.Figure(go.Bar(
            x=datos.values, y=datos.index, orientation="h",
            marker_color=[COLORES_CAT[c] for c in datos.index],
            text=[f"{fmt_cop(v)} · {fmt_pct(v / total, decimales=0)}" for v in datos.values],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{y}: $%{x:,.0f}<extra></extra>"))
        fig.update_layout(title="Ingreso neto por categoría", showlegend=False)
        fig.update_xaxes(showgrid=True, gridcolor=REJILLA)
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(eje_cop(estilo(fig, 340), datos.max(), "x", 1.4))
    with col_b:
        envio = (1 - df.groupby("categoria")["margen"].mean()).reindex(datos.index)
        fig = go.Figure(go.Bar(
            x=envio.values, y=envio.index, orientation="h",
            marker_color=[COLORES_CAT[c] for c in envio.index],
            text=[fmt_pct(v) for v in envio.values], textposition="outside", cliponaxis=False,
            hovertemplate="%{y}: el envío consume %{x:.2%} de cada venta<extra></extra>"))
        fig.update_layout(title="Costo de envío sobre el valor de la venta (menor es mejor)",
                          showlegend=False)
        fig.update_xaxes(tickformat=".0%", showgrid=True, gridcolor=REJILLA,
                         range=[0, envio.max() * 1.25])
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(estilo(fig, 340))
    st.caption("Margen promedio = ingreso neto ÷ ingreso bruto. Como no se registra el costo del "
               "producto, el margen solo refleja cuánto se pierde en envío.")

    prod = (df.groupby(["producto", "categoria"])
            .agg(ingreso_neto=("ingreso_neto", "sum"), ventas=("id_venta", "count"),
                 unidades=("cantidad", "sum"))
            .reset_index().sort_values("ingreso_neto", ascending=False))
    top10 = prod.head(10).iloc[::-1]
    fig = px.bar(top10, x="ingreso_neto", y="producto", color="categoria", orientation="h",
                 color_discrete_map=COLORES_CAT, category_orders={"categoria": ORDEN_CAT},
                 custom_data=["ventas", "unidades", "categoria"])
    fig.update_traces(
        hovertemplate="<b>%{y}</b> (%{customdata[2]})<br>Ingreso neto: $%{x:,.0f}"
                      "<br>Ventas: %{customdata[0]} · Unidades: %{customdata[1]}<extra></extra>")
    fig.update_layout(title="Top 10 productos por ingreso neto")
    fig.update_xaxes(showgrid=True, gridcolor=REJILLA)
    fig.update_yaxes(showgrid=False, categoryorder="array", categoryarray=top10["producto"])
    st.plotly_chart(eje_cop(estilo(fig, 440), top10["ingreso_neto"].max(), "x", 1.05))

    tabla = prod.assign(ticket=(prod["ingreso_neto"] / prod["ventas"]).round(0))
    st.dataframe(
        tabla.rename(columns={"producto": "Producto", "categoria": "Categoría",
                              "ingreso_neto": "Ingreso neto (COP)", "ventas": "Ventas",
                              "unidades": "Unidades", "ticket": "Ticket promedio (COP)"}),
        width="stretch", hide_index=True,
        column_config={
            "Ingreso neto (COP)": st.column_config.NumberColumn(format="localized"),
            "Ticket promedio (COP)": st.column_config.NumberColumn(format="localized"),
        })

# ---- Ciudades
with tab_ciu:
    col_a, col_b = st.columns(2)
    with col_a:
        datos = por_ciudad.sort_values()
        fig = go.Figure(go.Bar(
            x=datos.values, y=datos.index, orientation="h",
            marker_color=[GRIS if c == "Desconocida" else AZUL for c in datos.index],
            text=[f"{fmt_cop(v)} · {fmt_pct(v / total, decimales=0)}" for v in datos.values],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{y}: $%{x:,.0f}<extra></extra>"))
        fig.update_layout(title="Ingreso neto por ciudad", showlegend=False)
        fig.update_xaxes(showgrid=True, gridcolor=REJILLA)
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(eje_cop(estilo(fig, 360), datos.max(), "x", 1.45))
    with col_b:
        mix = (df.groupby(["ciudad", "categoria"])["ingreso_neto"].sum()
               .groupby(level=0).transform(lambda s: s / s.sum()).reset_index(name="participacion"))
        fig = px.bar(mix, x="participacion", y="ciudad", color="categoria", orientation="h",
                     color_discrete_map=COLORES_CAT,
                     category_orders={"categoria": ORDEN_CAT, "ciudad": list(datos.index[::-1])})
        fig.update_traces(marker_line_color="white", marker_line_width=2,
                          hovertemplate="%{y} · %{fullData.name}: %{x:.1%}<extra></extra>")
        fig.update_layout(title="Mezcla de categorías por ciudad", barmode="stack")
        fig.update_xaxes(tickformat=".0%")
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(estilo(fig, 360))

    calor = (df.pivot_table(index="ciudad", columns="mes", values="ingreso_neto",
                            aggfunc="sum", fill_value=0)
             .reindex(index=list(datos.index[::-1])))
    fig = go.Figure(go.Heatmap(
        z=calor.values / 1e6, x=[MESES[m - 1] for m in calor.columns], y=calor.index,
        colorscale=[[0, "#f2f7fd"], [1, "#0b4a94"]], xgap=2, ygap=2,
        text=[[fmt_cop(v) for v in fila] for fila in calor.values], texttemplate="%{text}",
        textfont=dict(size=11),
        hovertemplate="%{y} · %{x}: $%{z:,.1f} M<extra></extra>",
        colorbar=dict(title="M COP", thickness=12)))
    fig.update_layout(title="Ingreso neto por ciudad y mes")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    st.plotly_chart(estilo(fig, 340))

# ---- Ventas atípicas
with tab_atip:
    metodo = st.segmented_control(
        "Comparar cada venta contra", ["Su propia categoría", "Todas las ventas"],
        default="Su propia categoría",
        help="Por categoría compara una venta solo con ventas del mismo tipo (recomendado). "
             "Con todas las ventas, los productos caros aparecen siempre como atípicos.")
    atip = marcar_atipicas(df, por_categoria=(metodo != "Todas las ventas"))
    solo = atip[atip["atipica"]].sort_values("ingreso_neto", ascending=False)

    m1, m2, m3 = st.columns(3)
    m1.metric("Ventas atípicas", fmt_int(len(solo)), border=True)
    m2.metric("% de las ventas", fmt_pct(len(solo) / len(atip)), border=True)
    m3.metric("Ingreso en ventas atípicas", fmt_cop(solo["ingreso_neto"].sum()), border=True)

    normales = atip[~atip["atipica"]]
    fig = go.Figure()
    fig.add_scatter(x=normales["fecha"], y=normales["ingreso_neto"], mode="markers",
                    name="Normal", marker=dict(color=GRIS_CLARO, size=6),
                    hovertemplate="%{x|%d/%m/%Y}: $%{y:,.0f}<extra>Normal</extra>")
    for cat in ORDEN_CAT:
        d = solo[solo["categoria"] == cat]
        if d.empty:
            continue
        fig.add_scatter(
            x=d["fecha"], y=d["ingreso_neto"], mode="markers", name=f"Atípica · {cat}",
            marker=dict(color=COLORES_CAT[cat], size=10, line=dict(color="white", width=1.5)),
            customdata=d[["producto", "ciudad", "cantidad"]],
            hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}<br>%{x|%d/%m/%Y}"
                          "<br>Ingreso neto: $%{y:,.0f}<br>Cantidad: %{customdata[2]}<extra></extra>")
    fig.update_layout(title="Cada punto es una venta (atípicas resaltadas)")
    inicios_mes = pd.date_range(atip["fecha"].min().replace(day=1), atip["fecha"].max(), freq="MS")
    fig.update_xaxes(tickvals=inicios_mes,
                     ticktext=[f"{MESES[d.month - 1]} {d.year}" for d in inicios_mes])
    st.plotly_chart(eje_cop(estilo(fig, 440), atip["ingreso_neto"].max(), "y", 1.05))

    st.caption("Regla IQR: una venta es atípica si su ingreso neto queda fuera de "
               "[Q1 − 1,5·IQR, Q3 + 1,5·IQR].")
    cols = ["id_venta", "fecha", "producto", "categoria", "ciudad", "cantidad",
            "precio_unitario", "ingreso_neto", "tipo", "limite_superior"]
    st.dataframe(
        solo[cols].astype({"id_venta": str}), width="stretch", hide_index=True,
        column_config={
            "id_venta": st.column_config.TextColumn("ID venta"),
            "fecha": st.column_config.DateColumn("Fecha", format="DD/MM/YYYY"),
            "producto": "Producto", "categoria": "Categoría", "ciudad": "Ciudad",
            "cantidad": "Cantidad", "tipo": "Tipo",
            "precio_unitario": st.column_config.NumberColumn("Precio unitario (COP)", format="localized"),
            "ingreso_neto": st.column_config.NumberColumn("Ingreso neto (COP)", format="localized"),
            "limite_superior": st.column_config.NumberColumn("Límite superior (COP)", format="localized"),
        })
    st.download_button("Descargar ventas atípicas (CSV)",
                       solo[cols].to_csv(index=False).encode("utf-8"),
                       file_name="ventas_atipicas.csv", mime="text/csv")

# ---- Datos
with tab_datos:
    st.markdown(f"**{fmt_int(len(df))} ventas** con los filtros actuales.")
    st.dataframe(
        df.drop(columns=["mes"]), width="stretch", hide_index=True,
        column_config={
            "fecha": st.column_config.DateColumn("fecha", format="DD/MM/YYYY"),
            "precio_unitario": st.column_config.NumberColumn(format="localized"),
            "costo_envio": st.column_config.NumberColumn(format="localized"),
            "ingreso_neto": st.column_config.NumberColumn(format="localized"),
            "ingreso_bruto": st.column_config.NumberColumn(format="localized"),
            "margen": st.column_config.NumberColumn(format="percent"),
        })
    st.download_button("Descargar datos filtrados (CSV)",
                       df.drop(columns=["mes"]).to_csv(index=False).encode("utf-8"),
                       file_name="ventas_filtradas.csv", mime="text/csv")
    with st.expander("Calidad de los datos"):
        st.markdown(
            "Los datos originales pasaron por un proceso de limpieza (`limpieza.py`):\n"
            "- Se eliminaron filas duplicadas.\n"
            "- Se unificaron las fechas que venían en dos formatos distintos.\n"
            "- Los precios registrados con signo negativo se corrigieron como errores de digitación.\n"
            "- Las ventas sin ciudad se marcaron como **Desconocida**.")

st.caption("Fuente: ventas_limpias.csv · Datos simulados con fines de práctica.")
