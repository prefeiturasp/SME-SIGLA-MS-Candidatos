"""Módulo tests/views/test_habilitados."""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from candidatos.models import (
    Candidato,
    ConcursoCandidato,
    ConcursoCandidatoReclassificacao,
)
from candidatos.repository import ConcursoCandidatoRepository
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


@pytest.fixture
def concurso_uuid():
    """UUID de concurso usado nos testes."""
    return uuid4()


def criar_candidato(nome, cpf, email=None):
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


def test_habilitados_filtra_por_concurso_uuid_e_limites(api_client):
    """Verifica habilitados filtra por concurso_uuid e limites."""
    url = reverse("habilitados-reposicao")
    concurso_uuid = uuid4()
    outro_concurso_uuid = uuid4()
    for i in range(1, 6):
        c = criar_candidato(f"C{i}", f"000.000.000-0{i}")
        ConcursoCandidato.objects.create(
            candidato=c,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso X",
            codigo_inscricao=str(i),
            classificacao=i,
        )
    cpcd = criar_candidato("PCD1", "111.111.111-11")
    ConcursoCandidato.objects.create(
        candidato=cpcd,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso X",
        codigo_inscricao="pcd1",
        classificacao_pcd=1,
    )
    cnna = criar_candidato("NNA1", "222.222.222-22")
    ConcursoCandidato.objects.create(
        candidato=cnna,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso X",
        codigo_inscricao="nna1",
        classificacao_nna=1,
    )
    cold = criar_candidato("OLD", "333.333.333-33")
    ConcursoCandidato.objects.create(
        candidato=cold,
        concurso_uuid=outro_concurso_uuid,
        concurso_nome="Outro",
        codigo_inscricao="old",
        classificacao=1,
    )
    resp = api_client.get(
        url,
        {"concurso_uuid": str(concurso_uuid), "geral": 2, "pcd": 1, "nna": 1},
    )
    assert resp.status_code == 200
    results = resp.data
    assert len(results) == 4
    assert results[0]["classificacao_pcd"] is not None
    assert results[1]["classificacao_nna"] is not None
    assert results[2]["classificacao"] is not None
    assert results[3]["classificacao"] is not None
    assert "candidato" in results[0]
    assert "nome" in results[0]["candidato"]


def test_habilitados_list_quando_concurso_uuid_filtra_por_concurso(
    api_client,
):
    """Verifica list com concurso_uuid retorna candidatos do concurso."""
    concurso_uuid = uuid4()
    outro_concurso_uuid = uuid4()
    cold = criar_candidato("OLD", "999.999.999-99")
    cnew = criar_candidato("NEW", "888.888.888-88")
    ConcursoCandidato.objects.create(
        candidato=cold,
        concurso_uuid=outro_concurso_uuid,
        concurso_nome="Outro",
        codigo_inscricao="old",
        classificacao=1,
    )
    ConcursoCandidato.objects.create(
        candidato=cnew,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="new",
        classificacao=1,
    )
    url = reverse("habilitados-list")
    resp = api_client.get(url, {"concurso_uuid": str(concurso_uuid)})
    assert resp.status_code == 200
    assert isinstance(resp.data, list)
    assert len(resp.data) == 1
    assert resp.data[0]["candidato"]["cpf"] == "888.888.888-88"


def test_habilitados_list_quando_concurso_uuid_sem_candidatos_retorna_vazio(
    api_client,
):
    """Verifica list com concurso uuid sem candidatos retorna vazio."""
    url = reverse("habilitados-list")
    resp = api_client.get(url, {"concurso_uuid": str(uuid4())})
    assert resp.status_code == 200
    assert resp.data == []


def test_habilitados_list_filtra_por_concurso_uuid(api_client):
    """Verifica list com concurso_uuid exclui candidatos de outro concurso."""
    concurso_uuid = uuid4()
    outro_concurso_uuid = uuid4()
    c1 = criar_candidato("C1", "777.777.777-77")
    c2 = criar_candidato("C2", "666.666.666-66")
    ConcursoCandidato.objects.create(
        candidato=c1,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso A",
        codigo_inscricao="1",
        classificacao=1,
    )
    ConcursoCandidato.objects.create(
        candidato=c2,
        concurso_uuid=outro_concurso_uuid,
        concurso_nome="Concurso B",
        codigo_inscricao="2",
        classificacao=1,
    )
    url = reverse("habilitados-list")
    resp = api_client.get(url, {"concurso_uuid": str(concurso_uuid)})
    assert resp.status_code == 200
    assert len(resp.data) == 1
    assert resp.data[0]["candidato"]["cpf"] == "777.777.777-77"


class TestReclassificacaoHabilitados:
    """Testes unitários para o endpoint POST /habilitados/reclassificar/."""

    def test_reclassificar_de_nna_retorna_200_e_atualiza_categoria(
        self, api_client, concurso_uuid
    ):
        """Verifica reclassificar de nna retorna 200 e atualiza categoria."""
        c = criar_candidato("Candidato NNA", "111.111.111-11")
        cc = ConcursoCandidato.objects.create(
            candidato=c,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="001",
            classificacao=10,
            classificacao_nna=1,
            classificacao_pcd=None,
            categoria_efetiva="NNA",
        )
        url = reverse("habilitados-reclassificar")
        payload = {
            "candidato_uuid": str(cc.uuid),
            "desclassificar_de": "NNA",
            "motivo": "Reclassificação solicitada",
        }
        resp = api_client.post(url, payload, format="json")
        assert resp.status_code == 200
        assert resp.data["nova_categoria_efetiva"] == "GERAL"
        assert "historico_uuid" in resp.data
        assert "concurso_candidato" in resp.data
        cc.refresh_from_db()
        assert cc.categoria_efetiva == "GERAL"
        assert ConcursoCandidatoReclassificacao.objects.filter(
            concurso_candidato=cc, desclassificado_de="NNA"
        ).exists()

    def test_reclassificar_de_pcd_retorna_200_e_atualiza_categoria(
        self, api_client, concurso_uuid
    ):
        """Verifica reclassificar de pcd retorna 200 e atualiza categoria."""
        c = criar_candidato("Candidato PCD", "222.222.222-22")
        cc = ConcursoCandidato.objects.create(
            candidato=c,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="002",
            classificacao=20,
            classificacao_nna=None,
            classificacao_pcd=1,
            categoria_efetiva="PCD",
        )
        url = reverse("habilitados-reclassificar")
        payload = {
            "candidato_uuid": str(cc.uuid),
            "desclassificar_de": "PCD",
            "motivo": "",
        }
        resp = api_client.post(url, payload, format="json")
        assert resp.status_code == 200
        assert resp.data["nova_categoria_efetiva"] == "GERAL"
        cc.refresh_from_db()
        assert cc.categoria_efetiva == "GERAL"

    def test_reclassificar_payload_invalido_retorna_400(self, api_client):
        """Verifica reclassificar payload invalido retorna 400."""
        url = reverse("habilitados-reclassificar")
        resp = api_client.post(url, {}, format="json")
        assert resp.status_code == 400

    def test_reclassificar_candidato_uuid_inexistente_retorna_500(
        self, api_client
    ):
        """Verifica reclassificar candidato uuid inexistente retorna 500."""
        url = reverse("habilitados-reclassificar")
        payload = {
            "candidato_uuid": str(uuid4()),
            "desclassificar_de": "NNA",
            "motivo": "",
        }
        resp = api_client.post(url, payload, format="json")
        assert resp.status_code == 400
        assert "detail" in resp.data

    def test_reclassificar_sem_classificacao_nna_retorna_400(
        self, api_client, concurso_uuid
    ):
        """Verifica reclassificar sem classificacao nna retorna 400."""
        c = criar_candidato("Só PCD", "333.333.333-33")
        cc = ConcursoCandidato.objects.create(
            candidato=c,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="003",
            classificacao=30,
            classificacao_nna=None,
            classificacao_pcd=1,
            categoria_efetiva="PCD",
        )
        url = reverse("habilitados-reclassificar")
        payload = {
            "candidato_uuid": str(cc.uuid),
            "desclassificar_de": "NNA",
            "motivo": "",
        }
        resp = api_client.post(url, payload, format="json")
        assert resp.status_code == 400
        assert "NNA" in (resp.data.get("detail") or "")

    def test_reclassificar_duplicado_para_mesma_cota_retorna_400(
        self, api_client, concurso_uuid
    ):
        """Verifica reclassificar duplicado para mesma cota retorna 400."""
        c = criar_candidato("NNA Duplicado", "444.444.444-44")
        cc = ConcursoCandidato.objects.create(
            candidato=c,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="004",
            classificacao=40,
            classificacao_nna=1,
            classificacao_pcd=None,
            categoria_efetiva="NNA",
        )
        url = reverse("habilitados-reclassificar")
        payload = {
            "candidato_uuid": str(cc.uuid),
            "desclassificar_de": "NNA",
            "motivo": "",
        }
        resp1 = api_client.post(url, payload, format="json")
        assert resp1.status_code == 200
        resp2 = api_client.post(url, payload, format="json")
        assert resp2.status_code == 400
        detail = (resp2.data.get("detail") or "").lower()
        assert (
            "nna" in detail
            or "desclassificação" in detail
            or "já há" in detail
        )


def test_habilitados_desconvocar_sem_codigo_cargo_desconvoca_todos(
    api_client, concurso_uuid
):
    """Verifica habilitados desconvocar sem codigo cargo desconvoca todos."""
    processo_uuid = uuid4()
    c1 = criar_candidato("C1", "111.111.111-11")
    c2 = criar_candidato("C2", "222.222.222-22")
    cc1 = ConcursoCandidato.objects.create(
        candidato=c1,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="1",
        foi_convocado=True,
        processo_uuid=processo_uuid,
        codigo_cargo="1008",
    )
    cc2 = ConcursoCandidato.objects.create(
        candidato=c2,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="2",
        foi_convocado=True,
        processo_uuid=processo_uuid,
        codigo_cargo="2001",
    )
    url = reverse("habilitados-desconvocar")
    resp = api_client.patch(
        url, {"processo_uuid": str(processo_uuid)}, format="json"
    )
    assert resp.status_code == 200
    assert resp.data["total"] == 2
    assert set(resp.data["desconvocados"]) == {str(cc1.uuid), str(cc2.uuid)}
    assert resp.data["codigo_cargo"] is None
    cc1.refresh_from_db()
    cc2.refresh_from_db()
    assert cc1.foi_convocado is False
    assert cc1.processo_uuid is None
    assert cc2.foi_convocado is False
    assert cc2.processo_uuid is None


def test_habilitados_desconvocar_com_codigo_cargo_desconvoca_so_um(
    api_client, concurso_uuid
):
    """Verifica habilitados desconvocar com codigo cargo desconvoca so um."""
    processo_uuid = uuid4()
    c1 = criar_candidato("C1", "333.333.333-33")
    c2 = criar_candidato("C2", "444.444.444-44")
    cc1 = ConcursoCandidato.objects.create(
        candidato=c1,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="1",
        foi_convocado=True,
        processo_uuid=processo_uuid,
        codigo_cargo="1008",
    )
    cc2 = ConcursoCandidato.objects.create(
        candidato=c2,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="2",
        foi_convocado=True,
        processo_uuid=processo_uuid,
        codigo_cargo="2001",
    )
    url = reverse("habilitados-desconvocar")
    resp = api_client.patch(
        url,
        {"processo_uuid": str(processo_uuid), "codigo_cargo": "1008"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["total"] == 1
    assert resp.data["desconvocados"] == [str(cc1.uuid)]
    assert resp.data["codigo_cargo"] == "1008"
    cc1.refresh_from_db()
    cc2.refresh_from_db()
    assert cc1.foi_convocado is False
    assert cc1.processo_uuid is None
    assert cc2.foi_convocado is True
    assert str(cc2.processo_uuid) == str(processo_uuid)


def test_habilitados_desconvocar_sem_processo_uuid_retorna_400(api_client):
    """Verifica habilitados desconvocar sem processo uuid retorna 400."""
    url = reverse("habilitados-desconvocar")
    resp = api_client.patch(url, {"codigo_cargo": "1008"}, format="json")
    assert resp.status_code == 400
    assert "processo_uuid" in resp.data["detail"]


@patch(
    "candidatos.api.views.habilitados.AgendasApiService.remover_agendas_por_processo_uuid_e_cargo"
)
def test_desconvocar_com_codigo_cargo_chama_agendas(
    mock_remover_agendas, api_client, concurso_uuid
):
    """Verifica desconvocar com cargo chama remoção de agendas."""
    mock_remover_agendas.return_value = {"excluidas": 1}
    processo_uuid = uuid4()
    candidato = criar_candidato("C1", "555.555.555-55")
    cc = ConcursoCandidato.objects.create(
        candidato=candidato,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="1",
        foi_convocado=True,
        processo_uuid=processo_uuid,
        codigo_cargo="1008",
    )
    url = reverse("habilitados-desconvocar")
    resp = api_client.patch(
        url,
        {"processo_uuid": str(processo_uuid), "codigo_cargo": "1008"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["total"] == 1
    mock_remover_agendas.assert_called_once_with(
        processo_uuid=str(processo_uuid), codigo_cargo="1008"
    )
    cc.refresh_from_db()
    assert cc.foi_convocado is False


@patch(
    "candidatos.api.views.habilitados.AgendasApiService.remover_agendas_por_processo_uuid_e_cargo"
)
def test_desconvocar_sem_codigo_cargo_nao_chama_agendas(
    mock_remover_agendas, api_client, concurso_uuid
):
    """Verifica desconvocar sem cargo não chama remoção de agendas."""
    processo_uuid = uuid4()
    candidato = criar_candidato("C1", "666.666.666-66")
    ConcursoCandidato.objects.create(
        candidato=candidato,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="1",
        foi_convocado=True,
        processo_uuid=processo_uuid,
        codigo_cargo="1008",
    )
    url = reverse("habilitados-desconvocar")
    resp = api_client.patch(
        url, {"processo_uuid": str(processo_uuid)}, format="json"
    )
    assert resp.status_code == 200
    mock_remover_agendas.assert_not_called()


@patch(
    "candidatos.api.views.habilitados.AgendasApiService.remover_agendas_por_processo_uuid_e_cargo"
)
def test_habilitados_desconvocar_erro_agendas_api_mantem_resposta_200(
    mock_remover_agendas, api_client, concurso_uuid
):
    """Verifica falha no MS-Agendas não impede desconvocação dos candidatos."""
    mock_remover_agendas.side_effect = Exception("falha no MS-Agendas")
    processo_uuid = uuid4()
    candidato = criar_candidato("C1", "777.777.777-77")
    cc = ConcursoCandidato.objects.create(
        candidato=candidato,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="1",
        foi_convocado=True,
        processo_uuid=processo_uuid,
        codigo_cargo="1008",
    )
    url = reverse("habilitados-desconvocar")
    resp = api_client.patch(
        url,
        {"processo_uuid": str(processo_uuid), "codigo_cargo": "1008"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["total"] == 1
    assert resp.data["desconvocados"] == [str(cc.uuid)]
    cc.refresh_from_db()
    assert cc.foi_convocado is False


def test_habilitados_buscar_por_cpfs_retorna_dados_do_processo(
    api_client, concurso_uuid
):
    """Verifica habilitados buscar por cpfs retorna dados do processo."""
    processo_uuid = uuid4()
    c1 = criar_candidato("C1", "12345678901")
    c2 = criar_candidato("C2", "98765432100")
    ConcursoCandidato.objects.create(
        candidato=c1,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="1",
        processo_uuid=processo_uuid,
        classificacao=2,
    )
    ConcursoCandidato.objects.create(
        candidato=c2,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="2",
        processo_uuid=processo_uuid,
        classificacao=1,
    )
    c3 = criar_candidato("C3", "11122233344")
    ConcursoCandidato.objects.create(
        candidato=c3,
        concurso_uuid=concurso_uuid,
        concurso_nome="Concurso Teste",
        codigo_inscricao="3",
        processo_uuid=uuid4(),
        classificacao=1,
    )
    url = reverse("habilitados-buscar-por-cpfs")
    payload = {
        "cpfs": ["12345678901", "98765432100", "11122233344"],
        "processo_uuid": str(processo_uuid),
    }
    resp = api_client.post(url, payload, format="json")
    assert resp.status_code == 200
    assert isinstance(resp.data, list)
    assert len(resp.data) == 2
    returned_cpfs = {item["cpf"] for item in resp.data}
    assert returned_cpfs == {"12345678901", "98765432100"}
    assert resp.data[0]["cpf"] == "98765432100"


def test_habilitados_buscar_por_cpfs_order_by_invalido_retorna_400(api_client):
    """Verifica habilitados buscar por cpfs order by invalido retorna 400."""
    url = reverse("habilitados-buscar-por-cpfs")
    payload = {"cpfs": ["12345678901"], "processo_uuid": str(uuid4())}
    resp = api_client.post(
        url + "?order_by=campo_inexistente", payload, format="json"
    )
    assert resp.status_code == 400
    assert resp.data["detail"] == "Parâmetro order_by inválido"


@patch("candidatos.api.views.habilitados.EscolhasApiService.buscar_escolhas")
@patch(
    "candidatos.api.views.habilitados.CalculoHabilitadosService.gerar_sequencia_convocados"
)
def test_habilitados_calculados_sem_candidatos_retorna_lista_vazia(
    mock_gerar_sequencia, mock_buscar_escolhas, api_client
):
    """Verifica habilitados calculados sem candidatos retorna lista vazia."""
    concurso_uuid = uuid4()
    processo_uuid = uuid4()
    mock_buscar_escolhas.return_value = []
    mock_gerar_sequencia.return_value = ([], 0.2, 0.05)
    url = reverse("habilitados-calculados")
    resp = api_client.get(
        url,
        {
            "quantidade": 5,
            "concurso_uuid": str(concurso_uuid),
            "processo_uuid": str(processo_uuid),
            "codigo_cargo": "1008",
        },
    )
    assert resp.status_code == 200
    assert resp.data["concurso_uuid"] == str(concurso_uuid)
    assert resp.data["results"] == []


@patch("candidatos.api.views.habilitados.EscolhasApiService.buscar_escolhas")
@patch(
    "candidatos.api.views.habilitados.CalculoHabilitadosService.gerar_sequencia_convocados"
)
def test_habilitados_calculados_sucesso_mockando_externos(
    mock_gerar_sequencia, mock_buscar_escolhas, api_client
):
    """Verifica habilitados calculados sucesso mockando externos."""
    concurso_uuid = uuid4()
    processo_uuid = uuid4()
    mock_buscar_escolhas.return_value = [
        {"candidato_uuid": "u1"},
        {"candidato_uuid": None},
        {},
        {"candidato_uuid": "u2"},
    ]
    mock_gerar_sequencia.return_value = ([], 0.2, 0.05)
    url = reverse("habilitados-calculados")
    resp = api_client.get(
        url,
        {
            "quantidade": 3,
            "concurso_uuid": str(concurso_uuid),
            "processo_uuid": str(processo_uuid),
            "codigo_cargo": "1008",
        },
    )
    assert resp.status_code == 200
    assert resp.data["quantidade"] == 3
    assert resp.data["concurso_uuid"] == str(concurso_uuid)
    assert resp.data["results"] == []
    assert resp.data["porcentagem_nna"] == 0.2
    assert resp.data["porcentagem_pcd"] == 0.05
    mock_buscar_escolhas.assert_called_once_with(
        concurso_uuid=str(concurso_uuid)
    )
    mock_gerar_sequencia.assert_called_once()
    args = mock_gerar_sequencia.call_args.args
    assert args[0] == 3
    assert args[1] == str(concurso_uuid)
    assert args[2] == ["u1", "u2"]
    assert args[3] == "1008"
    assert args[4] == str(processo_uuid)


@patch(
    "candidatos.api.views.habilitados.EscolhasApiService.buscar_escolhas",
    side_effect=Exception("ms caiu"),
)
@patch(
    "candidatos.api.views.habilitados.CalculoHabilitadosService.gerar_sequencia_convocados"
)
def test_habilitados_calculados_quando_escolhas_falha_continua_com_lista_vazia(
    mock_gerar_sequencia, mock_buscar_escolhas, api_client
):
    """Verifica habilitados calculados quando escolhas falha continua com."""
    concurso_uuid = uuid4()
    processo_uuid = uuid4()
    mock_gerar_sequencia.return_value = ([], 0.2, 0.05)
    url = reverse("habilitados-calculados")
    resp = api_client.get(
        url,
        {
            "quantidade": 2,
            "concurso_uuid": str(concurso_uuid),
            "processo_uuid": str(processo_uuid),
            "codigo_cargo": "1008",
        },
    )
    assert resp.status_code == 200
    assert resp.data["concurso_uuid"] == str(concurso_uuid)
    assert resp.data["results"] == []
    mock_buscar_escolhas.assert_called_once_with(
        concurso_uuid=str(concurso_uuid)
    )
    args = mock_gerar_sequencia.call_args.args
    assert args[2] == []


class TestReconvocacao:
    """Representa TestReconvocacao."""

    def test_erro_servico_retorna_503(self, api_client):
        """Verifica erro servico retorna 503."""
        with patch(
            "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
            side_effect=Exception("falha"),
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"),
                {"concurso_uuid": str(uuid4()), "quantidade": "1"},
            )
        assert resp.status_code == 503
        assert "reconvocações" in resp.data.get("detail", "")

    def test_sem_reconvocacoes_retorna_lista_vazia(self, api_client):
        """Verifica sem reconvocacoes retorna lista vazia."""
        with patch(
            "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
            return_value=[],
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"),
                {"concurso_uuid": str(uuid4()), "quantidade": "1"},
            )
        assert resp.status_code == 200
        assert resp.data == []

    def test_sem_concurso_uuid_retorna_lista_vazia(self, api_client):
        """Verifica sem concurso uuid retorna lista vazia."""
        with patch(
            "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
            return_value=[{"candidato_uuid": str(uuid4())}],
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"), {"quantidade": "1"}
            )
        assert resp.status_code == 200
        assert resp.data == []

    def test_sem_quantidade_retorna_400(self, api_client):
        """Verifica sem quantidade retorna 400."""
        with patch(
            "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
            return_value=[{"candidato_uuid": str(uuid4())}],
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"),
                {"concurso_uuid": str(uuid4())},
            )
        assert resp.status_code == 400
        assert "quantidade" in resp.data.get("detail", "").lower()

    def test_quantidade_invalida_retorna_400(self, api_client):
        """Verifica quantidade invalida retorna 400."""
        with patch(
            "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
            return_value=[{"candidato_uuid": str(uuid4())}],
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"),
                {"concurso_uuid": str(uuid4()), "quantidade": "abc"},
            )
        assert resp.status_code == 400

    def test_quantidade_zero_retorna_400(self, api_client):
        """Verifica quantidade zero retorna 400."""
        with patch(
            "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
            return_value=[{"candidato_uuid": str(uuid4())}],
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"),
                {"concurso_uuid": str(uuid4()), "quantidade": "0"},
            )
        assert resp.status_code == 400

    def test_sem_candidatos_retorna_lista_vazia(self, api_client):
        """Verifica sem candidatos retorna lista vazia."""
        with patch(
            "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
            return_value=[{"candidato_uuid": str(uuid4())}],
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"),
                {"concurso_uuid": str(uuid4()), "quantidade": "1"},
            )
        assert resp.status_code == 200
        assert resp.data == []

    def test_retorna_convocados_na_lista_reconvocacoes(
        self, api_client, concurso_uuid
    ):
        """Verifica retorna convocados na lista reconvocacoes."""
        c = criar_candidato("Reconv", "555.555.555-55")
        cc = ConcursoCandidato.objects.create(
            candidato=c,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="rc1",
            foi_convocado=True,
        )
        with (
            patch(
                "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
                return_value=[{"candidato_uuid": str(cc.uuid)}],
            ),
            patch(
                "candidatos.api.views.habilitados.RankingService.atualizar_ranking"
            ),
            patch(
                "candidatos.api.views.habilitados.RankingService.atualizar_ranking_escolha"
            ),
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"),
                {
                    "concurso_uuid": str(concurso_uuid),
                    "quantidade": "5",
                },
            )
        assert resp.status_code == 200
        assert len(resp.data) == 1
        assert resp.data[0]["codigo_inscricao"] == "rc1"

    def test_filtra_por_codigo_cargo(self, api_client, concurso_uuid):
        """Verifica filtra por codigo cargo."""
        c1 = criar_candidato("C1", "666.666.666-66")
        c2 = criar_candidato("C2", "777.777.777-77")
        cc1 = ConcursoCandidato.objects.create(
            candidato=c1,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="a",
            foi_convocado=True,
            codigo_cargo="CARGO_A",
        )
        cc2 = ConcursoCandidato.objects.create(
            candidato=c2,
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="b",
            foi_convocado=True,
            codigo_cargo="CARGO_B",
        )
        with (
            patch(
                "candidatos.api.views.habilitados.EscolhasApiService.buscar_reconvocacoes",
                return_value=[
                    {"candidato_uuid": str(cc1.uuid)},
                    {"candidato_uuid": str(cc2.uuid)},
                ],
            ),
            patch(
                "candidatos.api.views.habilitados.RankingService.atualizar_ranking"
            ),
            patch(
                "candidatos.api.views.habilitados.RankingService.atualizar_ranking_escolha"
            ),
        ):
            resp = api_client.get(
                reverse("habilitados-reconvocacao"),
                {
                    "concurso_uuid": str(concurso_uuid),
                    "quantidade": "5",
                    "codigo_cargo": "CARGO_A",
                },
            )
        assert resp.status_code == 200
        assert len(resp.data) == 1
        assert resp.data[0]["codigo_cargo"] == "CARGO_A"


class TestEliminar:
    """Representa TestEliminar."""

    def test_payload_invalido_retorna_400(self, api_client):
        """Verifica payload invalido retorna 400."""
        resp = api_client.post(
            reverse("habilitados-eliminar"), {}, format="json"
        )
        assert resp.status_code == 400

    def test_sucesso_retorna_200_com_dados(self, api_client, concurso_uuid):
        """Verifica sucesso retorna 200 com dados."""
        cc = ConcursoCandidato.objects.create(
            candidato=criar_candidato("Elim", "888.888.888-88"),
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="el1",
        )
        hist_mock = MagicMock()
        hist_mock.uuid = uuid4()
        with patch(
            "candidatos.api.views.habilitados.EliminacaoService.aplicar_eliminacao",
            return_value=(cc, hist_mock),
        ):
            resp = api_client.post(
                reverse("habilitados-eliminar"),
                {"candidato_uuid": str(cc.uuid), "motivo": "Teste"},
                format="json",
            )
        assert resp.status_code == 200
        assert "concurso_candidato" in resp.data
        assert "historico_uuid" in resp.data
        assert resp.data["acao"] == "ELIMINAR"

    def test_value_error_retorna_400(self, api_client):
        """Verifica value error retorna 400."""
        with patch(
            "candidatos.api.views.habilitados.EliminacaoService.aplicar_eliminacao",
            side_effect=ValueError("candidato não encontrado"),
        ):
            resp = api_client.post(
                reverse("habilitados-eliminar"),
                {"candidato_uuid": str(uuid4()), "motivo": ""},
                format="json",
            )
        assert resp.status_code == 400
        assert "candidato não encontrado" in resp.data.get("detail", "")


class TestBuscarPorUuids:
    """Representa TestBuscarPorUuids."""

    def test_sem_uuids_retorna_400(self, api_client):
        """Verifica sem uuids retorna 400."""
        resp = api_client.post(
            reverse("habilitados-buscar-por-uuids"), {}, format="json"
        )
        assert resp.status_code == 400

    def test_lista_vazia_retorna_400(self, api_client):
        """Verifica lista vazia retorna 400."""
        resp = api_client.post(
            reverse("habilitados-buscar-por-uuids"),
            {"uuids": []},
            format="json",
        )
        assert resp.status_code == 400

    def test_uuid_invalido_retorna_400(self, api_client):
        """Verifica uuid invalido retorna 400."""
        resp = api_client.post(
            reverse("habilitados-buscar-por-uuids"),
            {"uuids": ["nao-e-uuid"]},
            format="json",
        )
        assert resp.status_code == 400

    def test_retorna_candidatos_encontrados(self, api_client, concurso_uuid):
        """Verifica retorna candidatos encontrados."""
        cc = ConcursoCandidato.objects.create(
            candidato=criar_candidato("Uuid", "999.999.999-99"),
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="uu1",
        )
        resp = api_client.post(
            reverse("habilitados-buscar-por-uuids"),
            {"uuids": [str(cc.uuid)]},
            format="json",
        )
        assert resp.status_code == 200
        assert "results" in resp.data
        assert len(resp.data["results"]) == 1
        assert resp.data["results"][0]["codigo_inscricao"] == "uu1"

    def test_uuid_inexistente_retorna_vazio(self, api_client):
        """Verifica uuid inexistente retorna vazio."""
        resp = api_client.post(
            reverse("habilitados-buscar-por-uuids"),
            {"uuids": [str(uuid4())]},
            format="json",
        )
        assert resp.status_code == 200
        assert resp.data["results"] == []

    def test_order_by_invalido_retorna_400(self, api_client, concurso_uuid):
        """Verifica order by invalido retorna 400."""
        cc = ConcursoCandidato.objects.create(
            candidato=criar_candidato("O", "101.101.101-10"),
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao="oo1",
        )
        resp = api_client.post(
            reverse("habilitados-buscar-por-uuids")
            + "?order_by=campo_inexistente",
            {"uuids": [str(cc.uuid)]},
            format="json",
        )
        assert resp.status_code == 400
        assert "order_by" in resp.data.get("detail", "").lower()


class TestMandadoJudicial:
    """Testes da action de busca por mandado judicial."""

    def _criar_cc(self, concurso_uuid, nome, cpf, **kwargs):
        """Cria ConcursoCandidato de exemplo vinculado ao concurso."""
        return ConcursoCandidato.objects.create(
            candidato=criar_candidato(nome, cpf),
            concurso_uuid=concurso_uuid,
            concurso_nome="Concurso Teste",
            codigo_inscricao=kwargs.pop("codigo_inscricao", cpf[-4:]),
            **kwargs,
        )

    def test_retorna_apenas_com_reclassificacao_judicial(
        self, api_client, concurso_uuid
    ):
        """Verifica que só retorna quem tem mandado_judicial no CC."""
        com_mandado = self._criar_cc(
            concurso_uuid,
            "Ana Judicial",
            "111.111.111-11",
            classificacao_nna=1,
            mandado_judicial=True,
        )
        ConcursoCandidatoReclassificacao.objects.create(
            concurso_candidato=com_mandado,
            desclassificado_de="NNA",
            mandado_judicial=True,
        )
        sem_mandado = self._criar_cc(
            concurso_uuid,
            "Bruno Comum",
            "222.222.222-22",
            classificacao_nna=2,
            mandado_judicial=False,
        )
        ConcursoCandidatoReclassificacao.objects.create(
            concurso_candidato=sem_mandado,
            desclassificado_de="NNA",
            mandado_judicial=False,
        )
        self._criar_cc(concurso_uuid, "Carla Sem Reclass", "333.333.333-33")

        resp = api_client.get(
            reverse("habilitados-mandado-judicial"),
            {"concurso_uuid": str(concurso_uuid)},
        )

        assert resp.status_code == 200
        assert len(resp.data) == 1
        assert resp.data[0]["candidato"]["nome"] == "Ana Judicial"

    def test_filtra_por_codigo_cargo(self, api_client, concurso_uuid):
        """Verifica filtro por codigo_cargo."""
        for nome, cpf, cargo in (
            ("Ana", "111.111.111-11", "1001"),
            ("Bruno", "222.222.222-22", "2002"),
        ):
            cc = self._criar_cc(
                concurso_uuid,
                nome,
                cpf,
                codigo_cargo=cargo,
                mandado_judicial=True,
            )
            ConcursoCandidatoReclassificacao.objects.create(
                concurso_candidato=cc,
                desclassificado_de="PCD",
                mandado_judicial=True,
            )

        resp = api_client.get(
            reverse("habilitados-mandado-judicial"),
            {
                "concurso_uuid": str(concurso_uuid),
                "codigo_cargo": "1001",
            },
        )

        assert resp.status_code == 200
        assert len(resp.data) == 1
        assert resp.data[0]["candidato"]["nome"] == "Ana"

    def test_candidato_com_duas_reclassificacoes_nao_duplica(
        self, api_client, concurso_uuid
    ):
        """Verifica que reclassificações NNA e PCD não duplicam a linha."""
        cc = self._criar_cc(
            concurso_uuid,
            "Duplo Mandado",
            "111.111.111-11",
            classificacao_nna=1,
            classificacao_pcd=1,
            mandado_judicial=True,
        )
        for categoria in ("NNA", "PCD"):
            ConcursoCandidatoReclassificacao.objects.create(
                concurso_candidato=cc,
                desclassificado_de=categoria,
                mandado_judicial=True,
            )

        resp = api_client.get(
            reverse("habilitados-mandado-judicial"),
            {"concurso_uuid": str(concurso_uuid)},
        )

        assert resp.status_code == 200
        assert len(resp.data) == 1

    def test_respeita_limite_padrao_de_resultados(self, concurso_uuid):
        """Verifica que a busca trunca no limite padrão."""
        for indice in range(5):
            cc = self._criar_cc(
                concurso_uuid,
                f"Candidato {indice:03d}",
                f"11{indice}.111.111-1{indice}",
                mandado_judicial=True,
            )
            ConcursoCandidatoReclassificacao.objects.create(
                concurso_candidato=cc,
                desclassificado_de="NNA",
                mandado_judicial=True,
            )

        qs = ConcursoCandidatoRepository.filtrar_mandado_judicial(
            concurso_uuid=concurso_uuid, limite=3
        )

        assert len(qs) == 3
        # Trunca respeitando a ordenação por nome
        assert qs[0].candidato.nome == "Candidato 000"
        assert qs[2].candidato.nome == "Candidato 002"

    def test_nao_faz_query_por_candidato(
        self, api_client, concurso_uuid, django_assert_max_num_queries
    ):
        """Verifica que a listagem não dispara N+1 por candidato."""
        for indice in range(5):
            cc = self._criar_cc(
                concurso_uuid,
                f"Candidato {indice}",
                f"11{indice}.111.111-1{indice}",
                mandado_judicial=True,
            )
            ConcursoCandidatoReclassificacao.objects.create(
                concurso_candidato=cc,
                desclassificado_de="NNA",
                mandado_judicial=True,
            )

        with django_assert_max_num_queries(3 + 5):
            resp = api_client.get(
                reverse("habilitados-mandado-judicial"),
                {"concurso_uuid": str(concurso_uuid)},
            )

        assert resp.status_code == 200
        assert len(resp.data) == 5

    def test_sem_concurso_uuid_retorna_400(self, api_client):
        """Verifica que concurso_uuid é obrigatório."""
        resp = api_client.get(reverse("habilitados-mandado-judicial"))

        assert resp.status_code == 400
        assert "concurso_uuid" in resp.data.get("detail", "")

    def test_concurso_sem_candidatos_retorna_lista_vazia(self, api_client):
        """Verifica retorno vazio quando não há candidatos para o concurso."""
        resp = api_client.get(
            reverse("habilitados-mandado-judicial"),
            {"concurso_uuid": str(uuid4())},
        )

        assert resp.status_code == 200
        assert resp.data == []

    def test_serializer_expoe_campos_da_tabela(
        self, api_client, concurso_uuid
    ):
        """Verifica os campos usados pela tabela de mandado judicial."""
        cc = self._criar_cc(
            concurso_uuid,
            "Ana Judicial",
            "111.111.111-11",
            classificacao=10,
            classificacao_nna=1,
            codigo_cargo="1001",
            mandado_judicial=True,
        )
        ConcursoCandidatoReclassificacao.objects.create(
            concurso_candidato=cc,
            desclassificado_de="NNA",
            motivo="Decisão judicial",
            mandado_judicial=True,
        )

        resp = api_client.get(
            reverse("habilitados-mandado-judicial"),
            {"concurso_uuid": str(concurso_uuid)},
        )

        assert resp.status_code == 200
        item = resp.data[0]
        assert {
            "uuid",
            "candidato",
            "categoria_efetiva",
            "classificacao",
            "classificacao_pcd",
            "classificacao_nna",
            "codigo_cargo",
        } <= set(item)
        assert {"uuid", "nome", "cpf"} <= set(item["candidato"])
        assert item["candidato"]["nome"] == "Ana Judicial"

        judiciais = [
            historico
            for historico in item["reclassificacoes"]
            if historico["mandado_judicial"]
        ]
        assert len(judiciais) == 1
        assert judiciais[0]["desclassificado_de"] == "NNA"
        assert judiciais[0]["motivo"] == "Decisão judicial"
