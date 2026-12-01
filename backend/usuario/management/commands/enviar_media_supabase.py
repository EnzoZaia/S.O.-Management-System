"""Envia para o Supabase Storage os arquivos que ficaram em backend/media/ de uma máquina.

Quem tem as fotos antigas no próprio computador roda uma vez:
    python manage.py enviar_media_supabase
O caminho dentro do bucket é o mesmo gravado no banco (ex.: evidencias_ordem/24/abc.jpeg),
então as evidências antigas voltam a aparecer para todos.
"""
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from utils.supabase_storage import SupabaseStorage

PASTAS = ('evidencias_ordem', 'evidencias_validacao')


class Command(BaseCommand):
    help = 'Envia as evidências salvas em MEDIA_ROOT para o bucket do Supabase Storage.'

    def handle(self, *args, **opcoes):
        if not (settings.SUPABASE_URL and settings.SUPABASE_SERVICE_KEY):
            raise CommandError('Configure SUPABASE_URL e SUPABASE_SERVICE_KEY no backend/.env antes de rodar.')

        raiz = Path(settings.MEDIA_ROOT)
        storage = SupabaseStorage()
        enviados = ignorados = 0
        for pasta in PASTAS:
            base = raiz / pasta
            if not base.is_dir():
                continue
            for arquivo in sorted(p for p in base.rglob('*') if p.is_file()):
                nome = arquivo.relative_to(raiz).as_posix()
                try:
                    storage.save(nome, ContentFile(arquivo.read_bytes(), name=nome))
                    enviados += 1
                    self.stdout.write(f'enviado: {nome}')
                except Exception as erro:  # arquivo já existente no bucket, por exemplo
                    ignorados += 1
                    self.stdout.write(self.style.WARNING(f'ignorado: {nome} ({erro})'))

        self.stdout.write(self.style.SUCCESS(f'{enviados} arquivo(s) enviado(s), {ignorados} ignorado(s).'))
