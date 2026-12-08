"""Direcciones de red de esta PC (v0.33.0): Wi-Fi del consultorio y red privada para usar el programa desde fuera.

NetBird (y otras redes privadas del mismo tipo) asignan direcciones del rango 100.64.0.0/10. Si la PC tiene una dirección de ese
rango, el programa la muestra como «acceso desde fuera» y la incluye en el certificado https propio.
"""
import ipaddress
import socket

PRIVATE_NET = ipaddress.ip_network("100.64.0.0/10")


def addresses() -> list[str]:
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.168.0.1", 9))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    host = socket.gethostname()
    try:
        for info in socket.getaddrinfo(host, None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    try:
        ips.update(socket.gethostbyname_ex(host)[2])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith(("127.", "169.254.")))


def is_remote_net(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip) in PRIVATE_NET
    except ValueError:
        return False


def split(ips):
    """(direcciones del Wi-Fi/red local, direcciones de la red privada para acceso desde fuera)"""
    return [i for i in ips if not is_remote_net(i)], [i for i in ips if is_remote_net(i)]
