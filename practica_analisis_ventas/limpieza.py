"""
Limpia ventas_2025.csv y guarda el resultado en ventas_limpias.csv.

Pasos:
  1. Elimina duplicados exactos.
  2. Estandariza las fechas (YYYY-MM-DD y DD/MM/YYYY) a datetime.
  3. Convierte precios negativos a positivos (error de digitación).
  4. Rellena ciudades nulas con 'Desconocida'.
  5. Calcula ingreso_neto = cantidad * precio_unitario - costo_envio.
  6. Guarda el CSV limpio e imprime un resumen.
"""

import pandas as pd

ARCHIVO_ENTRADA = "ventas_2025.csv"
ARCHIVO_SALIDA = "ventas_limpias.csv"


def parsear_fechas(serie: pd.Series) -> pd.Series:
    """Convierte una columna con formatos mixtos a datetime, formato por formato
    (evita que pandas confunda día y mes)."""
    iso = pd.to_datetime(serie, format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(serie, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(dmy)


def main() -> None:
    df = pd.read_csv(ARCHIVO_ENTRADA)
    filas_iniciales = len(df)

    # 1. Duplicados exactos
    n_duplicados = int(df.duplicated().sum())
    df = df.drop_duplicates().reset_index(drop=True)

    # 2. Fechas
    n_fechas_ddmmyyyy = int(df["fecha"].str.contains("/", na=False).sum())
    df["fecha"] = parsear_fechas(df["fecha"])
    n_fechas_invalidas = int(df["fecha"].isna().sum())

    # 3. Precios negativos
    n_precios_negativos = int((df["precio_unitario"] < 0).sum())
    df["precio_unitario"] = df["precio_unitario"].abs()

    # 4. Ciudades nulas
    n_ciudad_nula = int(df["ciudad"].isna().sum())
    df["ciudad"] = df["ciudad"].fillna("Desconocida")

    # 5. Ingreso neto
    df["ingreso_neto"] = df["cantidad"] * df["precio_unitario"] - df["costo_envio"]

    # 6. Guardar
    df.to_csv(ARCHIVO_SALIDA, index=False, date_format="%Y-%m-%d")

    print("=" * 50)
    print("RESUMEN DE LIMPIEZA")
    print("=" * 50)
    print(f"Filas iniciales:                    {filas_iniciales:>6}")
    print(f"Duplicados eliminados:              {n_duplicados:>6}")
    print(f"Filas finales:                      {len(df):>6}")
    print("-" * 50)
    print(f"Fechas DD/MM/YYYY estandarizadas:   {n_fechas_ddmmyyyy:>6}")
    print(f"Fechas que no se pudieron leer:     {n_fechas_invalidas:>6}")
    print(f"Precios negativos corregidos:       {n_precios_negativos:>6}")
    print(f"Ciudades nulas -> 'Desconocida':    {n_ciudad_nula:>6}")
    print("-" * 50)
    print(f"Archivo guardado: {ARCHIVO_SALIDA}")
    print(f"Ingreso neto total: ${df['ingreso_neto'].sum():,.0f}")


if __name__ == "__main__":
    main()
