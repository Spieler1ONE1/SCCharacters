from PySide6.QtCore import QAbstractAnimation
from PySide6.QtTest import QTest

from src.ui.tabs.about_tab import CreditsWidget


def test_credits_animation_removes_opacity_effects(qapp):
    """Opacity effects must not survive the intro animation: they break
    repainting inside the scroll area (texts disappear while scrolling)."""
    widget = CreditsWidget()
    try:
        widget.animate_in()
        assert widget.header_container.graphicsEffect() is not None  # animating

        timeout = 5000
        while widget.anim_group.state() != QAbstractAnimation.Stopped and timeout > 0:
            QTest.qWait(50)
            timeout -= 50

        assert widget.anim_group.state() == QAbstractAnimation.Stopped
        for item in (
            widget.header_container,
            widget.network_container,
            widget.referral_frame,
            widget.badge_label,
        ):
            assert item.graphicsEffect() is None, (
                "opacity effects must be removed after the intro animation"
            )
    finally:
        widget.close()
        widget.deleteLater()
        qapp.processEvents()
