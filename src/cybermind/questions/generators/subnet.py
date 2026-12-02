"""Exercices de sous-réseaux calculés avec le module ``ipaddress``.

Chaque exercice est **calculé**, donc toujours juste, et accompagné d'une
correction détaillant la méthode (pas seulement le résultat). Les énoncés
sont générés de façon déterministe (graine fixe) : les identifiants sont
stables d'une installation à l'autre et l'historique reste cohérent.
"""
from __future__ import annotations

import ipaddress
import random

SEED = 20240424


def _mask(prefix: int) -> str:
    return str(ipaddress.IPv4Network(f"0.0.0.0/{prefix}").netmask)


def _block(prefix: int) -> tuple[int, int]:
    """(numéro 1..4 de l'octet « intéressant », valeur du masque dans cet octet)."""
    octets = [int(o) for o in _mask(prefix).split(".")]
    for k, value in enumerate(octets):
        if value < 255:
            return k + 1, value
    return 4, 255


def _base(qid: str, level: int, prompt: str, sub: str) -> dict:
    return {
        "id": qid, "domain": "network", "subdomain": sub, "level": level,
        "type": "network_calc", "prompt": prompt, "time": 90 if level <= 2 else 150,
        "skills": ["Calcul de sous-réseaux", "CIDR"], "sources": ["RFC 4632 (CIDR)", "RFC 950"],
        "generated": True,
    }


def hosts_question(i: int, prefix: int) -> dict:
    hosts = 2 ** (32 - prefix) - 2
    q = _base(f"net-gen-hosts-{prefix}", 2 if prefix in (24, 25, 26) else 3,
              f"Combien d'adresses d'hôtes utilisables offre un sous-réseau IPv4 /{prefix} ?", "Subnetting")
    q.update({
        "format": "numeric", "accept": [hosts],
        "expected": f"{hosts} hôtes utilisables",
        "explanation": (f"Un /{prefix} laisse {32 - prefix} bits pour la partie hôte : 2^{32 - prefix} = "
                        f"{2 ** (32 - prefix)} adresses. On retire l'adresse réseau (tous les bits hôte à 0) et "
                        f"l'adresse de diffusion (tous à 1) : {2 ** (32 - prefix)} − 2 = {hosts}."),
        "example": f"Masque /{prefix} = {_mask(prefix)}.",
        "command": f"ipcalc 192.168.1.0/{prefix}   # ou : python3 -c \"import ipaddress;print(ipaddress.ip_network('10.0.0.0/{prefix}').num_addresses-2)\"",
        "pitfall": "Oublier de retirer 2 adresses (réseau et broadcast). Exception : /31 (liens point à point, RFC 3021) et /32 (hôte unique).",
        "followup": f"Quel préfixe minimal faut-il pour {hosts + 1} hôtes ?",
    })
    return q


def network_question(rng: random.Random, i: int) -> dict:
    prefix = rng.choice([19, 20, 21, 22, 25, 26, 27, 28, 29])
    ip = ipaddress.IPv4Address(rng.choice([10 << 24, (172 << 24) | (16 << 16), (192 << 24) | (168 << 16)]) + rng.randrange(1, 65000))
    net = ipaddress.IPv4Network(f"{ip}/{prefix}", strict=False)
    octet, mask_value = _block(prefix)
    block = 256 - mask_value
    q = _base(f"net-gen-netaddr-{i:02d}", 4 if prefix <= 22 else 3, f"Quelle est l'adresse du réseau auquel appartient {ip}/{prefix} ?", "Subnetting")
    q.update({
        "format": "text", "accept": [rf"^{str(net.network_address).replace('.', r'\.')}(/{prefix})?$"],
        "expected": f"{net.network_address}/{prefix}",
        "explanation": (f"Masque /{prefix} = {_mask(prefix)}. L'octet « intéressant » est le n°{octet} ; la taille de "
                        f"bloc y vaut 256 − {mask_value} = {block}. On prend le multiple de {block} inférieur ou égal à "
                        f"la valeur de l'octet : le réseau est {net.network_address}, la diffusion {net.broadcast_address}."),
        "example": f"Plage d'hôtes : {net.network_address + 1} → {net.broadcast_address - 1}.",
        "command": f"ipcalc {ip}/{prefix}",
        "pitfall": "Faire le ET logique sur le mauvais octet, ou confondre adresse réseau et première adresse utilisable.",
        "followup": f"Quelle est l'adresse de diffusion de ce réseau ? ({net.broadcast_address})",
    })
    return q


def broadcast_question(rng: random.Random, i: int) -> dict:
    prefix = rng.choice([20, 22, 23, 26, 27, 28, 29, 30])
    ip = ipaddress.IPv4Address((10 << 24) + rng.randrange(1, 2 ** 20))
    net = ipaddress.IPv4Network(f"{ip}/{prefix}", strict=False)
    q = _base(f"net-gen-bcast-{i:02d}", 3, f"Quelle est l'adresse de diffusion (broadcast) du réseau contenant {ip}/{prefix} ?", "Subnetting")
    q.update({
        "format": "text", "accept": [rf"^{str(net.broadcast_address).replace('.', r'\.')}$"],
        "expected": str(net.broadcast_address),
        "explanation": (f"Réseau : {net.network_address}/{prefix} ({net.num_addresses} adresses). La diffusion est la "
                        f"dernière adresse du bloc : {net.network_address} + {net.num_addresses - 1} = {net.broadcast_address}."),
        "command": f"ipcalc {ip}/{prefix}",
        "pitfall": "Ajouter la taille du bloc au lieu de (taille − 1), ce qui donne l'adresse du réseau suivant.",
        "followup": "Combien d'hôtes utilisables dans ce réseau ?",
    })
    return q


def prefix_for_hosts(i: int, hosts: int) -> dict:
    prefix = 32
    while 2 ** (32 - prefix) - 2 < hosts:
        prefix -= 1
    q = _base(f"net-gen-pfx-{hosts}", 3, f"Quel est le préfixe CIDR le plus long (le plus petit réseau) permettant d'adresser {hosts} hôtes ?", "VLSM")
    q.update({
        "format": "text", "accept": [rf"^/?{prefix}$", rf"^{_mask(prefix).replace('.', r'\.')}$"],
        "expected": f"/{prefix} ({_mask(prefix)}), soit {2 ** (32 - prefix) - 2} hôtes",
        "explanation": (f"Il faut h bits d'hôte tels que 2^h − 2 ≥ {hosts}. h = {32 - prefix} donne "
                        f"{2 ** (32 - prefix) - 2} ≥ {hosts}, alors que h = {31 - prefix} ne donne que "
                        f"{max(0, 2 ** (31 - prefix) - 2)}. Préfixe = 32 − {32 - prefix} = /{prefix}."),
        "pitfall": "Choisir 2^h ≥ hôtes sans retirer les deux adresses réservées.",
        "followup": "En VLSM, pourquoi attribue-t-on d'abord les plus grands sous-réseaux ?",
    })
    q["level"] = 4 if hosts >= 500 else 3
    return q


def same_subnet(rng: random.Random, i: int) -> dict:
    prefix = rng.choice([25, 26, 27, 28])
    base = ipaddress.IPv4Network(f"192.168.{rng.randrange(0, 255)}.0/{prefix}", strict=False)
    net = ipaddress.IPv4Network(f"{base.network_address}/{prefix}")
    a = net.network_address + rng.randrange(1, net.num_addresses - 1)
    same = rng.random() < 0.5
    if same:
        b = net.network_address + rng.randrange(1, net.num_addresses - 1)
    else:
        b = net.broadcast_address + rng.randrange(2, net.num_addresses)
    nb = ipaddress.IPv4Network(f"{b}/{prefix}", strict=False)
    q = _base(f"net-gen-same-{i:02d}", 2, f"Les hôtes {a}/{prefix} et {b}/{prefix} peuvent-ils communiquer directement sans routeur ?", "Subnetting")
    yes, no = "Oui, ils sont dans le même sous-réseau", "Non, ils sont dans des sous-réseaux différents"
    q.update({
        "type": "reasoning", "format": "single",
        "choices": [
            {"text": yes, "correct": same, "why": f"{a} ∈ {net}, {b} ∈ {nb}."},
            {"text": no, "correct": not same, "why": f"{a} ∈ {net}, {b} ∈ {nb}."},
        ],
        "expected": yes if same else no,
        "explanation": (f"Avec /{prefix} les blocs font {net.num_addresses} adresses. {a} appartient à {net} et {b} à {nb}. "
                        + ("Même réseau : communication directe via ARP." if same else
                           "Réseaux différents : l'hôte envoie le trafic à sa passerelle par défaut.")),
        "pitfall": "Comparer seulement les trois premiers octets alors que le masque n'est pas /24.",
    })
    return q


def generate_all() -> list[dict]:
    rng = random.Random(SEED)
    questions: list[dict] = []
    for i, p in enumerate((24, 26, 27, 28, 29, 30, 22, 20)):
        questions.append(hosts_question(i, p))
    for i in range(8):
        questions.append(network_question(rng, i))
    for i in range(6):
        questions.append(broadcast_question(rng, i))
    for i, h in enumerate((25, 60, 200, 500, 1000, 2000)):
        questions.append(prefix_for_hosts(i, h))
    for i in range(6):
        questions.append(same_subnet(rng, i))
    return questions
