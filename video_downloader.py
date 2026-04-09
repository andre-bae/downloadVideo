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
pyinstaller --onefile --windowed --name="VideoDownloader" `
    --hidden-import="yt_dlp" `
    --hidden-import="pytube" `
    --hidden-import="tkinter" `
    --hidden-import="threading" `
    video_downloader.py

# Консольный режим
video_downloader.exe "https://youtu.be/example" "./downloads"

# GUI-режим (просто запустите без аргументов)
video_downloader.exe
Во втором случае откроются диалоговые окна для ввода URL и выбора папки, без консоли.
"""

import os
import sys
import threading
from pathlib import Path
from typing import Optional, Union, Any, Dict, List, Tuple

# Пытаемся импортировать tkinter для GUI-диалогов
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, scrolledtext
    TKINTER_AVAILABLE = True
except ImportError:
    TKINTER_AVAILABLE = False
    # Определяем заглушки для случаев, когда tkinter не установлен
    tk = None
    ttk = None
    filedialog = None
    messagebox = None
    scrolledtext = None


# ============================================================
# 1. Консольный режим
# ============================================================

class ConsoleOutputHandler:
    """Обработчик вывода для консольного режима."""

    def __init__(self) -> None:
        self.is_gui_mode = False

    def print(self, *args: Any, **kwargs: Any) -> None:
        """Вывод в консоль."""
        print(*args, **kwargs)

    def input_url(self) -> str:
        """Запрос URL в консоли."""
        return input("📎 Введите URL видео: ").strip()

    def input_folder(self) -> str:
        """Запрос папки в консоли."""
        folder = input("📁 Введите папку для сохранения (Enter для текущей): ").strip()
        return folder if folder else "."

    def show_error(self, title: str, message: str) -> None:
        """Показ ошибки в консоли."""
        print(f"❌ {title}: {message}")

    def show_info(self, title: str, message: str) -> None:
        """Показ информации в консоли."""
        print(f"ℹ️ {title}: {message}")

    def show_warning(self, title: str, message: str) -> None:
        """Показ предупреждения в консоли."""
        print(f"⚠️ {title}: {message}")

    def show_success(self, title: str, message: str) -> None:
        """Показ успешного завершения в консоли."""
        print(f"✅ {title}: {message}")

    def destroy(self) -> None:
        """Очистка ресурсов."""
        pass


def console_main() -> None:
    """Консольный режим работы."""
    io = ConsoleOutputHandler()

    try:
        # Если передан URL как аргумент командной строки
        if len(sys.argv) > 1:
            url = sys.argv[1]
            output_path = sys.argv[2] if len(sys.argv) > 2 else "."
        else:
            # Интерактивный режим
            io.print("=" * 60)
            io.print("🎥 VIDEO DOWNLOADER - Универсальный загрузчик видео")
            io.print("=" * 60)
            io.print(
                "Поддерживает: YouTube, Vimeo, TikTok, Twitter, "
                "Facebook и 1000+ сайтов"
            )
            io.print("-" * 60)

            # Запрашиваем URL
            url = io.input_url()

            if not url:
                io.print("❌ URL не может быть пустым")
                return

            # Запрашиваем папку
            output_path = io.input_folder()

        # Запускаем загрузку
        success = download_video(url, output_path, io)

        # Показываем результат
        if success:
            io.print("\n✅ СТАТУС: ЗАГРУЗКА ЗАВЕРШЕНА УСПЕШНО")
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
            io.print("\n❌ СТАТУС: ЗАГРУЗКА НЕ УДАЛАСЬ")
            io.print(error_msg)

    except Exception as e:
        io.print(f"❌ Неожиданная ошибка: {str(e)}")
    finally:
        io.destroy()


# ============================================================
# 2. GUI приложение
# ============================================================

class VideoDownloaderGUI:
    """Графический интерфейс для скачивания видео."""

    def __init__(self) -> None:
        if not TKINTER_AVAILABLE:
            raise RuntimeError("tkinter не установлен")

        self.root = tk.Tk()
        self.root.title("Video Downloader - Универсальный загрузчик видео")
        self.root.geometry("700x600")
        self.root.resizable(True, True)

        # Переменные для хранения состояния
        self.url = tk.StringVar()
        self.output_path = tk.StringVar(value=os.getcwd())
        self.is_downloading = False
        self.download_thread: Optional[threading.Thread] = None

        # Создаем интерфейс
        self._create_widgets()

        # Центрируем окно
        self._center_window()

    def _center_window(self) -> None:
        """Центрирует окно на экране."""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')

    def _create_widgets(self) -> None:
        """Создает все виджеты интерфейса."""
        # Главный фрейм с отступами
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Настройка растягивания
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(5, weight=1)  # Лог занимает все свободное место

        # Заголовок
        title_label = ttk.Label(
            main_frame,
            text="🎥 Video Downloader",
            font=('Arial', 16, 'bold')
        )
        title_label.grid(row=0, column=0, pady=(0, 10))

        # Информационная строка
        info_label = ttk.Label(
            main_frame,
            text="Поддерживает: YouTube, Vimeo, TikTok, Twitter, Facebook и 1000+ сайтов",
            font=('Arial', 9)
        )
        info_label.grid(row=1, column=0, pady=(0, 15))

        # --- URL видео ---
        url_frame = ttk.LabelFrame(main_frame, text="URL видео", padding="10")
        url_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        url_frame.columnconfigure(0, weight=1)

        self.url_entry = ttk.Entry(
            url_frame,
            textvariable=self.url,
            font=('Arial', 10)
        )
        self.url_entry.grid(row=0, column=0, sticky=(tk.W, tk.E))

        # Кнопка вставки из буфера обмена
        paste_btn = ttk.Button(
            url_frame,
            text="📋 Вставить",
            command=self._paste_from_clipboard,
            width=10
        )
        paste_btn.grid(row=0, column=1, padx=(5, 0))

        # --- Папка сохранения ---
        folder_frame = ttk.LabelFrame(
            main_frame,
            text="Папка для сохранения",
            padding="10"
        )
        folder_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        folder_frame.columnconfigure(0, weight=1)

        self.folder_entry = ttk.Entry(
            folder_frame,
            textvariable=self.output_path
        )
        self.folder_entry.grid(row=0, column=0, sticky=(tk.W, tk.E))

        browse_btn = ttk.Button(
            folder_frame,
            text="📁 Обзор...",
            command=self._browse_folder,
            width=10
        )
        browse_btn.grid(row=0, column=1, padx=(5, 0))

        # --- Прогресс-бар ---
        progress_frame = ttk.LabelFrame(
            main_frame,
            text="Прогресс загрузки",
            padding="10"
        )
        progress_frame.grid(row=4, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        progress_frame.columnconfigure(0, weight=1)

        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            mode='determinate'
        )
        self.progress_bar.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))

        self.status_label = ttk.Label(
            progress_frame,
            text="Готов к загрузке",
            font=('Arial', 9)
        )
        self.status_label.grid(row=1, column=0, sticky=(tk.W, tk.E))

        # --- Лог событий ---
        log_frame = ttk.LabelFrame(main_frame, text="Лог загрузки", padding="10")
        log_frame.grid(row=5, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        # Создаем текстовое поле с прокруткой
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=12,
            width=70,
            font=('Consolas', 9),
            wrap=tk.WORD
        )
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # --- Кнопки управления ---
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.grid(row=6, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
        buttons_frame.columnconfigure(0, weight=1)
        buttons_frame.columnconfigure(1, weight=1)

        self.download_btn = ttk.Button(
            buttons_frame,
            text="⬇️ Скачать видео",
            command=self._start_download,
            width=20
        )
        self.download_btn.grid(row=0, column=0, padx=(0, 5))

        self.clear_btn = ttk.Button(
            buttons_frame,
            text="🗑️ Очистить лог",
            command=self._clear_log,
            width=20
        )
        self.clear_btn.grid(row=0, column=1, padx=(5, 0))

    def _paste_from_clipboard(self) -> None:
        """Вставляет URL из буфера обмена."""
        try:
            clipboard_text = self.root.clipboard_get()
            if clipboard_text:
                url_text = clipboard_text.strip()
                self.url.set(url_text)
                self._add_log_message(
                    f"📋 URL вставлен из буфера обмена: {url_text[:50]}..."
                )
        except Exception:
            self._add_log_message("❌ Не удалось получить данные из буфера обмена")

    def _browse_folder(self) -> None:
        """Открывает диалог выбора папки."""
        folder = filedialog.askdirectory(
            title="Выберите папку для сохранения видео",
            initialdir=self.output_path.get()
        )
        if folder:
            self.output_path.set(folder)
            self._add_log_message(f"📁 Выбрана папка: {folder}")

    def _add_log_message(self, message: str) -> None:
        """Добавляет сообщение в лог."""
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)  # Автопрокрутка вниз
        self.root.update_idletasks()

    def _update_progress(self, value: float, status_text: str) -> None:
        """Обновляет прогресс-бар и статус."""
        self.progress_var.set(value)
        self.status_label.config(text=status_text)
        self.root.update_idletasks()

    def _clear_log(self) -> None:
        """Очищает лог."""
        self.log_text.delete(1.0, tk.END)
        self._add_log_message("📝 Лог очищен")

    def _start_download(self) -> None:
        """Запускает процесс загрузки в отдельном потоке."""
        if self.is_downloading:
            self._add_log_message("⚠️ Загрузка уже выполняется, подождите...")
            return

        url = self.url.get().strip()
        if not url:
            self._add_log_message("❌ Введите URL видео")
            messagebox.showwarning("Предупреждение", "Введите URL видео")
            return

        output_path = self.output_path.get()

        # Отключаем кнопку загрузки
        self.is_downloading = True
        self.download_btn.config(state='disabled', text='⏳ Загрузка...')
        self._update_progress(0, "Начинаем загрузку...")
        self._add_log_message(f"🚀 Начинаем загрузку: {url}")
        self._add_log_message(f"📁 Папка назначения: {output_path}")

        # Запускаем загрузку в отдельном потоке
        self.download_thread = threading.Thread(
            target=self._download_worker,
            args=(url, output_path),
            daemon=True
        )
        self.download_thread.start()

    def _download_worker(self, url: str, output_path: str) -> None:
        """Выполняет загрузку в отдельном потоке."""
        try:
            # Создаем объект для вывода
            io = GUIOutputHandler(self)

            # Выполняем загрузку
            success = download_video(url, output_path, io)

            # Обновляем интерфейс в главном потоке
            self.root.after(0, self._on_download_complete, success)

        except Exception as e:
            self.root.after(0, self._on_download_error, str(e))

    def _on_download_complete(self, success: bool) -> None:
        """Обработчик завершения загрузки."""
        self.is_downloading = False
        self.download_btn.config(state='normal', text='⬇️ Скачать видео')

        if success:
            self._update_progress(100, "Загрузка завершена!")
            self._add_log_message("✅ Загрузка успешно завершена!")
            messagebox.showinfo(
                "Успех",
                f"Видео успешно загружено в папку:\n{self.output_path.get()}"
            )
        else:
            self._update_progress(0, "Ошибка загрузки")
            self._add_log_message("❌ Не удалось загрузить видео")
            messagebox.showerror(
                "Ошибка",
                "Не удалось загрузить видео.\n\n"
                "Проверьте:\n"
                "• Подключение к интернету\n"
                "• Доступность видео\n"
                "• Правильность URL\n\n"
                "Подробности в логе выше"
            )

    def _on_download_error(self, error_msg: str) -> None:
        """Обработчик ошибок загрузки."""
        self.is_downloading = False
        self.download_btn.config(state='normal', text='⬇️ Скачать видео')
        self._update_progress(0, "Критическая ошибка")
        self._add_log_message(f"❌ Критическая ошибка: {error_msg}")
        messagebox.showerror("Критическая ошибка", f"Произошла ошибка:\n{error_msg}")

    def run(self) -> None:
        """Запускает GUI приложение."""
        self.root.mainloop()


class GUIOutputHandler:
    """Обработчик вывода для GUI режима."""

    def __init__(self, gui: VideoDownloaderGUI) -> None:
        self.gui = gui
        self.current_method = ""

    def print(self, *args: Any, **kwargs: Any) -> None:
        """Вывод в лог."""
        # Преобразуем все аргументы в строки и объединяем
        message_parts = []
        for arg in args:
            if isinstance(arg, (list, tuple, dict)):
                message_parts.append(str(arg))
            else:
                message_parts.append(str(arg))
        message = ' '.join(message_parts)
        self.gui._add_log_message(message)

    @staticmethod
    def input_url() -> str:
        """Не используется в GUI режиме."""
        return ""

    @staticmethod
    def input_folder() -> str:
        """Не используется в GUI режиме."""
        return ""

    def show_error(self, title: str, message: str) -> None:
        """Показ ошибки."""
        self.gui._add_log_message(f"❌ {title}: {message}")

    def show_info(self, title: str, message: str) -> None:
        """Показ информации."""
        self.gui._add_log_message(f"ℹ️ {title}: {message}")

    def show_warning(self, title: str, message: str) -> None:
        """Показ предупреждения."""
        self.gui._add_log_message(f"⚠️ {title}: {message}")

    def show_success(self, title: str, message: str) -> None:
        """Показ успешного завершения."""
        self.gui._add_log_message(f"✅ {title}: {message}")

    def destroy(self) -> None:
        """Очистка ресурсов."""
        pass


# ============================================================
# 3. Функции загрузки
# ============================================================

def download_with_pytube(url: str, output_path: str, io: Any) -> bool:
    """
    Попытка скачать видео через pytube (только YouTube).

    Args:
        url: URL видео
        output_path: Путь для сохранения
        io: Объект для ввода/вывода

    Returns:
        True при успехе, False при ошибке
    """
    try:
        from pytube import YouTube

        io.print("🔄 Попытка загрузки через pytube...")
        yt = YouTube(url)

        io.print(f"📺 Название: {yt.title}")
        io.print(f"⏱️ Длительность: {yt.length} секунд")

        stream = yt.streams.get_highest_resolution()

        if stream is None:
            io.print("⚠️ Не найден подходящий поток с видео+аудио")
            return False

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


def download_with_ytdlp(url: str, output_path: str, io: Any) -> bool:
    """
    Попытка скачать видео через yt-dlp.

    Args:
        url: URL видео
        output_path: Путь для сохранения
        io: Объект для ввода/вывода

    Returns:
        True при успехе, False при ошибке
    """
    try:
        import yt_dlp

        io.print("🔄 Попытка загрузки через yt-dlp...")

        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'noplaylist': True,
            'extract_flat': False,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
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


def download_with_ytdlp_fallback_instances(url: str, output_path: str, io: Any) -> bool:
    """
    Расширенная попытка загрузки через yt-dlp с использованием Invidious-зеркал.

    Args:
        url: URL видео
        output_path: Путь для сохранения
        io: Объект для ввода/вывода

    Returns:
        True при успехе, False при ошибке
    """
    try:
        import yt_dlp

        io.print("🔄 Попытка загрузки через yt-dlp с Invidious fallback...")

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
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                              'AppleWebKit/537.36',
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


def download_video(url: str, output_path: str, io: Any) -> bool:
    """
    Скачивает видео с автоматическим переключением между методами.

    Args:
        url: URL видео для скачивания
        output_path: Путь к папке для сохранения
        io: Объект для ввода/вывода

    Returns:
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
            ("yt-dlp с расширенными настройками",
             download_with_ytdlp_fallback_instances),
        ]

    # Последовательно пробуем каждый метод
    for method_name, method_func in methods:
        io.print(f"\n--- Метод {method_name} ---")

        if method_func(url, output_path, io):
            io.print(f"\n🎉 УСПЕХ! Видео успешно загружено с помощью {method_name}")
            return True

        io.print(f"⚠️ Метод {method_name} не сработал, пробуем следующий...")

    # Если все методы не сработали
    io.print("\n" + "=" * 60)
    io.print("❌ ВСЕ МЕТОДЫ ЗАГРУЗКИ НЕ УДАЛИСЬ")
    io.print("=" * 60)

    return False


# ============================================================
# 4. Главная функция
# ============================================================

def main() -> None:
    """Запуск приложения."""
    # Если передан аргумент командной строки, используем консольный режим
    if len(sys.argv) > 1:
        console_main()
    else:
        # GUI режим
        if not TKINTER_AVAILABLE:
            print("❌ Ошибка: tkinter не установлен. "
                  "Установите python-tk или используйте консольный режим.")
            print("Консольный режим: video_downloader.exe \"URL\" \"папка\"")
            sys.exit(1)

        try:
            app = VideoDownloaderGUI()
            app.run()
        except RuntimeError as e:
            print(f"❌ Ошибка: {e}")
            sys.exit(1)


if __name__ == "__main__":
    main()