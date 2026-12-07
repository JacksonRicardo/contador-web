# Publicar o ContaFluxo na Vercel com Supabase

A **Vercel** executa o Django e entrega as telas e arquivos estáticos. O **Supabase** armazena usuários, atividades, contagens e sessões no PostgreSQL. O login continua sendo o do Django.

O projeto utiliza a integração nativa de Django da Vercel: detecção pelo `manage.py` e `collectstatic` automático, incluindo suporte ao WhiteNoise usado aqui. Não é necessário criar um frontend separado ou executar `runserver`/Waitress na Vercel. [Referência da Vercel](https://vercel.com/docs/frameworks/full-stack/django).

## 1. Criar o banco no Supabase

1. Entre no [Supabase](https://supabase.com/dashboard) e crie um projeto.
2. Defina uma senha para o banco e guarde-a para configurar a conexão.
3. Em **Connect**, consulte as conexões **Transaction pooler** e **Session pooler**.
4. Copie o host, usuário e nome do banco exatamente como aparecem no painel.

Use o **Transaction pooler** na Vercel, normalmente na porta **6543**. Para executar as migrações pelo computador, use a conexão direta quando sua rede for compatível ou o **Session pooler**, normalmente na porta **5432**. Os campos devem vir da opção escolhida em Connect; não tente montar o host a partir da região. [Conexões do Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres).

Este projeto usa o banco através do Django. No Supabase, deixe **Enable Data API** desativado na configuração da integração Data API: não precisamos dos endpoints REST/GraphQL. [Orientação do Supabase para aplicações sem Data API](https://supabase.com/docs/guides/api/securing-your-api#disable-the-data-api).

Os operadores são cadastrados pelo admin do ContaFluxo; não precisam ser cadastrados na seção Authentication do Supabase.

## 2. Preparar a configuração de produção no computador

Na pasta do projeto, abra um **novo terminal PowerShell**. Crie o arquivo local de produção apenas se ele ainda não existir:

```powershell
if (-not (Test-Path -LiteralPath .env.production.local)) {
    Copy-Item .env.production.example .env.production.local
}
```

Edite `.env.production.local`. Esse arquivo está ignorado pelo Git. O `.env` de desenvolvimento pode continuar usando SQLite.

Gere uma chave exclusiva para produção no seu terminal:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

Use o resultado em `DJANGO_SECRET_KEY`. Preencha os demais campos:

| Variável | Valor |
| --- | --- |
| `DJANGO_SECRET_KEY` | Chave gerada, com pelo menos 50 caracteres. |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | Opcional para domínios adicionais, sem `https://`. Os domínios fornecidos pela Vercel são reconhecidos automaticamente. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Opcional para origens adicionais, com `https://`. |
| `DJANGO_TIME_ZONE` | `America/Sao_Paulo` |
| `DJANGO_TRUST_PROXY` | `True` para o ambiente Vercel. |
| `DB_ENGINE` | `postgresql` |
| `POSTGRES_DB` | Banco exibido no painel, normalmente `postgres`. |
| `POSTGRES_USER` | Usuário exibido no pooler, normalmente `postgres.REFERENCIA-DO-PROJETO`. |
| `POSTGRES_PASSWORD` | Senha do banco, sem a codificação de uma URL. No arquivo `.env`, use aspas se houver caracteres especiais. |
| `POSTGRES_HOST` | Host da opção de conexão escolhida em Connect. |
| `POSTGRES_PORT` | Para esta etapa local, a porta do Session pooler ou da conexão direta, normalmente `5432`. |
| `POSTGRES_SSLMODE` | `require` |

Substitua os exemplos pelos dados reais. O domínio definitivo pode ser conferido em **Settings → Domains** no projeto Vercel. Se você ainda não criou o projeto Vercel, pode importar o repositório agora e voltar a esta etapa antes de concluir a publicação.

Os nomes e valores das variáveis deste guia correspondem a `config/settings.py`. Uma variável `DATABASE_URL` criada por uma integração, sozinha, não configura este projeto: ele utiliza os campos `POSTGRES_*` acima.

## 3. Criar as tabelas e o administrador no Supabase

Com `.env.production.local` preenchido, selecione-o para os comandos deste terminal:

```powershell
$env:DJANGO_ENV_FILE = ".env.production.local"
.\.venv\Scripts\python.exe manage.py migrate --noinput
.\.venv\Scripts\python.exe manage.py setup_local
.\.venv\Scripts\python.exe manage.py check --deploy
```

O `migrate` cria as tabelas e os perfis de acesso. O `setup_local` prepara as duas atividades iniciais e solicita a criação do superusuário se o banco ainda não tiver um.

Esses comandos atuam no banco do Supabase selecionado no arquivo de produção. Eles não copiam os registros do SQLite. **Os usuários, atividades e contagens locais não são transferidos automaticamente.** Se precisar levar esse histórico, planeje a transferência antes de começar a registrar no novo ambiente.

Ao terminar a preparação, volte à configuração local neste terminal:

```powershell
Remove-Item Env:\DJANGO_ENV_FILE
```

Execute migrações futuras de forma controlada pelo mesmo procedimento. Elas não são disparadas automaticamente durante cada build ou requisição.

## 4. Importar o projeto na Vercel

1. Entre na [Vercel](https://vercel.com/new) e escolha **Add New → Project**.
2. Importe o repositório **JacksonRicardo/contador-web**.
3. Selecione a branch `main` e mantenha a raiz do projeto em `./`.
4. Use o preset **Django** detectado pela plataforma.
5. Mantenha os comandos de instalação e build padrão da integração Django.

O arquivo `.python-version` seleciona Python **3.14**. O arquivo `requirements.txt` lista diretamente as versões verificadas de `requirements-lock.txt` para manter a instalação reproduzível na Vercel. [Versões de Python na Vercel](https://vercel.com/docs/functions/runtimes/python/python-version).

Se houver opção de região da função, escolha a mesma região do banco ou uma próxima para reduzir o caminho entre aplicação e banco.

## 5. Configurar as variáveis da Vercel

Em **Environment Variables**, cadastre as variáveis da tabela na seção 2, no ambiente **Production**.

Para a Vercel, use os campos de **Transaction pooler**, com a porta exibida pelo Supabase, normalmente `6543`. As credenciais devem corresponder a esse endpoint. A chave Django deve ser a mesma configurada para este ambiente de produção.

No painel Vercel, digite os valores sem aspas extras. Não envie o arquivo `.env.production.local` e não cadastre `DJANGO_ENV_FILE`: essa variável é somente para selecionar um arquivo ao rodar comandos no computador.

O projeto reconhece automaticamente os domínios de produção, branch e deployment informados pela Vercel. Mantenha **Enable access to System Environment Variables** ativado nas configurações de variáveis da plataforma. Isso permite publicar antes de conhecer o domínio atribuído, sem liberar `*.vercel.app` para todos os projetos. [Variáveis de sistema da Vercel](https://vercel.com/docs/environment-variables/system-environment-variables).

Para autorizar domínios adicionais, preencha `DJANGO_ALLOWED_HOSTS` e `DJANGO_CSRF_TRUSTED_ORIGINS`, separados por vírgulas. Não importe o texto de exemplo `SEU-PROJETO.vercel.app` como se fosse um domínio real.

Se você já tem um arquivo `.env.vercel.local` preparado, use o botão **Import .env** e selecione esse arquivo. Ele é uma cópia para importação no painel, usa a porta do Transaction pooler e fica ignorado pelo Git. O `.env.production.local` pode continuar usando a porta do Session pooler para os comandos locais.

Caso utilize deployments de **Preview**, configure um banco separado para eles. Não aponte testes de preview para as contagens de produção.

## 6. Publicar e conferir

Clique em **Deploy**. Quando a publicação terminar:

1. Abra o endereço HTTPS informado pela Vercel.
2. Entre com o superusuário criado no Supabase na etapa 3.
3. Confira se o layout e os arquivos estáticos carregam.
4. Cadastre a equipe no admin e atribua os operadores às atividades.
5. Faça uma contagem de validação e corrija pelo botão menos; a correção ficará no histórico.
6. Confira o relatório geral e as exportações Excel/PDF.

As contagens de operadores diferentes devem alimentar o mesmo total por atividade. Antes do uso real, valide a operação simultânea e as exportações no ambiente publicado.

Após mudar variáveis no painel, faça um novo deploy para que a aplicação use a nova configuração.

## O que foi preparado no código

- Seleção de `.env.production.local` pelo `DJANGO_ENV_FILE`, preservando o `.env` local.
- PostgreSQL com SSL e `CONN_MAX_AGE=0`, adequado ao fluxo ASGI/serverless.
- Prepared statements desativados explicitamente para o pooler.
- Cursores de servidor desativados para que a exportação Excel com `.iterator()` funcione com transaction pooling. [Referência do Django](https://docs.djangoproject.com/en/5.2/ref/databases/#transaction-pooling-and-server-side-cursors).
- Cookies seguros e redirecionamento HTTPS ao usar `DJANGO_DEBUG=False`.
- Suporte ao proxy HTTPS por `DJANGO_TRUST_PROXY=True` no ambiente Vercel.
- Arquivos de segredos, banco SQLite e ambiente virtual excluídos do Git e do upload por CLI.

## Problemas comuns

| Sintoma | O que conferir |
| --- | --- |
| Erro de chave Django no build | `DJANGO_SECRET_KEY` foi preenchida no ambiente correto e tem pelo menos 50 caracteres? |
| Erro dizendo para configurar PostgreSQL | `DB_ENGINE=postgresql` está definida na Vercel? |
| Erro de conexão ao banco | Host, usuário, senha e porta correspondem à opção escolhida em Connect? O banco está disponível? |
| `DisallowedHost` ou erro 400 | O domínio acessado está em `DJANGO_ALLOWED_HOSTS`, sem `https://`? |
| Erro de CSRF ao entrar ou salvar | A origem HTTPS exata está em `DJANGO_CSRF_TRUSTED_ORIGINS`? |
| Redirecionamentos HTTPS repetidos | Confira `DJANGO_TRUST_PROXY=True` no ambiente Vercel. |
| Tabela inexistente | Execute as migrações apontando para o mesmo banco usado na Vercel. |
| Credenciais locais não entram | O banco Supabase é separado do SQLite; crie ou transfira o usuário para ele. |
| Mudança de configuração não apareceu | Publique novamente após alterar as variáveis. |

Este guia prepara a publicação. A conexão real e os testes com o PostgreSQL dependem das credenciais do projeto Supabase; não são validados apenas pelos testes locais com SQLite.
