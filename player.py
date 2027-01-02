import os
import sys
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QMediaDevices
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
    QListWidget,
    QListWidgetItem,
    QMenu,
)
from audio_book_parser import MetadataSidebar
from progress_saver import ProgressSaver
from utils import ms_to_timestamp, timestamp_to_ms, extract_m4b_metadata
from database import DATABASE


class AudiobookPlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        self._title = "Audiobook Player"
        self.setWindowTitle(self._title)
        self.resize(1366, 768)

        # --- Handle saved progress ---
        self._progress_saver = ProgressSaver()
        self._pending_seek_pos = None
        self._pending_seek_applied = False

        # --- Media Engine Setup ---
        self.media_devices = QMediaDevices(self)
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self.media_devices.defaultAudioOutput(), self)
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(1.0)

        self.is_scrubbing = False
        self.library: dict[str, dict] = {}
        self.current_file: str | None = None
        self._setup_ui()
        self._connect_signals()

    def closeEvent(self, event):
        self.player.pause()
        if self.current_file and self.current_file in self.library:
            self.library[self.current_file]["last_pos_ms"] = self.player.position()

        for book in self.library:
            chapter_title, _, _ = self._find_current_chapter(
                self.library[book]["chapters"], self.library[book]["last_pos_ms"]
            )
            timestamp = ms_to_timestamp(self.library[book]["last_pos_ms"])
            self._progress_saver.save_book_progress(book, timestamp, chapter_title)

        DATABASE.close_connection()
        event.accept()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(16)

        self.sidebar = MetadataSidebar()
        main_layout.addWidget(self.sidebar)

        right_panel = QVBoxLayout()
        right_panel.setSpacing(12)

        # File header & Open button
        top_row = QHBoxLayout()
        self.title_label = QLabel("No file loaded")
        self.title_label.setStyleSheet("font-size: 13px; color: #999;")
        open_btn = QPushButton("Add Audiobooks...")
        open_btn.clicked.connect(self.open_files)
        folder_btn = QPushButton("Add Folder...")
        folder_btn.clicked.connect(self.open_folder)
        top_row.addWidget(self.title_label, stretch=1)
        top_row.addWidget(open_btn)
        top_row.addWidget(folder_btn)
        right_panel.addLayout(top_row)

        # Loaded Audiobooks List
        lib_header = QLabel("Library")
        lib_header.setStyleSheet("font-weight: bold; font-size: 13px;")
        right_panel.addWidget(lib_header)

        self.book_list = QListWidget()
        self.book_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        right_panel.addWidget(self.book_list, stretch=1)

        # Current chapter title above scrubber
        self.current_chapter_label = QLabel("")
        self.current_chapter_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        right_panel.addWidget(self.current_chapter_label)

        # Progress slider & time labels
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        right_panel.addWidget(self.slider)

        time_row = QHBoxLayout()
        self.elapsed_label = QLabel("00:00")
        self.total_label = QLabel("00:00")
        time_row.addWidget(self.elapsed_label)
        time_row.addStretch()
        time_row.addWidget(self.total_label)
        right_panel.addLayout(time_row)

        # Transport & Speed controls
        controls_row = QHBoxLayout()

        self.prev_btn = QPushButton(QIcon("static/previous.png"), "")
        self.back_btn = QPushButton(QIcon("static/backward.png"), "")
        self.play_btn = QPushButton(QIcon("static/play_pause.png"), "")
        self.fwd_btn = QPushButton(QIcon("static/forward.png"), "")
        self.next_btn = QPushButton(QIcon("static/next.png"), "")

        self.speed_box = QComboBox()
        self.speed_box.addItems(["0.75x", "1.0x", "1.25x", "1.5x", "1.75x", "2.0x"])
        self.speed_box.setCurrentText("1.0x")

        controls_row.addWidget(self.prev_btn)
        controls_row.addWidget(self.back_btn)
        controls_row.addWidget(self.play_btn)
        controls_row.addWidget(self.fwd_btn)
        controls_row.addWidget(self.next_btn)
        controls_row.addStretch()
        controls_row.addWidget(QLabel("Speed:"))
        controls_row.addWidget(self.speed_box)
        right_panel.addLayout(controls_row)

        main_layout.addLayout(right_panel, stretch=1)

    def _connect_signals(self):
        # Player -> UI updates
        self.media_devices.audioOutputsChanged.connect(self._on_audio_output_changed)
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.playbackStateChanged.connect(self._on_state_changed)
        self.player.errorOccurred.connect(self._on_error)
        self.player.mediaStatusChanged.connect(self._on_media_status_changed)

        # UI -> Player actions
        self.prev_btn.clicked.connect(self.play_previous_book)
        self.play_btn.clicked.connect(self.toggle_play)
        self.back_btn.clicked.connect(lambda: self.seek_relative(-15_000))
        self.fwd_btn.clicked.connect(lambda: self.seek_relative(15_000))
        self.next_btn.clicked.connect(self.play_next_book)
        self.speed_box.currentTextChanged.connect(self._on_speed_changed)

        # Sidebar chapter jump
        self.sidebar.chapterSelected.connect(self.player.setPosition)

        # Library book selection
        self.book_list.itemClicked.connect(self._on_book_selected)
        self.book_list.customContextMenuRequested.connect(self._on_book_context_menu)

        # Slider scrubbing (prevents jitter while dragging)
        self.slider.sliderPressed.connect(lambda: setattr(self, "is_scrubbing", True))
        self.slider.sliderReleased.connect(self._on_slider_released)
        self.slider.sliderMoved.connect(
            lambda pos: self.elapsed_label.setText(ms_to_timestamp(pos))
        )

    def open_files(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Audiobooks",
            "",
            "Audiobooks (*.m4b *.m4a *.mp3);;All Files (*)",
        )
        if file_paths:
            self._add_paths(file_paths)

    def open_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Audiobook Folder")
        if not folder:
            return

        supported = (".m4b", ".m4a", ".mp3")
        found_paths = []
        for root, _, files in os.walk(folder):
            for name in sorted(files):
                if name.lower().endswith(supported):
                    found_paths.append(os.path.join(root, name))

        if found_paths:
            self._add_paths(found_paths)
        else:
            self.status_label.setText("No audiobooks found in folder")

    def _add_paths(self, file_paths: list[str]):
        first_added_path = None
        for path in file_paths:
            if path not in self.library:
                meta = extract_m4b_metadata(path)
                meta["last_pos_ms"] = 0
                self.library[path] = meta

                label = f"{meta['title']} — {meta['author']}"
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, path)
                self.book_list.addItem(item)

                if first_added_path is None:
                    first_added_path = path

        if first_added_path:
            self.load_book(first_added_path)

    def remove_book(self, item: QListWidgetItem):
        file_path = item.data(Qt.ItemDataRole.UserRole)
        row = self.book_list.row(item)
        self.book_list.takeItem(row)
        self.library.pop(file_path, None)

        # If we removed the actively loaded book, stop playback & reset UI
        if file_path == self.current_file:
            self.player.stop()
            self.player.setSource(QUrl())
            self.current_file = None
            self.slider.setRange(0, 0)
            self.elapsed_label.setText("00:00")
            self.total_label.setText("00:00")
            self.status_label.setText("Ready")
            self.current_chapter_label.setText("")
            self.setWindowTitle("M4B Audiobook Player")
            self.sidebar.update_metadata({
                "title": "No Audiobook Loaded",
                "author": "Unknown Author",
                "narrator": None, "series": None, "year": None,
                "genre": None, "description": None, "cover_bytes": None,
                "chapters": [],
            })

    def load_book(self, file_path: str):
        # Save position of the book we are leaving
        if self.current_file and self.current_file in self.library and self.player.position() != self.player.duration():
            self.library[self.current_file]["last_pos_ms"] = self.player.position()

        self.current_file = file_path
        meta = self.library[file_path]

        # Sync selection in the library list
        for i in range(self.book_list.count()):
            if self.book_list.item(i).data(Qt.ItemDataRole.UserRole) == file_path:
                self.book_list.setCurrentRow(i)
                break

        self.sidebar.update_metadata(meta)
        self.setWindowTitle(f"{meta['title']} - {self._title}")
        self.title_label.setText(os.path.basename(file_path))

        chapters = meta.get("chapters", [])
        if chapters:
            self.current_chapter_label.setText(self._format_chapter_banner(chapters, 0))
        else:
            self.current_chapter_label.setText("")

        self.player.setSource(QUrl.fromLocalFile(file_path))
        if meta["last_pos_ms"] > 0:
            self._pending_seek_pos = meta["last_pos_ms"]
        else:
            book_record = self._progress_saver.check_book_record(book=file_path)
            self._pending_seek_pos = timestamp_to_ms(book_record[1]) if book_record else None

        self._pending_seek_applied = self._pending_seek_pos is None
        self.player.play()

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def seek_relative(self, delta_ms: int):
        new_pos = max(0, min(self.player.duration(), self.player.position() + delta_ms))
        self.player.setPosition(new_pos)

    def play_previous_book(self):
        # Play next book
        current_book_idx = list(self.library.keys()).index(self.current_file)
        next_book_idx = current_book_idx - 1 if current_book_idx - 1 >= 0 else self.book_list.count() - 1
        next_book_file_path = list(self.library.keys())[next_book_idx]
        self.load_book(file_path=next_book_file_path)

    def play_next_book(self):
        # Play next book
        current_book_idx = list(self.library.keys()).index(self.current_file)
        next_book_idx = current_book_idx + 1 if current_book_idx + 1 < self.book_list.count() else 0
        next_book_file_path = list(self.library.keys())[next_book_idx]
        self.load_book(file_path=next_book_file_path)

    def _find_current_chapter(self, chapters: list[dict], pos_ms: int) -> tuple[str, int, int]:
        idx = 0
        for i, ch in enumerate(chapters):
            if pos_ms >= ch["start_ms"]:
                idx = i
            else:
                break

        ch_title = chapters[idx]["title"]
        start_ms = chapters[idx]["start_ms"]
        end_ms = (
            chapters[idx + 1]["start_ms"]
            if idx + 1 < len(chapters)
            else self.player.duration()
        )
        return (ch_title, start_ms, end_ms)

    def _format_chapter_banner(self, chapters: list[dict], pos_ms: int) -> str:
        ch_title, start_ms, end_ms = self._find_current_chapter(chapters, pos_ms)
        return f"{ch_title} [{ms_to_timestamp(start_ms)} / {ms_to_timestamp(pos_ms)} / {ms_to_timestamp(end_ms)}]"

    def _on_audio_output_changed(self):
        new_default = QMediaDevices.defaultAudioOutput()
        if not new_default.isNull() and new_default != self.audio_output:
            self.audio_output.setDevice(new_default)

    def _on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.BufferedMedia:
            if not self._pending_seek_applied and self._pending_seek_pos:
                self.player.setPosition(self._pending_seek_pos)
                self._pending_seek_applied = True
                self._pending_seek_pos = None
        elif status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._progress_saver.delete_book_progress(self.current_file)
            self.library[self.current_file]["last_pos_ms"] = 0
            self.play_next_book()

    def _on_book_selected(self, item: QListWidgetItem):
        file_path = item.data(Qt.ItemDataRole.UserRole)
        if file_path and file_path != self.current_file:
            self.load_book(file_path)

    def _on_book_context_menu(self, pos):
        item = self.book_list.itemAt(pos)
        if not item:
            return

        menu = QMenu(self)
        remove_action = menu.addAction("Remove from library")
        action = menu.exec(self.book_list.mapToGlobal(pos))

        if action == remove_action:
            self.remove_book(item)

    def _on_position_changed(self, pos: int):
        if not self.is_scrubbing:
            self.slider.setValue(pos)
            self.elapsed_label.setText(ms_to_timestamp(pos))
            self.sidebar.highlight_chapter_at(pos)
            if self.current_file:
                chapters = self.library[self.current_file].get("chapters", [])
                if chapters:
                    self.current_chapter_label.setText(self._format_chapter_banner(chapters, pos))

    def _on_duration_changed(self, duration: int):
        self.slider.setRange(0, duration)
        self.total_label.setText(ms_to_timestamp(duration))

    def _on_slider_released(self):
        self.is_scrubbing = False
        self.player.setPosition(self.slider.value())

    def _on_state_changed(self, state: QMediaPlayer.PlaybackState):
        is_playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.play_btn.setIcon(QIcon("static/pause.png") if is_playing else QIcon("static/play.png"))

    def _on_speed_changed(self, text: str):
        rate = float(text.replace("x", ""))
        self.player.setPlaybackRate(rate)

    def _on_error(self, error, error_string: str):
        self.title_label.setText(f"Error: {error_string}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = AudiobookPlayer()
    window.show()
    sys.exit(app.exec())
