"""Qué dirección hay que dar a los amigos y si se llega desde Internet (1.4.12, foro: Geralt_de_rivia y Def-Leppard).

``comprobar(puerto)`` mira, por orden:
- La dirección de este equipo en la red local y, si hay una red privada como Tailscale (100.64.0.0/10), la de ella.
- La dirección pública, preguntando a un servidor STUN (protocolo estándar RFC 5389: se manda un paquete vacío de 20 bytes
  y contesta desde qué dirección ha llegado). No se manda ningún dato del juego ni de la persona.
- La dirección que tiene el router por fuera, por UPnP (solo lectura; no se abre ni se cambia ningún puerto). Si no es la
  pública, la compañía comparte la dirección entre varios clientes (CGNAT) y abrir puertos no sirve.
- Si el puerto responde al entrar por la dirección pública. Si contesta nuestro servidor, está abierto seguro. Si no
  contesta no se puede asegurar que esté cerrado: muchos routers no dejan dar la vuelta desde dentro.
"""
from __future__ import annotations

import ipaddress
import os
import re
import socket
import struct
import urllib.parse
import urllib.request

from ..nucleo import registro
from ..nucleo.i18n import tr
from . import protocolo

log = registro.log("alcance")
STUN = (("stun.cloudflare.com", 3478), ("stun.l.google.com", 19302))
MAGIA = 0x2112A442
CGNAT = ipaddress.ip_network("100.64.0.0/10")


def direcciones_locales() -> tuple[str, str]:
	"""(dirección en la red local, dirección de Tailscale o parecida). Vacías si no hay."""
	lan = privada = ""
	try:
		with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
			s.connect(("192.0.2.1", 9))                  # no manda nada: solo elige por dónde se saldría
			lan = s.getsockname()[0]
	except OSError:
		pass
	try:
		for d in socket.gethostbyname_ex(socket.gethostname())[2]:
			ip = ipaddress.ip_address(d)
			if ip in CGNAT:
				privada = d
			elif not lan and ip.is_private and not ip.is_loopback:
				lan = d
	except (OSError, ValueError):
		pass
	if lan and ipaddress.ip_address(lan) in CGNAT:
		lan, privada = "", lan
	return lan, privada


def _leer_stun(d: bytes, tid: bytes) -> str:
	if len(d) < 20 or d[8:20] != tid:
		return ""
	i = 20
	while i + 4 <= len(d):
		tipo, largo = struct.unpack(">HH", d[i:i + 4])
		v = d[i + 4:i + 4 + largo]
		if tipo in (0x0020, 0x0001) and len(v) >= 8 and v[1] == 1:
			n = struct.unpack(">I", v[4:8])[0]
			return str(ipaddress.IPv4Address(n ^ MAGIA if tipo == 0x0020 else n))
		i += 4 + largo + (-largo % 4)
	return ""


def direccion_publica(tiempo: float = 2.0) -> str:
	for host in STUN:
		tid = os.urandom(12)
		try:
			with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
				s.settimeout(tiempo)
				s.sendto(struct.pack(">HHI", 1, 0, MAGIA) + tid, host)
				ip = _leer_stun(s.recvfrom(512)[0], tid)
				if ip:
					return ip
		except OSError:
			log.debug("Sin respuesta de %s", host[0])
	return ""


def direccion_del_router(tiempo: float = 2.0) -> str:
	"""La dirección que el router tiene por fuera, preguntándosela por UPnP. Vacía si no contesta."""
	pide = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 1\r\n"
			"ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n\r\n").encode()
	try:
		with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
			s.settimeout(tiempo)
			s.sendto(pide, ("239.255.255.250", 1900))
			r, de = s.recvfrom(4096)
		m = re.search(rb"(?im)^location:\s*(\S+)", r)
		if not m:
			return ""
		url = m.group(1).decode("ascii", "ignore")
		if urllib.parse.urlsplit(url).hostname != de[0] or not ipaddress.ip_address(de[0]).is_private:
			return ""                                    # solo se habla con el router que ha contestado
		with urllib.request.urlopen(url, timeout=tiempo) as x:
			desc = x.read(200_000).decode("utf-8", "ignore")
		for tipo in ("WANIPConnection:1", "WANIPConnection:2", "WANPPPConnection:1"):
			m = re.search(r"<serviceType>urn:schemas-upnp-org:service:" + tipo + r"</serviceType>.*?<controlURL>(.*?)</controlURL>", desc, re.S)
			if not m:
				continue
			control = urllib.parse.urljoin(url, m.group(1).strip())
			if urllib.parse.urlsplit(control).hostname != de[0]:
				continue
			servicio = "urn:schemas-upnp-org:service:" + tipo
			cuerpo = (f'<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
					  f's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:GetExternalIPAddress xmlns:u="{servicio}"/></s:Body></s:Envelope>').encode()
			p = urllib.request.Request(control, cuerpo, {"Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{servicio}#GetExternalIPAddress"'})
			with urllib.request.urlopen(p, timeout=tiempo) as x:
				m = re.search(r"<NewExternalIPAddress>\s*([\d.]+)\s*<", x.read(20_000).decode("utf-8", "ignore"))
			if m:
				return str(ipaddress.IPv4Address(m.group(1)))
	except (OSError, ValueError):
		log.debug("El router no contesta por UPnP", exc_info=True)
	return ""


def responde(host: str, puerto: int, tiempo: float = 3.0) -> bool:
	"""¿Contesta en esa dirección un servidor de Frente Sonoro?"""
	try:
		with socket.create_connection((host, int(puerto)), timeout=tiempo) as s:
			s.settimeout(tiempo)
			s.sendall(protocolo.codificar({"tipo": "hola", "consulta": "info", "protocolo": protocolo.PROTOCOLO}))
			d = b""
			while b"\n" not in d and len(d) < 65536:
				x = s.recv(4096)
				if not x:
					break
				d += x
			return b'"info"' in d
	except OSError:
		return False


def comprobar(puerto: int, abierto_aqui: bool = True) -> dict:
	"""``abierto_aqui``: hay un servidor en marcha en este equipo; sin él no se puede probar si se llega."""
	lan, privada = direcciones_locales()
	publica = direccion_publica()
	router = direccion_del_router()
	compartida = False
	if router:
		ip = ipaddress.ip_address(router)
		compartida = ip in CGNAT or ip.is_private or bool(publica and publica != router)
	return {"puerto": int(puerto), "lan": lan, "privada": privada, "publica": publica, "router": router, "compartida": compartida,
			"en_marcha": abierto_aqui, "abierto": bool(publica) and abierto_aqui and responde(publica, puerto)}


def explicar(r: dict) -> list[str]:
	"""El resultado, en frases para leer."""
	p = r["puerto"]
	out = [tr("El puerto es el {p}, TCP.").format(p=p)]
	if r["lan"]:
		out.append(tr("Para quien esté en tu misma casa o red: {d}").format(d=r["lan"]))
	if r["privada"]:
		out.append(tr("Para quien esté en tu red privada, como Tailscale: {d}. No hace falta abrir puertos.").format(d=r["privada"]))
	if not r["publica"]:
		out.append(tr("No he podido saber tu dirección de Internet. ¿Hay conexión?"))
		return out
	out.append(tr("Para quien entre por Internet: {d}").format(d=r["publica"]))
	if r["abierto"]:
		out.append(tr("El puerto está abierto: se llega a tu servidor desde Internet."))
	elif r["compartida"]:
		out.append(tr("Tu compañía comparte esa dirección entre varios clientes: tu router no la tiene. Así, abrir puertos no sirve. "
					  "Pide a tu compañía una dirección pública propia, o usad todos una red privada como Tailscale."))
	elif not r["en_marcha"]:
		out.append(tr("Todavía no hay ningún servidor abierto en este equipo. Ábrelo y vuelve aquí para probar si se llega desde fuera."))
	else:
		out.append(tr("Desde aquí no consigo entrar por esa dirección. O el puerto está cerrado, o tu router no deja hacer esta prueba desde dentro. "
					  "Mira que el puerto {p} TCP esté abierto en el router hacia {l} y que el cortafuegos de Windows deje pasar el juego. "
					  "Después, pide a un amigo que pruebe a entrar.").format(p=p, l=r["lan"] or tr("este equipo")))
	return out
