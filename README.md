# Cyber Academy — versão 0.3.0

Plataforma educacional de cibersegurança, redes e infraestrutura. Esta versão preserva a interface React da 0.2 e acrescenta uma API FastAPI com banco SQLite, cadastro/login, progresso, favoritos, resultados de quiz e painel de administração.

## Requisitos
- Node.js 20+
- Python 3.10+
- npm e pip

## Inicialização no Windows (PowerShell)
Na raiz do projeto:

```powershell
npm.cmd install
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..
Copy-Item .env.example .env
```

Edite `.env` e defina `ADMIN_PASSWORD` com uma senha longa e exclusiva. Para usar a aplicação em outros dispositivos da rede local, inclua a origem `http://IP-DO-COMPUTADOR:5173` em `CORS_ORIGINS`. Em dois terminais PowerShell, inicie:

```powershell
# Terminal 1, na pasta backend
.\.venv\Scripts\python.exe -m uvicorn main:app --env-file ..\.env --host 0.0.0.0 --port 8000
```

```powershell
# Terminal 2, na raiz
npm.cmd run dev -- --host 0.0.0.0
```

Os servidores escutam nas portas 8000 e 5173. Isso não cria exceções no Firewall do Windows; o acesso por outros dispositivos depende das regras de rede já existentes. As páginas `/admin.html` e `/student.html` detectam automaticamente o endereço do servidor da API.

## 1. Iniciar a API (Kali Linux / Ubuntu)
Na raiz do projeto:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configure as credenciais do administrador **antes** de iniciar a API:

```bash
export ADMIN_USERNAME=admin
export ADMIN_PASSWORD='TROQUE_POR_UMA_SENHA_LONGA_E_EXCLUSIVA'
uvicorn main:app --host 127.0.0.1 --port 8000
```

A documentação interativa fica em `http://127.0.0.1:8000/docs` e a verificação em `/api/health`.

> Não exponha a API diretamente à internet sem HTTPS, firewall, política de CORS restrita, cópias de segurança e gestão adequada dos segredos. Para acesso em rede local, altere o host conscientemente e ajuste `CORS_ORIGINS`.

## 2. Iniciar a interface
Em outro terminal, na raiz do projeto:

```bash
npm install
npm run dev -- --host 0.0.0.0
```

Abra a URL exibida pelo Vite. O painel administrativo fica em `/admin.html` e o portal de estudante em `/student.html`.

Se a API estiver em outro endereço, abra o console do navegador e defina antes de carregar as páginas:

```js
localStorage.setItem('ca-api-url', 'http://IP-DO-SERVIDOR:8000')
```

## 3. Como usar
1. Inicie a API com `ADMIN_PASSWORD` definida. A conta admin é criada automaticamente na primeira inicialização do banco.
2. Entre em `/admin.html` para criar, editar, publicar, despublicar ou excluir materiais.
3. Acesse `/student.html` para cadastrar uma conta, entrar, favoritar materiais e registrar conclusão de estudos.
4. Consulte `/docs` para testar os endpoints e visualizar os contratos da API.

## O que está implementado
- API FastAPI com documentação OpenAPI.
- Banco SQLite criado automaticamente.
- Cadastro de estudantes e login com senhas derivadas via PBKDF2-HMAC-SHA256.
- Sessões por token aleatório e encerramento de sessão.
- Perfis estudante/administrador e proteção de rotas administrativas.
- CRUD de materiais, com rascunho/publicação.
- Favoritos e progresso por usuário, persistidos no servidor.
- Registro de resultados de quiz e resumo do painel.
- Portal de estudante e painel administrativo em páginas web simples.

## Limitações honestas desta versão
- A interface principal React ainda usa os materiais e o quiz locais da versão 0.2; o portal `/student.html` usa a API. A integração completa entre o dashboard React e a API é uma etapa posterior.
- Os materiais cadastrados pelo painel são exibidos no portal de estudante, mas não são automaticamente inseridos na biblioteca React.
- O registro de resultado de quiz está disponível na API, mas o quiz React ainda não envia os resultados automaticamente.
- O SQLite é adequado para MVP e uso pequeno; para crescimento, migre para PostgreSQL.
- Tokens são sessões persistidas no banco; use HTTPS em qualquer ambiente acessível por rede e proteja o arquivo do banco.
- Não há recuperação de senha, verificação de e-mail, limitação de tentativas, MFA, upload de arquivos nem trilhas com pré-requisitos.

## Estrutura
```text
cyber-academy-v03/
├── backend/
│   ├── main.py
│   └── requirements.txt
├── public/
│   ├── admin.html
│   └── student.html
├── src/                 # Interface React da versão 0.2
├── .env.example
├── index.html
├── package.json
└── README.md
```

## Próxima etapa sugerida — 0.4
Integrar a interface React à API, migrar todo o conteúdo atual para o banco, adicionar trilhas de aprendizagem e upload controlado de apostilas, além de testes automatizados e migração para PostgreSQL quando necessário.
