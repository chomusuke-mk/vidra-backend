import io
import logging
import logging.handlers
import os
import re
from threading import Lock
from typing import Any, Literal


class StringIOHandler(logging.Handler):
    def __init__(self, log_stream: io.StringIO, lock: Lock):
        super().__init__()
        self.log_stream = log_stream
        self._lock = lock

    def emit(self, record):
        try:
            msg = self.format(record)
            with self._lock:
                self.log_stream.write(msg + "\n")
        except Exception:
            self.handleError(record)


class SinColoresFormatter(logging.Formatter):
    def __init__(self, fmt=None, datefmt=None, style="%"):
        super().__init__(fmt, datefmt, style)  # type: ignore
        self.patron_ansi = re.compile(r"\x1b\[[0-9;]*m")

    def format(self, record):
        mensaje_original = super().format(record)
        return self.patron_ansi.sub("", mensaje_original)


class StreamToLogger:
    """Acumula llamadas a .write() hasta encontrar un salto de línea

    y despacha el mensaje completo al nivel de log indicado.
    """

    def __init__(self, logger: logging.Logger, log_level: int):
        self.logger = logger
        self.log_level = log_level
        self.buffer = ""

    def write(self, message: str) -> None:
        self.buffer += message
        # Procesamos cada línea completa que llegue en el buffer
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            line = line.rstrip("\r")
            # Ignoramos líneas completamente en blanco para no ensuciar el log
            if line.strip():
                self.logger.log(self.log_level, line)

    def flush(self) -> None:
        # Vaciamos cualquier texto remanente que no haya terminado en \n
        if self.buffer.strip():
            self.logger.log(self.log_level, self.buffer.rstrip("\r\n"))
            self.buffer = ""


def get_logger(
    *,
    name: str | None,
    log_file: str,
    rotative: bool = False,
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 3,
) -> tuple[logging.Logger, io.StringIO]:
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8") as f:
            contenido = f.read()
            f.close()
        log_stream = io.StringIO(contenido)
    else:
        log_stream = io.StringIO()
    log_stream.seek(0, io.SEEK_END)
    log_stream_handler = StringIOHandler(log_stream, Lock())
    file_handler = (
        logging.FileHandler(log_file, encoding="utf-8")
        if not rotative
        else logging.handlers.RotatingFileHandler(
            log_file, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
        )
    )
    logger = logging.getLogger(name)
    logger.propagate = False
    formatter = SinColoresFormatter(
        "%(asctime)s|%(levelname)s|%(message)s", datefmt="%m/%d %H:%M"
    )
    file_handler.setFormatter(formatter)
    log_stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(log_stream_handler)
    return logger, log_stream


def close_logger(logger: logging.Logger):
    handlers = logger.handlers[:]
    for handler in handlers:
        handler.close()
        logger.removeHandler(handler)


def clean_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or ""


def get_logs_messages(
    logs: str,
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] | None = None,
) -> list[str]:
    if not logs:
        return []
    lines = logs.split("\n")
    if level is not None:
        lines = []
        for line in logs.split("\n"):
            if f"|{level}|" in line:
                parts = line.split(f"|{level}|", 1)
                if len(parts) > 1 and parts[1].strip():
                    lines.append(parts[1].strip())
    return lines


def to_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return int(text)
        except ValueError:
            return None
    return None


def to_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    return None


def to_bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "on"}:
            return True
        if normalized in {"false", "0", "no", "off"}:
            return False
    return None


def bytes_to_human_readable(
    num_bytes: float | None, suffix: str = "", with_no_decimals: bool = False
) -> str:
    if num_bytes is None:
        return "--"

    # Lista de unidades de medida
    unidades = ["B", "KB", "MB", "GB", "TB", "PB"]

    # Vamos dividiendo por 1000 hasta que el número sea menor a 1000
    # o lleguemos a la unidad más grande (Petabytes)
    for unidad in unidades:
        if num_bytes < 1000.0:
            if with_no_decimals or num_bytes >= 10.0:
                return f"{num_bytes:.0f}{unidad}{suffix}"
            else:
                return f"{num_bytes:.1f}{unidad}{suffix}"
        num_bytes /= 1000.0

    # Si el archivo es ridículamente grande (más de 1000 PB), se queda en PB
    return f"{num_bytes:.0f}PB{suffix}"


def seconds_to_human_readable(seconds: float | None) -> str:
    if seconds is None:
        return "--"

    # Convertir a enteros
    seconds = int(seconds)

    # Calcular horas, minutos y segundos
    horas, remainder = divmod(seconds, 3600)
    minutos, segundos = divmod(remainder, 60)

    # Formatear la cadena de salida
    if horas > 0:
        return f"{horas}:{minutos:02d}:{segundos:02d}"
    else:
        return f"{minutos}:{segundos:02d}"
