# frontend/modulos/matrices/vista.py
# Operaciones con matrices: A⁻¹ y det(A), determinante (LU o cofactores), transpuesta, c·A,
# (A⁻¹)⁻¹, x = A⁻¹b, A + B, A − B y A × B.
# La matriz se escribe en la cuadricula o se pega como texto (por ejemplo copiada de un PDF).
import re

from nicegui import ui

from backend.algebra_lineal.fracciones import numeros_de_fila
from backend.algebra_lineal.matrices import (OperacionesMatrices, evaluar_expresiones, leer_definiciones,
                                             operaciones_en_texto)
from ... import guia
from ...componentes import (area_texto, aviso, boton, caja, campo, cuadricula_entrada, desplegable, encabezado, html,
                            lista_pasos, matriz, matriz_tex, numero_vivo, redimensionar, segmentado, selector_numero,
                            subtitulo, tarjeta, tex, valor_tex, vector_tex)
from ...formato import escapar
from .cofactores import nodo_html

# (valor, texto del selector, que necesita: "A" cuadrada, "AB" otra matriz, "Ab" vector b, "rect" A de cualquier tamano)
OPERACIONES = [
    ("inversa", "A⁻¹ y det(A)", "A"),
    ("determinante", "det(A)", "A"),
    ("transponer", "Aᵀ", "rect"),
    ("escalar", "c · A", "rect"),
    ("inversa_de_inversa", "(A⁻¹)⁻¹", "A"),
    ("resolver_por_inversa", "x = A⁻¹b", "Ab"),
    ("suma", "A + B", "AB"),
    ("resta", "A − B", "AB"),
    ("multiplicar", "A × B", "AB"),
    ("expresion", "2A + B, A − C…", "expr"),
]
EJEMPLO_EXPRESION = ("A = [[1, 2, 0, −1], [3, −2, 4, 1], [0, 5, −3, 2]]\n"
                     "B = [[−1, 0, 2, 3], [2, 1, −1, 0], [4, −2, 1, −3]]\n"
                     "C = [[2, 1, −2, 0], [−1, 3, 0, 2], [1, 0, 4, −1]]")
NECESITA = {v: n for v, _, n in OPERACIONES}
LETRAS = "ABCDE"   # matrices que se pueden definir en «2A + B, A − C…» con cuadriculas
ENUNCIADO = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{4,}")


def leer_texto_matriz(texto):
    """'[ -4 5 -4 5 ]' por linea, separado por comas o '[[1, 2], [3, 4]]' -> lista de filas de textos.
    Las lineas de enunciado copiadas con la matriz ('20. Dada la matriz A, calcule…') se ignoran."""
    texto = re.sub(r"\]\s*,\s*\[", "\n", texto or "")
    lineas = [l for l in texto.splitlines() if len(ENUNCIADO.findall(l)) < 2]
    filas = [fila for fila in (numeros_de_fila(l) for l in lineas) if fila]
    if not filas:
        raise ValueError("Pegue la matriz con una fila por línea, por ejemplo: [ -4 5 -4 5 ]")
    if len({len(f) for f in filas}) != 1:
        raise ValueError("Todas las filas deben tener la misma cantidad de números.")
    if len(filas) > 8 or len(filas[0]) > 8:
        raise ValueError("El tamaño máximo es 8 × 8.")
    return filas


def construir():
    e = {"op": "inversa", "metodo_det": "lu", "fa": 4, "ca": 4, "cb": 1, "escalar": "2", "modo": "cuadricula",
         "A": [["-4", "5", "-4", "5"], ["-3", "3", "-1", "3"], ["-3", "5", "1", "-1"], ["1", "-4", "-1", "-3"]],
         "B": [["1"], ["0"], ["0"], ["0"]], "texto": "", "texto_b": "", "defs": EJEMPLO_EXPRESION, "expr": "A + B, B − C, A + B + C",
         # Operaciones con varias matrices: texto pegado o cuadriculas (A, B, C… del mismo orden)
         "modo_expr": "texto", "mats": {}, "k_mats": 3, "fe": 3, "ce": 4}
    objetivos = {}

    def cuadrada():
        return NECESITA[e["op"]] in ("A", "Ab")

    def sincronizar():
        """A se vuelve cuadrada si la operacion lo exige; B toma el tamano compatible con A."""
        if cuadrada() and e["fa"] != e["ca"]:
            e["ca"] = e["fa"]
            e["A"] = redimensionar(e["A"], e["fa"], e["ca"])
        necesita = NECESITA[e["op"]]
        if necesita == "Ab":
            filas_b, cols_b = e["fa"], 1
        elif e["op"] in ("suma", "resta"):
            filas_b, cols_b = e["fa"], e["ca"]
        else:
            filas_b, cols_b = e["ca"], e["cb"]
        e["B"] = redimensionar(e["B"], filas_b, cols_b)

    with tarjeta():
        encabezado("Matrices", "Elija la operación, escriba o pegue la matriz y calcule.", "grid_on",
                   al_pedir_guia=lambda: guia.iniciar([
                       (objetivos.get("op"), "Operación", "«A⁻¹ y det(A)» calcula el determinante, la inversa y "
                                                          "comprueba que A·A⁻¹ = I."),
                       (objetivos.get("entrada"), "Matriz", "Cambie el tamaño con − y +, o elija «Texto» para "
                                                            "escribirla fila por fila."),
                       (objetivos.get("calcular"), "Calcular", "El resultado aparece arriba; el procedimiento, plegado."),
                   ]))
        with caja() as objetivos["op"]:
            segmentado([(v, t) for v, t, _ in OPERACIONES], lambda: e["op"], lambda v: cambiar_operacion(v), envolver=True)

        @ui.refreshable
        def entrada():
            necesita = NECESITA[e["op"]]
            if necesita == "expr":
                entrada_expresion()
                return
            with caja("fila").style("align-items:flex-end; gap:22px; justify-content:space-between"):
                with caja("fila").style("gap:22px"):
                    if e["modo"] == "cuadricula":
                        if cuadrada():
                            selector_numero("Orden n", e["fa"], 1, 8, lambda v: cambiar_tamano(v, v))
                        else:
                            selector_numero("Filas de A", e["fa"], 1, 8, lambda v: cambiar_tamano(v, e["ca"]))
                            selector_numero("Columnas de A", e["ca"], 1, 8, lambda v: cambiar_tamano(e["fa"], v))
                        if e["op"] == "multiplicar":
                            selector_numero("Columnas de B", e["cb"], 1, 8, lambda v: cambiar_columnas_b(v))
                    if e["op"] == "escalar":
                        campo("Escalar c", e["escalar"], lambda v: e.update(escalar=v), ancho="110px")
                    if e["op"] == "determinante":
                        with caja():
                            html("Método", "etiqueta")
                            segmentado([("lu", "LU"), ("cofactor", "Cofactores")], lambda: e["metodo_det"],
                                       lambda v: e.update(metodo_det=v))
                segmentado([("cuadricula", "Cuadrícula"), ("texto", "Texto")], lambda: e["modo"], lambda v: cambiar_modo(v))

            with caja("fila entrada-matrices").style("margin-top:12px; gap:22px; align-items:flex-start"):
                with caja("caja"):
                    subtitulo(f"Matriz A ({e['fa']} × {e['ca']})" if e["modo"] == "cuadricula" else "Matriz A").style(
                        "margin-top:0")
                    if e["modo"] == "cuadricula":
                        cuadricula_entrada(e["A"])
                    else:
                        area_texto(e["texto"] or texto_de(e["A"]), lambda v: e.update(texto=v), filas=5).style(
                            "min-width:280px")
                if necesita in ("AB", "Ab"):
                    with caja("caja"):
                        titulo = "Vector b" if necesita == "Ab" else "Matriz B"
                        if e["modo"] == "cuadricula":
                            subtitulo(f"{titulo} ({len(e['B'])} × {len(e['B'][0])})").style("margin-top:0")
                            cuadricula_entrada(e["B"], columna_destacada=0 if necesita == "Ab" else None)
                        else:
                            subtitulo(titulo).style("margin-top:0")
                            area_texto(e["texto_b"] or texto_de(e["B"]), lambda v: e.update(texto_b=v),
                                       filas=5).style("min-width:200px")

        def entrada_expresion():
            with caja("fila").style("align-items:flex-end; gap:22px; justify-content:space-between"):
                with caja("fila").style("gap:22px"):
                    if e["modo_expr"] == "cuadricula":
                        selector_numero("Matrices", e["k_mats"], 1, len(LETRAS), lambda v: tamano_expresion(k=v))
                        selector_numero("Filas", e["fe"], 1, 8, lambda v: tamano_expresion(filas=v))
                        selector_numero("Columnas", e["ce"], 1, 8, lambda v: tamano_expresion(columnas=v))
                segmentado([("texto", "Texto"), ("cuadricula", "Cuadrícula")], lambda: e["modo_expr"],
                           lambda v: cambiar_modo_expresion(v))
            if e["modo_expr"] == "texto":
                with caja().style("margin-top:12px"):
                    html("Matrices (una por línea)", "etiqueta")
                    area_texto(e["defs"], lambda v: e.update(defs=v), filas=4).style("min-width:280px")
            else:
                with caja("fila entrada-matrices").style("margin-top:12px; gap:16px; align-items:flex-start"):
                    for letra in LETRAS[:e["k_mats"]]:
                        with caja("caja"):
                            subtitulo(f"Matriz {letra} ({e['fe']} × {e['ce']})").style("margin-top:0")
                            cuadricula_entrada(e["mats"][letra], ancho="58px")
            with caja().style("margin-top:12px"):
                html("Operaciones", "etiqueta")
                campo(None, e["expr"], lambda v: e.update(expr=v), ancho="100%",
                      placeholder="2A + B, A − 3B, A + B + C")

        with caja().style("margin-top:14px") as objetivos["entrada"]:
            entrada()
        with caja("fila").style("margin-top:16px"):
            objetivos["calcular"] = boton("Calcular", lambda: ejecutar(), icono="play_arrow", principal=True)

    def completar_cuadriculas():
        """Cada matriz A, B, C… con el orden elegido (lo ya escrito se conserva)."""
        e["mats"] = {letra: redimensionar(e["mats"].get(letra, [[]]), e["fe"], e["ce"])
                     for letra in LETRAS[:e["k_mats"]]}

    def tamano_expresion(k=None, filas=None, columnas=None):
        e.update(k_mats=k or e["k_mats"], fe=filas or e["fe"], ce=columnas or e["ce"])
        completar_cuadriculas()
        entrada.refresh()

    def cambiar_modo_expresion(modo):
        """Texto -> cuadricula: lo escrito genera las cuadriculas. Cuadricula -> texto: se escribe A = [[…]]."""
        if modo == e["modo_expr"]:
            return
        if modo == "cuadricula":
            try:
                definiciones = leer_definiciones(e["defs"])
            except ValueError as error:
                ui.notify(str(error), type="warning", position="top")
                definiciones = {}
            if len({(len(m), len(m[0])) for m in definiciones.values()}) > 1:
                # Las cuadriculas tienen un solo orden: no se recorta nada en silencio
                ui.notify("Las matrices escritas no tienen todas el mismo orden; se quedan como texto.",
                          type="warning", position="top")
                return
            pedidas = operaciones_en_texto(e["defs"])
            if pedidas:
                e["expr"] = pedidas
            if definiciones:
                primera = definiciones[min(definiciones)]
                e.update(mats=dict(definiciones), k_mats=min(len(LETRAS), max(1, len(definiciones))),
                         fe=min(8, len(primera)), ce=min(8, len(primera[0])))
            completar_cuadriculas()
        else:
            e["defs"] = "\n".join(f"{letra} = [" + ", ".join("[" + ", ".join(fila) + "]" for fila in matriz_) + "]"
                                   for letra, matriz_ in sorted(e["mats"].items()))
        e["modo_expr"] = modo
        entrada.refresh()

    def cambiar_operacion(valor):
        e["op"] = valor
        sincronizar()
        entrada.refresh()

    def cambiar_tamano(filas, columnas):
        e.update(fa=filas, ca=columnas, A=redimensionar(e["A"], filas, columnas), texto="")
        sincronizar()
        entrada.refresh()

    def cambiar_columnas_b(columnas):
        e["cb"] = columnas
        sincronizar()
        entrada.refresh()

    def cambiar_modo(modo):
        if modo == e["modo"]:
            return
        if modo == "cuadricula" and (e["texto"] or e["texto_b"]):
            try:
                usar_texto()
            except ValueError as error:
                ui.notify(str(error), type="warning", position="top")
        e["modo"] = modo
        e.update(texto="", texto_b="")
        entrada.refresh()

    def usar_texto():
        """Pasa lo escrito como texto a A y a B (o b) con su propio tamano. B no se rellena con ceros:
        si no es compatible con A, la operacion lo dice."""
        if e["texto"]:
            filas = leer_texto_matriz(e["texto"])
            e.update(A=filas, fa=len(filas), ca=len(filas[0]))
        if e["texto_b"] and NECESITA[e["op"]] in ("AB", "Ab"):
            filas_b = leer_texto_matriz(e["texto_b"])
            if NECESITA[e["op"]] == "Ab" and len(filas_b) == 1:
                filas_b = [[v] for v in filas_b[0]]      # b escrito en una sola linea: 1 0 0 0
            e.update(B=filas_b, cb=len(filas_b[0]))

    # ---------------- Resultados ----------------
    @ui.refreshable
    def resultado(op=None, d=None, error=None):
        if error:
            aviso(error, "error")
        if not d:
            return
        with tarjeta("escalonado"):
            {"inversa": resultado_inversa, "inversa_de_inversa": resultado_inversa_de_inversa,
             "resolver_por_inversa": resultado_resolver, "determinante": resultado_determinante,
             "expresion": resultado_expresion}.get(op, resultado_matriz)(d)

    def resultado_expresion(lista):
        with caja("rejilla dos"):
            for r in lista:
                with caja("resaltado marcado-caja").style("display:block"):
                    html(f'<div class="r-etiqueta">{escapar(r["expresion"])} ({r["filas"]} × {r["cols"]})</div>')
                    tex(r["expresion"].replace("−", "-") + " = " + matriz_tex(r["resultado"]), bloque=True,
                        clases="formula-ancha")
        for r in lista:
            with desplegable(f"Cálculo de {r['expresion']} elemento por elemento").style("margin-top:8px"):
                if r["intermedias"]:
                    with caja("fila").style("gap:18px; flex-wrap:wrap"):
                        for nombre, mat in r["intermedias"]:
                            tex(nombre.replace("−", "-") + " = " + matriz_tex(mat), bloque=True)
                lista_pasos(r["pasos"])

    def resultado_matriz(d):
        with caja("resaltado marcado-caja").style("display:block"):
            html('<div class="r-etiqueta">Resultado</div>')
            tex(matriz_tex(d["resultado"]), bloque=True, clases="formula-ancha")
        if d.get("pasos"):
            with desplegable("Cálculo elemento por elemento").style("margin-top:12px"):
                lista_pasos(d["pasos"])

    def bloque_determinante(det, detalle=""):
        with caja("resaltado"):
            html(f'<div><div class="r-etiqueta">Determinante</div>'
                 f'<div class="r-valor mono">det(A) = {numero_vivo(det)}</div>'
                 f'{f"<div class=r-detalle>{escapar(detalle)}</div>" if detalle else ""}</div>')
            estado = "invertible" if det != "0" else "singular"
            html(f'<span class="estado-metodo {"exito" if det != "0" else "error"}"><span class="material-icons">'
                 f'{"check_circle" if det != "0" else "block"}</span>A es {estado}</span>')

    def resultado_inversa(d):
        if d.get("determinante") is not None:
            bloque_determinante(d["determinante"], d["motivo"])
        if not d["invertible"]:
            aviso(f"{d['motivo']} {d['detalle']}", "error").style("margin-top:12px")
            return
        n = d["n"]
        with caja("rejilla dos").style("margin-top:12px"):
            with caja("caja marcado-caja"):
                subtitulo(f"Matriz inversa A⁻¹ ({n} × {n})").style("margin-top:0")
                tex(r"A^{-1} = " + matriz_tex(d["inversa"]), bloque=True, clases="formula-ancha")
            with caja("caja"):
                subtitulo(f"Comprobación A · A⁻¹ = I{_sub(n)}").style("margin-top:0")
                tex(r"A\,A^{-1} = " + matriz_tex(d["verificacion_identidad"]), bloque=True, clases="formula-ancha")
                if d["es_identidad"]:
                    html('<span class="chip-diagnostico si"><span class="material-icons">check</span>'
                         'El producto es la identidad: la inversa es correcta.</span>')
        if any("/" in v for fila in d["inversa"] for v in fila):
            with desplegable("A⁻¹ en decimales (8 cifras)").style("margin-top:12px"):
                decimales = [[f"{_decimal(v):.8f}" for v in fila] for fila in d["inversa"]]
                tex("A^{-1} \\approx " + matriz_tex(decimales), bloque=True, clases="formula-ancha")
        with desplegable(f"Procedimiento: [A | I] → [I | A⁻¹] ({len(d['pasos_matrices']) - 1} operaciones)").style(
                "margin-top:12px"):
            with caja("rejilla dos"):
                for descripcion, mat in d["pasos_matrices"]:
                    with caja("caja"):
                        html(f'<div class="titulo-paso">{escapar(descripcion)}</div>')
                        matriz(mat, corte=n, compacta=True, estilo=lambda i, j: "verde" if j >= n else "")
        with desplegable("Comprobación entrada por entrada").style("margin-top:8px"):
            lista_pasos(d["detalles_verificacion"])

    def resultado_inversa_de_inversa(d):
        if not d["invertible"]:
            aviso(d["motivo"], "error")
            return
        aviso(d["teorema"], "exito")
        with caja("rejilla dos").style("margin-top:12px"):
            with caja("caja"):
                subtitulo("Primera inversa A⁻¹").style("margin-top:0")
                tex(matriz_tex(d["A_inversa"]), bloque=True, clases="formula-ancha")
            with caja("resaltado").style("display:block"):
                html('<div class="r-etiqueta">(A⁻¹)⁻¹</div>')
                tex(matriz_tex(d["A_inversa_de_inversa"]), bloque=True, clases="formula-ancha")
                if d["coincide"]:
                    html('<span class="chip-diagnostico si"><span class="material-icons">check</span>'
                         'Coincide con A</span>')
        n = d["n"]
        with desplegable(f"Paso 1: [A | I] → [I | A⁻¹], det(A) = {d['determinante']} "
                         f"({len(d['pasos_primera']) - 1} operaciones)").style("margin-top:12px"):
            pasos_gauss_jordan(d["pasos_primera"], n)
        with desplegable(f"Paso 2: [A⁻¹ | I] → [I | (A⁻¹)⁻¹], det(A⁻¹) = {d['determinante_inversa']} "
                         f"({len(d['pasos_segunda']) - 1} operaciones)").style("margin-top:8px"):
            pasos_gauss_jordan(d["pasos_segunda"], n)

    def pasos_gauss_jordan(pasos, n):
        with caja("rejilla dos"):
            for descripcion, mat in pasos:
                with caja("caja"):
                    html(f'<div class="titulo-paso">{escapar(descripcion)}</div>')
                    matriz(mat, corte=n, compacta=True, estilo=lambda i, j: "verde" if j >= n else "")

    def resultado_resolver(d):
        if not d["resuelto"]:
            aviso(f"{d['motivo']} {d['detalle']}", "error")
            return
        with caja("resaltado").style("display:block"):
            html('<div class="r-etiqueta">Solución x = A⁻¹·b</div>')
            chips = "".join(f'<span class="chip-solucion mono"><span class="nombre-var">x{_sub(i + 1)}</span> = '
                            f'{numero_vivo(v)}</span>' for i, v in enumerate(d["x_solucion"]))
            html(f'<div class="solucion-vector">{chips}</div><div class="r-detalle">{escapar(d["teorema"])}</div>')
        with caja("caja").style("margin-top:12px"):
            tex("x = " + matriz_tex(d["A_inversa"]) + vector_tex([fila[0] for fila in e["B"]]) + " = " +
                vector_tex(d["x_solucion"]), bloque=True, clases="formula-ancha")
        with desplegable(f"Paso 1: A⁻¹ por Gauss-Jordan, det(A) = {d['determinante']} ≠ 0 "
                         f"({len(d['pasos_inversa']) - 1} operaciones)").style("margin-top:12px"):
            pasos_gauss_jordan(d["pasos_inversa"], d["n"])
        with desplegable("Paso 2: producto A⁻¹ · b elemento por elemento").style("margin-top:8px"):
            lista_pasos(d["pasos_multiplicacion"])

    def resultado_determinante(d):
        metodo = "descomposición LU" if d["metodo"] == "lu" else "cofactores"
        bloque_determinante(d["determinante"], f"Por {metodo} · {d['operaciones']:,} operaciones aritméticas")
        if d["metodo"] == "lu":
            with caja("rejilla tres").style("margin-top:12px"):
                for titulo, datos in (("P", d["P"]), ("L", d["L"]), ("U", d["U"])):
                    with caja("caja"):
                        subtitulo(titulo).style("margin-top:0")
                        tex(matriz_tex(datos), bloque=True, clases="formula-ancha")
            diagonal = r" \cdot ".join(f"({valor_tex(v)})" for v in d["diagonal_U"])
            signo = "-" if d["intercambios"] % 2 else ""
            tex(rf"\det(A) = {signo}{diagonal} = {valor_tex(d['determinante'])}", bloque=True,
                clases="formula-ancha formula-final")
            with desplegable("Eliminación hacia U paso a paso").style("margin-top:12px"):
                with caja("rejilla dos"):
                    for descripcion, mat in d["pasos_matrices"]:
                        with caja("caja"):
                            html(f'<div class="titulo-paso">{escapar(descripcion)}</div>')
                            matriz(mat, compacta=True)
        elif d.get("arbol"):
            with desplegable("Expansión por cofactores", abierto=d["n"] <= 3).style("margin-top:12px"):
                html(nodo_html(d["arbol"]), "desplazable").style("overflow-x:auto")
                if d["n"] > 4:
                    html('<div class="texto-suave">Para orden mayor que 4 solo se despliegan los primeros niveles.</div>')
        with desplegable("Desarrollo en texto").style("margin-top:8px"):
            lista_pasos(d["pasos"], preformateado=True)

    def ejecutar():
        op = e["op"]
        try:
            if op == "expresion":
                # Si se pego el enunciado completo, las operaciones salen de 'Calcule …'
                pedidas = operaciones_en_texto(e["defs"])
                if pedidas and pedidas != e["expr"]:
                    e["expr"] = pedidas
                    entrada.refresh()
                if e["modo_expr"] == "cuadricula":
                    definiciones = {letra: e["mats"][letra] for letra in LETRAS[:e["k_mats"]]}
                else:
                    definiciones = leer_definiciones(e["defs"])
                resultado.refresh(op, evaluar_expresiones(e["expr"], definiciones))
                return
            if e["modo"] == "texto":
                usar_texto()
            A = e["A"]
            if cuadrada() and len(A) != len(A[0]):
                raise ValueError(f"Esta operación necesita una matriz cuadrada; A es {len(A)} × {len(A[0])}.")
            B = e["B"]
            llamadas = {
                "suma": lambda: OperacionesMatrices.sumar(A, B),
                "resta": lambda: OperacionesMatrices.restar(A, B),
                "escalar": lambda: OperacionesMatrices.escalar(e["escalar"], A),
                "multiplicar": lambda: OperacionesMatrices.multiplicar(A, B),
                "transponer": lambda: OperacionesMatrices.transponer(A),
                "inversa": lambda: OperacionesMatrices.calcular_inversa_gauss_jordan(A),
                "inversa_de_inversa": lambda: OperacionesMatrices.inversa_de_inversa(A),
                "resolver_por_inversa": lambda: OperacionesMatrices.resolver_por_inversa(A, B),
                "determinante": lambda: OperacionesMatrices.determinante(A, e["metodo_det"]),
            }
            resultado.refresh(op, llamadas[op]())
        except ValueError as error:
            resultado.refresh(error=str(error))

    with caja("auto-animar"):
        resultado()


def texto_de(matriz_valores):
    return "\n".join("[ " + "  ".join(str(v) for v in fila) + " ]" for fila in matriz_valores)


def _sub(n):
    return str(n).translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


def _decimal(texto):
    numerador, _, denominador = str(texto).partition("/")
    return float(numerador) / float(denominador or 1)
