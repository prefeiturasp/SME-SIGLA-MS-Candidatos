"""Módulo tests/views/test_habilitados_convocar."""

from uuid import uuid4

import pytest
from candidatos.models import (
    Candidato,
    ConcursoCandidato,
)
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    """Cliente HTTP para requisições de teste."""
    from django.contrib.auth.models import User

    api_client = APIClient()
    api_client.force_authenticate(user=User(username="testuser"))
    return api_client


@pytest.fixture
def concurso_uuid():
    """UUID de concurso usado nos testes."""
    return uuid4()


@pytest.fixture
def candidatos_no_concurso(concurso_uuid):
    """Candidatos vinculados ao concurso de teste."""
    cand1 = Candidato.objects.create(
        nome="Fulano", cpf="11111111111", email="john_wick@email.com"
    )
    cand2 = Candidato.objects.create(
        nome="Beltrano", cpf="22222222222", email="jardani@email.com"
    )
    cc1 = ConcursoCandidato.objects.create(
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        candidato=cand1,
        codigo_inscricao="A1",
        descricao_cargo="Cargo X",
    )
    cc2 = ConcursoCandidato.objects.create(
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        candidato=cand2,
        codigo_inscricao="A2",
        descricao_cargo="Cargo X",
    )
    return (cc1, cc2)


def test_convocar_sucesso(client, concurso_uuid, candidatos_no_concurso):
    """Verifica convocar sucesso."""
    url = reverse("habilitados-convocar")
    cc1, cc2 = candidatos_no_concurso
    payload = {
        "concurso_uuid": str(concurso_uuid),
        "candidatos": [str(cc1.uuid), str(cc2.uuid)],
    }
    resp = client.patch(url, payload, format="json")
    assert resp.status_code == status.HTTP_200_OK
    assert resp.data.get("total") == 2
    cc1.refresh_from_db()
    cc2.refresh_from_db()
    assert cc1.foi_convocado is True and cc2.foi_convocado is True
    assert cc1.data_convocacao is not None and cc2.data_convocacao is not None


def test_convocar_concurso_sem_candidatos_retorna_total_zero(client):
    """Verifica convocar concurso sem candidatos retorna total zero."""
    url = reverse("habilitados-convocar")
    payload = {"concurso_uuid": str(uuid4()), "candidatos": []}
    resp = client.patch(url, payload, format="json")
    assert resp.status_code == status.HTTP_200_OK
    assert resp.data.get("total") == 0


def test_convocar_payload_invalido(client):
    """Verifica convocar payload invalido."""
    url = reverse("habilitados-convocar")
    resp = client.patch(url, {}, format="json")
    assert resp.status_code == status.HTTP_400_BAD_REQUEST
