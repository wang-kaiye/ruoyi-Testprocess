"""首页 / 布局对象：菜单、退出登录。"""
from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage


class HomePage(BasePage):
    SIDEBAR = (By.CSS_SELECTOR, ".el-menu")
    MENU_TITLES = (By.CSS_SELECTOR, ".el-sub-menu__title, .el-menu-item")
    AVATAR = (By.CSS_SELECTOR, ".el-dropdown.right-menu-item")
    LOGOUT_ITEM = (By.XPATH, '//li[contains(@class,"el-dropdown-menu__item")][contains(.,"退出登录")]')
    CONFIRM_BTN = (By.CSS_SELECTOR, ".el-message-box__btns .el-button--primary")

    def wait_ready(self) -> "HomePage":
        self.wait_url_contains("/index")
        self.visible(self.SIDEBAR)
        return self

    def menu_titles(self) -> list[str]:
        return self.texts(self.MENU_TITLES)

    def has_menu(self, text: str) -> bool:
        return any(text in item for item in self.menu_titles())

    def logout(self) -> None:
        self.click(self.AVATAR)
        self.click(self.LOGOUT_ITEM)
        self.click(self.CONFIRM_BTN)
        self.wait_url_contains("/login")
