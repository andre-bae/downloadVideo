#!/usr/bin/env python3
"""
Video Downloader - Универсальный загрузчик видео с YouTube и других сайтов.

Программа автоматически скачивает видео в наилучшем качестве, объединяя
видео- и аудио-потоки с помощью FFmpeg. Поддерживает fallback-механизмы
при возникновении ошибок загрузки.

Возможности:
- Автоматическое объединение видео и аудио в один файл
- Автоматическая установка FFmpeg (Windows/macOS/Linux)
- Графический интерфейс (GUI) и консольный режим
- Поддержка YouTube, Vimeo, TikTok, Twitter, Facebook и 1000+ сайтов
- Автоматическое переключение между методами загрузки при ошибках

Запуск:
1. Графический режим (без аргументов):
   python video_downloader.py

2. Консольный режим (с аргументами):
   python video_downloader.py "URL" "путь_для_сохранения"

Сборка в .exe:
   pyinstaller --onefile --windowed --name="VideoDownloader" ^
       --hidden-import="yt_dlp" --hidden-import="pytube" video_downloader.py

Требования:
- Python 3.8+
- Библиотеки: pip install pytube yt-dlp
- FFmpeg (устанавливается автоматически при отсутствии)
"""

import os
import sys
import subprocess
import platform
import threading
import shutil
import urllib.request
import zipfile
import tarfile
from pathlib import Path
from typing import Any, Optional, Tuple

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
# 1. Управление FFmpeg
# ============================================================

def check_ffmpeg() -> bool:
    """
    Проверяет наличие FFmpeg в системе.

    Returns:
        True если FFmpeg найден, False если нет
    """
    try:
        # Проверяем, доступна ли команда ffmpeg
        result = subprocess.run(
            ['ffmpeg', '-version'],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


def get_ffmpeg_download_url() -> Tuple[str, str]:
    """
    Возвращает URL для скачивания FFmpeg в зависимости от ОС.

    Returns:
        Кортеж (url, имя_файла)
    """
    system = platform.system().lower()

    if system == 'windows':
        return (
            'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip',
            'ffmpeg.zip'
        )
    elif system == 'darwin':
        return (
            'https://evermeet.cx/ffmpeg/ffmpeg-6.1.1.zip',
            'ffmpeg.zip'
        )
    else:
        return (
            'https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz',
            'ffmpeg.tar.xz'
        )


def download_ffmpeg(io: Any) -> bool:
    """
    Скачивает и устанавливает FFmpeg автоматически.

    Args:
        io: Объект для вывода сообщений

    Returns:
        True если установка успешна, False если нет
    """
    system = platform.system().lower()
    temp_dir = None

    try:
        # Создаем временную папку
        temp_dir = Path.home() / '.video_downloader_temp'
        temp_dir.mkdir(exist_ok=True)

        # Получаем URL для скачивания
        url, filename = get_ffmpeg_download_url()
        zip_path = temp_dir / filename

        # Скачиваем FFmpeg
        io.print_message("⬇️ Скачивание FFmpeg...")
        urllib.request.urlretrieve(url, zip_path)

        # Создаем папку для FFmpeg
        ffmpeg_dir = Path.home() / '.video_downloader_ffmpeg'
        ffmpeg_dir.mkdir(exist_ok=True)

        # Распаковываем
        io.print_message("📦 Распаковка FFmpeg...")

        if filename.endswith('.zip'):
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(ffmpeg_dir)
        else:
            with tarfile.open(zip_path, 'r:xz') as tar_ref:
                tar_ref.extractall(ffmpeg_dir)

        # Находим исполняемый файл ffmpeg
        ffmpeg_exe = None
        for root, _, files in os.walk(ffmpeg_dir):
            for file in files:
                if file == 'ffmpeg.exe' or (file == 'ffmpeg' and system != 'windows'):
                    ffmpeg_exe = Path(root) / file
                    break
            if ffmpeg_exe:
                break

        if ffmpeg_exe and ffmpeg_exe.exists():
            # Делаем исполняемым (для Linux/macOS)
            if system != 'windows':
                ffmpeg_exe.chmod(0o755)

            # Добавляем в PATH для текущей сессии
            os.environ['PATH'] = str(ffmpeg_exe.parent) + os.pathsep + os.environ['PATH']

            # Для Windows копируем в папку с программой
            if system == 'windows':
                program_dir = Path(sys.executable).parent if hasattr(sys, 'frozen') else Path.cwd()
                shutil.copy(ffmpeg_exe, program_dir / 'ffmpeg.exe')
                io.print_message(f"✅ FFmpeg скопирован в: {program_dir}")

            io.print_message("✅ FFmpeg успешно установлен!")
            return True
        else:
            io.print_message("❌ Не удалось найти исполняемый файл FFmpeg")
            return False

    except Exception as e:
        io.print_message(f"❌ Ошибка при установке FFmpeg: {str(e)}")
        return False
    finally:
        # Очищаем временную папку
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


def ensure_ffmpeg(io: Any) -> bool:
    """
    Проверяет наличие FFmpeg и устанавливает при необходимости.

    Args:
        io: Объект для вывода сообщений

    Returns:
        True если FFmpeg доступен, False если нет
    """
    if check_ffmpeg():
        io.print_message("✅ FFmpeg найден в системе")
        return True

    io.print_message("⚠️ FFmpeg не найден! Он необходим для объединения видео и аудио.")
    io.print_message("   Программа попытается установить FFmpeg автоматически.")

    # Запрашиваем разрешение на установку
    if hasattr(io, 'is_gui_mode') and io.is_gui_mode:
        response = messagebox.askyesno(
            "Установка FFmpeg",
            "FFmpeg не найден в системе.\n\n"
            "Он необходим для объединения видео и аудио в один файл.\n\n"
            "Установить FFmpeg автоматически?"
        )
        if not response:
            io.print_message("⚠️ Установка FFmpeg отменена. Видео будут без звука.")
            return False
    else:
        response = input("Установить FFmpeg автоматически? (y/n): ").strip().lower()
        if response != 'y':
            io.print_message("⚠️ Установка FFmpeg отменена. Видео будут без звука.")
            return False

    # Пытаемся установить
    if download_ffmpeg(io):
        return check_ffmpeg()
    else:
        io.print_message("⚠️ Не удалось установить FFmpeg автоматически.")
        io.print_message("   Видео будут скачиваться без звука.")
        io.print_message("   Установите FFmpeg вручную: https://ffmpeg.org/download.html")
        return False


# ============================================================
# 2. Консольный режим
# ============================================================

class ConsoleOutputHandler:
    """Обработчик вывода для консольного режима."""

    def __init__(self) -> None:
        self.is_gui_mode = False

    @staticmethod
    def print_message(message: str) -> None:
        """Вывод сообщения в консоль."""
        print(message)

    @staticmethod
    def input_url() -> str:
        """Запрос URL в консоли."""
        return input("📎 Введите URL видео: ").strip()

    @staticmethod
    def input_folder() -> str:
        """Запрос папки в консоли."""
        folder = input("📁 Введите папку для сохранения (Enter для текущей): ").strip()
        return folder if folder else "."

    @staticmethod
    def show_error(title: str, message: str) -> None:
        """Показ ошибки в консоли."""
        print(f"❌ {title}: {message}")

    @staticmethod
    def show_info(title: str, message: str) -> None:
        """Показ информации в консоли."""
        print(f"ℹ️ {title}: {message}")

    @staticmethod
    def show_warning(title: str, message: str) -> None:
        """Показ предупреждения в консоли."""
        print(f"⚠️ {title}: {message}")

    @staticmethod
    def show_success(title: str, message: str) -> None:
        """Показ успешного завершения в консоли."""
        print(f"✅ {title}: {message}")

    @staticmethod
    def destroy() -> None:
        """Очистка ресурсов."""
        pass


def console_main() -> None:
    """Консольный режим работы."""
    io = ConsoleOutputHandler()

    # Проверяем наличие FFmpeg
    ensure_ffmpeg(io)

    try:
        # Если передан URL как аргумент командной строки
        if len(sys.argv) > 1:
            url = sys.argv[1]
            output_path = sys.argv[2] if len(sys.argv) > 2 else "."
        else:
            # Интерактивный режим
            io.print_message("=" * 60)
            io.print_message("🎥 VIDEO DOWNLOADER - Универсальный загрузчик видео")
            io.print_message("=" * 60)
            info_text = (
                "Поддерживает: YouTube, Vimeo, TikTok, Twitter, "
                "Facebook и 1000+ сайтов"
            )
            io.print_message(info_text)
            io.print_message("-" * 60)

            # Запрашиваем URL
            url = io.input_url()

            if not url:
                io.print_message("❌ URL не может быть пустым")
                return

            # Запрашиваем папку
            output_path = io.input_folder()

        # Запускаем загрузку
        success = download_video(url, output_path, io)

        # Показываем результат
        if success:
            io.print_message("\n✅ СТАТУС: ЗАГРУЗКА ЗАВЕРШЕНА УСПЕШНО")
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
            io.print_message("\n❌ СТАТУС: ЗАГРУЗКА НЕ УДАЛАСЬ")
            io.print_message(error_msg)

    except Exception as e:
        io.print_message(f"❌ Неожиданная ошибка: {str(e)}")
    finally:
        io.destroy()


# ============================================================
# 3. GUI приложение
# ============================================================

class VideoDownloaderGUI:
    """Графический интерфейс для скачивания видео."""

    def __init__(self) -> None:
        """Инициализация GUI приложения."""
        if not TKINTER_AVAILABLE:
            raise RuntimeError("tkinter не установлен")

        self.root = tk.Tk()
        self.root.title("Video Downloader - Универсальный загрузчик видео")
        self.root.geometry("700x650")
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

        # Проверяем FFmpeg после запуска интерфейса
        self.root.after(100, self._check_ffmpeg_gui)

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
        main_frame.rowconfigure(5, weight=1)

        # Заголовок
        title_label = ttk.Label(
            main_frame,
            text="🎥 Video Downloader",
            font=('Arial', 16, 'bold')
        )
        title_label.grid(row=0, column=0, pady=(0, 10))

        # Информационная строка
        info_text = (
            "Поддерживает: YouTube, Vimeo, TikTok, Twitter, "
            "Facebook и 1000+ сайтов"
        )
        info_label = ttk.Label(
            main_frame,
            text=info_text,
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
        log_frame.grid(row=5, column=0, sticky=(tk.W, tk.E, tk.N, tk.S),
                       pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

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

    def _check_ffmpeg_gui(self) -> None:
        """Проверяет наличие FFmpeg в GUI режиме."""
        temp_io = GUIOutputHandler(self)
        ensure_ffmpeg(temp_io)

    def _paste_from_clipboard(self) -> None:
        """Вставляет URL из буфера обмена."""
        try:
            clipboard_text = self.root.clipboard_get()
            if clipboard_text:
                url_text = clipboard_text.strip()
                self.url.set(url_text)
                self._add_log_message(f"📋 URL вставлен: {url_text[:50]}...")
        except Exception:
            self._add_log_message("❌ Не удалось получить данные из буфера")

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
        self.log_text.see(tk.END)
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
            self._add_log_message("⚠️ Загрузка уже выполняется...")
            return

        url = self.url.get().strip()
        if not url:
            self._add_log_message("❌ Введите URL видео")
            messagebox.showwarning("Предупреждение", "Введите URL видео")
            return

        output_path = self.output_path.get()

        self.is_downloading = True
        self.download_btn.config(state='disabled', text='⏳ Загрузка...')
        self._update_progress(0, "Начинаем загрузку...")
        self._add_log_message(f"🚀 Загрузка: {url}")
        self._add_log_message(f"📁 Папка: {output_path}")

        self.download_thread = threading.Thread(
            target=self._download_worker,
            args=(url, output_path),
            daemon=True
        )
        self.download_thread.start()

    def _download_worker(self, url: str, output_path: str) -> None:
        """Выполняет загрузку в отдельном потоке."""
        try:
            io = GUIOutputHandler(self)
            success = download_video(url, output_path, io)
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
                f"Видео загружено в:\n{self.output_path.get()}"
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
        self._add_log_message(f"❌ Ошибка: {error_msg}")
        messagebox.showerror("Ошибка", f"Произошла ошибка:\n{error_msg}")

    def run(self) -> None:
        """Запускает GUI приложение."""
        self.root.mainloop()


class GUIOutputHandler:
    """Обработчик вывода для GUI режима."""

    def __init__(self, gui: VideoDownloaderGUI) -> None:
        self._gui = gui
        self.is_gui_mode = True

    def print_message(self, message: str) -> None:
        """Вывод сообщения в лог."""
        self._gui._add_log_message(message)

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
        self._gui._add_log_message(f"❌ {title}: {message}")

    def show_info(self, title: str, message: str) -> None:
        """Показ информации."""
        self._gui._add_log_message(f"ℹ️ {title}: {message}")

    def show_warning(self, title: str, message: str) -> None:
        """Показ предупреждения."""
        self._gui._add_log_message(f"⚠️ {title}: {message}")

    def show_success(self, title: str, message: str) -> None:
        """Показ успешного завершения."""
        self._gui._add_log_message(f"✅ {title}: {message}")

    @staticmethod
    def destroy() -> None:
        """Очистка ресурсов."""
        pass


# ============================================================
# 4. Функции загрузки видео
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

        io.print_message("🔄 Попытка загрузки через pytube...")
        yt = YouTube(url)

        io.print_message(f"📺 Название: {yt.title}")
        io.print_message(f"⏱️ Длительность: {yt.length} секунд")

        stream = yt.streams.get_highest_resolution()

        if stream is None:
            io.print_message("⚠️ Не найден подходящий поток")
            return False

        resolution = stream.resolution if stream.resolution else "Unknown"
        io.print_message(f"⬇️ Скачивание: {resolution}...")
        stream.download(output_path=output_path)
        io.print_message("✅ Загрузка завершена!")
        return True

    except ImportError:
        io.print_message("⚠️ Библиотека pytube не установлена")
        return False
    except Exception as e:
        io.print_message(f"❌ Ошибка pytube: {str(e)[:100]}")
        return False


def download_with_ytdlp(url: str, output_path: str, io: Any) -> bool:
    """
    Попытка скачать видео через yt-dlp с автоматическим объединением.

    Args:
        url: URL видео
        output_path: Путь для сохранения
        io: Объект для ввода/вывода

    Returns:
        True при успехе, False при ошибке
    """
    try:
        import yt_dlp

        io.print_message("🔄 Попытка загрузки через yt-dlp...")

        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'format': 'bestvideo+bestaudio/best',
            'merge_output_format': 'mp4',
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'noplaylist': True,
            'extract_flat': False,
            'postprocessors': [{
                'key': 'FFmpegVideoConvertor',
                'preferedformat': 'mp4',
            }],
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            if info is None:
                io.print_message("❌ Не удалось получить информацию о видео")
                return False

            title = info.get('title', 'Unknown')
            duration = info.get('duration', 0)
            uploader = info.get('uploader', 'Unknown')

            io.print_message(f"📺 Название: {title}")
            io.print_message(f"👤 Автор: {uploader}")
            io.print_message(f"⏱️ Длительность: {duration} секунд")

            io.print_message("⬇️ Скачивание и объединение...")
            ydl.download([url])
            io.print_message("✅ Загрузка завершена! Видео с аудио объединены.")
            return True

    except ImportError:
        io.print_message("⚠️ Библиотека yt-dlp не установлена")
        return False
    except Exception as e:
        error_msg = str(e)
        if "ffmpeg" in error_msg.lower():
            io.print_message("❌ Ошибка: FFmpeg не найден! Видео будет без звука.")
            io.print_message("   Установите FFmpeg: https://ffmpeg.org/download.html")
        else:
            io.print_message(f"❌ Ошибка yt-dlp: {error_msg[:100]}")
        return False


def download_with_ytdlp_fallback(url: str, output_path: str, io: Any) -> bool:
    """
    Расширенная попытка загрузки с обходом блокировок и объединением.

    Args:
        url: URL видео
        output_path: Путь для сохранения
        io: Объект для ввода/вывода

    Returns:
        True при успехе, False при ошибке
    """
    try:
        import yt_dlp

        io.print_message("🔄 Попытка загрузки с обходом блокировок...")

        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'format': 'bestvideo+bestaudio/best',
            'merge_output_format': 'mp4',
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'noplaylist': True,
            'postprocessors': [{
                'key': 'FFmpegVideoConvertor',
                'preferedformat': 'mp4',
            }],
            'extractor_args': {
                'youtube': {
                    'player_client': ['android', 'web'],
                    'skip': ['hls', 'dash'],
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
                io.print_message("❌ Не удалось получить информацию о видео")
                return False

            title = info.get('title', 'Unknown')
            io.print_message(f"📺 Название: {title}")

            io.print_message("⬇️ Скачивание и объединение...")
            ydl.download([url])
            io.print_message("✅ Загрузка завершена! Видео с аудио объединены.")
            return True

    except ImportError:
        io.print_message("⚠️ Библиотека yt-dlp не установлена")
        return False
    except Exception as e:
        error_msg = str(e)
        if "ffmpeg" in error_msg.lower():
            io.print_message("❌ Ошибка: FFmpeg не найден! Видео будет без звука.")
        else:
            io.print_message(f"❌ Ошибка: {error_msg[:100]}")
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

    io.print_message("\n" + "=" * 60)
    io.print_message(f"🎬 НАЧАЛО ЗАГРУЗКИ: {url}")
    io.print_message(f"📁 Папка назначения: {output_path}")
    io.print_message("=" * 60)

    # Проверяем, является ли URL YouTube
    is_youtube = "youtube.com" in url.lower() or "youtu.be" in url.lower()

    # Список методов загрузки в порядке приоритета
    if is_youtube:
        methods = [
            ("pytube", download_with_pytube),
            ("yt-dlp", download_with_ytdlp),
            ("yt-dlp (обход блокировок)", download_with_ytdlp_fallback),
        ]
    else:
        methods = [
            ("yt-dlp", download_with_ytdlp),
            ("yt-dlp (обход блокировок)", download_with_ytdlp_fallback),
        ]

    # Последовательно пробуем каждый метод загрузки
    for method_name, method_func in methods:
        io.print_message(f"\n--- Метод {method_name} ---")

        if method_func(url, output_path, io):
            io.print_message(f"\n🎉 УСПЕХ! Загружено с помощью {method_name}")
            return True

        io.print_message(f"⚠️ Метод {method_name} не сработал, пробуем следующий...")

    # Если все методы не сработали
    io.print_message("\n" + "=" * 60)
    io.print_message("❌ ВСЕ МЕТОДЫ ЗАГРУЗКИ НЕ УДАЛИСЬ")
    io.print_message("=" * 60)

    return False


# ============================================================
# 5. Главная функция
# ============================================================

def main() -> None:
    """Запуск приложения в зависимости от режима."""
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