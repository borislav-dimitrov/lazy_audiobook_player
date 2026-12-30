from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QScrollArea,
    QVBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
)

from utils import format_time


class MetadataSidebar(QFrame):
    """Left panel displaying embedded audiobook cover art, details, and chapters."""
    chapterSelected = Signal(int)

    def __init__(self):
        super().__init__()
        self.setFixedWidth(280)
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.cover_label = QLabel("No Cover Art")
        self.cover_label.setFixedSize(236, 236)
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_label.setStyleSheet(
            "background-color: #2b2b2b; color: #888; border-radius: 6px;"
        )
        layout.addWidget(self.cover_label)

        self.title_label = QLabel("No Audiobook Loaded")
        self.title_label.setWordWrap(True)
        self.title_label.setStyleSheet("font-weight: bold; font-size: 15px;")
        layout.addWidget(self.title_label)

        self.author_label = QLabel("")
        self.author_label.setWordWrap(True)
        self.author_label.setStyleSheet("color: #aaa; font-size: 13px;")
        layout.addWidget(self.author_label)

        self.details_label = QLabel("")
        self.details_label.setWordWrap(True)
        self.details_label.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.details_label)

        self.desc_scroll = QScrollArea()
        self.desc_scroll.setWidgetResizable(True)
        self.desc_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.desc_label = QLabel("")
        self.desc_label.setWordWrap(True)
        self.desc_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.desc_label.setStyleSheet("font-size: 12px; color: #bbb;")
        self.desc_scroll.setWidget(self.desc_label)
        self.desc_scroll.setMaximumHeight(90)
        layout.addWidget(self.desc_scroll, stretch=1)

        # Chapters List
        self.chapters_header = QLabel("Chapters")
        self.chapters_header.setStyleSheet("font-weight: bold; font-size: 13px; margin-top: 4px;")
        self.chapters_header.setVisible(False)
        layout.addWidget(self.chapters_header)

        self.chapter_list = QListWidget()
        self.chapter_list.setVisible(False)
        self.chapter_list.itemClicked.connect(self._on_chapter_clicked)
        layout.addWidget(self.chapter_list, stretch=1)

    def update_metadata(self, meta: dict):
        if meta["cover_bytes"]:
            pixmap = QPixmap()
            if pixmap.loadFromData(meta["cover_bytes"]):
                scaled = pixmap.scaled(
                    self.cover_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.cover_label.setPixmap(scaled)
            else:
                self._clear_cover()
        else:
            self._clear_cover()

        self.title_label.setText(meta["title"])
        self.author_label.setText(f"By {meta['author']}")

        extra_lines = []
        if meta["narrator"]:
            extra_lines.append(f"<b>Narrator:</b> {meta['narrator']}")
        if meta["series"] and meta["series"] != meta["title"]:
            extra_lines.append(f"<b>Series:</b> {meta['series']}")
        if meta["year"]:
            extra_lines.append(f"<b>Year:</b> {meta['year'][:4]}")
        if meta["genre"]:
            extra_lines.append(f"<b>Genre:</b> {meta['genre']}")

        self.details_label.setText("<br>".join(extra_lines))
        self.details_label.setVisible(bool(extra_lines))

        self.desc_label.setText(meta["description"] or "")
        self.desc_scroll.setVisible(bool(meta["description"]))

        # Populate Chapters
        self.chapter_list.clear()
        chapters = meta.get("chapters", [])
        has_chapters = bool(chapters)
        self.chapters_header.setVisible(has_chapters)
        self.chapter_list.setVisible(has_chapters)

        for ch in chapters:
            item = QListWidgetItem(f"{format_time(ch['start_ms'])}  {ch['title']}")
            item.setData(Qt.ItemDataRole.UserRole, ch["start_ms"])
            self.chapter_list.addItem(item)

    def highlight_chapter_at(self, pos_ms: int) -> str | None:
        """Highlight the active chapter and return its title."""
        count = self.chapter_list.count()
        if count == 0:
            return None
        active_row = 0
        for i in range(count):
            start_ms = self.chapter_list.item(i).data(Qt.ItemDataRole.UserRole)
            if pos_ms >= start_ms:
                active_row = i
            else:
                break
        if self.chapter_list.currentRow() != active_row:
            self.chapter_list.setCurrentRow(active_row)
        parts = self.chapter_list.item(active_row).text().split("  ", 1)
        return parts[1] if len(parts) > 1 else parts[0]

    def _on_chapter_clicked(self, item: QListWidgetItem):
        start_ms = item.data(Qt.ItemDataRole.UserRole)
        self.chapterSelected.emit(start_ms)

    def _clear_cover(self):
        self.cover_label.clear()
        self.cover_label.setText("No Cover Art")
