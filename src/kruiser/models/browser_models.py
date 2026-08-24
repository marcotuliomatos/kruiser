from __future__ import annotations

from collections.abc import Mapping
from enum import IntEnum
from typing import ClassVar

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    Qt,
    Signal,
)

from kruiser.domain import Browser, Profile, profile_has_id
from kruiser.models.profile_images import profile_image_source

_INSTALLATION_ICON_NAMES = {
    "flatpak": "application-vnd.flatpak.ref",
    "snap": "application-vnd.snap",
}
_INVALID_INDEX = QModelIndex()


class _BrowserRole(IntEnum):
    BrowserId = Qt.ItemDataRole.UserRole + 1
    DisplayName = BrowserId + 1
    IconName = DisplayName + 1
    InstallationKind = IconName + 1
    InstallationIconName = InstallationKind + 1
    ProfileCount = InstallationIconName + 1
    SavedDefault = ProfileCount + 1
    SavedDefaultProfileName = SavedDefault + 1
    OpensProfilePage = SavedDefaultProfileName + 1


class BrowserListModel(QAbstractListModel):
    defaultsChanged = Signal()
    loadingChanged = Signal()

    _ROLE_NAMES: ClassVar[dict[int, QByteArray]] = {
        int(_BrowserRole.BrowserId): QByteArray(b"browserId"),
        int(_BrowserRole.DisplayName): QByteArray(b"displayName"),
        int(_BrowserRole.IconName): QByteArray(b"iconName"),
        int(_BrowserRole.InstallationKind): QByteArray(b"installationKind"),
        int(_BrowserRole.InstallationIconName): QByteArray(
            b"installationIconName"
        ),
        int(_BrowserRole.ProfileCount): QByteArray(b"profileCount"),
        int(_BrowserRole.SavedDefault): QByteArray(b"savedDefault"),
        int(_BrowserRole.SavedDefaultProfileName): QByteArray(
            b"savedDefaultProfileName"
        ),
        int(_BrowserRole.OpensProfilePage): QByteArray(b"opensProfilePage"),
    }

    def __init__(
        self,
        browsers: tuple[Browser, ...],
        default_browser_id: str | None = None,
        default_profile_ids: Mapping[str, str] | None = None,
        parent: QObject | None = None,
        *,
        loading: bool = False,
    ) -> None:
        super().__init__(parent)
        self._browsers = list(browsers)
        self._loading = loading
        self._default_browser_id = default_browser_id
        self._default_profile_ids = dict(default_profile_ids or {})
        self._force_profile_choice = False

    def roleNames(self) -> dict[int, QByteArray]:
        return self._ROLE_NAMES

    def rowCount(self, parent: QModelIndex = _INVALID_INDEX) -> int:
        return 0 if parent.isValid() else len(self._browsers)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        browser = self.browser_at(index.row()) if index.isValid() else None
        if browser is None:
            return None

        if role == Qt.ItemDataRole.DisplayRole:
            return browser.display_name
        if role == _BrowserRole.BrowserId:
            return browser.id
        if role == _BrowserRole.DisplayName:
            return browser.display_name
        if role == _BrowserRole.IconName:
            return browser.icon_name
        if role == _BrowserRole.InstallationKind:
            return browser.installation_kind
        if role == _BrowserRole.InstallationIconName:
            return _INSTALLATION_ICON_NAMES.get(browser.installation_kind, "")
        if role == _BrowserRole.ProfileCount:
            return len(browser.profiles)
        if role == _BrowserRole.SavedDefault:
            return browser.id == self._default_browser_id
        saved_profile = self._saved_profile(browser)
        if role == _BrowserRole.SavedDefaultProfileName:
            return "" if saved_profile is None else saved_profile.display_name
        if role == _BrowserRole.OpensProfilePage:
            return self._opens_profile_page(browser, saved_profile)
        return None

    @Property(bool, notify=loadingChanged)
    def loading(self) -> bool:
        return self._loading

    def set_loading(self, loading: bool) -> None:
        if loading == self._loading:
            return
        self._loading = loading
        self.loadingChanged.emit()

    @property
    def browsers(self) -> tuple[Browser, ...]:
        return tuple(self._browsers)

    def set_browsers(self, browsers: tuple[Browser, ...]) -> None:
        self.beginResetModel()
        self._browsers = list(browsers)
        self.endResetModel()
        self.defaultsChanged.emit()

    def update_browser(self, browser: Browser) -> bool:
        for row, candidate in enumerate(self._browsers):
            if candidate.id != browser.id:
                continue
            self._browsers[row] = browser
            index = self.index(row)
            self.dataChanged.emit(index, index, list(self._ROLE_NAMES))
            self.defaultsChanged.emit()
            return True
        return False

    @Property(bool, notify=defaultsChanged)
    def hasSavedDefault(self) -> bool:
        return self._default_browser_id is not None

    @Property(bool, notify=defaultsChanged)
    def hasSavedDefaults(self) -> bool:
        return self._default_browser_id is not None or bool(
            self._default_profile_ids
        )

    def browser_at(self, row: int) -> Browser | None:
        return self._browsers[row] if 0 <= row < len(self._browsers) else None

    def browser_order_after_move(
        self, row: int, destination: int
    ) -> tuple[str, ...] | None:
        if (
            not 0 <= row < len(self._browsers)
            or not 0 <= destination < len(self._browsers)
        ):
            return None
        reordered = self._browsers.copy()
        browser = reordered.pop(row)
        reordered.insert(destination, browser)
        return tuple(candidate.id for candidate in reordered)

    def move_browser(self, row: int, destination: int) -> bool:
        if (
            not 0 <= row < len(self._browsers)
            or not 0 <= destination < len(self._browsers)
            or row == destination
        ):
            return False
        destination_child = (
            destination if destination < row else destination + 1
        )
        self.beginMoveRows(
            QModelIndex(), row, row, QModelIndex(), destination_child
        )
        browser = self._browsers.pop(row)
        self._browsers.insert(destination, browser)
        self.endMoveRows()
        return True

    def _saved_profile(self, browser: Browser) -> Profile | None:
        saved_id = self._default_profile_ids.get(browser.id)
        return next(
            (
                profile
                for profile in browser.profiles
                if profile_has_id(profile, saved_id)
            ),
            None,
        )

    def _opens_profile_page(
        self, browser: Browser, saved_profile: Profile | None = None
    ) -> bool:
        saved = saved_profile or self._saved_profile(browser)
        return len(browser.profiles) > 1 and (
            saved is None or self._force_profile_choice
        )

    def set_force_profile_choice(self, enabled: bool) -> None:
        if enabled == self._force_profile_choice:
            return
        self._force_profile_choice = enabled
        if self._browsers:
            self.dataChanged.emit(
                self.index(0),
                self.index(len(self._browsers) - 1),
                [int(_BrowserRole.OpensProfilePage)],
            )

    def opens_profile_page(self, row: int) -> bool:
        browser = self.browser_at(row)
        return browser is not None and self._opens_profile_page(browser)

    def record_saved_defaults(
        self,
        browser_id: str,
        profile_id: str,
        *,
        save_browser: bool,
        save_profile: bool,
    ) -> None:
        roles: list[int] = []
        if save_browser and self._default_browser_id != browser_id:
            self._default_browser_id = browser_id
            roles.append(int(_BrowserRole.SavedDefault))
        if (
            save_profile
            and self._default_profile_ids.get(browser_id) != profile_id
        ):
            self._default_profile_ids[browser_id] = profile_id
            roles.extend(
                (
                    int(_BrowserRole.SavedDefaultProfileName),
                    int(_BrowserRole.OpensProfilePage),
                )
            )
        if not roles:
            return
        if self._browsers:
            self.dataChanged.emit(
                self.index(0), self.index(len(self._browsers) - 1), roles
            )
        self.defaultsChanged.emit()

    def set_saved_defaults(
        self,
        default_browser_id: str | None,
        default_profile_ids: Mapping[str, str],
    ) -> None:
        self._default_browser_id = default_browser_id
        self._default_profile_ids = dict(default_profile_ids)
        if self._browsers:
            self.dataChanged.emit(
                self.index(0),
                self.index(len(self._browsers) - 1),
                [
                    int(_BrowserRole.SavedDefault),
                    int(_BrowserRole.SavedDefaultProfileName),
                    int(_BrowserRole.OpensProfilePage),
                ],
            )
        self.defaultsChanged.emit()

    def clear_saved_default_browser(self) -> None:
        if self._default_browser_id is None:
            return
        previous_id = self._default_browser_id
        self._default_browser_id = None
        for row, browser in enumerate(self._browsers):
            if browser.id == previous_id:
                index = self.index(row)
                self.dataChanged.emit(
                    index, index, [int(_BrowserRole.SavedDefault)]
                )
                break
        self.defaultsChanged.emit()

    def clear_saved_default_profile(self, browser_id: str) -> None:
        if self._default_profile_ids.pop(browser_id, None) is None:
            return
        for row, browser in enumerate(self._browsers):
            if browser.id == browser_id:
                index = self.index(row)
                self.dataChanged.emit(
                    index,
                    index,
                    [
                        int(_BrowserRole.SavedDefaultProfileName),
                        int(_BrowserRole.OpensProfilePage),
                    ],
                )
                break
        self.defaultsChanged.emit()

    def clear_all_saved_defaults(self) -> None:
        if self._default_browser_id is None and not self._default_profile_ids:
            return
        self._default_browser_id = None
        self._default_profile_ids.clear()
        if self._browsers:
            self.dataChanged.emit(
                self.index(0),
                self.index(len(self._browsers) - 1),
                [
                    int(_BrowserRole.SavedDefault),
                    int(_BrowserRole.SavedDefaultProfileName),
                    int(_BrowserRole.OpensProfilePage),
                ],
            )
        self.defaultsChanged.emit()


class _ProfileRole(IntEnum):
    ProfileId = Qt.ItemDataRole.UserRole + 1
    DisplayName = ProfileId + 1
    IsLastUsed = DisplayName + 1
    SavedDefault = IsLastUsed + 1
    ImageSource = SavedDefault + 1


class ProfileListModel(QAbstractListModel):
    browserChanged = Signal()
    defaultsChanged = Signal()

    _ROLE_NAMES: ClassVar[dict[int, QByteArray]] = {
        int(_ProfileRole.ProfileId): QByteArray(b"profileId"),
        int(_ProfileRole.DisplayName): QByteArray(b"displayName"),
        int(_ProfileRole.IsLastUsed): QByteArray(b"isLastUsed"),
        int(_ProfileRole.SavedDefault): QByteArray(b"savedDefault"),
        int(_ProfileRole.ImageSource): QByteArray(b"imageSource"),
    }

    def __init__(
        self,
        browsers: tuple[Browser, ...],
        default_profile_ids: Mapping[str, str] | None = None,
        default_browser_id: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._browsers = list(browsers)
        self._default_profile_ids = dict(default_profile_ids or {})
        self._default_browser_id = default_browser_id
        self._browser: Browser | None = None

    def set_browsers(self, browsers: tuple[Browser, ...]) -> None:
        current_id = self.current_browser_id
        self._browsers = list(browsers)
        replacement = next(
            (candidate for candidate in self._browsers if candidate.id == current_id),
            None,
        )
        if replacement == self._browser:
            return
        self.beginResetModel()
        self._browser = replacement
        self.endResetModel()
        self.browserChanged.emit()
        self.defaultsChanged.emit()

    def update_browser(self, browser: Browser) -> bool:
        for index, candidate in enumerate(self._browsers):
            if candidate.id == browser.id:
                self._browsers[index] = browser
                break
        else:
            return False
        if self.current_browser_id != browser.id:
            return True
        self.beginResetModel()
        self._browser = browser
        self.endResetModel()
        self.browserChanged.emit()
        self.defaultsChanged.emit()
        return True

    def roleNames(self) -> dict[int, QByteArray]:
        return self._ROLE_NAMES

    def rowCount(self, parent: QModelIndex = _INVALID_INDEX) -> int:
        if parent.isValid() or self._browser is None:
            return 0
        return len(self._browser.profiles)

    @Property(str, notify=browserChanged)
    def browserName(self) -> str:
        return "" if self._browser is None else self._browser.display_name

    @Property(str, notify=browserChanged)
    def browserIconName(self) -> str:
        return "" if self._browser is None else self._browser.icon_name

    @Property(int, notify=browserChanged)
    def browserProfileCount(self) -> int:
        return 0 if self._browser is None else len(self._browser.profiles)

    @Property(bool, notify=defaultsChanged)
    def browserSavedDefault(self) -> bool:
        return (
            self._browser is not None
            and self._browser.id == self._default_browser_id
        )

    @Property(bool, notify=defaultsChanged)
    def browserHasSavedDefaultProfile(self) -> bool:
        if self._browser is None:
            return False
        saved_id = self._default_profile_ids.get(self._browser.id)
        return any(
            profile_has_id(profile, saved_id)
            for profile in self._browser.profiles
        )

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        profile = self.profile_at(index.row()) if index.isValid() else None
        if profile is None:
            return None

        if role == Qt.ItemDataRole.DisplayRole:
            return profile.display_name
        if role == _ProfileRole.ProfileId:
            return profile.id
        if role == _ProfileRole.DisplayName:
            return profile.display_name
        if role == _ProfileRole.IsLastUsed:
            return profile.is_last_used
        if role == _ProfileRole.ImageSource:
            return profile_image_source(profile)
        if role == _ProfileRole.SavedDefault:
            return (
                self._browser is not None
                and profile_has_id(
                    profile, self._default_profile_ids.get(self._browser.id)
                )
            )
        return None

    def choose_browser_id(self, browser_id: str) -> bool:
        browser = next(
            (
                candidate
                for candidate in self._browsers
                if candidate.id == browser_id
            ),
            None,
        )
        if browser is None:
            return False
        if browser is self._browser:
            return True

        self.beginResetModel()
        self._browser = browser
        self.endResetModel()
        self.browserChanged.emit()
        self.defaultsChanged.emit()
        return True

    def profile_at(self, row: int) -> Profile | None:
        if self._browser is None or not 0 <= row < len(self._browser.profiles):
            return None
        return self._browser.profiles[row]

    def saved_or_only_profile_row(self) -> int | None:
        if self._browser is None:
            return None
        saved_id = self._default_profile_ids.get(self._browser.id)
        saved_row = next(
            (
                row
                for row, profile in enumerate(self._browser.profiles)
                if profile_has_id(profile, saved_id)
            ),
            None,
        )
        if saved_row is not None:
            return saved_row
        return 0 if len(self._browser.profiles) == 1 else None

    def record_saved_defaults(
        self,
        browser_id: str,
        profile_id: str,
        *,
        save_browser: bool,
        save_profile: bool,
    ) -> None:
        changed = False
        if save_browser and self._default_browser_id != browser_id:
            self._default_browser_id = browser_id
            changed = True
        profile_changed = (
            save_profile
            and self._default_profile_ids.get(browser_id) != profile_id
        )
        if profile_changed:
            self._default_profile_ids[browser_id] = profile_id
            changed = True
        if not changed:
            return
        if (
            profile_changed
            and self._browser is not None
            and self._browser.id == browser_id
            and self._browser.profiles
        ):
            self.dataChanged.emit(
                self.index(0),
                self.index(len(self._browser.profiles) - 1),
                [int(_ProfileRole.SavedDefault)],
            )
        self.defaultsChanged.emit()

    @property
    def current_browser(self) -> Browser | None:
        return self._browser

    @property
    def current_browser_id(self) -> str | None:
        return None if self._browser is None else self._browser.id

    def set_saved_defaults(
        self,
        default_browser_id: str | None,
        default_profile_ids: Mapping[str, str],
    ) -> None:
        self._default_browser_id = default_browser_id
        self._default_profile_ids = dict(default_profile_ids)
        if self._browser is not None and self._browser.profiles:
            self.dataChanged.emit(
                self.index(0),
                self.index(len(self._browser.profiles) - 1),
                [int(_ProfileRole.SavedDefault)],
            )
        self.defaultsChanged.emit()

    def clear_saved_default_browser(self) -> None:
        if self._default_browser_id is None:
            return
        self._default_browser_id = None
        self.defaultsChanged.emit()

    def clear_saved_default_profile(self) -> None:
        if self._browser is None:
            return
        saved_id = self._default_profile_ids.pop(self._browser.id, None)
        if saved_id is None:
            return
        for row, profile in enumerate(self._browser.profiles):
            if profile_has_id(profile, saved_id):
                index = self.index(row)
                self.dataChanged.emit(
                    index, index, [int(_ProfileRole.SavedDefault)]
                )
                break
        self.defaultsChanged.emit()

    def clear_all_saved_defaults(self) -> None:
        if self._default_browser_id is None and not self._default_profile_ids:
            return
        saved_id = (
            None
            if self._browser is None
            else self._default_profile_ids.get(self._browser.id)
        )
        self._default_browser_id = None
        self._default_profile_ids.clear()
        if self._browser is not None and saved_id is not None:
            for row, profile in enumerate(self._browser.profiles):
                if profile_has_id(profile, saved_id):
                    index = self.index(row)
                    self.dataChanged.emit(
                        index, index, [int(_ProfileRole.SavedDefault)]
                    )
                    break
        self.defaultsChanged.emit()
