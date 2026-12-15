"""Per-page operations tab state, independent of business data."""


class OperationsTabs:
    def __init__(self):
        self.open_ids = []
        self.active_id = None

    def open(self, tool_id):
        if tool_id not in self.open_ids:
            self.open_ids.append(tool_id)
        self.active_id = tool_id

    def close(self, tool_id):
        if tool_id not in self.open_ids:
            return
        index = self.open_ids.index(tool_id)
        self.open_ids.remove(tool_id)
        if self.active_id == tool_id:
            self.active_id = self.open_ids[max(0, index - 1)] if self.open_ids else None
