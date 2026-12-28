"""Adaptador de captura pytest para logger isolado; casos congelados intactos.

Descoberto automaticamente pelo pytest para os testes de apps/api. O handler
do caplog é ligado diretamente ao logger, sem reativar a propagação ao logger
raiz. O conftest congelado em tests/ permanece intacto.
"""
import logging

import pytest


@pytest.fixture(autouse=True)
def capture_security_directly(caplog):
    logger = logging.getLogger('training_api.security')
    logger.addHandler(caplog.handler)
    try:
        yield
    finally:
        logger.removeHandler(caplog.handler)
