# !/usr/bin/env python3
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
- Отображение прогресса загрузки по частям в отдельной строке статуса
- Поддержка плейлистов с последовательным подтверждением
- Кнопка "Продолжить" для подтверждения загрузки каждого видео
- Кнопка "Закрыть" для немедленного завершения программы

Запуск:
1. Графический режим (без аргументов):
   python video_downloader.py

2. Консольный режим (с аргументами):
   python video_downloader.py "URL" "путь_для_сохранения"

СБОРКА С ПОМОЩЬЮ PYINSTALLER (с иконкой):

1. Поместите файл icon.ico в папку со скриптом

2. Для Windows (с иконкой и без консоли):
   pyinstaller --onefile --windowed --name="VideoDownloader" ^
       --icon="icon.ico" ^
       --add-data="icon.ico;." ^
       --hidden-import="yt_dlp" --hidden-import="pytube" ^
       --hidden-import="shutil" --hidden-import="subprocess" ^
       --collect-all="yt_dlp" ^
       video_downloader.py

3. Для отладки (с консолью):
   pyinstaller --onefile --name="VideoDownloader" ^
       --icon="icon.ico" ^
       --hidden-import="yt_dlp" --hidden-import="pytube" ^
       video_downloader.py

Требования:
- Python 3.8+
- Библиотеки: pip install pytube yt-dlp
- FFmpeg (ищется в глобальном PATH системы)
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
import warnings
from pathlib import Path
from typing import Any, Optional, Tuple, Dict, List

# Подавляем предупреждения (опционально)
try:
    from requests.packages.urllib3.exceptions import InsecureRequestWarning
    import warnings
    warnings.filterwarnings('ignore', category=InsecureRequestWarning)
    warnings.filterwarnings('ignore', category=UserWarning, module='requests')
except ImportError:
    # Если requests не установлен, определяем заглушку
    class InsecureRequestWarning:
        pass

# Пытаемся импортировать tkinter для GUI-диалогов
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, scrolledtext

    TKINTER_AVAILABLE = True
except ImportError:
    TKINTER_AVAILABLE = False
    tk = None
    ttk = None
    filedialog = None
    messagebox = None
    scrolledtext = None


# ============================================================
# 1. Управление FFmpeg (исправлено для работы в собранном exe)
# ============================================================

def check_ffmpeg() -> bool:
    """
    Проверяет наличие FFmpeg в глобальном PATH системы.

    Returns:
        True если FFmpeg найден, False если нет
    """
    ffmpeg_path = shutil.which('ffmpeg')
    if ffmpeg_path:
        return True

    try:
        result = subprocess.run(
            ['ffmpeg', '-version'],
            capture_output=True,
            text=True,
            timeout=5,
            env={**os.environ, 'PATH': os.environ.get('PATH', '')}
        )
        if result.returncode == 0:
            return True
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        pass

    if sys.platform == 'win32':
        search_paths = [
            Path.home() / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
            Path('C:') / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
            Path('C:') / 'Program Files' / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
            Path('C:') / 'Program Files (x86)' / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
        ]

        for path in search_paths:
            if path.exists():
                bin_dir = str(path.parent)
                if bin_dir not in os.environ['PATH']:
                    os.environ['PATH'] = bin_dir + os.pathsep + os.environ['PATH']
                return True

    return False


def get_ffmpeg_path() -> str:
    """Возвращает путь к исполняемому файлу FFmpeg."""
    ffmpeg_path = shutil.which('ffmpeg')
    if ffmpeg_path:
        return ffmpeg_path

    if sys.platform == 'win32':
        common_paths = [
            Path('C:') / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
            Path('C:') / 'Program Files' / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
            Path.home() / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
        ]
        for path in common_paths:
            if path.exists():
                return str(path)

    return ""


def get_ffmpeg_download_url() -> Tuple[str, str]:
    """Возвращает URL для скачивания FFmpeg в зависимости от ОС."""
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
    """Скачивает и устанавливает FFmpeg автоматически."""
    system = platform.system().lower()
    temp_dir = None

    try:
        temp_dir = Path.home() / '.video_downloader_temp'
        temp_dir.mkdir(exist_ok=True)

        url, filename = get_ffmpeg_download_url()
        zip_path = temp_dir / filename

        io.print_message("⬇️ Скачивание FFmpeg...")
        urllib.request.urlretrieve(url, zip_path)

        ffmpeg_dir = Path.home() / '.video_downloader_ffmpeg'
        ffmpeg_dir.mkdir(exist_ok=True)

        io.print_message("📦 Распаковка FFmpeg...")

        if filename.endswith('.zip'):
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(ffmpeg_dir)
        else:
            with tarfile.open(zip_path, 'r:xz') as tar_ref:
                tar_ref.extractall(ffmpeg_dir)

        ffmpeg_exe = None
        for root, _, files in os.walk(ffmpeg_dir):
            for file in files:
                if file == 'ffmpeg.exe' or (file == 'ffmpeg' and system != 'windows'):
                    ffmpeg_exe = Path(root) / file
                    break
            if ffmpeg_exe:
                break

        if ffmpeg_exe and ffmpeg_exe.exists():
            if system != 'windows':
                ffmpeg_exe.chmod(0o755)
            os.environ['PATH'] = str(ffmpeg_exe.parent) + os.pathsep + os.environ['PATH']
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
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


def ensure_ffmpeg(io: Any) -> bool:
    """Проверяет наличие FFmpeg и устанавливает при необходимости."""
    if check_ffmpeg():
        ffmpeg_path = get_ffmpeg_path()
        if ffmpeg_path:
            io.print_message(f"✅ FFmpeg найден: {ffmpeg_path}")
        else:
            io.print_message("✅ FFmpeg найден в системе")
        return True

    io.print_message("⚠️ FFmpeg не найден! Он необходим для объединения видео и аудио.")
    io.print_message("   Видео будут скачиваться без звука.")

    if hasattr(io, 'is_gui_mode') and io.is_gui_mode:
        response = messagebox.askyesno(
            "FFmpeg не найден",
            "FFmpeg не найден в системе.\n\n"
            "Он необходим для объединения видео и аудио в один файл.\n\n"
            "Хотите загрузить FFmpeg автоматически?"
        )
        if response:
            return download_ffmpeg(io)

    return False


# ============================================================
# 2. Консольный режим
# ============================================================

class ConsoleOutputHandler:
    """Обработчик вывода для консольного режима."""

    def __init__(self) -> None:
        self.is_gui_mode = False
        self.cancel_requested = False
        self.waiting_for_confirm = False
        self.confirm_callback = None

    def print_message(self, message: str) -> None:
        print(message)

    def print_status(self, current: int, total: int) -> None:
        if total > 0:
            msg = f"\r📊 Часть {current} из {total}"
        else:
            msg = f"\r📊 Часть {current}"
        print(msg, end='', flush=True)

    def input_url(self) -> str:
        return input("📎 Введите URL видео: ").strip()

    def input_folder(self) -> str:
        folder = input("📁 Введите папку для сохранения (Enter для текущей): ").strip()
        return folder if folder else "."

    def ask_continue(self, video_title: str, parts: int) -> bool:
        print(f"\n📺 Видео: {video_title}")
        if parts > 0:
            print(f"📊 Количество частей: {parts}")
        else:
            print("📊 Количество частей: определяется автоматически")
        response = input("⬇️ Загрузить это видео? (y/n/q - выход): ").strip().lower()
        if response == 'q':
            self.cancel_requested = True
            return False
        return response == 'y'

    def show_error(self, title: str, message: str) -> None:
        print(f"❌ {title}: {message}")

    def show_info(self, title: str, message: str) -> None:
        print(f"ℹ️ {title}: {message}")

    def show_warning(self, title: str, message: str) -> None:
        print(f"⚠️ {title}: {message}")

    def show_success(self, title: str, message: str) -> None:
        print(f"✅ {title}: {message}")

    def cancel_download(self) -> None:
        self.cancel_requested = True

    def destroy(self) -> None:
        pass


def console_main() -> None:
    """Консольный режим работы."""
    io = ConsoleOutputHandler()
    ensure_ffmpeg(io)

    try:
        if len(sys.argv) > 1:
            url = sys.argv[1]
            output_path = sys.argv[2] if len(sys.argv) > 2 else "."
        else:
            io.print_message("=" * 60)
            io.print_message("🎥 VIDEO DOWNLOADER - Универсальный загрузчик видео")
            io.print_message("=" * 60)
            io.print_message("Поддерживает: YouTube, Vimeo, TikTok, Twitter, Facebook и 1000+ сайтов")
            io.print_message("-" * 60)
            url = io.input_url()
            if not url:
                io.print_message("❌ URL не может быть пустым")
                return
            output_path = io.input_folder()

        success = download_video(url, output_path, io)

        if success:
            io.print_message("\n✅ СТАТУС: ЗАГРУЗКА ЗАВЕРШЕНА УСПЕШНО")
        else:
            if io.cancel_requested:
                io.print_message("\n⚠️ СТАТУС: ЗАГРУЗКА ОТМЕНЕНА")
            else:
                io.print_message("\n❌ СТАТУС: ЗАГРУЗКА НЕ УДАЛАСЬ")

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
        if not TKINTER_AVAILABLE:
            raise RuntimeError("tkinter не установлен")

        self.root = tk.Tk()
        self.root.title("Video Downloader - Универсальный загрузчик видео")

        # Установка иконки для окна программы
        self._set_window_icon()

        self.root.geometry("480x480")
        self.root.resizable(True, True)

        # Переменные состояния
        self.url = tk.StringVar()
        self.output_path = tk.StringVar(value=os.getcwd())
        self.is_downloading = False
        self.cancel_requested = False
        self.waiting_for_confirm = False
        self.download_thread: Optional[threading.Thread] = None
        self.current_ydl = None
        self.pending_download_info = None
        self.playlist_entries = None
        self.playlist_index = None

        # Создаем интерфейс
        self._create_widgets()
        self._center_window()
        self.root.after(100, self._check_ffmpeg_gui)
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _set_window_icon(self) -> None:
        """
        Устанавливает иконку для окна программы.
        Ищет иконку в разных форматах и расположениях.
        """
        # Список возможных имен файлов иконок
        icon_names = ['icon.ico', 'icon.png', 'app.ico', 'app.png', 'video.ico', 'video.png']

        # Пути для поиска иконки
        search_paths = [
            Path.cwd(),  # Текущая директория
            Path(__file__).parent,  # Директория скрипта
        ]

        # Добавляем путь для собранного exe
        if hasattr(sys, '_MEIPASS'):
            search_paths.append(Path(sys._MEIPASS))

        for search_path in search_paths:
            if search_path is None:
                continue
            for icon_name in icon_names:
                icon_path = search_path / icon_name
                if icon_path.exists():
                    try:
                        # Для Windows (.ico)
                        if icon_name.endswith('.ico'):
                            self.root.iconbitmap(str(icon_path))
                            print(f"✅ Иконка загружена: {icon_path}")
                            return
                        # Для Linux/macOS (.png)
                        else:
                            icon_image = tk.PhotoImage(file=str(icon_path))
                            self.root.iconphoto(True, icon_image)
                            # Сохраняем ссылку, чтобы изображение не удалилось сборщиком мусора
                            self.icon_image = icon_image
                            print(f"✅ Иконка загружена: {icon_path}")
                            return
                    except Exception as e:
                        print(f"⚠️ Не удалось загрузить иконку {icon_path}: {e}")

        # Если иконка не найдена, просто продолжаем без нее
        print("ℹ️ Иконка не найдена, используется стандартная")

    def _center_window(self) -> None:
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (w // 2)
        y = (self.root.winfo_screenheight() // 2) - (h // 2)
        self.root.geometry(f'{w}x{h}+{x}+{y}')

    def _create_widgets(self) -> None:
        main_frame = ttk.Frame(self.root, padding="8")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(5, weight=1)

        # Заголовок
        ttk.Label(main_frame, text="🎥 Video Downloader", font=('Arial', 12, 'bold')).grid(row=0, column=0, pady=(0, 5))
        ttk.Label(main_frame, text="YouTube, Vimeo, TikTok, Twitter, Facebook", font=('Arial', 8)).grid(row=1, column=0,
                                                                                                        pady=(0, 8))

        # URL
        url_frame = ttk.LabelFrame(main_frame, text="URL видео", padding="8")
        url_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        url_frame.columnconfigure(0, weight=1)
        self.url_entry = ttk.Entry(url_frame, textvariable=self.url, font=('Arial', 9))
        self.url_entry.grid(row=0, column=0, sticky=(tk.W, tk.E))
        ttk.Button(url_frame, text="📋 Вставить", command=self._paste_from_clipboard, width=8).grid(row=0, column=1,
                                                                                                   padx=(5, 0))

        # Папка
        folder_frame = ttk.LabelFrame(main_frame, text="Папка для сохранения", padding="8")
        folder_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        folder_frame.columnconfigure(0, weight=1)
        self.folder_entry = ttk.Entry(folder_frame, textvariable=self.output_path)
        self.folder_entry.grid(row=0, column=0, sticky=(tk.W, tk.E))
        ttk.Button(folder_frame, text="📁 Обзор...", command=self._browse_folder, width=8).grid(row=0, column=1,
                                                                                               padx=(5, 0))

        # Строка прогресса
        progress_frame = ttk.LabelFrame(main_frame, text="Прогресс загрузки", padding="8")
        progress_frame.grid(row=4, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        progress_frame.columnconfigure(0, weight=1)
        self.progress_label = ttk.Label(progress_frame, text="Готов к загрузке", font=('Arial', 9, 'bold'),
                                        foreground='blue')
        self.progress_label.grid(row=0, column=0, sticky=(tk.W, tk.E))

        # Лог событий
        log_frame = ttk.LabelFrame(main_frame, text="Лог загрузки", padding="8")
        log_frame.grid(row=5, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 8))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=8,
            font=('Consolas', 8),
            wrap=tk.WORD
        )
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Кнопки
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.grid(row=6, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
        for i in range(3):
            buttons_frame.columnconfigure(i, weight=1)

        self.download_btn = ttk.Button(buttons_frame, text="⬇️ Скачать", command=self._start_download, width=12)
        self.download_btn.grid(row=0, column=0, padx=(0, 3))

        self.continue_btn = ttk.Button(buttons_frame, text="▶ Продолжить", command=self._confirm_continue, width=12,
                                       state='disabled')
        self.continue_btn.grid(row=0, column=1, padx=(3, 3))

        self.close_btn = ttk.Button(buttons_frame, text="❌ Закрыть", command=self._close_application, width=12)
        self.close_btn.grid(row=0, column=2, padx=(3, 0))

    def _check_ffmpeg_gui(self) -> None:
        temp_io = GUIOutputHandler(self)
        ensure_ffmpeg(temp_io)

    def _paste_from_clipboard(self) -> None:
        try:
            text = self.root.clipboard_get().strip()
            if text:
                self.url.set(text)
                self._add_log_message(f"📋 URL вставлен: {text[:50]}...")
        except Exception:
            self._add_log_message("❌ Не удалось получить данные из буфера")

    def _browse_folder(self) -> None:
        folder = filedialog.askdirectory(title="Выберите папку", initialdir=self.output_path.get())
        if folder:
            self.output_path.set(folder)
            self._add_log_message(f"📁 Выбрана папка: {folder}")

    def _add_log_message(self, message: str) -> None:
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()

    def _update_progress(self, current: int, total: int) -> None:
        if total > 0:
            text = f"📊 Часть {current} из {total}"
        else:
            text = f"📊 Часть {current}"
        self.progress_label.config(text=text)
        self.root.update_idletasks()

    def _start_download(self) -> None:
        if self.is_downloading or self.waiting_for_confirm:
            self._add_log_message("⚠️ Загрузка уже выполняется или ожидает подтверждения")
            return

        url = self.url.get().strip()
        if not url:
            self._add_log_message("❌ Введите URL видео")
            messagebox.showwarning("Предупреждение", "Введите URL видео")
            return

        output_path = self.output_path.get()
        self.is_downloading = True
        self.cancel_requested = False
        self.download_btn.config(state='disabled')
        self.continue_btn.config(state='disabled')
        self.progress_label.config(text="Подготовка...", foreground='orange')
        self._add_log_message(f"🚀 Загрузка: {url}")
        self._add_log_message(f"📁 Папка: {output_path}")

        self.download_thread = threading.Thread(target=self._prepare_download, args=(url, output_path), daemon=True)
        self.download_thread.start()

    def _prepare_download(self, url: str, output_path: str) -> None:
        try:
            import yt_dlp
            ydl_opts = {'quiet': True, 'no_warnings': True, 'ignoreerrors': True, 'extract_flat': False}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if info is None:
                    self.root.after(0, self._on_prepare_error, "Не удалось получить информацию о видео")
                    return

                if 'entries' in info and info['entries']:
                    entries = info['entries']
                    self.root.after(0, self._on_playlist_detected, entries, output_path)
                else:
                    title = info.get('title', 'Unknown')
                    fragments = info.get('fragments', [])
                    parts = len(fragments)
                    self.root.after(0, self._request_confirm, url, output_path, title, parts)
        except Exception as e:
            self.root.after(0, self._on_prepare_error, str(e))

    def _on_playlist_detected(self, entries: List[Dict], output_path: str) -> None:
        self.playlist_entries = entries
        self.playlist_index = 0
        self._add_log_message(f"📋 Обнаружен плейлист из {len(entries)} видео")
        self._process_next_in_playlist(output_path)

    def _process_next_in_playlist(self, output_path: str) -> None:
        if self.playlist_index >= len(self.playlist_entries):
            self._on_download_complete(True, "Все видео из плейлиста обработаны")
            return

        entry = self.playlist_entries[self.playlist_index]
        video_url = entry.get('webpage_url', entry.get('url'))
        if not video_url:
            self._add_log_message(f"⚠️ Не удалось получить URL для видео #{self.playlist_index + 1}, пропускаем")
            self.playlist_index += 1
            self._process_next_in_playlist(output_path)
            return

        title = entry.get('title', f'Видео {self.playlist_index + 1}')
        fragments = entry.get('fragments', [])
        parts = len(fragments)
        self._request_confirm(video_url, output_path, title, parts)

    def _request_confirm(self, video_url: str, output_path: str, title: str, parts: int) -> None:
        self.waiting_for_confirm = True
        self.pending_download_info = (video_url, output_path, title, parts)
        self._add_log_message(f"\n📺 Видео: {title}")
        if parts > 0:
            self._add_log_message(f"📊 Количество частей: {parts}")
        else:
            self._add_log_message("📊 Количество частей: определяется автоматически")
        self._add_log_message("⏸ Ожидание подтверждения. Нажмите 'Продолжить' для загрузки.")
        self.progress_label.config(text="Ожидание подтверждения", foreground='orange')
        self.continue_btn.config(state='normal')

    def _confirm_continue(self) -> None:
        if not self.waiting_for_confirm or not self.pending_download_info:
            return

        video_url, output_path, title, parts = self.pending_download_info
        self.waiting_for_confirm = False
        self.pending_download_info = None
        self.continue_btn.config(state='disabled')
        self.progress_label.config(text="Загрузка...", foreground='blue')
        self._add_log_message(f"▶ Начинаем загрузку: {title}")

        download_thread = threading.Thread(target=self._execute_download, args=(video_url, output_path, title),
                                           daemon=True)
        download_thread.start()

    def _execute_download(self, video_url: str, output_path: str, title: str) -> None:
        try:
            io = GUIOutputHandler(self)
            io.set_title(title)
            success = download_single_video(video_url, output_path, io)
            self.root.after(0, self._on_single_video_complete, success, title)
        except Exception as e:
            self.root.after(0, self._on_single_video_error, str(e), title)

    def _on_single_video_complete(self, success: bool, title: str) -> None:
        if success:
            self._add_log_message(f"✅ Успешно загружено: {title}")
        else:
            self._add_log_message(f"❌ Не удалось загрузить: {title}")

        if self.playlist_entries is not None and self.playlist_index is not None:
            self.playlist_index += 1
            if self.playlist_index < len(self.playlist_entries):
                self._process_next_in_playlist(self.output_path.get())
            else:
                self._on_download_complete(True, "Все видео из плейлиста обработаны")
        else:
            self._on_download_complete(success, title)

    def _on_single_video_error(self, error: str, title: str) -> None:
        self._add_log_message(f"❌ Ошибка при загрузке {title}: {error}")
        if self.playlist_entries is not None and self.playlist_index is not None:
            self.playlist_index += 1
            if self.playlist_index < len(self.playlist_entries):
                self._process_next_in_playlist(self.output_path.get())
            else:
                self._on_download_complete(False, "Некоторые видео не загружены")
        else:
            self._on_download_complete(False, title)

    def _on_prepare_error(self, error: str) -> None:
        self.is_downloading = False
        self.waiting_for_confirm = False
        self.download_btn.config(state='normal')
        self.continue_btn.config(state='disabled')
        self.progress_label.config(text="Ошибка получения информации", foreground='red')
        self._add_log_message(f"❌ Ошибка: {error}")
        messagebox.showerror("Ошибка", f"Не удалось получить информацию о видео:\n{error}")

    def _on_download_complete(self, success: bool, message: str) -> None:
        self.is_downloading = False
        self.waiting_for_confirm = False
        self.download_btn.config(state='normal')
        self.continue_btn.config(state='disabled')
        self.current_ydl = None
        self.playlist_entries = None
        self.playlist_index = None

        if success:
            self.progress_label.config(text="✅ Загрузка завершена", foreground='green')
            self._add_log_message(f"✅ {message}")
            if self.playlist_entries is None:
                messagebox.showinfo("Успех", f"Видео загружено в:\n{self.output_path.get()}")
        else:
            self.progress_label.config(text="❌ Загрузка не удалась", foreground='red')
            self._add_log_message(f"❌ {message}")
            if self.playlist_entries is None:
                messagebox.showerror("Ошибка", "Не удалось загрузить видео.\nПроверьте URL и подключение.")

    def _close_application(self) -> None:
        if self.is_downloading or self.waiting_for_confirm:
            if messagebox.askyesno("Подтверждение", "Загрузка еще не завершена. Выйти?"):
                self.cancel_requested = True
                if self.current_ydl:
                    try:
                        self.current_ydl.report_error("Загрузка отменена пользователем")
                    except Exception:
                        pass
                self.root.after(500, self._destroy)
        else:
            self._destroy()

    def _destroy(self) -> None:
        self.root.quit()
        self.root.destroy()
        sys.exit(0)

    def _on_closing(self) -> None:
        self._close_application()

    def run(self) -> None:
        self.root.mainloop()


class GUIOutputHandler:
    """Обработчик вывода для GUI режима."""

    def __init__(self, gui: VideoDownloaderGUI) -> None:
        self._gui = gui
        self.is_gui_mode = True
        self.cancel_requested = False
        self.current_title = ""

    def set_title(self, title: str) -> None:
        self.current_title = title

    def print_message(self, message: str) -> None:
        if "часть" in message.lower() and "из" in message.lower():
            return
        if "прогресс:" in message.lower() and "%" in message:
            return
        self._gui._add_log_message(message)

    def print_status(self, current: int, total: int) -> None:
        self._gui._update_progress(current, total)

    def set_ydl(self, ydl: Any) -> None:
        self._gui.current_ydl = ydl

    def cancel_download(self) -> None:
        self.cancel_requested = True
        self._gui.cancel_requested = True

    @staticmethod
    def input_url() -> str:
        return ""

    @staticmethod
    def input_folder() -> str:
        return ""

    def show_error(self, title: str, message: str) -> None:
        self._gui._add_log_message(f"❌ {title}: {message}")

    def show_info(self, title: str, message: str) -> None:
        self._gui._add_log_message(f"ℹ️ {title}: {message}")

    def show_warning(self, title: str, message: str) -> None:
        self._gui._add_log_message(f"⚠️ {title}: {message}")

    def show_success(self, title: str, message: str) -> None:
        self._gui._add_log_message(f"✅ {title}: {message}")

    def destroy(self) -> None:
        pass


# ============================================================
# 4. Функции загрузки видео (низкоуровневые)
# ============================================================

class ProgressHook:
    def __init__(self, io: Any):
        self.io = io
        self.last_current = 0

    def __call__(self, d: Dict[str, Any]) -> None:
        if hasattr(self.io, 'cancel_requested') and self.io.cancel_requested:
            raise Exception("Загрузка отменена пользователем")
        if d['status'] == 'downloading':
            if 'fragment_index' in d and 'fragment_count' in d:
                current = d['fragment_index']
                total = d['fragment_count']
                if current != self.last_current:
                    self.last_current = current
                    if hasattr(self.io, 'print_status'):
                        self.io.print_status(current, total)
        elif d['status'] == 'finished':
            if hasattr(self.io, 'print_status'):
                self.io.print_status(0, 0)


def download_single_video(url: str, output_path: str, io: Any) -> bool:
    """Скачивает одно видео (без запроса подтверждения)."""
    try:
        import yt_dlp
        progress_hook = ProgressHook(io)
        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'format': 'bestvideo+bestaudio/best',
            'merge_output_format': 'mp4',
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'noplaylist': True,
            'progress_hooks': [progress_hook],
            'postprocessors': [{'key': 'FFmpegVideoConvertor', 'preferedformat': 'mp4'}],
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            if hasattr(io, 'set_ydl'):
                io.set_ydl(ydl)
            info = ydl.extract_info(url, download=True)
            return info is not None
    except Exception as e:
        if "cancel" in str(e).lower():
            io.print_message("⚠️ Загрузка отменена")
        else:
            io.print_message(f"❌ Ошибка загрузки: {str(e)[:200]}")
        return False


def download_video(url: str, output_path: str, io: Any) -> bool:
    """Основная функция для консольного режима (с подтверждением)."""
    try:
        import yt_dlp
        ydl_opts = {'quiet': True, 'no_warnings': True, 'ignoreerrors': True, 'extract_flat': False}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if info is None:
                io.print_message("❌ Не удалось получить информацию о видео")
                return False

            if 'entries' in info and info['entries']:
                entries = info['entries']
                io.print_message(f"📋 Обнаружен плейлист из {len(entries)} видео")
                success_all = True
                for idx, entry in enumerate(entries, 1):
                    if io.cancel_requested:
                        break
                    video_url = entry.get('webpage_url', entry.get('url'))
                    if not video_url:
                        io.print_message(f"⚠️ Видео #{idx}: не удалось получить URL, пропускаем")
                        continue
                    title = entry.get('title', f'Видео {idx}')
                    fragments = entry.get('fragments', [])
                    parts = len(fragments)
                    if not io.ask_continue(title, parts):
                        if io.cancel_requested:
                            break
                        continue
                    io.print_message(f"⬇️ Загрузка видео #{idx}: {title}")
                    ok = download_single_video(video_url, output_path, io)
                    if ok:
                        io.print_message(f"✅ Видео #{idx} загружено успешно")
                    else:
                        io.print_message(f"❌ Видео #{idx} не загружено")
                        success_all = False
                    io.print_message("")
                return success_all
            else:
                title = info.get('title', 'Unknown')
                fragments = info.get('fragments', [])
                parts = len(fragments)
                if not io.ask_continue(title, parts):
                    return False
                return download_single_video(url, output_path, io)
    except Exception as e:
        io.print_message(f"❌ Ошибка: {str(e)}")
        return False


# ============================================================
# 5. Главная функция
# ============================================================

def main() -> None:
    if len(sys.argv) > 1:
        console_main()
    else:
        if not TKINTER_AVAILABLE:
            print("❌ Ошибка: tkinter не установлен. Установите python-tk или используйте консольный режим.")
            sys.exit(1)
        try:
            app = VideoDownloaderGUI()
            app.run()
        except RuntimeError as e:
            print(f"❌ Ошибка: {e}")
            sys.exit(1)


if __name__ == "__main__":
    main()