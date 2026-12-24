"""Pairing two devices with a nine-digit code, on a network where others may listen.

A key stretched from the code alone would give the code away: whoever recorded the pairing
could try all thousand million codes on a graphics card in an afternoon. So the devices agree
on a key with SPEKE (Jablon 1996), a Diffie-Hellman exchange whose base is made from the code.
Each sends one number, and both arrive at the same long key only when the code is the same.
What was sent says nothing about the code, so it can only be guessed by taking part: one guess
each time, and TRIES of them before the code on screen changes.

Two keys come out of an exchange: one for the TLS connection that the pairing goes on over
(core.wifi_sync), where a wrong code shows, and one that the pair keeps. The devices' ids and
both numbers go into them, so no part of one exchange can be used in another.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from collections.abc import Callable
from typing import NamedTuple

TRIES = 5  # wrong attempts a code allows before a new one takes its place
_LABEL = b"zettelapp-pairing-v2"

# The 3072-bit group of RFC 3526: 2^3072 - 2^3008 - 1 + 2^64 * ([2^2942 pi] + 1690314). Both
# it and (PRIME - 1) / 2 are prime, so a square other than 1 has no small order to fall into.
PRIME = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74"
    "020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F1437"
    "4FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF05"
    "98DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB"
    "9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF695581718"
    "3995497CEA956AE515D2261898FA051015728E5A8AAAC42DAD33170D04507A33"
    "A85521ABDF1CBA64ECFB850458DBEF0A8AEA71575D060C7DB3970F85A6E1E4C7"
    "ABF5AE8CDB0933D71E8C94E04A25619DCEE3D2261AD2EE6BF12FFA06D98A0864"
    "D87602733EC86A64521F2B18177B200CBBE117577A615D6C770988C0BAD946E2"
    "08E24FA074E5AB3143DB5BFCE0FD108E4B82D120A93AD2CAFFFFFFFFFFFFFFFF",
    16,
)
_SIZE = 384  # bytes of a number of the group


class PairKeys(NamedTuple):
    """What an exchange gives both devices: the key of the connection the pairing goes on
    over, and the one the pair keeps."""

    connection: bytes
    lasting: bytes


class KeyAgreement:
    """One device's side of an exchange; *typed* says whether the code was typed on it (the
    other device shows it). Used once: its secret must never meet a second number."""

    def __init__(self, code: str, typed: bool):
        wide = hashlib.shake_256(_LABEL + code.encode("utf-8")).digest(_SIZE + 16)
        base = pow(int.from_bytes(wide, "big"), 2, PRIME)
        self._typed = typed
        self._secret = secrets.randbits(256)
        self._share = pow(base, self._secret, PRIME).to_bytes(_SIZE, "big")

    @property
    def share(self) -> str:
        """The number to send to the other device."""
        return self._share.hex()

    def keys(self, theirs: object, own_id: str, their_id: str) -> PairKeys:
        """The keys, from the number the other device sent. ValueError when it isn't one of
        the group, or is one that would give the keys away."""
        share = bytes.fromhex(theirs) if isinstance(theirs, str) else b""
        number = int.from_bytes(share, "big")
        if len(share) != _SIZE or not 1 < number < PRIME - 1 or share == self._share:
            raise ValueError("not a number of the pairing's group")
        shared = pow(number, self._secret, PRIME).to_bytes(_SIZE, "big")
        sides = [(own_id.encode("utf-8"), self._share), (their_id.encode("utf-8"), share)]
        if not self._typed:
            sides.reverse()
        root = hashlib.sha256(_LABEL)
        for part in (*sides[0], *sides[1], shared):
            root.update(len(part).to_bytes(4, "big") + part)
        connection, lasting = (
            hmac.digest(root.digest(), use, "sha256") for use in (b"connection", b"lasting")
        )
        return PairKeys(connection, lasting)


class PairingCode:
    """The code on this device's screen while its pairing dialog is open. The server's threads
    try it; after TRIES attempts that failed it changes, and *on_change* says so."""

    def __init__(self, on_change: Callable[[], None] | None = None):
        self.value = ""  # none on screen
        self._tries = 0
        self._lock = threading.Lock()
        self._on_change = on_change

    def show(self) -> str:
        """Put a new code on screen."""
        with self._lock:
            self.value, self._tries = f"{secrets.randbelow(10**9):09d}", 0
            return self.value

    def hide(self) -> None:
        self.value = ""

    def attempt(self) -> str:
        """The code for one attempt, or "" when none may be made. It counts at once, so many
        attempts side by side are no way around the limit."""
        with self._lock:
            if not self.value or self._tries >= TRIES:
                return ""
            self._tries += 1
            return self.value

    def worked(self) -> None:
        self._tries = 0

    def failed(self) -> None:
        """An attempt failed: the last one a code allows brings a new one."""
        if self.value and self._tries >= TRIES:
            self.show()
            if self._on_change is not None:
                self._on_change()
