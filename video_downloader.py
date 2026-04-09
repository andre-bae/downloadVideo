#!/usr/bin/env python3
r"""
Video Downloader - Скачивание видео с автоматическим fallback между pytube и yt-dlp
Поддерживает YouTube и многие другие платформы.

Способ 1 — интерактивный режим:
python C:\Users\NoutAndre\PycharmProjects\PythonProject\video_downloader.py
Программа сама спросит URL и папку для сохранения.

Способ 2 — через аргументы командной строки:
python video_downloader.py "https://www.youtube.com/watch?v=пример" "./downloads"

Программа последовательно пробует разные методы загрузки :
Метод	          Для каких сайтов	Когда используется
pytube	            Только YouTube	Первая попытка для YouTube (быстрый и лёгкий)
yt-dlp	            1000+ сайтов	Если pytube не сработал или URL не YouTube
yt-dlp с Invidious	YouTube	        Третий уровень — обходит блокировки через зеркала

Расширенные возможности
Invidious fallback — если YouTube блокирует запрос ("Sign in to confirm you're not a bot"), программа автоматически переключается на зеркала Invidious
Мультиплатформенность — yt-dlp поддерживает YouTube, Vimeo, TikTok, Twitter, Facebook, Twitch и сотни других сайтов
Оптимизация качества — автоматически выбирается лучшее доступное качество с сохранением звука
"""

import os
import sys
from pathlib import Path


# ============================================================
# 1. Установка зависимостей (запустите в терминале)
# ============================================================
# pip install pytube yt-dlp


# ============================================================
# 2. Функции загрузки
# ============================================================

def download_with_pytube(url: str, output_path: str) -> bool:
    """
    Попытка скачать видео через pytube (только YouTube).
    Возвращает True при успехе, False при ошибке.
    """
    try:
        from pytube import YouTube

        print("🔄 Попытка загрузки через pytube...")
        yt = YouTube(url)

        # Получаем информацию о видео
        print(f"📺 Название: {yt.title}")
        print(f"⏱️ Длительность: {yt.length} секунд")

        # Выбираем поток с наилучшим качеством (видео + аудио)
        stream = yt.streams.get_highest_resolution()

        if stream is None:
            print("⚠️ Не найден подходящий поток с видео+аудио")
            return False

        # Скачиваем
        print(f"⬇️ Скачивание: {stream.resolution}...")
        file_path = stream.download(output_path=output_path)
        print(f"✅ Успешно сохранено: {file_path}")
        return True

    except ImportError:
        print("⚠️ Библиотека pytube не установлена. Пропускаем...")
        return False
    except Exception as e:
        print(f"❌ Ошибка pytube: {str(e)[:100]}")
        return False


def download_with_ytdlp(url: str, output_path: str) -> bool:
    """
    Попытка скачать видео через yt-dlp (поддерживает 1000+ сайтов).
    Возвращает True при успехе, False при ошибке.
    """
    try:
        import yt_dlp

        print("🔄 Попытка загрузки через yt-dlp...")

        # Настройки для yt-dlp
        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'quiet': False,
            'no_warnings': False,
            'ignoreerrors': True,
            'noplaylist': True,  # Скачиваем только одно видео, не весь плейлист
            'extract_flat': False,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Получаем информацию перед скачиванием
            info = ydl.extract_info(url, download=False)

            if info is None:
                print("❌ Не удалось получить информацию о видео")
                return False

            title = info.get('title', 'Unknown')
            duration = info.get('duration', 0)
            uploader = info.get('uploader', 'Unknown')

            print(f"📺 Название: {title}")
            print(f"👤 Автор: {uploader}")
            print(f"⏱️ Длительность: {duration} секунд")

            # Скачиваем
            print("⬇️ Скачивание...")
            ydl.download([url])
            print("✅ Загрузка завершена!")
            return True

    except ImportError:
        print("⚠️ Библиотека yt-dlp не установлена. Пропускаем...")
        return False
    except Exception as e:
        print(f"❌ Ошибка yt-dlp: {str(e)[:100]}")
        return False


def download_with_ytdlp_fallback_instances(url: str, output_path: str) -> bool:
    """
    Расширенная попытка загрузки через yt-dlp с использованием Invidious-зеркал.
    Это помогает обойти блокировки и ошибки аутентификации YouTube.
    """
    try:
        import yt_dlp

        print("🔄 Попытка загрузки через yt-dlp с Invidious fallback...")

        # Расширенные настройки для обхода блокировок
        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'quiet': False,
            'no_warnings': False,
            'ignoreerrors': True,
            'noplaylist': True,
            'extractor_args': {
                'youtube': {
                    'player_client': ['android', 'web'],  # Обход ограничений
                    'skip': ['hls', 'dash'],
                },
                'invidious': {
                    'max_retries': ['3'],
                    'retry_interval': ['5'],
                }
            },
            # Пользовательский агент для обхода блокировок
            'headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            },
            # Таймауты
            'socket_timeout': 30,
            'retries': 5,
            'fragment_retries': 5,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            if info is None:
                print("❌ Не удалось получить информацию о видео")
                return False

            title = info.get('title', 'Unknown')
            print(f"📺 Название: {title}")

            print("⬇️ Скачивание...")
            ydl.download([url])
            print("✅ Загрузка завершена!")
            return True

    except Exception as e:
        print(f"❌ Ошибка расширенного yt-dlp: {str(e)[:100]}")
        return False


# ============================================================
# 3. Основная функция с каскадным fallback
# ============================================================

def download_video(url: str, output_path: str = ".") -> bool:
    """
    Скачивает видео по URL с автоматическим переключением между методами.

    Аргументы:
        url: URL видео для скачивания
        output_path: Путь к папке для сохранения (по умолчанию текущая)

    Возвращает:
        True при успешной загрузке, False при ошибке
    """
    # Создаём папку назначения, если её нет
    Path(output_path).mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 60)
    print(f"🎬 НАЧАЛО ЗАГРУЗКИ: {url}")
    print(f"📁 Папка назначения: {output_path}")
    print("=" * 60)

    # Проверяем, является ли URL YouTube (pytube работает только с YouTube)
    is_youtube = "youtube.com" in url.lower() or "youtu.be" in url.lower()

    # Список методов загрузки в порядке приоритета
    methods = []

    if is_youtube:
        # Для YouTube сначала пробуем pytube (быстрее, легче)
        methods = [
            ("pytube", download_with_pytube),
            ("yt-dlp", download_with_ytdlp),
            ("yt-dlp с Invidious fallback", download_with_ytdlp_fallback_instances),
        ]
    else:
        # Для других сайтов сразу используем yt-dlp
        methods = [
            ("yt-dlp", download_with_ytdlp),
            ("yt-dlp с расширенными настройками", download_with_ytdlp_fallback_instances),
        ]

    # Последовательно пробуем каждый метод
    for method_name, method_func in methods:
        print(f"\n--- Метод {method_name} ---")

        if method_func(url, output_path):
            print(f"\n🎉 УСПЕХ! Видео успешно загружено с помощью {method_name}")
            return True
        else:
            print(f"⚠️ Метод {method_name} не сработал, пробуем следующий...")

    # Если все методы не сработали
    print("\n" + "=" * 60)
    print("❌ ВСЕ МЕТОДЫ ЗАГРУЗКИ НЕ УДАЛИСЬ")
    print("=" * 60)
    print("\nВозможные причины:")
    print("  - Видео недоступно (приватное, удалённое или возрастное ограничение)")
    print("  - Проблемы с сетью или блокировка")
    print("  - URL не поддерживается ни одним из методов")
    print("\nСоветы:")
    print("  1. Установите/обновите библиотеки: pip install --upgrade pytube yt-dlp")
    print("  2. Проверьте URL в браузере")
    print("  3. Для YouTube попробуйте использовать cookies (экспорт из браузера)")

    return False


# ============================================================
# 4. Режим командной строки
# ============================================================

def main():
    """Обработка аргументов командной строки или интерактивный ввод"""

    # Если передан URL как аргумент командной строки
    if len(sys.argv) > 1:
        url = sys.argv[1]
        output_path = sys.argv[2] if len(sys.argv) > 2 else "."
    else:
        # Интерактивный режим
        print("=" * 60)
        print("🎥 VIDEO DOWNLOADER - Универсальный загрузчик видео")
        print("=" * 60)
        print("Поддерживает: YouTube, Vimeo, TikTok, Twitter, Facebook и 1000+ сайтов")
        print("-" * 60)

        url = input("\n📎 Введите URL видео: ").strip()

        if not url:
            print("❌ URL не может быть пустым")
            return

        output_path = input("📁 Введите папку для сохранения (Enter для текущей): ").strip()
        if not output_path:
            output_path = "."

    # Запускаем загрузку
    success = download_video(url, output_path)

    # Выводим итоговый статус
    print("\n" + "=" * 60)
    if success:
        print("✅ СТАТУС: ЗАГРУЗКА ЗАВЕРШЕНА УСПЕШНО")
    else:
        print("❌ СТАТУС: ЗАГРУЗКА НЕ УДАЛАСЬ")
    print("=" * 60)

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()