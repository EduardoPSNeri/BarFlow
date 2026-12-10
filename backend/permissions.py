"""Permissões operacionais para um terminal local."""

from enum import StrEnum


class Permission(StrEnum):
    TABLES = "tables.read"
    SERVICE = "service.write"
    SERVICE_ADMIN = "service.admin"
    CATALOG = "catalog.read"
    INVENTORY = "inventory.read"
    INVENTORY_MANAGE = "inventory.write"
    PAYMENT = "payments.write"
    CASH_STATUS = "cash.status"
    CASH = "cash.write"
    CASH_CONTROL = "cash.admin"
    REPORTS = "reports.read"
    USERS = "users.admin"
    AUDIT = "audit.read"
    SETTINGS = "settings.write"


ROLE_PERMISSIONS = {
    "ADMINISTRADOR": frozenset(Permission),
    "GERENTE": frozenset(Permission) - {Permission.USERS, Permission.SETTINGS},
    "CAIXA": frozenset({
        Permission.TABLES, Permission.SERVICE, Permission.PAYMENT,
        Permission.CATALOG, Permission.INVENTORY, Permission.CASH_STATUS, Permission.CASH,
    }),
    "GARCOM": frozenset({Permission.TABLES, Permission.SERVICE, Permission.CATALOG, Permission.CASH_STATUS}),
    "ESTOQUISTA": frozenset({Permission.CATALOG, Permission.INVENTORY, Permission.INVENTORY_MANAGE}),
    "VISUALIZADOR": frozenset({Permission.TABLES, Permission.CATALOG, Permission.CASH_STATUS, Permission.REPORTS}),
}


def permitted(role: str) -> frozenset[Permission]:
    return ROLE_PERMISSIONS.get(role, frozenset())
