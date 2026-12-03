import os
import readline
import subprocess
import yt_dlp
from mutagen.oggopus import OggOpus


# -----------
# CONSTANTES
# -----------
DIRECTORIO_SALIDA = '/descargas'


# ---------------------
# LOGGER PERSONALIZADO
# ---------------------
class logger:
    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass


# -------------------
# MÉTODOS AUXILIARES
# -------------------
def asignar_album_audio(ruta_audio, nombre_album=""):
    try:
        audio = OggOpus(ruta_audio)
        if nombre_album:
            audio['album'] = nombre_album
        elif 'album' in audio:
            del audio['album']
        audio.save()
    except Exception as e:
        print(f"\t\t>>> Error asignando álbum en {ruta_audio}: {e}")

def asignar_numero_pista(ruta_audio, numero_pista):
    try:
        audio = OggOpus(ruta_audio)
        audio['tracknumber'] = str(numero_pista)
        audio.save()
    except Exception as e:
        print(f"\t\t>>> Error asignando número de pista en {ruta_audio}: {e}")

def asignar_genero_audio(ruta_audio, genero=""):
    try:
        audio = OggOpus(ruta_audio)
        if genero:
            audio['genre'] = genero
        elif 'genre' in audio:
            del audio['genre']
        audio.save()
    except Exception as e:
        print(f"\t\t>>> Error asignando género musical en {ruta_audio}: {e}")

def extraer_artistas_pista(info_video):
    descripcion = info_video.get('description', '')

    # 1. Plantilla oficial de YouTube Music ("Título · Artista 1 · Artista 2")
    if 'Provided to YouTube by' in descripcion:
        for linea in descripcion.splitlines():
            if ' · ' in linea:
                partes = [p.strip() for p in linea.split(' · ') if p.strip()]
                if len(partes) > 1:
                    return partes[1:]

    # 2. Respaldo para vídeos estándar con etiqueta 'artist'
    artist = info_video.get('artist')
    if artist:
        return [a.strip() for a in artist.split(',') if a.strip()]

    # 3. Último recurso: nombre del canal limpio
    canal = info_video.get('channel') or info_video.get('uploader') or ''
    canal_limpio = canal.removesuffix(' - Topic').strip()
    return [canal_limpio] if canal_limpio else []

def asignar_artistas_album_audio(ruta_audio, artistas_pista, artista_album):
    try:
        audio = OggOpus(ruta_audio)

        if artistas_pista:
            audio['artist'] = ", ".join(artistas_pista)

        if artista_album:
            audio['albumartist'] = artista_album

        audio.save()
    except Exception as e:
        print(f"\t\t>>> Error escribiendo artistas en {ruta_audio}: {e}")

def limpiar_etiquetas_residuales(ruta_audio):
    try:
        audio = OggOpus(ruta_audio)
        for etiqueta in ('description', 'comment', 'synopsis', 'purl'):
            if etiqueta in audio:
                del audio[etiqueta]
        audio.save()
    except Exception as e:
        print(f"\t\t>>> Error limpiando etiquetas residuales en {ruta_audio}: {e}")


# --------------------------------
# MÉTODO PARA ESCANEAR UN ARCHIVO
# --------------------------------
def escanear_archivo(ruta):
    print(f"\t>> Escaneando {ruta}...")
    result = subprocess.run(["clamscan", "--no-summary", ruta], capture_output=True)
    
    if result.returncode == 0:
        print("\t\t>>> ARCHIVO LIMPIO.")

    elif result.returncode == 1:
        print("\t\t>>> ARCHIVO SOSPECHOSO. Borrando...")
        if os.path.exists(ruta):
            os.remove(ruta)
    else:
        print("\t>> Error ejecutando escaneo:", result.stderr.decode())


# -------------------------------------
# MÉTODO PARA DESCARGAR UN ÚNICO AUDIO
# -------------------------------------
def descargar_audio_youtube(url, nombre=""):
    os.makedirs(DIRECTORIO_SALIDA, exist_ok=True)

    if nombre == "":
        nombre = "%(title)s"
    
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': f'{DIRECTORIO_SALIDA}/{nombre}.%(ext)s',
        'writethumbnail': True,
        'noplaylist': True,
        'logger': logger(),

        'quiet': True,
        'no_warnings': True,

        'postprocessors': [
            {
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'opus',
                'preferredquality': '96',
            },
            {
                'key': 'FFmpegMetadata',
            },
            {
                'key': 'FFmpegThumbnailsConvertor',
                'format': 'jpg',
            },
            {
                'key': 'EmbedThumbnail',
            },
        ],

        'postprocessor_args': {
            'thumbnailsconvertor': ['-vf', 'crop=ih:ih'],
            'extractaudio': ['-c:a', 'libopus', '-b:a', '96k'],
            'metadata': ['-metadata', 'date='],
        }
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        print("\t>> Descargando...")

        try:
            info = ydl.extract_info(url, download=True)
            ruta_archivo = os.path.splitext(ydl.prepare_filename(info))[0] + ".opus"
            
            asignar_album_audio(ruta_archivo, info.get('title', ''))
            
            artistas_pista = extraer_artistas_pista(info)
            artista_album = artistas_pista[0] if artistas_pista else None
            asignar_artistas_album_audio(ruta_archivo, artistas_pista, artista_album)
            
            limpiar_etiquetas_residuales(ruta_archivo)

            print("\t\t>>> DESCARGA COMPLETADA.")
            return ruta_archivo
        except Exception as e:
            print("\t\t>>> DESCARGA FALLIDA.")
            print(f"\t\t>>> Más información: {e}")
            return None


# -------------------------------
# MÉTODO PARA DESCARGAR UN ÁLBUM
# -------------------------------
def descargar_album_youtube(url, nombre_carpeta="", genero=""):
    os.makedirs(DIRECTORIO_SALIDA, exist_ok=True)

    if nombre_carpeta == "":
        nombre_carpeta = '%(playlist_title,playlist)s'

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': {
            'default': f'{DIRECTORIO_SALIDA}/{nombre_carpeta}/%(playlist_index)s %(title)s.%(ext)s',
            'pl_thumbnail': '',
        },
        'writethumbnail': True,
        'logger': logger(),

        'quiet': True,
        'no_warnings': True,

        'postprocessors': [
            {
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'opus',
                'preferredquality': '96',
            },
            {
                'key': 'FFmpegMetadata',
            },
            {
                'key': 'FFmpegThumbnailsConvertor',
                'format': 'jpg',
            },
            {
                'key': 'EmbedThumbnail',
            },
        ],

        'postprocessor_args': {
            'thumbnailsconvertor': ['-vf', 'crop=ih:ih'],
            'extractaudio': ['-c:a', 'libopus', '-b:a', '96k'],
            'metadata': ['-metadata', 'date='],
        }
    }

    archivos_descargados = []

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        print("\t>> Descargando álbum...")

        try:
            info = ydl.extract_info(url, download=True)

            if 'entries' in info:
                n = 1
                artista_album = None

                for entry in info['entries']:
                    if entry:
                        ruta_original = ydl.prepare_filename(entry)
                        ruta_audio = os.path.splitext(ruta_original)[0] + ".opus"

                        asignar_numero_pista(ruta_audio, n); n+=1
                        asignar_genero_audio(ruta_audio, genero)

                        artistas_pista = extraer_artistas_pista(entry)
                        if not artista_album and artistas_pista:
                            artista_album = artistas_pista[0]
                        asignar_artistas_album_audio(ruta_audio, artistas_pista, artista_album)

                        limpiar_etiquetas_residuales(ruta_audio)
                        
                        archivos_descargados.append(ruta_audio)

            print("\t\t>>> DESCARGA DEL ÁLBUM COMPLETA.\n")
            return archivos_descargados

        except Exception as e:
            print("\t\t>>> DESCARGA FALLIDA.")
            print(f"\t\t>>> Más información: {e}")
            return []


# -----------------------------------
# MÉTODO PARA DESCARGAR UNA PLAYLIST
# -----------------------------------
def descargar_playlist_youtube(url, nombre_carpeta="", genero=""):
    os.makedirs(DIRECTORIO_SALIDA, exist_ok=True)

    if nombre_carpeta == "":
        nombre_carpeta = '%(playlist_title,playlist)s'

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': {
            'default': f'{DIRECTORIO_SALIDA}/{nombre_carpeta}/%(title)s.%(ext)s',
            'pl_thumbnail': '',
        },
        'writethumbnail': True,
        'logger': logger(),

        'ignoreerrors': True,
        'quiet': True,
        'no_warnings': True,

        'postprocessors': [
            {
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'opus',
                'preferredquality': '96',
            },
            {
                'key': 'FFmpegMetadata',
            },
            {
                'key': 'FFmpegThumbnailsConvertor',
                'format': 'jpg',
            },
            {
                'key': 'EmbedThumbnail',
            },
        ],

        'postprocessor_args': {
            'thumbnailsconvertor': ['-vf', 'crop=ih:ih'],
            'extractaudio': ['-c:a', 'libopus', '-b:a', '96k'],
            'metadata': ['-metadata', 'date='],
        }
    }

    archivos_descargados = []

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        print("\t>> Descargando playlist...")

        try:
            info = ydl.extract_info(url, download=True)

            if 'entries' in info:
                n = 1
                for entry in info['entries']:
                    if entry:
                        ruta_original = ydl.prepare_filename(entry)
                        ruta_audio = os.path.splitext(ruta_original)[0] + ".opus"

                        if os.path.exists(ruta_audio):
                            asignar_numero_pista(ruta_audio,n); n+=1
                            asignar_genero_audio(ruta_audio,genero)
                            asignar_album_audio(ruta_audio, entry.get('title', ''))

                            artistas_pista = extraer_artistas_pista(entry)
                            artista_album = artistas_pista[0] if artistas_pista else None
                            asignar_artistas_album_audio(ruta_audio, artistas_pista, artista_album)
                            
                            limpiar_etiquetas_residuales(ruta_audio)
                            
                            archivos_descargados.append(ruta_audio)

            print("\t\t>>> DESCARGA DE LA PLAYLIST COMPLETA.\n")
            return archivos_descargados

        except Exception as e:
            print("\t\t>>> DESCARGA FALLIDA.")
            print(f"\t\t>>> Más información: {e}")
            return []



# -----
# MAIN
# -----
if __name__ == "__main__":

    limpiar = 'cls' if os.name == 'nt' else 'clear'
    subprocess.run(limpiar, shell=True)
    
    try:
        escanear = input("¿Quieres escanear los archivos descargados? [s/N]: ").strip()
                    
        if escanear.capitalize() == "S":
            print("> Comprobando actualizaciones del escáner de virus (ClamAV)...")
            try:
                resultado = subprocess.run(["freshclam"], capture_output=True, text=True, timeout=60)
                if resultado.returncode == 0:
                    print("\t>> Base de datos del escáner actualizada correctamente.")
                else:
                    print("\t>> ClamAV ya está actualizado o no hubo cambios.")
            except Exception as e:
                print(f"\t>> No se pudo actualizar la base de datos.")

        print("")
        print("#########################################")
        print("##               ¡BÁJALO!             ##")
        print("##-------------------------------------##")
        print("## Descargador de audio para YouTube. ##")
        print("#########################################")
        print("##        Creado por Curro Ayala.     ##")
        print("#########################################")
        
        while True:
            
            
            eleccion = input("\n> ¿Qué quieres descargar?\n" +
            "  Escribe [1] para descargar un audio,\n" +
            "          [2] para descargar un álbum,\n"
            "          [3] para descargar una playlist (debe ser pública)\n" +
            "  o [SALIR] para salir.\n" +
            "  --> ")
    
            if eleccion == "1":
                print("")
                print("\t>> Opción seleccionada: DESCARGAR UN AUDIO.")
                url = input("\t>> Introduce la URL: ").strip()
                nombre = input("\t>> Indica cómo nombrar el archivo (dejar vacío para asignar el predeterminado): ").strip()
                genero = input("\t>> Indica qué género musical asignar (dejar vacío para no asignar): ").strip()
                
                archivo = descargar_audio_youtube(url,nombre)
                if archivo and os.path.exists(archivo):
                    if escanear.capitalize() == "S": escanear_archivo(archivo)
                    asignar_genero_audio(archivo, genero)

            elif eleccion == "2":
                print("")
                print("\t>> Opción seleccionada: DESCARGAR UN ÁLBUM.")
                url = input("\t>> Introduce la URL del álbum: ").strip()
                nombre_carpeta = input("\t>> Indica cómo nombrar la carpeta contenedora (dejar vacío para usar el nombre del álbum): ").strip()
                genero = input("\t>> Indica qué género musical asignar (dejar vacío para no asignar): ").strip()

                archivos = descargar_album_youtube(url, nombre_carpeta, genero)
                if archivos and escanear.capitalize() == "S":
                    print(f"\t>> Escaneando {len(archivos)} archivos...")
                    for archivo in archivos:
                        if archivo and os.path.exists(archivo):
                            escanear_archivo(archivo)

            elif eleccion == "3":
                print("")
                print("\t>> Opción seleccionada: DESCARGAR UNA PLAYLIST.")
                url = input("\t>> Introduce la URL de la playlist: ").strip()
                nombre_carpeta = input("\t>> Indica cómo nombrar la carpeta contenedora (dejar vacío para usar el nombre de la playlist): ").strip()
                genero = input("\t>> Indica qué género musical asignar (dejar vacío para no asignar): ").strip()

                archivos = descargar_playlist_youtube(url, nombre_carpeta, genero)
                if archivos and escanear.capitalize() == "S":
                    print(f"\t>> Escaneando {len(archivos)} archivos...")
                    for archivo in archivos:
                        if archivo and os.path.exists(archivo):
                            escanear_archivo(archivo)
    
            elif eleccion.lower() == "salir" or eleccion.lower() == "s":
                break
    
            else:
                print("")
                print("\tERROR: elección no soportada.")
                
    except KeyboardInterrupt:
        print("\n\n> Aplicación interrumpida.")

    finally:
        print("\n> Cerrando aplicación...")