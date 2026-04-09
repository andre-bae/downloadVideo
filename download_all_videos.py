# -*- coding: utf-8 -*-
r"""
Скачать все видео с URL в F:\1 через yt-dlp с:
- прогрессом
- лучшим качеством
- докачкой
- fallback-режимами при ошибках

Как запустить
Установи Python-пакет:
py -m pip install -U yt-dlp
(Рекомендуется) Установи ffmpeg и добавь в PATH —
это нужно для корректного объединения лучших видео+аудио потоков.

Сохрани скрипт, например как download_all_videos.py.

Запуск:
py "C:\Users\NoutAndre\PycharmProjects\PythonProject\download_all_videos.py"
py download_all_videos.py "ВСТАВЬ_СЮДА_URL"
"""

import os
import sys
import time
import traceback
from pathlib import Path

import yt_dlp


DEST_DIR = r"F:\1"


def human_readable(n):
    if n is None:
        return "N/A"
    units = ["B", "KB", "MB", "GB", "TB"]
    f = float(n)
    for u in units:
        if f < 1024 or u == units[-1]:
            return f"{f:.2f} {u}"
        f /= 1024
    return f"{n} B"


def progress_hook(d):
    status = d.get("status")
    if status == "downloading":
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        downloaded = d.get("downloaded_bytes", 0)
        speed = d.get("speed")
        eta = d.get("eta")

        pct = (downloaded / total * 100) if total else 0
        msg = (
            f"\r[DOWNLOADING] {pct:6.2f}% | "
            f"{human_readable(downloaded)}/{human_readable(total)} | "
            f"speed: {human_readable(speed)}/s | eta: {eta if eta is not None else 'N/A'}s"
        )
        print(msg, end="", flush=True)

    elif status == "finished":
        filename = d.get("filename", "")
        print(f"\n[FINISHED] Загружено: {filename}")

    elif status == "error":
        print("\n[ERROR] Ошибка во время скачивания элемента.")


def build_base_opts():
    # Шаблон имени файла: максимально близко к оригинальному названию на платформе
    # Ограничиваем длину для Windows и запрещенные символы yt-dlp сам очищает.
    outtmpl = os.path.join(DEST_DIR, "%(title).200B [%(id)s].%(ext)s")

    return {
        # Плейлисты/каналы: качаем все элементы
        "noplaylist": False,

        # Вывод и прогресс
        "progress_hooks": [progress_hook],
        "quiet": False,
        "no_warnings": False,
        "consoletitle": True,

        # Докачка и устойчивость к обрывам
        "continuedl": True,              # продолжить частично скачанный файл
        "retries": 20,                   # retries на файл
        "fragment_retries": 20,          # retries на фрагменты (HLS/DASH)
        "file_access_retries": 10,
        "extractor_retries": 10,
        "skip_unavailable_fragments": True,
        "ignoreerrors": True,            # не падать на 1 битом видео в плейлисте
        "socket_timeout": 30,
        "http_chunk_size": 10 * 1024 * 1024,  # 10MB chunks

        # Архив: чтобы повторно не качать уже скачанное
        "download_archive": os.path.join(DEST_DIR, "downloaded_archive.txt"),

        # Ограничения и аккуратность
        "windowsfilenames": True,
        "trim_file_name": 200,
        "restrictfilenames": False,      # сохраняем максимально "человеческие" названия
        "paths": {"home": DEST_DIR},
        "outtmpl": {"default": outtmpl},

        # Постобработка (слияние видео+аудио)
        "merge_output_format": "mp4",
        "overwrites": False,
    }


def run_with_strategy(url, format_selector, strategy_name):
    opts = build_base_opts()
    opts["format"] = format_selector
    opts["format_sort"] = ["res", "fps", "vcodec:vp9.2", "vcodec:vp9", "vcodec:h264", "acodec"]

    print(f"\n=== Стратегия: {strategy_name} ===")
    print(f"Формат: {format_selector}")

    with yt_dlp.YoutubeDL(opts) as ydl:
        # download() вернет код ошибки только при фатальной ошибке
        return_code = ydl.download([url])

    return return_code == 0


def main():
    # URL можно передать аргументом:
    # python download_all_videos.py "https://..."
    if len(sys.argv) < 2:
        print("Использование:")
        print('  python download_all_videos.py "URL_или_плейлист"')
        sys.exit(1)

    url = sys.argv[1].strip()
    Path(DEST_DIR).mkdir(parents=True, exist_ok=True)

    # Набор fallback-стратегий: от лучшей к более совместимым
    # 1) Лучшее видео+лучшее аудио с объединением
    # 2) Любой best
    # 3) mp4-предпочтение
    # 4) Самый универсальный вариант
    strategies = [
        ("bestvideo*+bestaudio/best", "Лучшее качество (video+audio)"),
        ("best", "Лучший единый поток"),
        ("bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best", "Предпочесть MP4"),
        ("bv*+ba/b", "Универсальный fallback"),
    ]

    last_error = None

    for fmt, name in strategies:
        try:
            ok = run_with_strategy(url, fmt, name)
            if ok:
                print("\nГотово. Скачивание завершено успешно.")
                return
            else:
                print(f"\nСтратегия '{name}' завершилась с ошибкой, пробуем следующую...")
        except Exception as e:
            last_error = e
            print(f"\nСтратегия '{name}' не сработала: {e}")
            print("Пробуем следующий вариант...")
            time.sleep(1)

    print("\nНе удалось скачать по всем стратегиям.")
    if last_error:
        print("Последняя ошибка:")
        traceback.print_exception(type(last_error), last_error, last_error.__traceback__)
    sys.exit(2)


if __name__ == "__main__":
    main()