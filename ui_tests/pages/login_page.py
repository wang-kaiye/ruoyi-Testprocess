"""登录页对象。"""
from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage


class LoginPage(BasePage):
    USERNAME = (By.CSS_SELECTOR, 'input[placeholder="账号"]')
    PASSWORD = (By.CSS_SELECTOR, 'input[placeholder="密码"]')
    LOGIN_BTN = (By.CSS_SELECTOR, ".el-button--primary")
    REMEMBER = (By.CSS_SELECTOR, ".el-checkbox__original")
    MESSAGE = (By.CSS_SELECTOR, ".el-message__content")
    FORM_ERROR = (By.CSS_SELECTOR, ".el-form-item__error")
    TITLE = (By.CSS_SELECTOR, ".login-form h3, .title")

    def open_page(self) -> "LoginPage":
        self.open("/")
        self.visible(self.USERNAME)
        return self

    def login(self, username: str, password: str, press_enter: bool = False) -> None:
        self.type(self.USERNAME, username)
        self.type(self.PASSWORD, password)
        if press_enter:
            self.visible(self.PASSWORD).send_keys("\n")
        else:
            self.click(self.LOGIN_BTN)

    def message(self) -> str:
        return self.text_of(self.MESSAGE)

    def form_error(self) -> str:
        return self.text_of(self.FORM_ERROR)

    def title(self) -> str:
        return self.text_of(self.TITLE)

    def password_type(self) -> str:
        return self.visible(self.PASSWORD).get_attribute("type")
