# Segurança e autorização

| Perfil | Acesso |
|---|---|
| Administrador | Operação, estoque, caixa, relatórios, auditoria, usuários e configurações. |
| Gerente | Operação, estoque, caixa, relatórios e auditoria, com cancelamentos, estornos e fechamento. |
| Caixa | Mesas, pedidos, recebimentos, encerramento de comanda, abertura de caixa, despesas e consulta de estoque. |
| Garçom | Mesas, pedidos, consulta ao catálogo e estado aberto/fechado do caixa. |
| Estoquista | Produtos, categorias, preços e estoque. |
| Visualizador | Consulta de mesas, catálogo, estado do caixa e relatórios. |

A API impõe essas permissões em cada rota. Senhas usam Argon2id. O cookie de sessão é HttpOnly, SameSite Strict e tem oito horas de duração. O modo de demonstração HTTPS usa a flag Secure. O banco guarda hashes do token da sessão e do CSRF. Logout e troca de senha revogam sessões. As regras de CSP restringem scripts e folhas de estilo à origem. As consultas operacionais usam SQLAlchemy com parâmetros.

O instalador solicita nome de usuário e senha com confirmação para a primeira conta administrativa. A senha fica oculta no terminal. Para uma conta antiga que ainda usa a senha padrão, rode `scripts/criar_admin.py --redefinir` com a pasta de dados da instalação. A ferramenta troca a senha anterior e revoga sessões vinculadas. A reinstalação preserva a conta, a senha e as sessões existentes. Para trocar a senha pelo BarFlow, use **Minha senha** e informe uma nova senha de 6 a 128 caracteres.

O `pip-audit` identificou avisos na Starlette 0.50.0 da linha de base, incluindo PYSEC-2026-161, 2280, 2281, 248 e 249. Atualizamos FastAPI para 0.167.0 e Starlette para 1.10.0. Na nova resolução, a ferramenta retornou **No known vulnerabilities found**. A operação local continua usando as mesmas APIs.

Limitações abertas: a limitação de login é por usuário e endereço em memória e perde o estado ao reiniciar. Falta revisar a resposta a volume alto de tentativas e executar uma avaliação independente. Eventos administrativos registram ator, identificador, ação e dados operacionais. Trilhas locais podem ser alteradas por quem tem acesso direto ao arquivo SQLite. A configuração de usuários inclui criação e perfis, com gestão de ciclo de vida ainda pendente.
