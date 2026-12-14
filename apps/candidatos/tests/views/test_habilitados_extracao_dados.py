from uuid import uuid4

import pytest
from candidatos.models import (
    Candidato,
    ConcursoCandidato,
)
from django.urls import reverse
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client():
    """Crie um cliente da API para os testes."""
    from django.contrib.auth.models import User

    client = APIClient()
    client.force_authenticate(user=User(username="testuser"))
    return client


def criar_candidato(nome, cpf):
    """Crie um candidato de exemplo."""
    return Candidato.objects.create(
        nome=nome,
        cpf=cpf,
        email=f"user-{uuid4().hex[:8]}@example.com",
        telefone="",
        data_nascimento="1990-01-01",
        genero="M",
        endereco="",
        cidade="",
        estado="",
        cep="",
        status="ativo",
        observacoes="",
    )


def criar_concurso_candidato(
    concurso_uuid,
    categoria,
    foi_convocado,
    processo_uuid,
    concurso_nome="Concurso",
):
    """Crie um concurso candidato de exemplo."""
    candidato = criar_candidato(f"C-{uuid4().hex[:6]}", uuid4().hex[:14])
    return ConcursoCandidato.objects.create(
        candidato=candidato,
        concurso_uuid=concurso_uuid,
        concurso_nome=concurso_nome,
        codigo_inscricao=uuid4().hex[:8],
        categoria_efetiva=categoria,
        foi_convocado=foi_convocado,
        processo_uuid=processo_uuid,
    )


def test_extracao_dados_agrega_habilitados_e_convocados_por_ano(api_client):
    """Testa agregação de habilitados e convocados por ano."""
    url = reverse("habilitados-extracao-dados")
    concurso_uuid = uuid4()
    processo_2026 = uuid4()
    processo_2025 = uuid4()
    criar_concurso_candidato(concurso_uuid, "GERAL", True, processo_2026)
    criar_concurso_candidato(concurso_uuid, "PCD", True, processo_2025)
    criar_concurso_candidato(concurso_uuid, "GERAL", True, processo_2026)
    criar_concurso_candidato(concurso_uuid, "GERAL", True, processo_2025)
    criar_concurso_candidato(concurso_uuid, "GERAL", False, None)
    criar_concurso_candidato(concurso_uuid, "PCD", False, None)
    criar_concurso_candidato(concurso_uuid, "NNA", False, None)
    outro_concurso_uuid = uuid4()
    criar_concurso_candidato(outro_concurso_uuid, "GERAL", True, uuid4())
    payload = {
        "concurso_uuid": str(concurso_uuid),
        "filtros": [
            {"ano": 2026, "processo_uuids": [str(processo_2026)]},
            {"ano": 2025, "processo_uuids": [str(processo_2025)]},
        ],
    }
    resp = api_client.post(url, payload, format="json")
    assert resp.status_code == 200, resp.content
    data = resp.json()
    assert data["habilitados"] == {"total": 7, "geral": 4, "pcd": 2, "nna": 1}
    assert data["2026"] == {
        "habilitados": {"total": 2, "geral": 2, "pcd": 0, "nna": 0},
        "convocados": {"total": 2, "geral": 2, "pcd": 0, "nna": 0},
        "nao-convocados": {"total": 5, "geral": 2, "pcd": 2, "nna": 1},
    }
    assert data["2025"] == {
        "habilitados": {"total": 2, "geral": 1, "pcd": 1, "nna": 0},
        "convocados": {"total": 2, "geral": 1, "pcd": 1, "nna": 0},
        "nao-convocados": {"total": 5, "geral": 3, "pcd": 1, "nna": 1},
    }


def test_extracao_dados_sem_filtros_retorna_total(api_client):
    """Testa extração de dados sem filtros retornando totais."""
    url = reverse("habilitados-extracao-dados")
    concurso_uuid = uuid4()
    criar_concurso_candidato(concurso_uuid, "GERAL", True, uuid4())
    criar_concurso_candidato(concurso_uuid, "PCD", True, uuid4())
    criar_concurso_candidato(concurso_uuid, "GERAL", False, None)
    criar_concurso_candidato(concurso_uuid, "NNA", False, None)
    outro_concurso_uuid = uuid4()
    criar_concurso_candidato(outro_concurso_uuid, "GERAL", True, uuid4())
    resp = api_client.post(
        url, {"concurso_uuid": str(concurso_uuid)}, format="json"
    )
    assert resp.status_code == 200, resp.content
    data = resp.json()
    assert data["habilitados"] == {"total": 4, "geral": 2, "pcd": 1, "nna": 1}
    assert data["convocados"] == {"total": 2, "geral": 1, "pcd": 1, "nna": 0}
    assert data["nao-convocados"] == {
        "total": 2,
        "geral": 1,
        "pcd": 0,
        "nna": 1,
    }
    assert set(data.keys()) == {"habilitados", "convocados", "nao-convocados"}


def test_extracao_dados_filtros_vazio_lista(api_client):
    """Testa extração de dados com lista de filtros vazia."""
    url = reverse("habilitados-extracao-dados")
    concurso_uuid = uuid4()
    criar_concurso_candidato(concurso_uuid, "GERAL", True, uuid4())
    criar_concurso_candidato(concurso_uuid, "GERAL", False, None)
    resp = api_client.post(
        url,
        {"concurso_uuid": str(concurso_uuid), "filtros": []},
        format="json",
    )
    assert resp.status_code == 200, resp.content
    data = resp.json()
    assert data["convocados"] == {"total": 1, "geral": 1, "pcd": 0, "nna": 0}
    assert data["nao-convocados"] == {
        "total": 1,
        "geral": 1,
        "pcd": 0,
        "nna": 0,
    }
    assert set(data.keys()) == {"habilitados", "convocados", "nao-convocados"}


def test_extracao_dados_sem_concurso_agrega_todos(api_client):
    """Testa agregação de todos os concursos sem filtro de concurso."""
    url = reverse("habilitados-extracao-dados")
    concurso_a = uuid4()
    concurso_b = uuid4()
    criar_concurso_candidato(concurso_a, "GERAL", True, uuid4())
    criar_concurso_candidato(concurso_a, "PCD", False, None)
    criar_concurso_candidato(concurso_b, "GERAL", True, uuid4())
    resp = api_client.post(url, {}, format="json")
    assert resp.status_code == 200, resp.content
    data = resp.json()
    assert data["habilitados"] == {"total": 3, "geral": 2, "pcd": 1, "nna": 0}
    assert data["convocados"] == {"total": 2, "geral": 2, "pcd": 0, "nna": 0}
    assert data["nao-convocados"] == {
        "total": 1,
        "geral": 0,
        "pcd": 1,
        "nna": 0,
    }
    assert set(data.keys()) == {"habilitados", "convocados", "nao-convocados"}


def test_extracao_dados_sem_concurso_agrega_todos_os_concursos(api_client):
    """Testa agregação dos concursos quando nenhum filtro é informado."""
    url = reverse("habilitados-extracao-dados")
    concurso_a = uuid4()
    concurso_b = uuid4()
    criar_concurso_candidato(concurso_a, "GERAL", True, uuid4())
    criar_concurso_candidato(concurso_a, "PCD", True, uuid4())
    criar_concurso_candidato(concurso_a, "GERAL", True, uuid4())
    criar_concurso_candidato(concurso_a, "NNA", False, None)
    criar_concurso_candidato(concurso_b, "GERAL", True, uuid4())
    criar_concurso_candidato(concurso_b, "PCD", True, uuid4())
    criar_concurso_candidato(concurso_b, "GERAL", False, None)
    resp = api_client.post(url, {}, format="json")
    assert resp.status_code == 200, resp.content
    data = resp.json()
    assert data["habilitados"] == {"total": 7, "geral": 4, "pcd": 2, "nna": 1}
    assert data["convocados"] == {"total": 5, "geral": 3, "pcd": 2, "nna": 0}
    assert data["nao-convocados"] == {
        "total": 2,
        "geral": 1,
        "pcd": 0,
        "nna": 1,
    }
    assert set(data.keys()) == {"habilitados", "convocados", "nao-convocados"}
