# backend/algebra_lineal/parser_ecuaciones.py
# Lee un sistema lineal escrito como texto, una ecuacion por linea:
#     -3x - y + 4z + 5w = -6          10x₁ − x₂ + 2x₃ = 6          2x + 1/2 y = 3 - z
# Acepta signos copiados de un PDF (−), subindices (x₁, x_1), coeficientes enteros,
# decimales o fracciones, y variables o constantes en cualquiera de los dos lados.
import re
from fractions import Fraction

from .fracciones import parse_frac

_SUBINDICES = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_A_SUBINDICE = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
# Orden habitual de las incognitas escritas con una sola letra
_ORDEN_LETRAS = "xyzwtuvsrpqabcdefghijklmno"
_TERMINO = re.compile(r"^(?P<coef>\d*\.?\d*(?:/\d*\.?\d+)?)\*?(?P<var>[a-z]\d*)?$")


def nombre_bonito(nombre):
    """'x1' -> 'x₁' para mostrar."""
    letras = nombre.rstrip("0123456789")
    return letras + nombre[len(letras):].translate(_A_SUBINDICE)


def nombre_latex(nombre):
    """'x1' -> 'x_{1}' para KaTeX."""
    letras = nombre.rstrip("0123456789")
    return letras + (f"_{{{nombre[len(letras):]}}}" if letras != nombre else "")


def _limpiar(linea):
    t = linea.translate(_SUBINDICES).lower()
    for viejo, nuevo in (("−", "-"), ("–", "-"), ("—", "-"), ("·", "*"), ("×", "*"), ("_", ""), (",", ".")):
        t = t.replace(viejo, nuevo)
    t = re.sub(r"\s+", "", t)
    # Coeficientes entre parentesis: (1/2)x -> 1/2x ; -(-3/4)y -> +3/4y ; +(2)z -> +2z
    numero = r"\d*\.?\d+(?:/\d*\.?\d+)?"

    def quitar_parentesis(m):
        signo_fuera, signo_dentro, valor = m.group(1), m.group(2), m.group(3)
        negativo = (signo_fuera == "-") != (signo_dentro == "-")
        return ("-" if negativo else ("+" if signo_fuera else "")) + valor

    # Solo si despues viene una incognita: '2(1)' no es un coeficiente y debe dar error
    t = re.sub(rf"([+-]?)\(([+-]?)({numero})\)\*?(?=[a-z])", quitar_parentesis, t)
    return t.replace("+-", "-").replace("-+", "-")


_SUB = "₀₁₂₃₄₅₆₇₈₉"


def _subindices_al_final(linea):
    """Al copiar del PDF los subindices pueden quedar al final de la linea:
         '2x1 + x − x + 3x = 8 ₂ ₃ ₄'  ->  '2x1 + x₂ − x₃ + 3x₄ = 8'
    Se reparten en orden entre las incognitas que quedaron sin numero."""
    final = re.search(rf"\s((?:[{_SUB}]+\s*)+)$", linea)
    if not final or "=" not in linea[:final.start()]:
        return linea
    subindices = final.group(1).split()
    cuerpo = linea[:final.start()]
    sueltas = list(re.finditer(rf"(?<![A-Za-z])([A-Za-z])(?![A-Za-z0-9{_SUB}])", cuerpo))
    if len(sueltas) != len(subindices):
        return linea
    for m, sub in reversed(list(zip(sueltas, subindices))):
        cuerpo = cuerpo[:m.end()] + sub + cuerpo[m.end():]
    return cuerpo


def _quitar_etiquetas(linea):
    """'1. -3x + y = 2', '(2) x - y = 0', 'Ec. 1: x + y = 2', 'x + y = 4   (3)' -> solo la ecuacion."""
    linea = re.sub(r"^\s*(?:\d+[.)]|\(\d+\)|ec(?:uaci[oó]n)?\.?\s*\d+\s*[:.)])\s+(?=\S)", "", linea,
                   flags=re.IGNORECASE)
    return re.sub(r"(=[^=]*\S)\s+\(\d+\)\s*$", r"\1", linea)


_SOLO_NUMERO = re.compile(r"[-−–]?\d+(?:[.,]\d+)?")


def _unir_fracciones_apiladas(lineas):
    """Al copiar del PDF, una fraccion escrita en dos pisos queda en lineas separadas:
         '0.5x - 0.75y + 2z – 1' / '3' / 'w =' / '181' / '60'   ->   '0.5x - 0.75y + 2z – 1/3 w = 181/60'
    Una linea que es solo un numero es el denominador del numero con que termina la linea anterior; y una
    ecuacion que todavia no tiene su lado derecho sigue en la linea siguiente. Si no hay ninguna linea que sea
    solo un numero, el texto no se toca."""
    if not any(_SOLO_NUMERO.fullmatch(l) for l in lineas):
        return lineas

    def completa(texto):
        izquierda, igual, derecha = texto.partition("=")
        return bool(igual) and bool(derecha.strip())

    unidas, actual = [], None
    for linea in lineas:
        numero = _SOLO_NUMERO.fullmatch(linea)
        if actual is None:
            actual = linea
        elif numero and re.search(r"\d\s*$", actual) and not re.search(r"/\s*\d+(?:[.,]\d+)?\s*$", actual):
            actual = actual.rstrip() + "/" + linea          # denominador del numero anterior
        elif not completa(actual):
            actual = actual.rstrip() + " " + linea          # la ecuacion sigue en esta linea
        else:
            unidas.append(actual)
            actual = linea
    if actual is not None:
        unidas.append(actual)
    return unidas


def _es_texto(linea):
    """Linea de enunciado copiada junto con el sistema ('Resuelva el sistema lineal:', o el resto de un titulo
    partido en dos lineas como 'incógnitas)'). Las incognitas son de una letra, asi que una palabra larga es texto."""
    if "=" in linea:
        return False
    palabras = re.findall(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{4,}", linea)
    return len(palabras) >= 2 or any(len(p) >= 6 for p in palabras)


def _terminos(lado, linea):
    """'-3x+4z-6' -> [(-3, 'x'), (4, 'z'), (-6, None)]."""
    if not lado:
        raise ValueError(f"En «{linea}» falta un lado de la igualdad.")
    if re.search(r"[+-]{2,}|[+-]$", lado):
        raise ValueError(f"En «{linea}» hay dos signos seguidos o un signo sin término después.")
    resultado = []
    for signo, cuerpo in re.findall(r"([+-]?)([^+-]+)", lado):
        encontrado = _TERMINO.match(cuerpo)
        if not encontrado or (not encontrado["coef"] and not encontrado["var"]):
            raise ValueError(f"No se entiende el término «{signo}{cuerpo}» en «{linea}». "
                             "Escriba cada término como 3x, -1/2y o 4.5 (sin productos de variables).")
        coef = parse_frac(encontrado["coef"]) if encontrado["coef"] else Fraction(1)
        resultado.append((-coef if signo == "-" else coef, encontrado["var"]))
    return resultado


def _orden(nombre, apariciones):
    """Clave para ordenar incognitas: x, y, z, w...  o  x1, x2, x3..."""
    letras, numero = re.match(r"([a-z]+)(\d*)", nombre).groups()
    if numero:
        return (1, apariciones[letras], int(numero))
    if len(letras) == 1 and letras in _ORDEN_LETRAS:
        return (0, _ORDEN_LETRAS.index(letras), 0)
    return (2, apariciones[letras], 0)


def parse_ecuaciones(texto):
    """Devuelve (matriz aumentada, m, n, nombres de las incognitas)."""
    return parse_ecuaciones_detalle(texto)[:4]


def parse_ecuaciones_detalle(texto):
    """Como parse_ecuaciones, y ademas las lineas de enunciado que se ignoraron."""
    lineas = [l.strip() for l in re.split(r"[\n;]", texto or "") if l.strip()]
    ignoradas = [l for l in lineas if _es_texto(l)]
    lineas = _unir_fracciones_apiladas([l for l in lineas if not _es_texto(l)])
    lineas = [_quitar_etiquetas(_subindices_al_final(l)) for l in lineas]
    if not lineas:
        raise ValueError("Escriba al menos una ecuación, por ejemplo: 2x + y = 5")
    ecuaciones = []
    apariciones = {}
    for linea in lineas:
        limpia = _limpiar(linea)
        if limpia.count("=") != 1:
            raise ValueError(f"La ecuación «{linea}» debe tener exactamente un signo =.")
        izquierda, derecha = limpia.split("=")
        coeficientes, constante = {}, Fraction(0)
        for lado, signo_lado in ((izquierda, 1), (derecha, -1)):
            for coef, variable in _terminos(lado, linea):
                if variable is None:
                    constante -= signo_lado * coef         # las constantes van al lado derecho
                else:
                    coeficientes[variable] = coeficientes.get(variable, Fraction(0)) + signo_lado * coef
                    apariciones.setdefault(re.match(r"[a-z]+", variable).group(), len(apariciones))
        ecuaciones.append((coeficientes, constante))

    nombres = sorted({v for coefs, _ in ecuaciones for v in coefs}, key=lambda v: _orden(v, apariciones))
    if not nombres:
        raise ValueError("No se encontró ninguna incógnita (x, y, z, w o x1, x2…).")
    matriz = [[coefs.get(v, Fraction(0)) for v in nombres] + [constante] for coefs, constante in ecuaciones]
    return matriz, len(matriz), len(nombres), nombres, ignoradas
