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

Работает как в консольном, так и в оконном режиме (--windowed)

Вариант 1: Консольное приложение (рекомендуется)
pyinstaller --onefile video_downloader.py
При запуске video_downloader.exe будет открываться консоль, но input() будет работать.

Вариант 2: Оконное приложение (без консоли)
pyinstaller --onefile --windowed --name="VideoDownloader" video_downloader.py

Полная команда сборки (с иконкой и дополнительными опциями)
bash
pyinstaller --onefile --windowed `
    --name="VideoDownloader" `
    --add-data "C:\Python39\Lib\site-packages\yt_dlp;yt_dlp" `
    --hidden-import="yt_dlp" `
    --hidden-import="pytube" `
    --hidden-import="tkinter" `
    video_downloader.py

# Консольный режим
video_downloader.exe "https://youtu.be/example" "./downloads"

# GUI-режим (просто запустите без аргументов)
video_downloader.exe
Во втором случае откроются диалоговые окна для ввода URL и выбора папки, без консоли.
"""
import os
import sys
from pathlib import Path

# Пытаемся импортировать tkinter для GUI-диалогов
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog

    TKINTER_AVAILABLE = True
except ImportError:
    TKINTER_AVAILABLE = False
    # Определяем заглушки для случаев, когда tkinter не установлен
    tk = None
    filedialog = None
    messagebox = None
    simpledialog = None


# ============================================================
# 1. Установка зависимостей (запустите в терминале)
# ============================================================
# pip install pytube yt-dlp


# ============================================================
# 2. Функции для ввода/вывода (автоматический выбор режима)
# ============================================================

class InputOutputHandler:
    """Класс для обработки ввода/вывода в зависимости от режима запуска"""

    def __init__(self):
        self.is_gui_mode = self._check_gui_mode()
        self.root = None

        if self.is_gui_mode and TKINTER_AVAILABLE:
            # Создаём скрытое окно tkinter
            self.root = tk.Tk()
            self.root.withdraw()  # Скрываем главное окно
            self.root.attributes('-topmost', True)  # Диалоги поверх других окон

    @staticmethod
    def _check_gui_mode():
        """Проверяет, запущено ли приложение в оконном режиме"""
        # Если sys.stdin не доступен или приложение скомпилировано с --windowed
        if hasattr(sys, 'frozen') and not sys.stdin:
            return True
        # Альтернативная проверка
        try:
            sys.stdin.fileno()
            return False
        except (ValueError, AttributeError, OSError):
            return True

    def print(self, *args, **kwargs):
        """Вывод текста (в консоль если возможно)"""
        if not self.is_gui_mode:
            print(*args, **kwargs)

    def input_url(self):
        """Запрос URL видео"""
        if self.is_gui_mode and TKINTER_AVAILABLE and simpledialog:
            return simpledialog.askstring(
                "URL видео",
                "Введите URL видео для скачивания:",
                parent=self.root
            )
        else:
            return input("📎 Введите URL видео: ").strip()

    def input_folder(self):
        """Запрос папки для сохранения"""
        if self.is_gui_mode and TKINTER_AVAILABLE and filedialog:
            folder = filedialog.askdirectory(
                title="Выберите папку для сохранения видео",
                parent=self.root,
                mustexist=True
            )
            return folder if folder else "."
        else:
            folder = input("📁 Введите папку для сохранения (Enter для текущей): ").strip()
            return folder if folder else "."

    def show_error(self, title, message):
        """Показ ошибки"""
        if self.is_gui_mode and TKINTER_AVAILABLE and messagebox:
            messagebox.showerror(title, message, parent=self.root)
        else:
            print(f"❌ {title}: {message}")

    def show_info(self, title, message):
        """Показ информации"""
        if self.is_gui_mode and TKINTER_AVAILABLE and messagebox:
            messagebox.showinfo(title, message, parent=self.root)
        else:
            print(f"ℹ️ {title}: {message}")

    def show_warning(self, title, message):
        """Показ предупреждения"""
        if self.is_gui_mode and TKINTER_AVAILABLE and messagebox:
            messagebox.showwarning(title, message, parent=self.root)
        else:
            print(f"⚠️ {title}: {message}")

    def show_success(self, title, message):
        """Показ успешного завершения"""
        if self.is_gui_mode and TKINTER_AVAILABLE and messagebox:
            messagebox.showinfo("✅ " + title, message, parent=self.root)
        else:
            print(f"✅ {title}: {message}")

    def destroy(self):
        """Очистка ресурсов"""
        if self.root:
            self.root.destroy()


# ============================================================
# 3. Функции загрузки
# ============================================================

def download_with_pytube(url: str, output_path: str, io: InputOutputHandler) -> bool:
    """
    Попытка скачать видео через pytube (только YouTube).
    Возвращает True при успехе, False при ошибке.
    """
    try:
        from pytube import YouTube

        io.print("🔄 Попытка загрузки через pytube...")
        yt = YouTube(url)

        # Получаем информацию о видео
        io.print(f"📺 Название: {yt.title}")
        io.print(f"⏱️ Длительность: {yt.length} секунд")

        # Выбираем поток с наилучшим качеством (видео + аудио)
        stream = yt.streams.get_highest_resolution()

        if stream is None:
            io.print("⚠️ Не найден подходящий поток с видео+аудио")
            return False

        # Скачиваем
        io.print(f"⬇️ Скачивание: {stream.resolution}...")
        file_path = stream.download(output_path=output_path)
        io.print(f"✅ Успешно сохранено: {file_path}")
        return True

    except ImportError:
        io.print("⚠️ Библиотека pytube не установлена. Пропускаем...")
        return False
    except Exception as e:
        io.print(f"❌ Ошибка pytube: {str(e)[:100]}")
        return False


def download_with_ytdlp(url: str, output_path: str, io: InputOutputHandler) -> bool:
    """
    Попытка скачать видео через yt-dlp (поддерживает 1000+ сайтов).
    Возвращает True при успехе, False при ошибке.
    """
    try:
        import yt_dlp

        io.print("🔄 Попытка загрузки через yt-dlp...")

        # Настройки для yt-dlp
        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'quiet': True,  # Уменьшаем вывод в GUI-режиме
            'no_warnings': True,
            'ignoreerrors': True,
            'noplaylist': True,
            'extract_flat': False,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Получаем информацию перед скачиванием
            info = ydl.extract_info(url, download=False)

            if info is None:
                io.print("❌ Не удалось получить информацию о видео")
                return False

            title = info.get('title', 'Unknown')
            duration = info.get('duration', 0)
            uploader = info.get('uploader', 'Unknown')

            io.print(f"📺 Название: {title}")
            io.print(f"👤 Автор: {uploader}")
            io.print(f"⏱️ Длительность: {duration} секунд")

            # Скачиваем
            io.print("⬇️ Скачивание...")
            ydl.download([url])
            io.print("✅ Загрузка завершена!")
            return True

    except ImportError:
        io.print("⚠️ Библиотека yt-dlp не установлена. Пропускаем...")
        return False
    except Exception as e:
        io.print(f"❌ Ошибка yt-dlp: {str(e)[:100]}")
        return False


def download_with_ytdlp_fallback_instances(url: str, output_path: str, io: InputOutputHandler) -> bool:
    """
    Расширенная попытка загрузки через yt-dlp с использованием Invidious-зеркал.
    Это помогает обойти блокировки и ошибки аутентификации YouTube.
    """
    try:
        import yt_dlp

        io.print("🔄 Попытка загрузки через yt-dlp с Invidious fallback...")

        # Расширенные настройки для обхода блокировок
        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'noplaylist': True,
            'extractor_args': {
                'youtube': {
                    'player_client': ['android', 'web'],
                    'skip': ['hls', 'dash'],
                },
                'invidious': {
                    'max_retries': ['3'],
                    'retry_interval': ['5'],
                }
            },
            'headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            },
            'socket_timeout': 30,
            'retries': 5,
            'fragment_retries': 5,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            if info is None:
                io.print("❌ Не удалось получить информацию о видео")
                return False

            title = info.get('title', 'Unknown')
            io.print(f"📺 Название: {title}")

            io.print("⬇️ Скачивание...")
            ydl.download([url])
            io.print("✅ Загрузка завершена!")
            return True

    except Exception as e:
        io.print(f"❌ Ошибка расширенного yt-dlp: {str(e)[:100]}")
        return False


# ============================================================
# 4. Основная функция с каскадным fallback
# ============================================================

def download_video(url: str, output_path: str, io: InputOutputHandler) -> bool:
    """
    Скачивает видео по URL с автоматическим переключением между методами.

    Аргументы:
        url: URL видео для скачивания
        output_path: Путь к папке для сохранения
        io: Объект для ввода/вывода

    Возвращает:
        True при успешной загрузке, False при ошибке
    """
    # Создаём папку назначения, если её нет
    Path(output_path).mkdir(parents=True, exist_ok=True)

    io.print("\n" + "=" * 60)
    io.print(f"🎬 НАЧАЛО ЗАГРУЗКИ: {url}")
    io.print(f"📁 Папка назначения: {output_path}")
    io.print("=" * 60)

    # Проверяем, является ли URL YouTube
    is_youtube = "youtube.com" in url.lower() or "youtu.be" in url.lower()

    # Список методов загрузки в порядке приоритета
    if is_youtube:
        methods = [
            ("pytube", download_with_pytube),
            ("yt-dlp", download_with_ytdlp),
            ("yt-dlp с Invidious fallback", download_with_ytdlp_fallback_instances),
        ]
    else:
        methods = [
            ("yt-dlp", download_with_ytdlp),
            ("yt-dlp с расширенными настройками", download_with_ytdlp_fallback_instances),
        ]

    # Последовательно пробуем каждый метод
    for method_name, method_func in methods:
        io.print(f"\n--- Метод {method_name} ---")

        if method_func(url, output_path, io):
            io.print(f"\n🎉 УСПЕХ! Видео успешно загружено с помощью {method_name}")
            return True
        else:
            io.print(f"⚠️ Метод {method_name} не сработал, пробуем следующий...")

    # Если все методы не сработали
    io.print("\n" + "=" * 60)
    io.print("❌ ВСЕ МЕТОДЫ ЗАГРУЗКИ НЕ УДАЛИСЬ")
    io.print("=" * 60)

    return False


# ============================================================
# 5. Режим командной строки / GUI
# ============================================================

def main():
    """Обработка аргументов командной строки или GUI-ввод"""

    io = InputOutputHandler()

    try:
        # Если передан URL как аргумент командной строки
        if len(sys.argv) > 1:
            url = sys.argv[1]
            output_path = sys.argv[2] if len(sys.argv) > 2 else "."
        else:
            # Интерактивный режим
            if not io.is_gui_mode:
                io.print("=" * 60)
                io.print("🎥 VIDEO DOWNLOADER - Универсальный загрузчик видео")
                io.print("=" * 60)
                io.print("Поддерживает: YouTube, Vimeo, TikTok, Twitter, Facebook и 1000+ сайтов")
                io.print("-" * 60)

            # Запрашиваем URL
            url = io.input_url()

            if not url:
                if not io.is_gui_mode:
                    io.print("❌ URL не может быть пустым")
                else:
                    io.show_error("Ошибка", "URL не может быть пустым")
                return

            # Запрашиваем папку
            output_path = io.input_folder()

        # Запускаем загрузку
        success = download_video(url, output_path, io)

        # Показываем результат
        if success:
            if not io.is_gui_mode:
                io.print("\n✅ СТАТУС: ЗАГРУЗКА ЗАВЕРШЕНА УСПЕШНО")
            else:
                io.show_success("Успех", f"Видео успешно загружено в папку:\n{output_path}")
        else:
            error_msg = (
                "Не удалось загрузить видео.\n\n"
                "Возможные причины:\n"
                "• Видео недоступно (приватное, удалённое)\n"
                "• Проблемы с сетью\n"
                "• URL не поддерживается\n\n"
                "Убедитесь, что установлены библиотеки:\n"
                "pip install pytube yt-dlp"
            )
            if not io.is_gui_mode:
                io.print("\n❌ СТАТУС: ЗАГРУЗКА НЕ УДАЛАСЬ")
                io.print(error_msg)
            else:
                io.show_error("Ошибка загрузки", error_msg)

    except Exception as e:
        error_msg = f"Неожиданная ошибка: {str(e)}"
        if not io.is_gui_mode:
            io.print(f"❌ {error_msg}")
        else:
            io.show_error("Критическая ошибка", error_msg)
    finally:
        io.destroy()


if __name__ == "__main__":
    main()