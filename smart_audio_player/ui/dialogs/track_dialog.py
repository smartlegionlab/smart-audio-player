# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout,
    QWidget
)

from ..widgets.buttons import make_button


class TrackDetailsDialog(QDialog):
    def __init__(self, track, cover=None, parent=None):
        super().__init__(parent)
        self.track = track
        self.setWindowTitle("Track Details")
        self.resize(620, 560)
        self.setMinimumSize(520, 440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(10)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(14)

        if cover is not None and not cover.isNull():
            image = QLabel()
            image.setFixedSize(148, 148)
            image.setPixmap(cover.scaled(148, 148, Qt.KeepAspectRatioByExpanding,
                                         Qt.SmoothTransformation))
            image.setStyleSheet("QLabel { border-radius: 8px; }")
            header.addWidget(image, 0, Qt.AlignTop)

        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(2)

        name = QLabel(track.display_title)
        name.setObjectName("titleLabel")
        name.setWordWrap(True)
        titles.addWidget(name)

        artist = QLabel(track.display_artist)
        artist.setObjectName("subtitleLabel")
        artist.setWordWrap(True)
        titles.addWidget(artist)

        album = QLabel(track.display_album)
        album.setObjectName("hintLabel")
        album.setWordWrap(True)
        titles.addWidget(album)
        titles.addStretch()
        header.addLayout(titles, 1)
        card_layout.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(7)
        grid.setColumnStretch(1, 1)

        from ...core.track import (
            UNKNOWN, format_bitrate, format_channels, format_duration,
            format_sample_rate, format_size
        )
        rows = (
            ("Title", track.title or UNKNOWN),
            ("Artist", track.display_artist),
            ("Album", track.display_album),
            ("Year", track.year or UNKNOWN),
            ("Genre", track.genre or UNKNOWN),
            ("Track number", track.track_number or UNKNOWN),
            ("Duration", format_duration(track.duration)),
            ("Container", track.container or UNKNOWN),
            ("Bitrate", format_bitrate(track.bitrate)),
            ("Sample rate", format_sample_rate(track.sample_rate)),
            ("Channels", format_channels(track.channels)),
            ("File size", format_size(track.size)),
            ("File name", track.file_name),
            ("Folder", track.folder),
            ("Full path", track.path),
        )
        for index, (caption, value) in enumerate(rows):
            label = QLabel(caption)
            label.setObjectName("fieldLabel")
            value_label = QLabel(value)
            value_label.setObjectName("fieldValue")
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(label, index, 0, Qt.AlignTop)
            grid.addWidget(value_label, index, 1)

        scroll.setWidget(body)
        card_layout.addWidget(scroll, 1)
        layout.addWidget(card, 1)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        close_button = make_button("Close", "primary", min_width=110)
        close_button.clicked.connect(self.accept)
        buttons.addStretch()
        buttons.addWidget(close_button)
        layout.addLayout(buttons)
