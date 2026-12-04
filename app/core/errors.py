"""Прикладные ошибки"""


class DomainError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def not_found(entity: str) -> DomainError:
    return DomainError("not_found", f"{entity} не найден(а).", 404)


def forbidden() -> DomainError:
    return DomainError("forbidden", "Недостаточно прав для этой операции.", 403)
