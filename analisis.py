"""
Análisis de ventas_limpias.csv.

Responde:
  1. Categoría con mayor ingreso neto total y categoría con menor margen promedio.
  2. Mes con la caída más brusca de ventas y ciudad que más explica esa caída.
  +  Detecta ventas atípicas en ingreso_neto con el método IQR y las guarda
     en anomalias.csv.
  3. Genera dos gráficos en reportes/:
       - ingresos_por_ciudad.png      (barras)
       - ventas_mensuales_categoria.png (líneas)

Definiciones:
  - ingreso_bruto = cantidad * precio_unitario
  - margen        = ingreso_neto / ingreso_bruto  (qué % del bruto queda tras el envío)
  - "ventas"      = ingreso neto del mes
  - caída brusca  = la mayor variación porcentual negativa mes contra mes
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # guardar archivos sin abrir ventanas
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import seaborn as sns

ARCHIVO = "ventas_limpias.csv"
CARPETA_REPORTES = Path("reportes")
ARCHIVO_ANOMALIAS = "anomalias.csv"
FACTOR_IQR = 1.5  # regla de Tukey: fuera de [Q1 - 1.5*IQR, Q3 + 1.5*IQR]

MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
         "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

# Paleta categórica validada (orden fijo: el color sigue a la categoría)
COLORES_CATEGORIA = {
    "Electrónica": "#257de0",
    "Hogar": "#f47230",
    "Ropa": "#00b894",
    "Deportes": "#f2a600",
}
COLOR_BARRAS = "#257de0"
COLOR_DESCONOCIDA = "#a3a3a3"
TEXTO = "#191919"
TEXTO_SECUNDARIO = "#666666"
REJILLA = "#e5e5e5"


def formato_millones(valor: float, _pos=None) -> str:
    return f"${valor / 1e6:,.0f} M"


def cargar() -> pd.DataFrame:
    df = pd.read_csv(ARCHIVO, parse_dates=["fecha"])
    df["ingreso_bruto"] = df["cantidad"] * df["precio_unitario"]
    df["margen"] = df["ingreso_neto"] / df["ingreso_bruto"]
    df["mes"] = df["fecha"].dt.month
    return df


# ---------------------------------------------------------------- pregunta 1
def analizar_categorias(df: pd.DataFrame) -> None:
    resumen = (
        df.groupby("categoria")
        .agg(ingreso_neto=("ingreso_neto", "sum"),
             margen_promedio=("margen", "mean"),
             ventas=("id_venta", "count"))
        .sort_values("ingreso_neto", ascending=False)
    )
    top = resumen["ingreso_neto"].idxmax()
    menor_margen = resumen["margen_promedio"].idxmin()

    print("\n1) INGRESO Y MARGEN POR CATEGORÍA")
    print("-" * 60)
    tabla = resumen.copy()
    tabla["ingreso_neto"] = tabla["ingreso_neto"].map(lambda v: f"${v:,.0f}")
    tabla["margen_promedio"] = tabla["margen_promedio"].map(lambda v: f"{v:.2%}")
    print(tabla.to_string())
    print(f"\n-> Mayor ingreso neto total: {top} "
          f"(${resumen.loc[top, 'ingreso_neto']:,.0f})")
    print(f"-> Margen promedio más bajo: {menor_margen} "
          f"({resumen.loc[menor_margen, 'margen_promedio']:.2%}): el costo de "
          f"envío pesa más en productos baratos.")


# ---------------------------------------------------------------- pregunta 2
def analizar_caida(df: pd.DataFrame) -> None:
    mensual = df.groupby("mes")["ingreso_neto"].sum().reindex(range(1, 13), fill_value=0)
    variacion = mensual.pct_change()
    mes_caida = int(variacion.idxmin())
    mes_previo = mes_caida - 1

    por_ciudad = df.pivot_table(index="ciudad", columns="mes",
                                values="ingreso_neto", aggfunc="sum", fill_value=0)
    cambio_ciudad = (por_ciudad[mes_caida] - por_ciudad[mes_previo]).sort_values()
    caida_total = mensual[mes_caida] - mensual[mes_previo]
    ciudad = cambio_ciudad.idxmin()

    print("\n2) CAÍDA BRUSCA DE VENTAS")
    print("-" * 60)
    for m in range(1, 13):
        var = "" if pd.isna(variacion[m]) else f"{variacion[m]:+.1%}"
        print(f"   {MESES[m - 1]}: ${mensual[m]:>15,.0f}  {var}")
    print(f"\n-> Mayor caída: {MESES[mes_previo - 1]} -> {MESES[mes_caida - 1]} "
          f"({variacion[mes_caida]:+.1%}, ${caida_total:,.0f})")
    print("   Cambio por ciudad en ese mes:")
    for c, v in cambio_ciudad.items():
        print(f"     {c:<13} ${v:>15,.0f}")
    print(f"-> Ciudad que más explica la caída: {ciudad} "
          f"({cambio_ciudad[ciudad] / caida_total:.0%} de la caída total)")


# ---------------------------------------------------------------- anomalías
def detectar_anomalias(df: pd.DataFrame) -> pd.DataFrame:
    """Marca como atípicas las ventas cuyo ingreso_neto queda fuera de
    [Q1 - 1.5*IQR, Q3 + 1.5*IQR] y las guarda en ARCHIVO_ANOMALIAS."""
    q1 = df["ingreso_neto"].quantile(0.25)
    q3 = df["ingreso_neto"].quantile(0.75)
    iqr = q3 - q1
    limite_inf = q1 - FACTOR_IQR * iqr
    limite_sup = q3 + FACTOR_IQR * iqr

    mascara = (df["ingreso_neto"] < limite_inf) | (df["ingreso_neto"] > limite_sup)
    anomalias = df.loc[mascara, ["id_venta", "fecha", "producto", "categoria",
                                 "cantidad", "precio_unitario", "costo_envio",
                                 "ciudad", "ingreso_neto"]].copy()
    anomalias["tipo"] = anomalias["ingreso_neto"].gt(limite_sup).map(
        {True: "alto", False: "bajo"})
    anomalias = anomalias.sort_values("ingreso_neto", ascending=False)
    anomalias.to_csv(ARCHIVO_ANOMALIAS, index=False, date_format="%Y-%m-%d")

    print("\nANOMALÍAS (IQR) EN INGRESO NETO")
    print("-" * 60)
    print(f"   Q1: ${q1:,.0f}   Q3: ${q3:,.0f}   IQR: ${iqr:,.0f}")
    print(f"   Rango normal: ${limite_inf:,.0f}  a  ${limite_sup:,.0f}")
    print(f"-> Ventas atípicas: {len(anomalias)} de {len(df)} "
          f"({len(anomalias) / len(df):.1%})")
    print(f"   Altas: {(anomalias['tipo'] == 'alto').sum()}   "
          f"Bajas: {(anomalias['tipo'] == 'bajo').sum()}")
    if not anomalias.empty:
        print("   Por categoría:")
        for cat, n in anomalias["categoria"].value_counts().items():
            print(f"     {cat:<13} {n:>4}")
    print(f"-> Guardadas en {ARCHIVO_ANOMALIAS}")
    return anomalias


# ---------------------------------------------------------------- pregunta 3
def estilo_base() -> None:
    sns.set_theme(style="white")
    plt.rcParams.update({
        "font.size": 11,
        "axes.edgecolor": REJILLA,
        "axes.labelcolor": TEXTO_SECUNDARIO,
        "xtick.color": TEXTO_SECUNDARIO,
        "ytick.color": TEXTO_SECUNDARIO,
        "axes.titlecolor": TEXTO,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })


def grafico_ciudades(df: pd.DataFrame) -> Path:
    datos = df.groupby("ciudad")["ingreso_neto"].sum().sort_values(ascending=False)
    colores = [COLOR_DESCONOCIDA if c == "Desconocida" else COLOR_BARRAS
               for c in datos.index]

    fig, ax = plt.subplots(figsize=(9, 5.5))
    barras = ax.bar(datos.index, datos.values, color=colores, width=0.6)
    ax.bar_label(barras, labels=[formato_millones(v) for v in datos.values],
                 padding=4, color=TEXTO, fontsize=10)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(formato_millones))
    ax.yaxis.grid(True, color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("")
    ax.set_ylabel("Ingreso neto (COP)")
    ax.set_title("Ingreso neto por ciudad · 2025", loc="left",
                 fontsize=14, fontweight="bold", pad=14)

    ruta = CARPETA_REPORTES / "ingresos_por_ciudad.png"
    fig.tight_layout()
    fig.savefig(ruta, dpi=150)
    plt.close(fig)
    return ruta


def grafico_mensual(df: pd.DataFrame) -> Path:
    datos = (df.pivot_table(index="mes", columns="categoria", values="ingreso_neto",
                            aggfunc="sum", fill_value=0)
             .reindex(range(1, 13), fill_value=0))

    fig, ax = plt.subplots(figsize=(11, 6))
    for categoria, color in COLORES_CATEGORIA.items():
        serie = datos[categoria]
        ax.plot(serie.index, serie.values, color=color, linewidth=2,
                marker="o", markersize=5, label=categoria)

    # Etiquetas directas al final de cada línea, separadas si se solapan
    finales = sorted(((datos[c].iloc[-1], c) for c in COLORES_CATEGORIA))
    min_sep = (ax.get_ylim()[1] - ax.get_ylim()[0]) * 0.05
    posiciones, previo = [], None
    for valor, cat in finales:
        y = valor if previo is None else max(valor, previo + min_sep)
        posiciones.append((y, cat))
        previo = y
    for y, cat in posiciones:
        ax.annotate(cat, xy=(12, datos[cat].iloc[-1]), xytext=(12.25, y),
                    color=TEXTO, fontsize=10, va="center")

    ax.set_xticks(range(1, 13), MESES)
    ax.set_xlim(0.7, 13.4)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(formato_millones))
    ax.yaxis.grid(True, color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("")
    ax.set_ylabel("Ingreso neto (COP)")
    ax.set_title("Ventas mensuales por categoría · 2025", loc="left",
                 fontsize=14, fontweight="bold", pad=14)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 1.0), ncol=4,
              frameon=False, fontsize=10)

    ruta = CARPETA_REPORTES / "ventas_mensuales_categoria.png"
    fig.tight_layout()
    fig.savefig(ruta, dpi=150)
    plt.close(fig)
    return ruta


def main() -> None:
    df = cargar()
    print(f"Registros analizados: {len(df)}")

    analizar_categorias(df)
    analizar_caida(df)
    detectar_anomalias(df)

    CARPETA_REPORTES.mkdir(exist_ok=True)
    estilo_base()
    print("\n3) GRÁFICOS")
    print("-" * 60)
    print(f"-> {grafico_ciudades(df)}")
    print(f"-> {grafico_mensual(df)}")


if __name__ == "__main__":
    main()
