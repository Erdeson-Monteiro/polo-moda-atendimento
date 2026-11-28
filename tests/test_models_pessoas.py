"""Testes de Pessoa, Cliente e Usuario (herança, polimorfismo, abstração, RF18, RNF03)."""

import unittest
from typing import ClassVar

from polo_moda.exceptions import ErroPermissaoNegada, ErroValidacao
from polo_moda.models import (
    Administrador,
    Atendente,
    Cliente,
    Gestor,
    IdentificavelMixin,
    Perfil,
    Pessoa,
    Usuario,
    criar_usuario,
)
from tests.fabricas import admin, atendente, gestor


class TestAbstracao(unittest.TestCase):
    def test_pessoa_e_usuario_sao_abstratas(self):
        with self.assertRaises(TypeError):
            Pessoa("Fulano")
        with self.assertRaises(TypeError):
            Usuario("Fulano", "fulano", "senha123")

    def test_hierarquia_de_heranca(self):
        for usuario in (admin(), atendente(), gestor()):
            with self.subTest(usuario=usuario):
                self.assertIsInstance(usuario, Usuario)
                self.assertIsInstance(usuario, Pessoa)
                self.assertIsInstance(usuario, IdentificavelMixin)
        self.assertIsInstance(Cliente("99988887777"), Pessoa)


class TestCliente(unittest.TestCase):
    def test_numero_e_normalizado(self):
        self.assertEqual(Cliente("+55 (99) 98888-7777").numero_whatsapp, "5599988887777")

    def test_numero_invalido(self):
        for numero in ("", "123", "1" * 14, None):
            with self.subTest(numero=numero), self.assertRaises(ErroValidacao):
                Cliente(numero)

    def test_nome_e_opcional(self):
        cliente = Cliente("99988887777")
        self.assertIsNone(cliente.nome)
        cliente.nome = "  João   Silva "
        self.assertEqual(cliente.nome, "João Silva")

    def test_numero_mascarado_rn09(self):
        self.assertEqual(Cliente("99988887777").numero_mascarado, "*******7777")

    def test_identificacao_polimorfica(self):
        self.assertEqual(str(Cliente("99988887777")), "*******7777")
        self.assertEqual(str(Cliente("99988887777", "João")), "João")
        self.assertEqual(str(admin()), "Ana Admin (Administrador)")

    def test_igualdade_pelo_numero(self):
        self.assertEqual(Cliente("(99) 98888-7777"), Cliente("99988887777", "Outro nome"))
        self.assertNotEqual(Cliente("99988887777"), Cliente("99988886666"))
        self.assertEqual(
            repr(Cliente("99988887777", "João")), "Cliente(numero_whatsapp='99988887777', nome='João')"
        )


class TestUsuario(unittest.TestCase):
    def test_senha_armazenada_com_hash(self):
        usuario = admin()
        self.assertNotIn("senha123", usuario.senha_hash)
        self.assertTrue(usuario.senha_hash.startswith("pbkdf2_sha256$"))
        self.assertTrue(usuario.verificar_senha("senha123"))
        self.assertFalse(usuario.verificar_senha("errada"))

    def test_hash_usa_sal_aleatorio(self):
        self.assertNotEqual(admin().senha_hash, admin().senha_hash)

    def test_senha_curta_e_rejeitada(self):
        with self.assertRaises(ErroValidacao):
            Administrador("Ana", "ana", "123")

    def test_senha_obrigatoria(self):
        with self.assertRaises(ErroValidacao):
            Administrador("Ana", "ana")

    def test_login_valido(self):
        self.assertEqual(Administrador("Ana", "  Ana.Admin ", "senha123").login, "ana.admin")
        for login in ("ab", "com espaço", "ç@!", ""):
            with self.subTest(login=login), self.assertRaises(ErroValidacao):
                Administrador("Ana", login, "senha123")

    def test_nome_obrigatorio_para_usuario(self):
        with self.assertRaises(ErroValidacao):
            Administrador("", "ana", "senha123")

    def test_hash_corrompido_nao_autentica(self):
        usuario = Administrador("Ana", "ana", senha_hash="formato-invalido")
        self.assertFalse(usuario.verificar_senha("qualquer"))

    def test_login_e_somente_leitura(self):
        with self.assertRaises(AttributeError):
            admin().login = "outro"  # type: ignore[misc]

    def test_eq_e_repr(self):
        self.assertEqual(Administrador("A", "ana", "senha123"), Gestor("B", "ana", "outra123"))
        self.assertEqual(repr(atendente()), "Atendente(login='atendente', nome='Beto Atendente')")


class TestPermissoesPolimorficas(unittest.TestCase):
    """Quadro 15 – matriz de permissões por perfil."""

    MATRIZ: ClassVar[dict[type[Usuario], tuple[bool, ...]]] = {
        # perfil: (catálogo, disponibilidade, atender, registros, usuários)
        Administrador: (True, True, True, True, True),
        Atendente: (False, True, True, False, False),
        Gestor: (False, False, False, True, False),
    }

    def test_matriz_de_permissoes(self):
        for usuario in (admin(), atendente(), gestor()):
            esperado = self.MATRIZ[type(usuario)]
            obtido = (
                usuario.pode_manter_catalogo(),
                usuario.pode_alterar_disponibilidade(),
                usuario.pode_atender(),
                usuario.pode_consultar_registros(),
                usuario.pode_gerenciar_usuarios(),
            )
            with self.subTest(perfil=usuario.perfil):
                self.assertEqual(obtido, esperado)

    def test_perfil_de_cada_subclasse(self):
        self.assertIs(admin().perfil, Perfil.ADMINISTRADOR)
        self.assertIs(atendente().perfil, Perfil.ATENDENTE)
        self.assertIs(gestor().perfil, Perfil.GESTOR)

    def test_exigir_lanca_permissao_negada(self):
        usuario = gestor()
        usuario.exigir(usuario.pode_consultar_registros(), "consultar")
        with self.assertRaises(ErroPermissaoNegada):
            usuario.exigir(usuario.pode_manter_catalogo(), "editar produtos")

    def test_usuario_inativo_nao_tem_permissao(self):
        usuario = admin()
        usuario.ativo = False
        with self.assertRaises(ErroPermissaoNegada):
            usuario.exigir(usuario.pode_manter_catalogo(), "editar produtos")

    def test_fabrica_cria_subclasse_correta(self):
        self.assertIsInstance(criar_usuario("ATENDENTE", "Beto", "beto", "senha123"), Atendente)
        self.assertIsInstance(criar_usuario(Perfil.GESTOR, "Carla", "carla", "senha123"), Gestor)
        with self.assertRaises(ErroValidacao):
            criar_usuario("SUPERUSUARIO", "X", "xxx", "senha123")


class TestIdentificavelMixin(unittest.TestCase):
    def test_id_atribuido_uma_unica_vez(self):
        cliente = Cliente("99988887777")
        cliente.atribuir_id(5)
        cliente.atribuir_id(5)  # idempotente
        with self.assertRaises(ErroValidacao):
            cliente.atribuir_id(6)

    def test_id_invalido(self):
        for valor in (0, -1, "1", True):
            with self.subTest(valor=valor), self.assertRaises(ErroValidacao):
                Cliente("99988887777").atribuir_id(valor)


if __name__ == "__main__":
    unittest.main()
