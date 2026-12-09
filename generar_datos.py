"""
Genera ventas_2025.csv con 2,000 filas de ventas simuladas e introduce
problemas de calidad de datos de forma intencional (para practicar limpieza):

  - 5% de valores nulos en la columna `ciudad`
  - Algunos precios unitarios con signo negativo
  - Fechas en formato YYYY-MM-DD mezcladas con DD/MM/YYYY
  - Filas duplicadas
"""

import csv
import random
from datetime import date, timedelta

SEED = 42
TOTAL_FILAS = 2000
N_DUPLICADOS = 60            # filas duplicadas dentro de las 2,000
PCT_CIUDAD_NULA = 0.05       # 5% de nulos en ciudad
PCT_PRECIO_NEGATIVO = 0.03   # ~3% de precios negativos
PCT_FECHA_DDMMYYYY = 0.30    # ~30% de fechas en formato DD/MM/YYYY
ARCHIVO_SALIDA = "ventas_2025.csv"

PRODUCTOS = {
    "Electrónica": {
        "Televisor 55\"": (1_800_000, 3_500_000),
        "Smartphone": (700_000, 4_500_000),
        "Audífonos inalámbricos": (80_000, 600_000),
        "Portátil": (1_900_000, 6_000_000),
        "Tablet": (600_000, 2_500_000),
    },
    "Hogar": {
        "Licuadora": (120_000, 450_000),
        "Juego de sábanas": (60_000, 250_000),
        "Lámpara de mesa": (45_000, 200_000),
        "Sartén antiadherente": (50_000, 220_000),
        "Aspiradora": (250_000, 1_200_000),
    },
    "Ropa": {
        "Camiseta": (30_000, 90_000),
        "Jean": (80_000, 250_000),
        "Chaqueta": (150_000, 450_000),
        "Vestido": (90_000, 320_000),
        "Zapatos casuales": (120_000, 380_000),
    },
    "Deportes": {
        "Balón de fútbol": (50_000, 180_000),
        "Bicicleta": (800_000, 3_000_000),
        "Tenis para correr": (200_000, 650_000),
        "Mancuernas": (70_000, 300_000),
        "Esterilla de yoga": (40_000, 150_000),
    },
}

CIUDADES = ["Bogotá", "Medellín", "Cali", "Barranquilla"]
COLUMNAS = ["id_venta", "fecha", "producto", "categoria", "cantidad",
            "precio_unitario", "costo_envio", "ciudad"]


def fecha_aleatoria_2025(rng: random.Random) -> date:
    return date(2025, 1, 1) + timedelta(days=rng.randint(0, 364))


def generar_fila(rng: random.Random, id_venta: int) -> dict:
    categoria = rng.choice(list(PRODUCTOS))
    producto = rng.choice(list(PRODUCTOS[categoria]))
    pmin, pmax = PRODUCTOS[categoria][producto]
    precio = int(round(rng.uniform(pmin, pmax), -2))  # redondeado a centenas
    return {
        "id_venta": id_venta,
        "fecha": fecha_aleatoria_2025(rng),
        "producto": producto,
        "categoria": categoria,
        "cantidad": rng.randint(1, 5),
        "precio_unitario": precio,
        "costo_envio": rng.choice([0, 8_000, 12_000, 15_000, 20_000, 25_000]),
        "ciudad": rng.choice(CIUDADES),
    }


def main() -> None:
    rng = random.Random(SEED)
    n_unicas = TOTAL_FILAS - N_DUPLICADOS

    # 1) Filas base limpias
    filas = [generar_fila(rng, 1000 + i) for i in range(n_unicas)]

    # 2) Precios negativos
    for i in rng.sample(range(n_unicas), int(n_unicas * PCT_PRECIO_NEGATIVO)):
        filas[i]["precio_unitario"] = -filas[i]["precio_unitario"]

    # 3) Formatos de fecha mezclados
    idx_ddmm = set(rng.sample(range(n_unicas), int(n_unicas * PCT_FECHA_DDMMYYYY)))
    for i, f in enumerate(filas):
        f["fecha"] = f["fecha"].strftime("%d/%m/%Y" if i in idx_ddmm else "%Y-%m-%d")

    # 4) Ciudad nula: exactamente 5% del total final (2,000 -> 100 filas).
    #    Se aplica sobre las filas únicas antes de duplicar; los duplicados
    #    se toman de filas con ciudad informada para mantener el 5% exacto.
    n_nulos = int(TOTAL_FILAS * PCT_CIUDAD_NULA)
    idx_nulos = set(rng.sample(range(n_unicas), n_nulos))
    for i in idx_nulos:
        filas[i]["ciudad"] = ""

    # 5) Duplicados exactos (mismo id_venta y mismos valores)
    candidatos = [i for i in range(n_unicas) if i not in idx_nulos]
    duplicados = [dict(filas[i]) for i in rng.sample(candidatos, N_DUPLICADOS)]
    filas.extend(duplicados)
    rng.shuffle(filas)

    with open(ARCHIVO_SALIDA, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNAS)
        writer.writeheader()
        writer.writerows(filas)

    # Resumen
    print(f"Archivo generado: {ARCHIVO_SALIDA}")
    print(f"  Filas totales:          {len(filas)}")
    print(f"  Filas duplicadas:       {N_DUPLICADOS}")
    print(f"  Ciudad nula:            {sum(1 for f in filas if not f['ciudad'])}")
    print(f"  Precios negativos:      {sum(1 for f in filas if f['precio_unitario'] < 0)}")
    print(f"  Fechas DD/MM/YYYY:      {sum(1 for f in filas if '/' in f['fecha'])}")


if __name__ == "__main__":
    main()
