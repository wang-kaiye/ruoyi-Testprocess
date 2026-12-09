"""用户管理页面对象：菜单进入、搜索、新增、修改、删除。"""
from __future__ import annotations

from selenium.webdriver.common.by import By

from pages.base_page import BasePage


class UserPage(BasePage):
    SIDEBAR_SYSTEM = (By.XPATH, '//div[contains(@class,"el-sub-menu__title")][contains(.,"系统管理")]')
    SIDEBAR_USER = (By.XPATH, '//li[contains(@class,"el-menu-item")][contains(.,"用户管理")]')

    SEARCH_NAME = (By.CSS_SELECTOR, 'input[placeholder="请输入用户名称"]')
    BTN_SEARCH = (By.XPATH, '//button[contains(.,"搜索")]')
    BTN_RESET = (By.XPATH, '//button[contains(.,"重置")]')
    BTN_ADD = (By.XPATH, '//button[contains(.,"新增")]')

    DIALOG = (By.CSS_SELECTOR, ".el-dialog")
    DIALOG_TITLE = (By.CSS_SELECTOR, ".el-dialog__title")
    BTN_SAVE = (By.CSS_SELECTOR, ".el-dialog__footer .el-button--primary")
    BTN_CANCEL = (By.CSS_SELECTOR, ".el-dialog__footer .el-button:not(.el-button--primary)")

    MESSAGE = (By.CSS_SELECTOR, ".el-message__content")
    TABLE_ROWS = (By.CSS_SELECTOR, ".el-table__body-wrapper tbody tr")
    EMPTY_TEXT = (By.CSS_SELECTOR, ".el-table__empty-text")
    CONFIRM_BTN = (By.CSS_SELECTOR, ".el-message-box__btns .el-button--primary")

    # ------------------------------------------------------------------ 导航
    def goto(self) -> "UserPage":
        self.click(self.SIDEBAR_SYSTEM)
        self.click(self.SIDEBAR_USER)
        self.wait_url_contains("/system/user")
        self.visible(self.BTN_ADD)
        return self

    # ------------------------------------------------------------------ 查询
    def search(self, keyword: str) -> None:
        self.type(self.SEARCH_NAME, keyword)
        self.click(self.BTN_SEARCH)

    def reset(self) -> None:
        self.click(self.BTN_RESET)

    def rows(self) -> list[str]:
        return self.texts(self.TABLE_ROWS)

    def has_user(self, keyword: str, timeout: int = 10) -> bool:
        import time

        end = time.time() + timeout
        while time.time() < end:
            if any(keyword in row for row in self.rows()):
                return True
            time.sleep(0.3)
        return False

    def empty_text(self) -> str:
        return self.text_of(self.EMPTY_TEXT)

    # ------------------------------------------------------------------ 新增
    def open_add(self) -> "UserPage":
        self.click(self.BTN_ADD)
        self.visible(self.DIALOG)
        return self

    def _form_input(self, label: str):
        return (
            By.XPATH,
            f'//div[contains(@class,"el-dialog")]//div[contains(@class,"el-form-item")]'
            f'[.//label[contains(normalize-space(),"{label}")]]//input',
        )

    def _form_textarea(self, label: str):
        return (
            By.XPATH,
            f'//div[contains(@class,"el-dialog")]//div[contains(@class,"el-form-item")]'
            f'[.//label[contains(normalize-space(),"{label}")]]//textarea',
        )

    def fill_user(self, nickname: str, username: str, password: str, phone: str, email: str) -> None:
        self.type(self._form_input("用户昵称"), nickname)
        self.type(self._form_input("用户名称"), username)
        self.type(self._form_input("用户密码"), password)
        self.type(self._form_input("手机号码"), phone)
        self.type(self._form_input("邮箱"), email)

    def save(self) -> None:
        self.click(self.BTN_SAVE)

    def message(self) -> str:
        return self.text_of(self.MESSAGE)

    # ------------------------------------------------------------------ 行操作
    def _row_buttons(self, keyword: str):
        """操作列是纯图标按钮（无文本），按行内按钮顺序取：0 修改、1 删除。"""
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait

        xpath = (
            '//div[contains(@class,"el-table__body-wrapper")]'
            f'//tr[.//td[normalize-space()="{keyword}"]]//button[contains(@class,"is-link")]'
        )
        WebDriverWait(self.driver, 10).until(lambda d: len(d.find_elements(By.XPATH, xpath)) >= 2)
        return self.driver.find_elements(By.XPATH, xpath)

    def edit_nickname(self, username: str, new_nickname: str) -> None:
        assert self.has_user(username), f"列表中未找到用户 {username}"
        buttons = self._row_buttons(username)
        self.click_element(buttons[0])
        self.visible(self.DIALOG)
        self.type(self._form_input("用户昵称"), new_nickname)
        self.save()

    def delete_user(self, username: str) -> None:
        assert self.has_user(username), f"列表中未找到用户 {username}"
        buttons = self._row_buttons(username)
        self.click_element(buttons[1])
        self.click(self.CONFIRM_BTN)

    def close_dialog(self) -> None:
        self.click((By.CSS_SELECTOR, ".el-dialog__headerbtn"))
