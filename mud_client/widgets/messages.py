from textual.message import Message


class PanelClose(Message):
    def __init__(self, panel_id: str) -> None:
        super().__init__()
        self.panel_id = panel_id


class TogglePanel(Message):
    def __init__(self, panel_id: str) -> None:
        super().__init__()
        self.panel_id = panel_id


class SwitchMode(Message):
    def __init__(self, mode: str) -> None:
        super().__init__()
        self.mode = mode  # "game" | "manage" | "notes"


class ConnectRequest(Message):
    def __init__(self, host: str, port: int) -> None:
        super().__init__()
        self.host = host
        self.port = port


class DisconnectRequest(Message):
    pass
