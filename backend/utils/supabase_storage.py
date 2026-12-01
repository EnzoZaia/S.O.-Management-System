"""Armazenamento de arquivos (evidências) no Supabase Storage.

Antes, os arquivos ficavam em backend/media/ do computador que recebeu o upload. Como o banco é
compartilhado pelo grupo, as outras máquinas tinham o registro no banco mas não a imagem, e o
navegador recebia 404. Com este storage, o arquivo vai para um bucket do Supabase e todos enxergam
a mesma URL pública.

Usa só a biblioteca padrão (urllib); não precisa instalar nada.
"""
import json
import mimetypes
import urllib.error
import urllib.request
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


class SupabaseStorageError(Exception):
    pass


@deconstructible
class SupabaseStorage(Storage):
    def __init__(self, bucket=None, url=None, chave=None, timeout=30):
        self.base_url = (url or settings.SUPABASE_URL).rstrip('/')
        self.chave = chave or settings.SUPABASE_SERVICE_KEY
        self.bucket = bucket or settings.SUPABASE_STORAGE_BUCKET
        self.timeout = timeout

    # ---- HTTP -------------------------------------------------------------
    def _cabecalhos(self, extras=None):
        cabecalhos = {'Authorization': f'Bearer {self.chave}', 'apikey': self.chave}
        cabecalhos.update(extras or {})
        return cabecalhos

    def _caminho(self, name):
        return quote(name.replace('\\', '/').lstrip('/'))

    def _requisitar(self, metodo, url, corpo=None, cabecalhos=None):
        requisicao = urllib.request.Request(url, data=corpo, method=metodo, headers=self._cabecalhos(cabecalhos))
        try:
            with urllib.request.urlopen(requisicao, timeout=self.timeout) as resposta:
                return resposta.status, resposta.read()
        except urllib.error.HTTPError as erro:
            return erro.code, erro.read()
        except (urllib.error.URLError, OSError) as erro:
            raise SupabaseStorageError(f'Falha ao acessar o Supabase Storage: {erro}') from erro

    # ---- API do Storage do Django -----------------------------------------
    def _save(self, name, content):
        if hasattr(content, 'seek'):
            content.seek(0)
        dados = content.read()
        tipo = getattr(content, 'content_type', None) or mimetypes.guess_type(name)[0] or 'application/octet-stream'
        url = f'{self.base_url}/storage/v1/object/{self.bucket}/{self._caminho(name)}'
        status, corpo = self._requisitar('POST', url, dados, {'Content-Type': tipo, 'x-upsert': 'false'})
        if status >= 300:
            raise SupabaseStorageError(f'Upload de "{name}" falhou ({status}): {corpo[:300]!r}')
        return name.replace('\\', '/')

    def _open(self, name, mode='rb'):
        url = f'{self.base_url}/storage/v1/object/{self.bucket}/{self._caminho(name)}'
        status, corpo = self._requisitar('GET', url)
        if status >= 300:
            raise FileNotFoundError(f'"{name}" não existe no bucket {self.bucket} ({status}).')
        return ContentFile(corpo, name=name)

    def delete(self, name):
        url = f'{self.base_url}/storage/v1/object/{self.bucket}'
        corpo = json.dumps({'prefixes': [name.replace('\\', '/')]}).encode('utf-8')
        self._requisitar('DELETE', url, corpo, {'Content-Type': 'application/json'})

    def exists(self, name):
        # Os nomes são gerados com uuid (ver upload_to dos modelos), então não há colisão.
        return False

    def size(self, name):
        return len(self._open(name).read())

    def url(self, name):
        return f'{self.base_url}/storage/v1/object/public/{self.bucket}/{self._caminho(name)}'
