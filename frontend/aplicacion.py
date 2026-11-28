# frontend/aplicacion.py
# Marco principal: barra lateral con los modulos, buscador rapido (Ctrl + K) y el area de contenido.
from typing import Callable, NamedTuple

from nicegui import ui

from .componentes import caja, html
from .formato import escapar
from .modulos import abiertos, biseccion, conversor, ecuaciones, inicio, iterativos, matrices, regla_falsa, romanos, vectores


class Modulo(NamedTuple):
    id: str
    nombre: str
    corto: str        # nombre en la barra lateral (cabe en una linea)
    icono: str
    construir: Callable
    nuevo: bool
    descripcion: str  # se muestra en la pantalla principal y en el buscador
    claves: str = ""  # palabras extra para el buscador


# Registro de modulos por grupo (en este orden aparecen en la barra lateral y en el inicio)
GRUPOS = [
    ("Sistemas de ecuaciones", [
        Modulo("gauss_jordan", "Gauss-Jordan", "Gauss-Jordan", "functions",
               lambda: ecuaciones.construir("gauss_jordan"), False,
               "Lleva [A | B] a la forma escalonada reducida. Solución única, infinitas (forma paramétrica) o ninguna.",
               "sistema ecuaciones lineal gauss jordan reducida rectangular parametrica rango"),
        Modulo("gauss", "Eliminación de Gauss", "Eliminación de Gauss", "stairs",
               lambda: ecuaciones.construir("gauss"), False,
               "Escalona [A | B] y despeja con sustitución hacia atrás.",
               "sistema ecuaciones lineal gauss escalonada sustitucion atras"),
        Modulo("pivote", "Gauss con pivoteo parcial", "Gauss con pivoteo", "swap_vert",
               lambda: ecuaciones.construir("pivote"), False,
               "Como Gauss, pero sube la fila con el pivote de mayor |valor| (menos error de redondeo).",
               "sistema ecuaciones lineal pivote parcial pivoteo"),
        Modulo("iterativos", "Jacobi y Gauss-Seidel", "Jacobi y Gauss-Seidel", "autorenew", iterativos.construir, False,
               "Métodos iterativos para A·x = b: tabla de iteraciones, paso a paso, gráficas y convergencia.",
               "jacobi gauss seidel iterativo dominancia diagonal convergencia"),
    ]),
    ("Matrices y vectores", [
        Modulo("matrices", "Matrices", "Matrices", "grid_on", matrices.construir, False,
               "Determinante e inversa (con comprobación), LU, cofactores, producto, x = A⁻¹b y 2A + B.",
               "determinante inversa cofactores lu producto suma resta expresion rectangular"),
        Modulo("vectores", "Vectores Rⁿ", "Vectores Rⁿ", "north_east", vectores.construir, False,
               "Operaciones con vectores, combinación lineal e independencia lineal (rango y relación).",
               "combinacion lineal independencia dependencia rango"),
    ]),
    ("Métodos cerrados", [
        Modulo("biseccion", "Método de Bisección", "Bisección", "my_location", biseccion.construir, False,
               "Encierra la raíz en [a, b] y lo parte a la mitad hasta que el error sea menor que E.",
               "biseccion cerrado intervalo bolzano raiz no lineal"),
        Modulo("regla_falsa", "Método de Regla Falsa", "Regla falsa", "timeline", regla_falsa.construir, False,
               "Une (a, f(a)) y (b, f(b)) con una recta y usa su corte con el eje x. Incluye la variante modificada.",
               "falsa posicion regula falsi cerrado intervalo raiz no lineal"),
    ]),
    ("Métodos abiertos", [
        Modulo("newton", "Método de Newton-Raphson", "Newton-Raphson", "trending_up", abiertos.construir_newton, False,
               "Desde x₀ sigue la recta tangente. Calcula f'(x) automáticamente.",
               "tangente derivada abierto raiz ecuacion no lineal"),
        Modulo("secante", "Método de la Secante", "Secante", "insights", abiertos.construir_secante, False,
               "Con x₀ y x₁ traza la recta secante, sin necesitar la derivada.",
               "secante abierto raiz ecuacion dos puntos no lineal"),
    ]),
    ("Sistemas numéricos", [
        Modulo("conversor", "Conversor de bases", "Conversor de bases", "swap_horiz", conversor.construir, False,
               "Convierte números entre bases mostrando el procedimiento.", "binario octal hexadecimal"),
        Modulo("romanos", "Números romanos", "Números romanos", "account_balance", romanos.construir, False,
               "Convierte y opera con romanos del I al MMMCMXCIX.", "romano"),
    ]),
]
INICIO = "inicio"
METODOS_DE_RAICES = ("newton", "secante", "biseccion", "regla_falsa")


class Aplicacion:
    def __init__(self):
        self.activo = INICIO
        self.marcador = True   # trazo amarillo detras de los resultados
        self.vistas = {}       # id -> contenedor de la vista (se muestra u oculta)
        self.instancias = {}   # id -> objeto de la vista (para cargarle una funcion desde el inicio)
        self.items_menu = {}   # id -> elemento de la barra lateral (se le cambia la clase "activo")

        with caja("fondo"):
            for _ in range(5):
                ui.element("span")

        # Los paneles flotan sobre el fondo: asi el vidrio tiene algo que refractar
        with caja("marco"):
            self.menu()
            with caja("contenido"):
                # Todas las vistas se crean una vez; asi no se pierde lo escrito al cambiar de modulo
                # Las vistas ocultas usan visibility (clase .oculta), no display: none. Con display: none el
                # navegador reiniciaria todas las animaciones internas al mostrarlas y la entrada parpadearia.
                with caja("vista entrar") as vista:
                    inicio.construir(GRUPOS, self.elegir, self.resolver_desde_inicio)
                self.vistas[INICIO] = vista
                for _, modulos in GRUPOS:
                    for modulo in modulos:
                        with caja("vista entrar" + ("" if modulo.id == self.activo else " oculta")) as vista:
                            self.instancias[modulo.id] = modulo.construir()
                        self.vistas[modulo.id] = vista
        # Los metodos de raices recomiendan otro metodo cuando el suyo no sirve: un boton lo abre ya resuelto
        for id_metodo in METODOS_DE_RAICES:
            self.instancias[id_metodo].abrir_metodo = self.abrir_recomendado
        self.instancias["iterativos"].abrir_sistema = self.abrir_en_gauss_jordan

        self.buscador()
        # Ctrl + K (o Cmd + K) abre el buscador desde cualquier parte. Se evita que el navegador
        # use el atajo para su propia barra de busqueda.
        ui.on("abrir_buscador", self.abrir_buscador)
        ui.add_body_html("""
<script>
  document.addEventListener('keydown', function (ev) {
    if ((ev.ctrlKey || ev.metaKey) && !ev.repeat && (ev.key === 'k' || ev.key === 'K')) {
      ev.preventDefault();
      if (window.emitEvent) window.emitEvent('abrir_buscador');
    }
  });
</script>
""")

    # ------------------------------------------------------------------
    # Barra lateral
    # ------------------------------------------------------------------
    def menu(self):
        # El vidrio va en .lateral y el desplazamiento en .lateral-interior: asi el fondo cubre toda la barra
        # aunque haya mas modulos de los que caben en la pantalla
        with caja("vidrio lateral"), caja("lateral-interior desplazable"):
            with caja("marca") as marca:
                html("∑", "logo")
                html("<h1>Calculadora</h1><p>Álgebra y métodos</p>", "nombre-marca")
            marca.style("cursor:pointer").on("click", lambda: self.elegir(INICIO))
            with caja("buscar-menu") as buscar:
                ui.icon("search")
                html("Buscar módulo", "buscar-texto")
                html("Ctrl K", "tecla")
            buscar.on("click", self.abrir_buscador)
            self.item_menu(INICIO, "Inicio", "space_dashboard")
            for titulo, modulos in GRUPOS:
                html(escapar(titulo), "grupo-menu")
                for modulo in modulos:
                    self.item_menu(modulo.id, modulo.corto, modulo.icono, modulo.nuevo)
            with caja("pie-menu"):
                self.interruptor = html(self._texto_interruptor(), "interruptor-marcador")
                self.interruptor.props('title="Resaltar los resultados con un marcador amarillo"')
                self.interruptor.on("click", self.alternar_marcador)

    def item_menu(self, id_modulo, nombre, icono, nuevo=False):
        item = caja("item-menu" + (" activo" if id_modulo == self.activo else "")).mark(f"menu-{id_modulo}")
        with item:
            ui.icon(icono)
            html(escapar(nombre), "item-nombre")
        item.on("click", lambda m=id_modulo: self.elegir(m))
        self.items_menu[id_modulo] = item

    def elegir(self, id_modulo):
        if id_modulo == self.activo or id_modulo not in self.vistas:
            return
        anterior, vista = self.vistas[self.activo], self.vistas[id_modulo]
        # Solo cambian clases: no se redibuja la barra lateral ni la vista
        anterior.classes(add="oculta")
        vista.classes(remove="oculta")
        self.items_menu[self.activo].classes(remove="activo")
        self.items_menu[id_modulo].classes(add="activo")
        self.activo = id_modulo
        # Se repite la animacion de entrada (solo del contenedor) y se vuelve arriba. Se usa el cliente
        # de la vista: el boton que pidio el cambio pudo haberse redibujado (y su contexto ya no existe)
        vista.client.run_javascript(
            f"const v = document.getElementById('{vista.html_id}');"
            "if (v) { v.classList.remove('oculta'); v.classList.remove('entrar'); void v.offsetWidth; "
            "v.classList.add('entrar'); }"
            "document.querySelector('.contenido')?.scrollTo({top: 0});"
        )

    def _texto_interruptor(self):
        return (f'<span class="material-icons">{"border_color" if self.marcador else "format_color_reset"}</span>'
                f'Resaltar: {"sí" if self.marcador else "no"}')

    def alternar_marcador(self):
        self.marcador = not self.marcador
        ui.run_javascript(f"document.body.classList.toggle('sin-marcador', {'false' if self.marcador else 'true'})")
        self.interruptor.set_content(self._texto_interruptor())

    def abrir_en_gauss_jordan(self, texto):
        """Jacobi y Gauss-Seidel no convergieron: el mismo sistema se resuelve por Gauss-Jordan."""
        self.instancias["gauss_jordan"].cargar(texto)
        self.elegir("gauss_jordan")

    async def abrir_recomendado(self, id_metodo, texto, x_cercano=None, tolerancia=None):
        """Un metodo de raices recomendo otro: se abre con la funcion cargada y, si hay de donde partir,
        se resuelve de una vez (con la misma tolerancia)."""
        vista = self.instancias[id_metodo]
        if not await vista.abrir_con_funcion(texto, x_cercano):
            return
        if tolerancia:
            vista.estado.tolerancia = tolerancia
        # El error absoluto existe en los cuatro metodos y sirve aunque la raiz sea 0 (el relativo no)
        vista.estado.criterio = "absoluto"
        t = vista.estado.tabulacion
        if t and t["intervalos"]:
            await vista.resolver()
        self.elegir(id_metodo)

    async def resolver_desde_inicio(self, id_modulo, texto, x_cercano=None):
        """La pantalla principal pide resolver una funcion o ecuacion con un metodo de raices."""
        vista = self.instancias.get(id_modulo)
        if vista is None or not hasattr(vista, "abrir_con_funcion"):
            self.elegir(id_modulo)
            return
        if await vista.abrir_con_funcion(texto, x_cercano):
            self.elegir(id_modulo)

    # ------------------------------------------------------------------
    # Buscador rapido (Ctrl + K)
    # ------------------------------------------------------------------
    def _todos(self):
        lista = [("inicio", "Inicio", "space_dashboard", "Pantalla principal con la resolución rápida", "Inicio", "")]
        for grupo, modulos in GRUPOS:
            lista += [(m.id, m.nombre, m.icono, m.descripcion, grupo, m.claves) for m in modulos]
        return lista

    def buscador(self):
        self.consulta = ""
        with ui.dialog() as self.dialogo_buscar, caja("vidrio buscador"):
            with caja("buscador-cabeza"):
                ui.icon("search")
                self.entrada_buscar = ui.input(placeholder="Buscar un método o herramienta…",
                                               on_change=lambda e: self._filtrar(e.value or ""))
                self.entrada_buscar.props("borderless dense autofocus spellcheck=false").classes("buscador-entrada")
                self.entrada_buscar.on("keydown.enter", self._abrir_primero)
                html("Esc", "tecla")
            self.resultados_buscar()
            html('<div class="buscador-pie"><span class="tecla">Enter</span> abrir el primero &nbsp;·&nbsp; '
                 '<span class="tecla">Esc</span> cerrar</div>')

    def _coincidencias(self):
        palabras = self.consulta.lower().split()
        quitar = str.maketrans("áéíóúñ", "aeioun")
        resultado = []
        for item in self._todos():
            texto = " ".join(item[1:]).lower().translate(quitar)
            if all(p.translate(quitar) in texto for p in palabras):
                resultado.append(item)
        return resultado

    @ui.refreshable_method
    def resultados_buscar(self):
        coincidencias = self._coincidencias()
        with caja("buscador-lista"):
            if not coincidencias:
                html('<div class="texto-suave" style="padding:18px">No hay módulos con ese nombre.</div>')
            for indice, (id_modulo, nombre, icono, descripcion, grupo, _) in enumerate(coincidencias):
                with caja("buscador-item" + (" primero" if indice == 0 else "")) as fila:
                    html(f'<span class="material-icons">{icono}</span>', "buscador-icono")
                    html(f'<div class="buscador-nombre">{escapar(nombre)}</div>'
                         f'<div class="buscador-detalle">{escapar(descripcion)}</div>')
                    html(escapar(grupo), "buscador-grupo")
                fila.on("click", lambda m=id_modulo: self._ir_desde_buscador(m))

    def _filtrar(self, texto):
        self.consulta = texto
        self.resultados_buscar.refresh()

    def _abrir_primero(self):
        coincidencias = self._coincidencias()
        if coincidencias:
            self._ir_desde_buscador(coincidencias[0][0])

    def _ir_desde_buscador(self, id_modulo):
        self.dialogo_buscar.close()
        self.elegir(id_modulo)

    def abrir_buscador(self):
        self.consulta = ""
        self.entrada_buscar.value = ""
        self.resultados_buscar.refresh()
        self.dialogo_buscar.open()
        ui.run_javascript("setTimeout(() => document.querySelector('.buscador-entrada input')?.focus(), 120)")
