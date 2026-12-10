"""Regressão da política de senhas 12–128 caracteres."""
from pydantic import ValidationError
import pytest
from backend.schemas import ChangePasswordIn, UserIn

def test_password_change_length_boundaries():
    for value in ('x'*12, 'x'*128):
        assert ChangePasswordIn(current_password='admin', new_password=value).new_password == value
    for value in ('x'*11, 'x'*129):
        with pytest.raises(ValidationError):
            ChangePasswordIn(current_password='admin', new_password=value)

def test_user_creation_length_boundaries():
    for value in ('x'*12, 'x'*128):
        assert UserIn(username='caixa1',password=value,role='CAIXA').password == value
    for value in ('x'*11, 'x'*129):
        with pytest.raises(ValidationError):
            UserIn(username='caixa1',password=value,role='CAIXA')

def test_long_existing_password_can_still_be_checked():
    # A senha anterior pode ter sido criada em uma versão antiga (>20 caracteres).
    assert ChangePasswordIn(current_password='old-long-password-more-than-20',new_password='nova-senha-teste').new_password == 'nova-senha-teste'
