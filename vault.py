"""Small POSIX vault. Every read/modify/write holds the same per-profile lock."""
import fcntl
import json
import os
import re
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from formats import MirrorError

MAX_STATE = 96 * 1024 * 1024
MAGIC = b"Mirror-v3\0"


def private_dir(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    mode = path.lstat()
    if not stat.S_ISDIR(mode.st_mode) or mode.st_uid != os.getuid() or mode.st_mode & 0o077:
        raise MirrorError("La carpeta de Mirror debe pertenecer al usuario y tener modo 0700.")


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def replace(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".mirror-", delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            os.replace(tmp, path)
            sync_dir(path.parent)
        finally:
            tmp.unlink(missing_ok=True)


class Vault:
    def __init__(self, profile):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", profile):
            raise MirrorError("Perfil inválido.")
        self.profile = profile
        data = Path(os.getenv("MIRROR_DATA_DIR", Path.home() / ".local/share/mirror-v3")).absolute()
        keys = Path(os.getenv("MIRROR_KEY_DIR", Path.home() / ".config/mirror-keys")).absolute()
        if data.resolve().is_relative_to(keys.resolve()) or keys.resolve().is_relative_to(data.resolve()):
            raise MirrorError("Guardá las claves en una carpeta separada.")
        for folder in (data, keys):
            private_dir(folder)
        self.file = data / (profile + ".vault")
        self.key = keys / (profile + ".key")
        self.lock = data / (profile + ".lock")

    @contextmanager
    def locked(self):
        fd = os.open(self.lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def init(self):
        with self.locked():
            if self.file.exists():
                raise MirrorError("El perfil ya existe.")
            if self.key.exists():
                raise MirrorError("Ya existe una clave para este perfil. Revisá la recuperación.")
            key = AESGCM.generate_key(bit_length=256)
            replace(self.key, key)
            self.save({"version": 1, "events": {}, "grants": [], "deleted": [], "insight": None,
                       "schedule": None}, key)

    def save(self, state, key):
        raw = json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode()
        if len(raw) > MAX_STATE:
            raise MirrorError("La bóveda supera el límite de 96 MiB.")
        nonce = os.urandom(12)
        body = AESGCM(key).encrypt(nonce, raw, MAGIC + self.profile.encode())
        replace(self.file, MAGIC + nonce + body)

    @contextmanager
    def transaction(self, write=False):
        with self.locked():
            mode = self.key.lstat()
            if not stat.S_ISREG(mode.st_mode) or mode.st_uid != os.getuid() or mode.st_mode & 0o077:
                raise MirrorError("La clave debe ser privada (0600).")
            key = self.key.read_bytes()
            with self.file.open("rb") as stream:
                data = stream.read(MAX_STATE + 64)
            if not data.startswith(MAGIC) or len(data) >= MAX_STATE + 64:
                raise MirrorError("Formato de bóveda inválido.")
            start = len(MAGIC)
            raw = AESGCM(key).decrypt(data[start:start+12], data[start+12:], MAGIC + self.profile.encode())
            state = json.loads(raw)
            if state.get("version") != 1:
                raise MirrorError("Versión incompatible.")
            yield state
            if write and json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode() != raw:
                self.save(state, key)

    def erase(self):
        with self.locked():
            self.key.unlink(missing_ok=True)
            sync_dir(self.key.parent)
            self.file.unlink(missing_ok=True)
            sync_dir(self.file.parent)
