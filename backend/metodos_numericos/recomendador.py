# backend/metodos_numericos/recomendador.py
# Revisa si el metodo elegido puede resolver la ecuacion y, si no, recomienda otro:
#   - Biseccion y regla falsa necesitan un intervalo con cambio de signo (Bolzano). Si la curva solo
#     TOCA el eje (raiz doble, o √g = 0 en el borde del dominio) no pueden encerrarla.
#   - Newton-Raphson y la secante no garantizan convergencia: si divergen, salen del dominio o la
#     derivada se anula, un metodo cerrado en el intervalo con cambio de signo si converge.
#   - √(g(x)) = 0 equivale a g(x) = 0: g suele cambiar de signo y se puede resolver con cualquier metodo.
# Cada recomendacion trae botones (acciones) para abrir el metodo sugerido con la funcion cargada.
from .analizador import Funcion, a_texto
from .biseccion import tabular
from .newton_raphson import newton_raphson

NOMBRES = {"biseccion": "Bisección", "regla_falsa": "Regla falsa", "newton": "Newton-Raphson",
           "secante": "Secante"}
CERRADOS = ("biseccion", "regla_falsa")


def _accion(metodo, funcion=None, x=None, etiqueta=None):
    return {"metodo": metodo, "funcion": funcion, "x": x,
            "etiqueta": etiqueta or f"Resolver con {NOMBRES[metodo]}"}


def radicando(f):
    """Si f(x) = √(g(x)) (o √g − c con c ≥ 0), la ecuacion equivale a g(x) = c²: devuelve g − c² como texto."""
    arbol = f.arbol
    if arbol[0] == "func" and arbol[1] in ("sqrt", "raiz"):
        return a_texto(arbol[2])
    if arbol[0] == "bin" and arbol[1] == "-" and arbol[2][0] == "func" and arbol[2][1] in ("sqrt", "raiz") \
            and arbol[3][0] == "num" and arbol[3][1] >= 0:
        c2 = arbol[3][1] ** 2
        return f"{a_texto(arbol[2][2])} - {c2:g}"
    return None


def toques(f, t):
    """Puntos de la tabulacion donde la curva llega a 0 (o casi) sin cambiar de signo:
    raices dobles y raices en el borde del dominio (√g = 0)."""
    tabla = t["tabla"]
    escala = max([1e-12] + [abs(p["y"]) for p in tabla if p["y"] is not None])
    puntos = list(t["raices_que_tocan"])

    def agregar(x):
        if all(abs(x - q) > 1e-6 * max(1.0, abs(x)) for q in puntos):
            puntos.append(x)

    for i, p in enumerate(tabla):
        if p["y"] is None or p["y"] == 0:
            continue
        for j in (i - 1, i + 1):
            # Borde del dominio: el vecino no esta definido. Se busca el ultimo x definido y se mira si f -> 0
            if 0 <= j < len(tabla) and tabla[j]["y"] is None:
                x = _borde(f, p["x"], tabla[j]["x"])
                y = f.evaluar(x)
                if y is not None and abs(y) <= 1e-6 * escala:
                    agregar(x)
        vecinos = [tabla[j]["y"] for j in (i - 1, i + 1) if 0 <= j < len(tabla)]
        if len(vecinos) == 2 and None not in vecinos and all(v * p["y"] > 0 for v in vecinos) \
                and all(abs(p["y"]) <= abs(v) for v in vecinos):
            # Minimo local de |f| sin cambio de signo: se afina y se ve si llega a 0 (raiz doble)
            x = _minimo_abs(f, tabla[i - 1]["x"], tabla[i + 1]["x"])
            y = f.evaluar(x)
            if y is not None and abs(y) <= 1e-6 * escala:
                agregar(x)
    # Solo los que no estan ya dentro de un intervalo con cambio de signo
    return [x for x in puntos if not any(iv["a"] <= x <= iv["b"] and iv["exacta"] is None for iv in t["intervalos"])]


def _borde(f, definido, indefinido):
    """Ultimo x donde f esta definida entre un punto del dominio y uno fuera de el (60 pasos de biseccion)."""
    for _ in range(60):
        medio = (definido + indefinido) / 2
        if f.evaluar(medio) is None:
            indefinido = medio
        else:
            definido = medio
    return definido


def _minimo_abs(f, a, b):
    """x donde |f| es minimo en [a, b] (seccion dorada)."""
    razon = (5 ** 0.5 - 1) / 2

    def valor(x):
        y = f.evaluar(x)
        return float("inf") if y is None else abs(y)

    c, d = b - razon * (b - a), a + razon * (b - a)
    for _ in range(80):
        if valor(c) < valor(d):
            b, d = d, c
            c = b - razon * (b - a)
        else:
            a, c = c, d
            d = a + razon * (b - a)
    return (a + b) / 2


def _cruza(f, x):
    """¿f cambia de signo al pasar por x? (False si toca el eje o si a un lado no esta definida)."""
    d = 1e-6 * max(1.0, abs(x))
    izq, der = f.evaluar(x - d), f.evaluar(x + d)
    return izq is not None and der is not None and izq * der < 0


def _intervalos_reales(t):
    """Intervalos donde un metodo cerrado puede trabajar (con cambio de signo o con la raiz exacta en la tabla)."""
    return list(t["intervalos"])


def _x(valor):
    """Numero corto para los textos (sin el ruido de 1e-19 cuando es 0)."""
    return "0" if abs(valor) < 1e-9 else f"{valor:.6g}"


def _cambia_de_signo(texto, cerca):
    """¿g(x) cambia de signo cerca del punto? (para proponer resolver g en lugar de √g)."""
    try:
        g = Funcion(texto)
        tg = tabular(g, cerca - 1, cerca + 1, 40)
    except ValueError:
        return False
    return any(iv["a"] - 1e-9 <= cerca <= iv["b"] + 1e-9 for iv in tg["intervalos"])


def antes_de_iterar(metodo, f, t):
    """Lo que conviene saber despues de graficar (paso 2), antes de elegir el intervalo o x0."""
    if t is None:
        return []
    recomendaciones = []
    reales = _intervalos_reales(t)
    puntos = toques(f, t)
    g = radicando(f)

    if puntos and not reales:
        x = puntos[0]
        acciones = []
        if metodo in CERRADOS:
            texto = (f"La curva toca el eje en x ≈ {_x(x)} sin cruzarlo: f no cambia de signo, así que "
                     f"{NOMBRES[metodo]} no puede encerrar esa raíz (Bolzano exige f(a)·f(b) < 0).")
        else:
            texto = (f"La curva toca el eje en x ≈ {_x(x)} sin cruzarlo (raíz doble o en el borde del dominio): "
                     f"{NOMBRES[metodo]} puede acercarse, pero más lento o saliéndose del dominio.")
        if g and _cambia_de_signo(g, x):
            texto += (f" Como √(g) = 0 equivale a g(x) = 0, conviene resolver g(x) = {g}, que sí cambia de "
                      f"signo en x ≈ {_x(x)}.")
            # Biseccion: g puede tener una raiz multiple (2x³ en x = 0) y ahi regla falsa avanza muy lento
            acciones.append(_accion("biseccion", g, x, f"Resolver g(x) = {g} con Bisección"))
        elif metodo in CERRADOS:
            texto += " Newton-Raphson sí llega a una raíz doble (con convergencia lineal)."
            acciones.append(_accion("newton", f.texto, x))
        if acciones or metodo in CERRADOS:
            recomendaciones.append({"tipo": "advertencia", "texto": texto, "acciones": acciones})
    elif reales and all(iv["exacta"] is not None and not _cruza(f, iv["exacta"]) for iv in reales):
        # La raiz cayo justo en la tabla, pero ahi f no cambia de signo (raiz doble o borde del dominio):
        # el metodo la "confirma" porque f = 0 exactamente, no porque la encierre
        x = reales[0]["exacta"]
        texto = (f"f({_x(x)}) = 0 justo en un punto de la tabla, pero f no cambia de signo ahí (toca el eje o es el "
                 f"borde del dominio). {NOMBRES[metodo]} solo la confirma porque el punto cayó en la tabla; con otro "
                 "rango no podría encerrarla.")
        acciones = []
        if g and _cambia_de_signo(g, x):
            texto += f" Para iterar de verdad resuelva g(x) = {g} (√g = 0 equivale a g = 0), que sí cambia de signo."
            acciones.append(_accion("biseccion", g, x, f"Resolver g(x) = {g} con Bisección"))
        recomendaciones.append({"tipo": "info", "texto": texto, "acciones": acciones})
    elif metodo in CERRADOS and not t["intervalos"] and not puntos:
        recomendaciones.append({
            "tipo": "info", "acciones": [],
            "texto": ("Sin un intervalo con cambio de signo no se puede usar un método cerrado. Amplíe el rango; "
                      "si f nunca cambia de signo puede que no tenga raíces reales."),
        })
    return recomendaciones


def bolzano_fallido(metodo, f, t):
    """El usuario escribio un [a, b] que no cumple Bolzano: que intervalo o metodo usar."""
    recomendaciones = []
    reales = _intervalos_reales(t) if t else []
    if reales:
        iv = reales[0]
        recomendaciones.append({
            "tipo": "info", "acciones": [],
            "texto": (f"Use un intervalo donde f cambie de signo, por ejemplo I{iv['numero']} = [{iv['a']:g}, {iv['b']:g}] "
                      "(paso 2)."),
        })
    else:
        recomendaciones += antes_de_iterar(metodo, f, t)
    return recomendaciones


def despues_de_iterar(metodo, f, r, t, x_inicial=None):
    """Despues de resolver: si el metodo fallo o fue muy lento, que conviene usar.
    r = None cuando el metodo no pudo ni empezar (por ejemplo x₁ salio del dominio): se usa x_inicial."""
    recomendaciones = []
    veredicto = (r or {}).get("veredicto")
    reales = _intervalos_reales(t) if t else []
    referencia = (r or {}).get("x0", (r or {}).get("raiz", x_inicial))
    if referencia is None:
        referencia = 0.0
    fallo_abierto = metodo in ("newton", "secante") and (r is None or (veredicto and veredicto["tipo"] != "converge"))

    if fallo_abierto:
        acciones = []
        if reales:
            iv = min(reales, key=lambda iv: 0 if iv["a"] <= referencia <= iv["b"]
                     else min(abs(iv["a"] - referencia), abs(iv["b"] - referencia)))
            texto = (f"{NOMBRES[metodo]} no convergió desde este valor inicial (los métodos abiertos no garantizan "
                     f"convergencia). En I{iv['numero']} = [{iv['a']:g}, {iv['b']:g}] f cambia de signo: bisección o "
                     "regla falsa convergen siempre ahí.")
            x = (iv["a"] + iv["b"]) / 2
            acciones += [_accion("biseccion", f.texto, x), _accion("regla_falsa", f.texto, x)]
            if metodo == "newton":
                acciones.append(_accion("secante", f.texto, x))
        else:
            texto = (f"{NOMBRES[metodo]} no convergió y en el rango graficado no hay un cambio de signo. Pruebe otro "
                     "valor inicial cerca de donde la curva toca el eje.")
        g = radicando(f)
        if g:
            texto += f" Como √(g) = 0 equivale a g(x) = 0, también puede resolver g(x) = {g}."
            acciones.append(_accion("biseccion", g, referencia, f"Resolver g(x) = {g} con Bisección"))
        recomendaciones.append({"tipo": "advertencia", "texto": texto, "acciones": acciones})

    elif r and metodo in CERRADOS and r.get("convergio"):
        n = r["total_iteraciones"]
        lento = (metodo == "regla_falsa" and r.get("extremo_fijo") and not r.get("modificada") and n > 12) or n > 25
        if lento:
            try:
                comparacion = newton_raphson(f, f.derivada(), r["raiz"] + 0.1 * (r["b_inicial"] - r["a_inicial"])
                                             if "a_inicial" in r else r["raiz"], r["tolerancia"], "absoluto", 50)
            except (ValueError, KeyError):
                comparacion = None
            texto = f"{NOMBRES[metodo]} necesitó {n} iteraciones."
            if comparacion and comparacion["convergio"] and comparacion["total_iteraciones"] < n:
                texto += (f" Newton-Raphson llega a la misma raíz en {comparacion['total_iteraciones']} iteraciones "
                          "(convergencia cuadrática).")
            if metodo == "regla_falsa":
                texto += " También puede activar la variante «modificada» en el paso 3."
            recomendaciones.append({"tipo": "info", "texto": texto,
                                    "acciones": [_accion("newton", f.texto, r["raiz"])]})
    return recomendaciones

