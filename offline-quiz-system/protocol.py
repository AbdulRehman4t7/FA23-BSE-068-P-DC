"""Length-prefixed JSON messages for the quiz application."""
import json

HEADER_SIZE = 10
MAX_PAYLOAD = 4 * 1024 * 1024


def receive_exact(sock, size):
    chunks = bytearray()
    while len(chunks) < size:
        part = sock.recv(size - len(chunks))
        if not part:
            raise EOFError("Connection closed")
        chunks.extend(part)
    return bytes(chunks)


def send_message(sock, message):
    data = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(data) > MAX_PAYLOAD:
        raise ValueError("Message is too large")
    sock.sendall(str(len(data)).zfill(HEADER_SIZE).encode("ascii") + data)


def receive_message(sock):
    header = receive_exact(sock, HEADER_SIZE)
    if not header.isdigit():
        raise ValueError("Invalid message header")
    size = int(header)
    if not 0 < size <= MAX_PAYLOAD:
        raise ValueError("Invalid message size")
    message = json.loads(receive_exact(sock, size).decode("utf-8"))
    if not isinstance(message, dict) or not isinstance(message.get("type"), str):
        raise ValueError("Invalid message")
    return message
