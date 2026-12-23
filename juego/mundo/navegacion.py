"""Rutas por el mapa para cada forma de moverse: a pie, en vehículo de ruedas, de cadenas y por el agua.

Una rejilla de 8 m (la del relieve) con el coste de pisar cada celda; A* con 8 vecinos y después se quitan los puntos
que sobran mientras haya paso en línea recta. La usan los bots y la baliza de ruta del jugador: el «siguiente punto
transitable» es el primer punto de esta ruta, distinto del rumbo directo al destino.
"""
from __future__ import annotations

import heapq
import math

import numpy as np

from .mapa import NIVEL_MAR, Mapa

INF = float("inf")
LOCOMOCIONES = ("pie", "rueda", "oruga", "agua", "agua_profunda")
GRANDES = ("sacos", "erizo", "muro", "roca", "seto", "escombros")
ARBOLES = ("arbol", "abeto", "bambu", "palmera")
CELDAS_POR_PASO = 1500         # de un campo de flujo, en cada paso de la simulación (1.4.12)
MAX_EN_MARCHA = 40


class _Calculo:
	"""Un campo de flujo a medio calcular: Dijkstra desde el destino, que se puede dejar y seguir (1.4.12)."""

	def __init__(self, nav: "Navegacion", clave: tuple):
		loc, celda = clave
		self.n = nav.n
		self.costes = nav._coste_celda(loc)
		self.dist = [INF] * (self.n * self.n)
		self.cola: list = []
		if celda is not None:
			i = celda[1] * self.n + celda[0]
			self.dist[i] = 0.0
			self.cola.append((0.0, i))

	@property
	def hecho(self) -> bool:
		return not self.cola

	def avanzar(self, celdas: int) -> int:
		"""Calcula hasta ese número de celdas y devuelve cuántas le han sobrado. El borde del mapa está siempre cerrado
		(coste infinito), así que ningún vecino se sale de la rejilla."""
		n, costes, dist, cola = self.n, self.costes, self.dist, self.cola
		pop, push, inf = heapq.heappop, heapq.heappush, INF
		while cola and celdas > 0:
			d, i = pop(cola)
			if d > dist[i]:
				continue
			celdas -= 1
			ci = costes[i]
			e, o, s, t = costes[i + 1], costes[i - 1], costes[i + n], costes[i - n]
			for j, cj in ((i + 1, e), (i - 1, o), (i + n, s), (i - n, t)):
				if cj != inf:
					nd = d + (cj + ci) * 0.5
					if nd < dist[j]:
						dist[j] = nd
						push(cola, (nd, j))
			if e != inf:
				if s != inf:
					j = i + n + 1
					nd = d + 1.414 * (costes[j] + ci) * 0.5
					if nd < dist[j]:
						dist[j] = nd
						push(cola, (nd, j))
				if t != inf:
					j = i - n + 1
					nd = d + 1.414 * (costes[j] + ci) * 0.5
					if nd < dist[j]:
						dist[j] = nd
						push(cola, (nd, j))
			if o != inf:
				if s != inf:
					j = i + n - 1
					nd = d + 1.414 * (costes[j] + ci) * 0.5
					if nd < dist[j]:
						dist[j] = nd
						push(cola, (nd, j))
				if t != inf:
					j = i - n - 1
					nd = d + 1.414 * (costes[j] + ci) * 0.5
					if nd < dist[j]:
						dist[j] = nd
						push(cola, (nd, j))
		return celdas


class Navegacion:
	def __init__(self, mapa: Mapa):
		self.mapa = mapa
		self.n = mapa.n
		self.c = mapa.celda
		self._costes: dict = {}
		self._campos: dict = {}               # (forma de moverse, celda) -> distancia desde cada celda
		self._en_marcha: dict = {}            # los que se están calculando a trozos (1.4.12)
		self._costes_viejos: list = []        # formas de moverse cuyos costes hay que rehacer, una por paso
		self._caducados: set = set()          # los que hay que rehacer porque ha cambiado el mapa

	def _coste_celda(self, loc: str) -> list:
		if loc == "submarino":
			loc = "agua_profunda"                  # 1.4.11: en superficie, como un barco de aguas profundas
		if loc not in self._costes:
			self._costes[loc] = self._calcular_costes(loc)
		return self._costes[loc]

	def _calcular_costes(self, loc: str) -> list:
		"""El coste de pisar cada celda. 1.4.12: con numpy, que se rehace en mitad de la partida cada vez que cae una pared
		o se levanta una obra, y celda a celda paraba el juego un tercio de segundo."""
		m, n, c = self.mapa, self.n, self.c
		h = np.asarray(m.alturas, dtype=float)
		fila, col = np.divmod(np.arange(n * n), n)
		x, y = col * c, fila * c
		if loc in ("agua", "agua_profunda"):
			minimo = 1.0 if loc == "agua" else 4.0
			prof = NIVEL_MAR - h
			costes = np.where(prof < minimo + 1.5, 3.0, 1.0)
			costes[prof < minimo] = INF
			for p in m.plataformas:
				costes[(p.x0 - 10 <= x) & (x <= p.x1 + 10) & (p.y0 - 10 <= y) & (y <= p.y1 + 10)] = INF
			costes[(col < 2) | (fila < 2) | (col > n - 3) | (fila > n - 3)] = INF
			return costes.tolist()
		vehiculo = loc != "pie"
		# La pendiente de cada celda no cambia en toda la partida: se calcula una vez.
		pendientes = getattr(self, "_pendientes", None)
		if pendientes is None:
			pendientes = self._pendientes = np.array([m.pendiente(ix * c, iy * c) for iy in range(n) for ix in range(n)])
		limite = {"pie": 42, "rueda": 26, "oruga": 34}[loc]
		costes = 1.0 + pendientes / limite
		for e in m.edificios:
			dentro = (int(e.x0 // c) <= col) & (col <= int(e.x1 // c)) & (int(e.y0 // c) <= fila) & (fila <= int(e.y1 // c))
			costes[dentro] = INF if vehiculo else 12.0      # a pie, por dentro solo si no hay otra
		obst = np.zeros(n * n)
		extra = np.zeros(n * n)
		obstaculos = m.obstaculos
		if obstaculos:
			ox, oy = np.array([o.x for o in obstaculos], dtype=float), np.array([o.y for o in obstaculos], dtype=float)
			radio = np.array([o.radio for o in obstaculos], dtype=float)
			grande = np.array([o.radio >= 1.0 or o.tipo in GRANDES for o in obstaculos], dtype=bool)
			celda = np.rint(oy / c).astype(int) * n + np.rint(ox / c).astype(int)
			vale = grande & (celda >= 0) & (celda < n * n)
			np.maximum.at(obst, celda[vale], radio[vale])
			if vehiculo:
				# 1.4.7: para un vehículo cuentan también los árboles (antes eran invisibles y los bots se estrellaban
				# contra ellos) y el borde de lo grande, con la anchura del vehículo. Encarecen la celda, no la cierran:
				# un bosque se cruza si no hay otro camino. Los de cadenas tumban los árboles: les cuestan poco.
				arbol = np.array([o.tipo in ARBOLES for o in obstaculos], dtype=bool)
				sube = np.where(grande, 4.0, np.where(arbol, 0.4 if loc == "oruga" else 1.5, 0.0))
				r = radio + 2.5
				x0, x1 = ((ox - r) / c + 0.5).astype(int), ((ox + r) / c + 0.5).astype(int)
				y0, y1 = ((oy - r) / c + 0.5).astype(int), ((oy + r) / c + 0.5).astype(int)
				for dx in range(int((x1 - x0).max()) + 1):
					for dy in range(int((y1 - y0).max()) + 1):
						jx, jy = x0 + dx, y0 + dy
						v = (sube > 0) & (jx <= x1) & (jy <= y1) & (jx >= 0) & (jx < n) & (jy >= 0) & (jy < n)
						np.add.at(extra, jy[v] * n + jx[v], sube[v])
		hay = obst > 0
		if vehiculo:
			costes[hay] = INF
			superficie = np.asarray(m.superficies)
			costes[np.isin(superficie, (4, 5, 9))] *= 0.6         # los vehículos prefieren caminos
			costes += np.minimum(extra, 6.0)
		else:
			costes[hay] += 2
			costes[obst > 1.5] = INF
		costes[pendientes > limite] = INF
		sobre = np.zeros(n * n, dtype=bool)
		for p in m.plataformas:
			if p.alto < 5:
				sobre |= (p.x0 <= x) & (x <= p.x1) & (p.y0 <= y) & (y <= p.y1)
		if vehiculo:
			costes[sobre] = INF
		moja = (h < NIVEL_MAR - 0.3) & ~sobre
		if vehiculo:
			costes[moja] = np.where(h[moja] < -0.8, INF, 3.0)
		else:
			costes[moja] = np.where(h[moja] > -1.2, 1.0, 6.0)      # vadear o nadar
		costes[(col < 1) | (fila < 1) | (col > n - 2) | (fila > n - 2)] = INF
		return costes.tolist()

	def celda(self, x: float, y: float) -> tuple[int, int]:
		return (min(max(int(round(x / self.c)), 0), self.n - 1), min(max(int(round(y / self.c)), 0), self.n - 1))

	def transitable(self, x: float, y: float, loc: str = "pie") -> bool:
		ix, iy = self.celda(x, y)
		return self._coste_celda(loc)[iy * self.n + ix] < INF

	def _cercana_transitable(self, ix: int, iy: int, costes: list, radio: int = 12):
		n = self.n
		if costes[iy * n + ix] < INF:
			return ix, iy
		for r in range(1, radio + 1):
			mejor = None
			for dx in range(-r, r + 1):
				for dy in (-r, r) if abs(dx) != r else range(-r, r + 1):
					jx, jy = ix + dx, iy + dy
					if 0 <= jx < n and 0 <= jy < n and costes[jy * n + jx] < INF:
						d = dx * dx + dy * dy
						if mejor is None or d < mejor[0]:
							mejor = (d, jx, jy)
			if mejor:
				return mejor[1], mejor[2]
		return None

	def ruta(self, origen, destino, loc: str = "pie", max_nodos: int = 40000) -> list[tuple[float, float]] | None:
		"""Lista de puntos (x, y) desde origen (sin incluirlo) hasta destino. None si no hay camino."""
		costes = self._coste_celda(loc)
		n, c = self.n, self.c
		a = self._cercana_transitable(*self.celda(origen[0], origen[1]), costes)
		b = self._cercana_transitable(*self.celda(destino[0], destino[1]), costes)
		if a is None or b is None:
			return None
		ia, ib = a[1] * n + a[0], b[1] * n + b[0]
		if ia == ib:
			return [(destino[0], destino[1])]
		bx, by = b
		abiertos = [(0.0, ia)]
		g = {ia: 0.0}
		padre = {ia: -1}
		vecinos = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414))
		explorados = 0
		while abiertos:
			_, i = heapq.heappop(abiertos)
			if i == ib:
				break
			explorados += 1
			if explorados > max_nodos:
				return None
			ix, iy = i % n, i // n
			gi = g[i]
			for dx, dy, dc in vecinos:
				jx, jy = ix + dx, iy + dy
				if not (0 <= jx < n and 0 <= jy < n):
					continue
				j = jy * n + jx
				cj = costes[j]
				if cj == INF:
					continue
				if dx and dy and (costes[iy * n + jx] == INF or costes[jy * n + ix] == INF):
					continue
				ng = gi + dc * (cj + costes[i]) * 0.5
				if ng < g.get(j, INF):
					g[j] = ng
					padre[j] = i
					heapq.heappush(abiertos, (ng + math.hypot(bx - jx, by - jy), j))
		if ib not in padre:
			return None
		celdas = []
		i = ib
		while i != -1:
			celdas.append(i)
			i = padre[i]
		celdas.reverse()
		puntos = [((i % n) * c, (i // n) * c) for i in celdas]
		puntos = self._suavizar(puntos, costes)
		if puntos and math.hypot(puntos[-1][0] - destino[0], puntos[-1][1] - destino[1]) < c * 1.5:
			puntos[-1] = (destino[0], destino[1])
		return puntos[1:] if len(puntos) > 1 else puntos

	# ------------------------------------------------------------------ campos de flujo
	def campo(self, destino, loc: str = "pie") -> list:
		"""Distancia (coste) desde cada celda al destino: con ella cada bot sabe hacia dónde ir sin buscar una ruta.

		Se calcula una vez por destino y forma de moverse (Dijkstra sobre toda la rejilla) y se guarda. Este método lo
		termina en el acto si hace falta; durante la partida se pide antes con ``pedir_campo``, que lo reparte.
		"""
		clave = self._clave_campo(destino, loc)
		dist = self._campos.get(clave)
		if dist is None:
			calculo = self._en_marcha.pop(clave, None)
			if calculo is None:
				calculo = _Calculo(self, clave)
			calculo.avanzar(1 << 60)
			dist = self._guardar_campo(clave, calculo.dist)
		return dist

	def _clave_campo(self, destino, loc: str) -> tuple:
		return loc, self._cercana_transitable(*self.celda(destino[0], destino[1]), self._coste_celda(loc))

	def _guardar_campo(self, clave: tuple, dist: list) -> list:
		self._campos.pop(clave, None)
		if len(self._campos) > 160:
			viejo = next(iter(self._campos))
			del self._campos[viejo]
			self._caducados.discard(viejo)
		self._campos[clave] = dist
		self._caducados.discard(clave)
		return dist

	def tiene_campo(self, destino, loc: str = "pie") -> bool:
		return self._clave_campo(destino, loc) in self._campos

	def pedir_campo(self, destino, loc: str = "pie") -> bool:
		"""¿Está ya el campo hacia ese destino? Si no, se apunta para calcularlo a trozos en ``avanzar`` (1.4.12). Uno
		caducado, porque ha cambiado el mapa, se sigue usando mientras se rehace."""
		clave = self._clave_campo(destino, loc)
		listo = clave in self._campos
		if (not listo or clave in self._caducados) and not self._costes_viejos and clave not in self._en_marcha and len(self._en_marcha) < MAX_EN_MARCHA:
			self._en_marcha[clave] = _Calculo(self, clave)
		return listo

	def avanzar(self, celdas: int = CELDAS_POR_PASO) -> None:
		"""Un trozo de los campos pedidos. Un número fijo de celdas, no un tiempo: así la misma semilla da la misma partida
		en cualquier equipo."""
		if self._costes_viejos:
			loc = self._costes_viejos.pop()
			self._costes[loc] = self._calcular_costes(loc)
			return
		while celdas > 0 and self._en_marcha:
			clave, calculo = next(iter(self._en_marcha.items()))
			celdas = calculo.avanzar(celdas)
			if calculo.hecho:
				del self._en_marcha[clave]
				self._guardar_campo(clave, calculo.dist)

	def mapa_cambiado(self, campos: bool = True) -> None:
		"""Ha caído una pared o se ha levantado una obra. ``campos``: puede cambiar mucho por dónde se va."""
		self._costes_viejos = list(self._costes)
		if campos:
			self._caducados = set(self._campos)
			self._en_marcha.clear()

	def paso_campo(self, x: float, y: float, destino, loc: str = "pie", adelanto: int = 4):
		"""El siguiente punto hacia el destino siguiendo su campo de flujo (unas celdas por delante). None si no hay camino."""
		dist = self.campo(destino, loc)
		n = self.n
		ix, iy = self.celda(x, y)
		i = iy * n + ix
		if dist[i] == INF:
			# Pegado a un seto o a un muro: la celda de al lado que más acerca **de este lado**. Antes se cogía la mejor aunque
			# estuviera al otro lado, y el soldado se quedaba empujando contra el seto para siempre (1.4.12).
			vecinas = []
			for dx in (-1, 0, 1):
				for dy in (-1, 0, 1):
					jx, jy = ix + dx, iy + dy
					if 0 <= jx < n and 0 <= jy < n and dist[jy * n + jx] < INF:
						vecinas.append((dist[jy * n + jx], jy * n + jx))
			if not vecinas:
				return None
			vecinas.sort()
			if loc == "pie":
				for _, j in vecinas:
					q = ((j % n) * self.c, (j // n) * self.c)
					if self._sin_tropiezo((x, y), q):
						return q
			i = vecinas[0][1]
		for _ in range(adelanto):
			ix, iy = i % n, i // n
			mejor = i
			for dx in (-1, 0, 1):
				for dy in (-1, 0, 1):
					jx, jy = ix + dx, iy + dy
					if 0 <= jx < n and 0 <= jy < n:
						j = jy * n + jx
						if dist[j] < dist[mejor]:
							mejor = j
			if mejor == i:
				break
			i = mejor
		return ((i % n) * self.c, (i // n) * self.c)

	def paso_campo_recto(self, x: float, y: float, destino, loc: str = "pie", adelanto: int = 4):
		"""Como paso_campo, pero el punto más lejano (de «adelanto» celdas a una) al que se llega en línea recta sin pisar
		celdas cerradas ni mucho más caras. Así un vehículo no recorta la esquina de una casa, un seto o un bosquecillo
		por ir derecho a un punto que está cuatro celdas más allá (1.4.7)."""
		costes = self._coste_celda(loc)
		p = None
		for k in range(adelanto, 0, -1):
			p = self.paso_campo(x, y, destino, loc, adelanto=k)
			if p is None or self._recta_libre((x, y), p, costes):
				return p
		return p

	def _sin_tropiezo(self, p, q) -> bool:
		"""¿Se puede andar de p a q en línea recta sin tropezar con un obstáculo? Lo que ya se toca al salir no cuenta si
		q queda más lejos de ello (se está pegado a un seto y se quiere salir)."""
		dx, dy = q[0] - p[0], q[1] - p[1]
		l2 = dx * dx + dy * dy
		if l2 < 1e-6:
			return True
		vistos = set()
		for f in (0.0, 0.5, 1.0):
			for o in self.mapa.obstaculos_cerca(p[0] + dx * f, p[1] + dy * f):
				if id(o) in vistos or getattr(o, "alto", 2.0) < 0.6:
					continue
				vistos.add(id(o))
				t = max(0.0, min(1.0, ((o.x - p[0]) * dx + (o.y - p[1]) * dy) / l2))
				d = math.hypot(p[0] + dx * t - o.x, p[1] + dy * t - o.y)
				if d < o.radio + 0.4 and not (t < 0.05 and math.hypot(p[0] - o.x, p[1] - o.y) <= d + 0.05):
					return False
		return True

	def recta_libre(self, p, q, loc: str = "pie") -> bool:
		"""¿Se puede ir de p a q en línea recta sin pisar celdas cerradas ni mucho más caras para esa forma de moverse?"""
		return self._recta_libre(p, q, self._coste_celda(loc))

	def _recta_libre(self, p, q, costes) -> bool:
		d = math.hypot(q[0] - p[0], q[1] - p[1])
		pasos = max(1, int(d / (self.c * 0.5)))
		base = costes[self.celda(*p)[1] * self.n + self.celda(*p)[0]]
		for k in range(1, pasos + 1):
			t = k / pasos
			ix, iy = self.celda(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
			cc = costes[iy * self.n + ix]
			if cc == INF or cc > max(base, 1.0) * 2.5:
				return False
		return True

	def _suavizar(self, puntos, costes):
		if len(puntos) < 3:
			return puntos
		out = [puntos[0]]
		i = 0
		while i < len(puntos) - 1:
			j = len(puntos) - 1
			while j > i + 1 and not self._recta_libre(puntos[i], puntos[j], costes):
				j -= 1
			out.append(puntos[j])
			i = j
		return out
