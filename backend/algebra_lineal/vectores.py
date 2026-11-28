# backend/algebra_lineal/vectores.py
import math
import re
from fractions import Fraction

from .fracciones import format_frac, numeros_de_fila, parse_frac
from .sistemas import _pivotes, eliminar, resolver_sistema

_SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def leer_vectores(texto):
    """'v1 = (1, 2, 0), v2 = (0, 1, 3)' o una lista por linea -> [['1', '2', '0'], ['0', '1', '3']].
    Acepta parentesis, corchetes o llaves, signos copiados de un PDF (−) y fracciones."""
    limpio = (texto or "").replace("−", "-").replace("–", "-")
    # Las lineas del enunciado ('60. Tres vectores en R³', 'Se solicita: …') no son vectores
    limpio = "\n".join(l for l in limpio.splitlines()
                       if len(re.findall(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{4,}", l)) < 2)
    grupos = re.findall(r"[(\[{]([^()\[\]{}]*)[)\]}]", limpio)
    if not grupos:   # sin parentesis: un vector por linea
        grupos = [l for l in limpio.splitlines() if l.strip()]
    vectores = []
    for grupo in grupos:
        valores = numeros_de_fila(grupo)
        if valores:
            vectores.append(valores)
    if not vectores:
        raise ValueError("Escriba los vectores, por ejemplo: v1 = (1, 2, 0), v2 = (0, 1, 3)")
    if len({len(v) for v in vectores}) != 1:
        raise ValueError("Todos los vectores deben tener la misma cantidad de componentes.")
    return vectores


def _a_enteros(valores):
    """Multiplica una lista de fracciones por el minimo comun denominador y divide por el MCD."""
    mcm = 1
    for v in valores:
        mcm = mcm * v.denominator // math.gcd(mcm, v.denominator)
    enteros = [int(v * mcm) for v in valores]
    mcd = 0
    for v in enteros:
        mcd = math.gcd(mcd, abs(v))
    enteros = [v // (mcd or 1) for v in enteros]
    # Que el primer coeficiente distinto de cero sea positivo
    primero = next((v for v in enteros if v != 0), 1)
    return [-v for v in enteros] if primero < 0 else enteros


def _termino(coef, nombre, primero):
    if coef == 0:
        return ""
    signo = "−" if coef < 0 else "+"
    valor = format_frac(abs(coef))
    valor = "" if valor == "1" else (f"({valor})" if "/" in valor else valor)
    if primero:
        return f"{'−' if coef < 0 else ''}{valor}{nombre}"
    return f" {signo} {valor}{nombre}"


def _combinacion(coeficientes, nombres):
    texto = ""
    for c, nombre in zip(coeficientes, nombres):
        if c != 0:
            texto += _termino(c, nombre, not texto)
    return texto or "0"


class OperacionesVectores:
    @staticmethod
    def validar_vector(v, nombre="Vector"):
        if not v or not isinstance(v, list):
            raise ValueError(f"{nombre} no tiene un formato válido.")
        if len(v) == 0:
            raise ValueError(f"{nombre} no puede estar vacío.")
        valores = []
        for i, x in enumerate(v):
            try:
                valores.append(parse_frac(x))
            except ValueError as error:
                raise ValueError(f"En {nombre}, componente {i + 1}: {error}") from None
        return valores

    @classmethod
    def suma(cls, v1, v2):
        u1 = cls.validar_vector(v1, "Vector 1")
        u2 = cls.validar_vector(v2, "Vector 2")
        if len(u1) != len(u2):
            raise ValueError(f"Dimensión incompatible: Vector 1 tiene dimensión {len(u1)} y Vector 2 tiene dimensión {len(u2)}.")

        n = len(u1)
        pasos = [
            f"Operación: Suma componente a componente en R^{n}.",
            f"u + v = [ (u_1 + v_1), (u_2 + v_2), ..., (u_{n} + v_{n}) ]"
        ]
        
        detalles = []
        resultado = []
        for i in range(n):
            s = u1[i] + u2[i]
            detalles.append(f"Componente {i + 1}: ({format_frac(u1[i])}) + ({format_frac(u2[i])}) = {format_frac(s)}")
            resultado.append(format_frac(s))

        pasos.extend(detalles)
        return {
            "resultado": resultado,
            "pasos": pasos
        }

    @classmethod
    def resta(cls, v1, v2):
        u1 = cls.validar_vector(v1, "Vector 1")
        u2 = cls.validar_vector(v2, "Vector 2")
        if len(u1) != len(u2):
            raise ValueError(f"Dimensión incompatible: Vector 1 tiene dimensión {len(u1)} y Vector 2 tiene dimensión {len(u2)}.")

        n = len(u1)
        pasos = [
            f"Operación: Resta componente a componente en R^{n}.",
            f"u - v = [ (u_1 - v_1), (u_2 - v_2), ..., (u_{n} - v_{n}) ]"
        ]

        detalles = []
        resultado = []
        for i in range(n):
            r = u1[i] - u2[i]
            detalles.append(f"Componente {i + 1}: ({format_frac(u1[i])}) - ({format_frac(u2[i])}) = {format_frac(r)}")
            resultado.append(format_frac(r))

        pasos.extend(detalles)
        return {
            "resultado": resultado,
            "pasos": pasos
        }

    @classmethod
    def producto_escalar(cls, c, v):
        u = cls.validar_vector(v, "Vector")
        c_frac = parse_frac(c)
        n = len(u)
        
        pasos = [
            f"Operación: Múltiplo escalar c * u en R^{n} con c = {format_frac(c_frac)}.",
            f"c * u = [ c * u_1, c * u_2, ..., c * u_{n} ]"
        ]

        detalles = []
        resultado = []
        for i in range(n):
            prod = c_frac * u[i]
            detalles.append(f"Componente {i + 1}: ({format_frac(c_frac)}) * ({format_frac(u[i])}) = {format_frac(prod)}")
            resultado.append(format_frac(prod))

        pasos.extend(detalles)
        return {
            "resultado": resultado,
            "pasos": pasos
        }

    @classmethod
    def combinacion_lineal(cls, vectores_k, b):
        if not vectores_k or len(vectores_k) == 0:
            raise ValueError("Debe ingresar al menos un vector generador.")

        b_val = cls.validar_vector(b, "Vector objetivo b")
        n = len(b_val)
        k = len(vectores_k)

        for idx, v in enumerate(vectores_k):
            u = cls.validar_vector(v, f"Vector v{idx + 1}")
            if len(u) != n:
                raise ValueError(
                    f"Dimensión incompatible: El vector v{idx + 1} tiene dimensión {len(u)}, "
                    f"pero el vector b tiene dimensión {n}."
                )

        pasos_teoricos = [
            f"1. Ecuación Vectorial planteada: x_1*v_1 + x_2*v_2 + ... + x_{k}*v_{k} = b",
            f"2. Construcción de la matriz aumentada del sistema [v_1  v_2 ... v_{k} | b]:"
        ]

        matriz = []
        for i in range(n):
            fila = [vectores_k[j][i] for j in range(k)] + [b[i]]
            matriz.append(fila)

        datos = resolver_sistema(matriz, "gauss_jordan", [f"c{i + 1}" for i in range(k)])
        tipo = datos["clasificacion"]
        clasificacion = tipo["texto"]
        es_cl = tipo["tipo"] != "ninguna"
        solucion_pesos = datos["solucion"]
        pasos_eliminacion = [(descripcion, mat) for descripcion, mat, _ in datos["pasos"]]

        if tipo["tipo"] == "unica":
            detalles = "El vector b SÍ es combinación lineal única con pesos: " + ", ".join(
                f"c{i + 1} = {solucion_pesos[i]}" for i in range(k))
        elif es_cl:
            detalles = "El vector b SÍ es combinación lineal (existen infinitas combinaciones de pesos)."
        else:
            detalles = "El vector b NO es combinación lineal del conjunto de vectores (el sistema lineal no tiene solución)."

        return {
            "es_combinacion": es_cl,
            "clasificacion": clasificacion,
            "detalles": detalles,
            "solucion_pesos": solucion_pesos,
            "pasos_teoricos": pasos_teoricos,
            "pasos_matriz": pasos_eliminacion
        }

    @classmethod
    def independencia_lineal(cls, vectores_k):
        """¿Son linealmente independientes v1..vk? Se resuelve α1·v1 + ... + αk·vk = 0 (sistema homogeneo).
        Independientes  <=>  rango = k  <=>  la unica solucion es la trivial."""
        if not vectores_k:
            raise ValueError("Escriba al menos un vector.")
        vectores = [cls.validar_vector(v, f"v{i + 1}") for i, v in enumerate(vectores_k)]
        n, k = len(vectores[0]), len(vectores)
        for i, v in enumerate(vectores):
            if len(v) != n:
                raise ValueError(f"v{i + 1} tiene {len(v)} componentes y v1 tiene {n}.")
        nombres_v = [f"v{(i + 1)}".translate(_SUB) for i in range(k)]
        alfas = [f"α{(i + 1)}".translate(_SUB) for i in range(k)]

        matriz = [[vectores[j][i] for j in range(k)] + [Fraction(0)] for i in range(n)]
        pasos, final = eliminar(matriz, k, "gauss_jordan")
        pivotes = _pivotes(final, k)
        rango = len(pivotes)
        columnas_pivote = [c for _, c in pivotes]
        libres = [j for j in range(k) if j not in columnas_pivote]
        independiente = rango == k

        justificacion = [
            f"Se plantea {' + '.join(f'{a}{v}' for a, v in zip(alfas, nombres_v))} = 0.",
            f"Matriz con los vectores como columnas: {n} × {k}. rango = {rango}.",
        ]
        if k > n:
            justificacion.append(f"Hay más vectores ({k}) que componentes ({n}): en Rⁿ como mucho hay n vectores "
                                 "independientes, así que el conjunto ya es dependiente.")
        resultado = {
            "independiente": independiente, "rango": rango, "n": n, "k": k,
            "matriz": [[format_frac(vectores[j][i]) for j in range(k)] for i in range(n)],
            "pasos_matriz": [(d, m) for d, m, _ in pasos],
            "relacion": None, "despeje": None, "verificacion": [], "libres": [alfas[j] for j in libres],
        }
        if independiente:
            justificacion.append(f"rango = {rango} = número de vectores: cada columna tiene pivote, no hay variables "
                                 f"libres y la única solución es la trivial {' = '.join(alfas)} = 0.")
            resultado.update(justificacion=justificacion,
                             conclusion="Los vectores son linealmente independientes.")
            return resultado

        justificacion.append(f"rango = {rango} < {k} vectores: hay {len(libres)} variable(s) libre(s) "
                             f"({', '.join(alfas[j] for j in libres)}), así que existen soluciones no triviales.")
        # Una solucion no trivial: la primera variable libre = 1, las demas libres = 0
        libre = libres[0]
        alfa = [Fraction(0)] * k
        alfa[libre] = Fraction(1)
        for i, col in pivotes:
            alfa[col] = -final[i][libre]
        enteros = _a_enteros(alfa)
        relacion = _combinacion(enteros, nombres_v) + " = 0"
        # Se despeja el vector de mayor indice con coeficiente distinto de cero
        j = max(i for i, c in enumerate(enteros) if c != 0)
        coef_despeje = [Fraction(-c, enteros[j]) for i, c in enumerate(enteros) if i != j]
        otros = [v for i, v in enumerate(nombres_v) if i != j]
        despeje = f"{nombres_v[j]} = {_combinacion(coef_despeje, otros)}"
        verificacion = []
        for i in range(n):
            suma = sum(Fraction(enteros[jj]) * vectores[jj][i] for jj in range(k))
            sumandos = " + ".join(f"({enteros[jj]})({format_frac(vectores[jj][i])})" for jj in range(k)
                                  if enteros[jj] != 0)
            verificacion.append(f"Componente {i + 1}: {sumandos} = {format_frac(suma)}")
        resultado.update(
            justificacion=justificacion, relacion=relacion, despeje=despeje, verificacion=verificacion,
            coeficientes=[str(c) for c in enteros],
            conclusion="Los vectores son linealmente dependientes.",
        )
        return resultado
