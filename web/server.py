from base64 import b64decode
from contextlib import contextmanager
from datetime import date
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
from urllib.parse import urlsplit

import libsql_client

from etiquetas import folha_etiquetas
from importar import READS, make_snapshot

ROOT = Path(__file__).resolve().parent
COLLECTIONS = ("supplies", "recipes", "sales", "drinks")


def valid_ruth_password(password):
    return len(password) == 8 and password.isascii() and password.isalnum()


def valid_credentials(credentials):
    admin = ("kombito:" + os.environ["KOMBITO_PASSWORD"]).encode()
    if compare_digest(credentials, admin):
        return True
    password = os.getenv("KOMBITO_RUTH_PASSWORD", "")
    return valid_ruth_password(password) and compare_digest(credentials, ("ruth:" + password).encode())


@contextmanager
def database():
    with libsql_client.create_client_sync(
        url=os.environ["TURSO_DATABASE_URL"], auth_token=os.environ["TURSO_AUTH_TOKEN"],
    ) as client:
        yield client


def initialize():
    with database() as db:
        db.batch([
            """CREATE TABLE IF NOT EXISTS kombito_web_estado (
                id INTEGER PRIMARY KEY CHECK (id = 1), versao INTEGER NOT NULL, dados TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS kombito_web_etiquetas (
                id INTEGER PRIMARY KEY, criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                dados TEXT NOT NULL
            )""",
        ])
        if db.execute("SELECT id FROM kombito_web_estado WHERE id = 1").rows:
            return
        rows = db.batch(READS)
        snapshot = make_snapshot(*(result.rows for result in rows))
        snapshot["drinks"] = []
        db.execute("INSERT OR IGNORE INTO kombito_web_estado VALUES (1, 0, ?)",
                   [json.dumps(snapshot, allow_nan=False)])


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, status=200, content_type="text/html; charset=utf-8", headers=()):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def reply_json(self, value, status=200):
        self.reply(json.dumps(value), status, "application/json")

    def authorized(self):
        header = self.headers.get("Authorization", "")
        if header.startswith("Basic "):
            try:
                if valid_credentials(b64decode(header[6:], validate=True)):
                    return True
            except ValueError:
                pass
        self.reply("Acesso restrito ao Kombito.", 401, "text/plain; charset=utf-8",
                   (("WWW-Authenticate", 'Basic realm="Kombito", charset="UTF-8"'),))
        return False

    def do_GET(self):
        if self.path == "/health":
            self.reply_json({"status": "ok"})
            return
        if self.path not in ("/", "/kombito-web.html"):
            self.reply_json({}, 404)
            return
        if not self.authorized():
            return
        try:
            with database() as db:
                revision, saved = db.execute(
                    "SELECT versao, dados FROM kombito_web_estado WHERE id = 1"
                ).rows[0]
            snapshot = json.loads(saved)
            snapshot["revision"] = revision
            data = json.dumps(snapshot, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
            html = (ROOT / "kombito-web.html").read_text(encoding="utf-8")
            self.reply(html.replace('>null</script>', f'>{data}</script>', 1))
        except libsql_client.LibsqlError:
            logging.error("Não foi possível ler os dados do Kombito.")
            self.reply_json({"message": "Banco temporariamente indisponível."}, 503)

    def do_POST(self):
        if not self.authorized():
            return
        if (self.path not in ("/estado", "/etiquetas")
                or self.headers.get_content_type() != "application/json"
                or self.headers.get("Origin") != public_origin()):
            self.reply_json({"message": "Solicitação inválida."}, 403)
            return
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= (4096 if self.path == "/etiquetas" else 4 * 1024 * 1024):
                raise ValueError("Tamanho de solicitação inválido.")
            data = json.loads(self.rfile.read(size))
            if self.path == "/estado":
                self.save_state(data)
            else:
                self.save_labels(data)
        except (TypeError, ValueError, KeyError, IndexError) as error:
            self.reply_json({"message": str(error) if isinstance(error, ValueError) else "Dados inválidos."}, 400)
        except libsql_client.LibsqlError:
            logging.error("Não foi possível gravar os dados do Kombito.")
            self.reply_json({"message": "Banco temporariamente indisponível."}, 503)

    def save_state(self, data):
        revision, updated = data["revision"], data["state"]
        if type(revision) is not int or not all(isinstance(updated[key], list) for key in COLLECTIONS):
            raise ValueError("Dados de gravação inválidos.")
        if "onlineFee" in updated and (
            type(updated["onlineFee"]) is not int or not 0 <= updated["onlineFee"] < 10000
        ):
            raise ValueError("Informe uma taxa entre 0% e 99,99%.")
        if "company" in updated:
            company = updated["company"]
            limits = {"name": 120, "email": 150, "phone": 40, "logo": 350000}
            if not isinstance(company, dict) or any(
                not isinstance(company.get(key, ""), str) or len(company.get(key, "")) > limit
                for key, limit in limits.items()
            ):
                raise ValueError("Dados da empresa inválidos.")
            logo = company.get("logo", "")
            if logo:
                encoded = logo.removeprefix("data:image/webp;base64,")
                if encoded == logo:
                    raise ValueError("Logo inválida.")
                decoded = b64decode(encoded, validate=True)
                if not decoded.startswith(b"RIFF") or decoded[8:12] != b"WEBP":
                    raise ValueError("Logo inválida.")
        with database() as db:
            current, raw = db.execute("SELECT versao, dados FROM kombito_web_estado WHERE id = 1").rows[0]
            if current != revision:
                self.reply_json({}, 409)
                return
            saved = json.loads(raw)
            saved.update({key: updated[key] for key in COLLECTIONS})
            if "onlineFee" in updated:
                saved["onlineFee"] = updated["onlineFee"]
            if "company" in updated:
                saved["company"] = {key: company.get(key, "").strip() for key in limits}
            result = db.execute(
                "UPDATE kombito_web_estado SET versao = versao + 1, dados = ? WHERE id = 1 AND versao = ?",
                [json.dumps(saved, allow_nan=False), revision],
            )
        if result.rows_affected != 1:
            self.reply_json({}, 409)
            return
        self.reply_json({"revision": revision + 1})

    def save_labels(self, data):
        name, lot, count = data["name"], data["lot"], data["copies"]
        if not (isinstance(name, str) and isinstance(lot, str) and 0 < len(name) <= 400 and len(lot) <= 32):
            raise ValueError("Confira o nome do produto e o lote.")
        html = folha_etiquetas(
            name, date.fromisoformat(data["made"]), date.fromisoformat(data["expires"]), count, lot,
            tipo=data["kind"], conservacao=data.get("storage", ""),
            formato=data.get("format", "a4"), largura=data.get("width"), altura=data.get("height"),
        )
        with database() as db:
            db.execute("INSERT INTO kombito_web_etiquetas(dados) VALUES (?)",
                       [json.dumps(data, ensure_ascii=False, allow_nan=False)])
        self.reply(html)


def public_origin():
    return (os.getenv("KOMBITO_PUBLIC_URL") or os.environ["RENDER_EXTERNAL_URL"]).rstrip("/")


if __name__ == "__main__":
    origin = urlsplit(public_origin())
    if origin.scheme != "https" or not origin.hostname or origin.path or origin.query or origin.fragment:
        raise SystemExit("Configure a URL HTTPS do aplicativo.")
    if len(os.environ["KOMBITO_PASSWORD"]) < 24:
        raise SystemExit("Configure uma senha com pelo menos 24 caracteres.")
    ruth_password = os.getenv("KOMBITO_RUTH_PASSWORD", "")
    if ruth_password and not valid_ruth_password(ruth_password):
        logging.warning("Acesso da Ruth desativado: a senha deve ter 8 letras ou números.")
    initialize()
    with ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "10000"))), Handler) as server:
        server.serve_forever()
