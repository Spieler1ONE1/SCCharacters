from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton, QFrame, QGraphicsOpacityEffect, 
                                QHBoxLayout, QGridLayout, QSizePolicy, QTabWidget)
from PySide6.QtCore import (Qt, QUrl, QSize, QPropertyAnimation, QParallelAnimationGroup, 
                            QSequentialAnimationGroup, QEasingCurve)
from PySide6.QtGui import QDesktopServices, QFont, QCursor, QIcon, QPixmap
import os
from src.ui.styles import ThemeColors
from src.utils.translations import translator
from src.ui.tabs.changelog_tab import ChangelogTab
from src.ui.widgets.auto_scroll_area import AutoScrollArea

class TechButton(QPushButton):
    """Link button styled like the rest of the app: neutral card, accent on hover."""
    def __init__(self, text, url, parent=None):
        super().__init__(text, parent)
        self.url = url
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFixedHeight(44)
        self.clicked.connect(self.open_link)
        self.update_theme(True)

    def update_theme(self, is_dark):
        c = ThemeColors("light" if not is_dark else "default")
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.bg_secondary};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: 8px;
                font-family: 'Segoe UI', sans-serif;
                font-weight: 600;
                font-size: 13px;
                padding: 0 16px;
                text-align: left;
            }}
            QPushButton:hover {{
                background-color: {c.bg_tertiary};
                border: 1px solid {c.accent};
                color: #ffffff;
            }}
            QPushButton:pressed {{
                background-color: {c.accent};
                border: 1px solid {c.accent};
                color: #ffffff;
            }}
        """)

    def open_link(self):
        QDesktopServices.openUrl(QUrl(self.url))

class CreditsWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setup_ui()
        self.update_theme(True) 
        
    def tr(self, key, **kwargs):
        return translator.get(key, **kwargs)

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setAlignment(Qt.AlignTop)
        
        # --- 1. Identity Header (Minimalist) ---
        self.header_container = QWidget()
        header_layout = QVBoxLayout(self.header_container)
        header_layout.setContentsMargins(0, 0, 0, 20)
        header_layout.setSpacing(5)
        
        # "CREDITS // SYSTEM"
        self.title_label = QLabel(f"// {self.tr('credits_title').upper()}")
        self.title_label.setAlignment(Qt.AlignLeft)
        
        self.name_label = QLabel("SPIELERWAN")
        self.name_label.setAlignment(Qt.AlignLeft)
        
        header_layout.addWidget(self.title_label)
        header_layout.addWidget(self.name_label)
        
        layout.addWidget(self.header_container)
        
        # --- 2. Network Grid (Websites + Socials) ---
        self.network_container = QWidget()
        network_layout = QVBoxLayout(self.network_container)
        network_layout.setContentsMargins(0, 0, 0, 0)
        network_layout.setSpacing(15)
        
        # Sub-header style (reused)
        self.section_labels = []

        def create_sub_header(text):
            lbl = QLabel(text.upper())
            self.section_labels.append(lbl)
            return lbl

        # > DATA SOURCES
        network_layout.addWidget(create_sub_header(self.tr("credits_datasources")))
        
        grid_sources = QGridLayout()
        grid_sources.setSpacing(10)
        
        btn_source = TechButton(self.tr("credits_database"), "https://www.star-citizen-characters.com")
        btn_app = TechButton(self.tr("credits_app_portal"), "https://starchar.app")
        
        grid_sources.addWidget(btn_source, 0, 0)
        grid_sources.addWidget(btn_app, 0, 1)
        network_layout.addLayout(grid_sources)
        
        # > TRANSMISSION
        network_layout.addSpacing(10)
        network_layout.addWidget(create_sub_header(self.tr("credits_transmission")))
        
        grid_socials = QGridLayout()
        grid_socials.setSpacing(10)
        
        # Columns
        btn_yt1 = TechButton("YOUTUBE: SpielerWAN", "https://www.youtube.com/@SpielerWAN")
        btn_yt2 = TechButton("YOUTUBE: SCpi9", "https://www.youtube.com/@SCpi9")
        btn_twitch = TechButton("TWITCH: Live Feed", "https://www.twitch.tv/spielerwan")
        btn_twitter = TechButton(self.tr("credits_comms"), "https://x.com/SpielerWAN")
        btn_discord = TechButton(self.tr("credits_discord"), "https://discord.gg/TGjCmzHR")
        
        grid_socials.addWidget(btn_yt1, 0, 0)
        grid_socials.addWidget(btn_yt2, 0, 1)
        grid_socials.addWidget(btn_twitch, 1, 0)
        grid_socials.addWidget(btn_twitter, 1, 1)
        grid_socials.addWidget(btn_discord, 2, 0, 1, 2)
        
        network_layout.addLayout(grid_socials)
        
        layout.addWidget(self.network_container)
        
        layout.addSpacing(30)
        
        # --- 3. Referral Panel (Tech Look) ---
        self.referral_frame = QFrame()
        self.referral_frame.setObjectName("RefPanel")
        ref_layout = QHBoxLayout(self.referral_frame)
        ref_layout.setContentsMargins(20, 20, 20, 20)
        ref_layout.setSpacing(20)
        
        # Left side: Text
        text_container = QWidget()
        text_bg = QVBoxLayout(text_container)
        text_bg.setContentsMargins(0, 0, 0, 0)
        text_bg.setSpacing(5)
        
        self.ref_title_label = QLabel(self.tr("credits_referral_title").upper())
        self.ref_desc_label = QLabel(self.tr("credits_referral_desc"))
        self.ref_desc_label.setWordWrap(True)
        
        text_bg.addWidget(self.ref_title_label)
        text_bg.addWidget(self.ref_desc_label)
        
        # Right side: Code Button
        self.ref_code_btn = QPushButton("STAR-SZ4B-VBHC")
        self.ref_code_btn.setCursor(Qt.PointingHandCursor)
        self.ref_code_btn.setFixedSize(200, 50)
        self.ref_code_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://www.robertsspaceindustries.com/enlist?referral=STAR-SZ4B-VBHC")))
        
        ref_layout.addWidget(text_container, 1)
        ref_layout.addWidget(self.ref_code_btn)
        
        layout.addWidget(self.referral_frame)
        
        # --- 4. Legal & Community Footer ---
        layout.addStretch()
        
        footer_container = QWidget()
        footer_layout = QVBoxLayout(footer_container)
        footer_layout.setContentsMargins(0, 20, 0, 0)
        footer_layout.setSpacing(10)
        footer_layout.setAlignment(Qt.AlignCenter)
        
        # Community Badge (Ajustado para no recortarse)
        self.badge_label = QLabel()
        self.badge_label.setAlignment(Qt.AlignCenter)
        # Importante: Permitir que el label se adapte si es necesario, pero fijar minimo
        self.badge_label.setMinimumSize(120, 120) 
        
        from src.utils.paths import get_resource_path
        image_path = get_resource_path("src/assets/made_by_community.png")
        if os.path.exists(image_path):
            pixmap = QPixmap(image_path)
            if not pixmap.isNull():
                # Scaled contents False para mejor control manual, usamos scaled() del pixmap
                # Usamos 120x120 para que sea visible pero no enorme
                pixmap = pixmap.scaled(120, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.badge_label.setPixmap(pixmap)
                footer_layout.addWidget(self.badge_label)
        
        # Add spacing to prevent overlap
        footer_layout.addSpacing(15)
        
        # Legal Disclaimer (Compacto)
        self.legal_label = QLabel()
        self.legal_label.setAlignment(Qt.AlignCenter)
        self.legal_label.setWordWrap(True)
        self.legal_label.setOpenExternalLinks(True)
        self.legal_label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        footer_layout.addWidget(self.legal_label)
        
        layout.addWidget(footer_container)

    def showEvent(self, event):
        super().showEvent(event)
        self.animate_in()

    def animate_in(self):
        items = [self.header_container, self.network_container, self.referral_frame, self.badge_label]
        self._animated_items = items
        self.anim_group = QParallelAnimationGroup(self)
        
        delay = 0
        for item in items:
            eff = QGraphicsOpacityEffect(self)
            item.setGraphicsEffect(eff)
            eff.setOpacity(0)
            
            seq = QSequentialAnimationGroup()
            if delay > 0: seq.addPause(delay)
            
            anim = QPropertyAnimation(eff, b"opacity")
            anim.setStartValue(0)
            anim.setEndValue(1)
            anim.setDuration(800)
            anim.setEasingCurve(QEasingCurve.OutExpo)
            
            seq.addAnimation(anim)
            self.anim_group.addAnimation(seq)
            delay += 100
            
        # Opacity effects force software rendering of their subtree and cause
        # text to vanish while scrolling, so drop them once the intro ends.
        self.anim_group.finished.connect(self._clear_animation_effects)
        self.anim_group.start()

    def _clear_animation_effects(self):
        for item in getattr(self, "_animated_items", []):
            item.setGraphicsEffect(None)
        
    def update_theme(self, is_dark):
        c = ThemeColors("light" if not is_dark else "default")

        # Use the app background so the credits screen blends with the window
        # (the scroll viewport otherwise paints the system palette color).
        self.setObjectName("CreditsRoot")
        self.setStyleSheet(f"QWidget#CreditsRoot {{ background-color: {c.bg_primary}; }}")

        # Header: tech eyebrow + creator name, consistent with the app typography
        self.title_label.setStyleSheet(
            f"color: {c.text_secondary}; font-family: 'Consolas', monospace; "
            f"font-size: 11px; font-weight: bold; letter-spacing: 3px;"
        )
        self.name_label.setStyleSheet(
            f"color: {c.text_primary}; font-family: 'Segoe UI'; "
            f"font-size: 34px; font-weight: 800; letter-spacing: 0px;"
        )

        # Section sub-headers
        for lbl in self.section_labels:
            lbl.setStyleSheet(
                f"color: {c.text_secondary}; font-size: 11px; font-weight: bold; "
                f"letter-spacing: 2px; font-family: 'Segoe UI';"
            )

        # Link buttons
        for btn in self.findChildren(TechButton):
            btn.update_theme(is_dark)

        # Referral Panel (accent card, same language as the app's action buttons)
        self.referral_frame.setStyleSheet(f"""
            QFrame#RefPanel {{
                background-color: rgba(99, 102, 241, 0.08);
                border: 1px solid rgba(99, 102, 241, 0.30);
                border-radius: 12px;
            }}
        """)
        self.ref_title_label.setStyleSheet(
            f"color: {c.accent_hover}; font-size: 15px; font-weight: 800; "
            f"letter-spacing: 1px; font-family: 'Segoe UI';"
        )
        self.ref_desc_label.setStyleSheet(f"color: {c.text_secondary}; font-size: 13px;")

        self.ref_code_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.accent};
                color: #ffffff;
                border: 1px solid {c.accent};
                border-radius: 8px;
                font-family: 'Consolas', monospace;
                font-size: 17px;
                font-weight: bold;
                letter-spacing: 1px;
            }}
            QPushButton:hover {{
                background-color: {c.accent_hover};
                border: 1px solid {c.accent_hover};
            }}
            QPushButton:pressed {{
                background-color: {c.accent_pressed};
                border: 1px solid {c.accent_pressed};
            }}
        """)

        # Legal footer
        self.legal_label.setText(f"""
            <div style='color: {c.text_secondary}; font-size: 10px; font-family: Segoe UI; line-height: 120%;'>
                <p>
                    <b>{self.tr('legal_fan_project')}</b><br>
                    <span style='color: {c.text_disabled};'>{self.tr('legal_not_affiliated')}</span>
                </p>
                <p>
                    <a href='https://robertsspaceindustries.com/' style='color: {c.accent_hover}; text-decoration: none;'>{self.tr('legal_official_site')}</a> | 
                    <a href='https://support.robertsspaceindustries.com/hc/en-us/articles/360006895793-Star-Citizen-Fankit-and-Fandom-FAQ' style='color: {c.accent_hover}; text-decoration: none;'>{self.tr('legal_fandom_faq')}</a>
                </p>
                <p style='color: {c.text_disabled}; font-size: 9px;'>
                     {self.tr('legal_trademarks')}
                </p>
            </div>
        """)

class AboutTab(QWidget):
    """
    Main info tab that holds Credits and Changelog in sub-tabs.
    """
    def __init__(self, current_version="1.0.0"):
        super().__init__()
        self.current_version = current_version
        self.setup_ui()
        
    def tr(self, key):
        return translator.get(key)
        
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 0)
        
        # Create sub-tabs
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border: 0; }
            QTabBar::tab {
                background: transparent;
                color: #64748b;
                padding: 8px 16px;
                border-bottom: 2px solid transparent;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                color: #38bdf8;
                border-bottom: 2px solid #38bdf8;
            }
            QTabBar::tab:hover {
                color: #e2e8f0;
            }
        """)
        
        self.credits_widget = CreditsWidget()
        self.credits_scroll = AutoScrollArea(self)
        self.credits_scroll.setWidget(self.credits_widget)
        self.credits_scroll.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )

        self.changelog_widget = ChangelogTab(self.current_version)
        
        self.tabs.addTab(self.credits_scroll, self.tr("tab_credits"))
        self.tabs.addTab(self.changelog_widget, self.tr("changelog"))
        
        layout.addWidget(self.tabs)
        
    def update_theme(self, is_dark):
        if hasattr(self, 'credits_widget'):
            self.credits_widget.update_theme(is_dark)
