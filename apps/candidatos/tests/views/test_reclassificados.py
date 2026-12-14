"""Testes unitários para o ViewSet de candidatos reclassificados (GET.

/reclassificados/).
"""

from uuid import uuid4

import pytest
from candidatos.models import (
    Candidato,
    ConcursoCandidato,
    ConcursoCandidatoReclassificacao,
)
from candidatos.service.reclassificacao_service import ReclassificacaoService
from django.urls import reverse
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client():
    """Cliente HTTP para requisições de teste."""
    from django.contrib.auth.models import User

    client = APIClient()
    client.force_authenticate(user=User(username="testuser"))
    return client


def _criar_candidato(nome, cpf, email=None):
    """Cria candidato de exemplo no banco."""
    if email is None:
        email = f"user-{uuid4().hex[:8]}@example.com"
    return Candidato.objects.create(
        nome=nome,
        cpf=cpf,
        email=email,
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


@pytest.fixture
def concurso_uuid():
    """UUID de concurso usado nos testes."""
    return uuid4()


class TestReclassificadosViewSetList:
    """Testes para GET /reclassificados/ (list)."""

    def test_list_sem_concurso_uuid_retorna_400(self, api_client):
        """Verifica list sem concurso uuid retorna 400."""
        url = reverse("reclassificados-list")
        resp = api_client.get(url, {"processo_uuid": str(uuid4())})
        assert resp.status_code == 400
        assert "concurso_uuid" in (resp.data.get("detail") or "").lower()

    def test_list_sem_processo_uuid_retorna_400(self, api_client):
        """Verifica list sem processo uuid retorna 400."""
        url = reverse("reclassificados-list")
        resp = api_client.get(url, {"concurso_uuid": str(uuid4())})
        assert resp.status_code == 400
        assert "processo_uuid" in (resp.data.get("detail") or "").lower()

    def test_list_sem_params_retorna_400(self, api_client):
        """Verifica list sem params retorna 400."""
        url = reverse("reclassificados-list")
        resp = api_client.get(url)
        assert resp.status_code == 400

    def test_list_concurso_sem_candidatos_retorna_listas_vazias(
        self, api_client
    ):
        """Verifica list concurso sem candidatos retorna listas vazias."""
        url = reverse("reclassificados-list")
        resp = api_client.get(
            url, {"concurso_uuid": str(uuid4()), "processo_uuid": str(uuid4())}
        )
        assert resp.status_code == 200
        assert resp.data["nna"] == []
        assert resp.data["pcd"] == []

    def test_list_com_reclassificados_nna_e_pcd_retorna_agrupados(
        self, api_client, concurso_uuid
    ):
        """Verifica list com reclassificados nna e pcd retorna agrupados."""
        processo_uuid = uuid4()
        c_nna = _criar_candidato("NNA Reclass", "111.111.111-11")
        cc_nna = ConcursoCandidato.objects.create(
            candidato=c_nna,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="001",
            classificacao=5,
            classificacao_nna=1,
            classificacao_pcd=None,
            categoria_efetiva="GERAL",
            eliminado=False,
        )
        ReclassificacaoService.aplicar_reclassificacao(
            candidato_uuid=str(cc_nna.uuid),
            desclassificar_de="NNA",
            motivo="",
            executado_por="",
        )
        ConcursoCandidatoReclassificacao.objects.filter(
            concurso_candidato=cc_nna
        ).update(processo_uuid=processo_uuid)
        c_pcd = _criar_candidato("PCD Reclass", "222.222.222-22")
        cc_pcd = ConcursoCandidato.objects.create(
            candidato=c_pcd,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="002",
            classificacao=10,
            classificacao_nna=None,
            classificacao_pcd=1,
            categoria_efetiva="GERAL",
            eliminado=False,
        )
        ReclassificacaoService.aplicar_reclassificacao(
            candidato_uuid=str(cc_pcd.uuid),
            desclassificar_de="PCD",
            motivo="",
            executado_por="",
        )
        ConcursoCandidatoReclassificacao.objects.filter(
            concurso_candidato=cc_pcd
        ).update(processo_uuid=processo_uuid)
        url = reverse("reclassificados-list")
        resp = api_client.get(
            url,
            {
                "concurso_uuid": str(concurso_uuid),
                "processo_uuid": str(processo_uuid),
            },
        )
        assert resp.status_code == 200
        assert "nna" in resp.data
        assert "pcd" in resp.data
        assert len(resp.data["nna"]) == 1
        assert len(resp.data["pcd"]) == 1
        assert resp.data["nna"][0]["candidato"]["nome"] == "NNA Reclass"
        assert resp.data["pcd"][0]["candidato"]["nome"] == "PCD Reclass"

    def test_list_nao_retorna_eliminados(self, api_client, concurso_uuid):
        """Verifica list nao retorna eliminados."""
        processo_uuid = uuid4()
        c = _criar_candidato("Eliminado", "333.333.333-33")
        cc = ConcursoCandidato.objects.create(
            candidato=c,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="003",
            classificacao=1,
            classificacao_nna=1,
            classificacao_pcd=None,
            categoria_efetiva="GERAL",
            eliminado=True,
        )
        ConcursoCandidatoReclassificacao.objects.create(
            concurso_candidato=cc,
            desclassificado_de="NNA",
            processo_uuid=processo_uuid,
        )
        url = reverse("reclassificados-list")
        resp = api_client.get(
            url,
            {
                "concurso_uuid": str(concurso_uuid),
                "processo_uuid": str(processo_uuid),
            },
        )
        assert resp.status_code == 200
        assert len(resp.data["nna"]) == 0
        assert len(resp.data["pcd"]) == 0
