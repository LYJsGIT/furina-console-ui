class QQError(Exception):
    pass


def load():
    raise QQError("未接入 QQ。")
