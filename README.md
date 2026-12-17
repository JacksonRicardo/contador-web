# ContaFluxo

Sistema de contagem de participações por atividade, com acesso por usuário, distribuição de operadores e relatórios consolidados. A interface funciona no computador e no celular.

Cada operador acompanha as atividades atribuídas a ele. A gestão pode consultar todas as atividades, comparar períodos e exportar os resultados em Excel ou PDF.

[Como rodar](#como-rodar-no-windows) · [Configurar a equipe](#configurar-a-equipe-e-as-atividades) · [Como contar](#como-funciona-a-contagem) · [Relatórios](#relatórios-e-visão-geral) · [Admin](#painel-administrativo) · [Publicar na Vercel](docs/DEPLOY_VERCEL_SUPABASE.md) · [Manutenção](#estrutura-e-manutenção)

> As imagens deste README usam usuários e contagens fictícios, gerados em um banco temporário. Esses dados e contas de demonstração não são inseridos no banco usado pelo sistema.

![Contador de atividades com a atividade Buggy VR selecionada e o total compartilhado do dia](docs/images/contador.png)

## Como rodar no Windows

Requisitos: Python 3.12 ou superior disponível pelo comando `py` e internet para a primeira instalação das dependências. O ambiente foi validado com Python 3.14 e Django 5.2.20.

Na pasta do projeto, execute no PowerShell:

```powershell
.\iniciar.bat
```

Também é possível abrir o arquivo `iniciar.bat` com dois cliques.

O script prepara o ambiente virtual quando necessário, instala as dependências se o Django ou o Unfold estiverem ausentes, cria o `.env` caso não exista, aplica as migrações e inicia o servidor local.

1. No primeiro acesso, o terminal solicita a criação do administrador: escolha um usuário e uma senha. A senha não aparece durante a digitação.
2. Abra **http://127.0.0.1:8000** no navegador e entre com esse usuário.
3. Mantenha o terminal aberto enquanto usa o sistema. Para encerrar, pressione **Ctrl+C**.

Não existe usuário ou senha padrão. As atividades de exemplo **Parquinho** e **Piscina aquática** são criadas na preparação inicial, sem contagens fictícias. Em uma instalação que já possui superusuário, a inicialização não recria as atividades excluídas.

### Instalação manual

Na pasta do projeto:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe scripts\init_env.py
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py setup_local
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

O comando `init_env.py` gera a chave local quando o `.env` ainda não existe. As opções de configuração estão em [.env.example](.env.example).

### Tela de entrada

O acesso é individual. Cada registro fica associado ao usuário que realizou a operação.

![Tela de entrada do ContaFluxo com campos de usuário e senha](docs/images/entrada.png)

## Configurar a equipe e as atividades

### Perfis de acesso

Os grupos padrão são criados automaticamente por `migrate`.

| Perfil | O que pode fazer |
| --- | --- |
| **Operadores** | Registrar participações nas atividades atribuídas e corrigir os próprios registros do dia. |
| **Administradores** | Contar em todas as atividades ativas, gerenciar atividades e responsáveis, excluir atividades, consultar relatórios e exportar arquivos. |
| **Superusuário** | Usar todos os recursos e administrar usuários, perfis de acesso e configurações pelo admin. |

O grupo **Administradores** usa as telas de gestão do sistema. Ele não concede automaticamente acesso ao painel `/admin/` nem à administração de usuários.

No cadastro de usuários, **Acesso ao painel administrativo** corresponde à condição de membro da equipe do Django. Essa opção permite entrar no admin; as ações disponíveis continuam dependendo das permissões. Operadores não precisam dela.

### Cadastrar um operador

1. Entre como superusuário e abra **Admin → Usuários**.
2. Adicione um usuário e defina sua senha.
3. No cadastro desse usuário, selecione o perfil **Operadores**, mantenha a conta ativa e salve.
4. Abra **Atividades → Editar atividade → Operadores responsáveis**.
5. Marque o usuário e salve a atividade.

Para cadastrar um gestor, selecione o perfil **Administradores**. Gestores têm acesso a todas as atividades, sem atribuição individual.

### Distribuir as atividades

- Um operador pode atender **uma ou várias atividades**.
- Uma atividade pode ter **vários operadores**.
- Operadores visualizam e registram apenas nas atividades ativas atribuídas a eles.
- Sem uma atribuição ativa, a tela orienta o operador a procurar o administrador.
- Remover uma atribuição bloqueia novas contagens nessa atividade para o operador e mantém os registros anteriores.

A autorização é verificada no servidor. A restrição também vale para tentativas de envio direto a uma atividade não atribuída.

![Edição da atividade Buggy VR com Marina e Rafael selecionados como operadores responsáveis](docs/images/atribuicao-operadores.png)

Em bancos atualizados a partir da versão anterior à atribuição de operadores, a migração preserva o acesso dos operadores existentes às atividades já cadastradas. Revise os responsáveis para distribuir os postos. Novos usuários e novas atividades precisam de atribuição explícita.

## Como funciona a contagem

### O que é contado

O sistema conta **participações**, e não pessoas únicas ou ocupação simultânea. Se uma pessoa participa do Buggy VR e depois da piscina, são duas participações, uma em cada atividade.

O total de cada atividade é **diário e compartilhado pela equipe**. Dois operadores no Buggy VR alimentam o mesmo contador, com identificação individual no histórico.

### Registrar uma participação

1. Entre com seu usuário.
2. Se você atende uma única atividade, o contador dela abre diretamente.
3. Se atende várias, escolha a atividade no seletor **Atividade em atendimento**.
4. Clique em **Adicionar** para registrar uma participação.

A última atividade escolhida fica lembrada durante a sessão. Com o aprimoramento JavaScript ativo, a contagem é atualizada após o envio e sincronizada a cada 10 segundos. Os formulários também funcionam sem JavaScript: use **Abrir atividade** para trocar de atividade e envie a contagem normalmente.

### Entender os totais da tela

| Informação | O que representa |
| --- | --- |
| **Número dentro do cartão** | Participações de hoje na atividade selecionada, somando os registros de todos os operadores. |
| **Total de hoje · Minhas atividades** | Soma das participações de hoje nas atividades ativas atribuídas ao operador. Não representa apenas os registros feitos por ele. |
| **Total de hoje · Atividades ativas** | Para a gestão, soma das participações de hoje em todas as atividades ativas. |
| **Relatório geral** | Consolidado do período escolhido, incluindo o histórico de atividades inativas. |

Na captura do contador, **42** é o total do Buggy VR, enquanto **73** é a soma das duas atividades atribuídas à operadora de demonstração.

### Corrigir uma contagem

O botão **menos (−)** desfaz o último registro válido **do próprio operador, na mesma atividade e no mesmo dia**.

A correção fica registrada no histórico e desconta a participação do horário original. O botão não permite corrigir contagens de outro operador ou de dias anteriores.

Se houver falha de conexão ou dúvida sobre um envio, atualize a página e confira o total antes de tentar registrar novamente.

### Virada do dia

À meia-noite, pelo fuso configurado no sistema, a atividade começa um novo total em **zero**. As contagens dos dias anteriores continuam disponíveis nos relatórios; não é necessário recriar a atividade nem zerá-la manualmente.

O fuso padrão é **America/Sao_Paulo**.

### Uso no celular

A tela mantém uma atividade em foco, com nome destacado e botões grandes para registrar e corrigir.

<img src="docs/images/contador-celular.png" alt="Contador no celular com seletor de atividade, total do dia e botões de contagem" width="340">

## Relatórios e visão geral

Acesse **Relatórios** pelo menu para consultar os resultados da equipe.

1. Preencha as datas **De** e **Até**.
2. Escolha uma atividade ou mantenha **Todas as atividades** para obter o relatório macro.
3. Clique em **Aplicar filtros**.
4. Use **Baixar Excel** ou **Baixar PDF** para exportar o mesmo período e filtro.

As datas inicial e final são inclusivas. Cada consulta permite até **366 dias**.

O relatório apresenta:

- Total de participações válidas no período.
- Totais por data e turno, incluindo dias sem movimento, e detalhamento por data e atividade.
- Movimento por atividade, inclusive de atividades inativas.
- Totais por turno e faixas horárias de pico.
- Gráfico e tabela de participações por hora.
- Quantidade de correções realizadas no período.

Atividades sem movimento aparecem com zero. A faixa horária de pico corresponde à hora com mais participações **acumuladas nos dias selecionados**; empates são exibidos.

![Relatório consolidado de três dias com totais, comparação entre atividades, turnos e gráfico por hora](docs/images/relatorios.png)

### Turnos

Os horários seguem o fuso configurado, com padrão de São Paulo.

| Turno | Horário local |
| --- | --- |
| Manhã | 06:00–11:59 |
| Tarde | 12:00–17:59 |
| Noite | 18:00–23:59 e 00:00–05:59 |

A madrugada pertence ao turno da noite, mantendo a data local em que a participação ocorreu.

### Arquivos exportados

| Formato | Conteúdo |
| --- | --- |
| **Excel** | Resumo, totais por dia, por dia e atividade, turnos, horas, atividades e histórico das operações com operador, data, horário e vínculo das correções. |
| **PDF** | Resumo, totais por dia, por dia e atividade, turnos e totais por hora, com paginação automática. |

Os relatórios identificam o período consultado e a data e hora de geração. As datas são exibidas em **dd/mm/aaaa**, no fuso configurado. O nome dos arquivos identifica o dia ou intervalo do relatório. O detalhamento por dia e atividade lista as participações válidas; dias sem movimento aparecem com zero no total diário.

No Excel, a aba **Atividades** e, no PDF, a tabela **Por dia e atividade** apresentam **Data | Atividade | Total**, com uma linha por atividade em cada dia do período e total zero quando não há contagens. O filtro de atividade também se aplica a essas tabelas.

A distribuição dos operadores não limita o relatório macro da gestão. Atribuir ou remover responsáveis não altera os resultados históricos.

## Gerenciar atividades

Na tela **Atividades**, a gestão pode cadastrar, editar, atribuir responsáveis e alterar a disponibilidade de uma atividade.

![Lista de atividades com status, equipe responsável e botões de edição e exclusão](docs/images/atividades.png)

### Desativar ou excluir?

| Ação | Resultado |
| --- | --- |
| **Desativar** | Pausa novos registros, retira a atividade do contador e preserva todo o histórico nos relatórios. Pode ser reativada depois. |
| **Excluir** | Apaga permanentemente a atividade e todas as contagens e correções vinculadas, inclusive nos relatórios. |

Para pausar uma atividade, abra **Editar atividade** e desmarque **Atividade ativa para contagem**.

Ao clicar em **Excluir atividade**, um popup informa que a ação não pode ser desfeita. A exclusão só acontece depois de confirmar em **Sim, excluir atividade**. Ela está disponível para administradores mesmo quando a atividade já possui contagens.

## Painel administrativo

O painel está em **http://127.0.0.1:8000/admin/** e utiliza **Django Unfold**.

A página inicial oferece resumo do dia e atalhos para:

- **Usuários:** cadastrar pessoas, definir perfis e redefinir senhas.
- **Atividades e responsáveis:** gerenciar os cadastros e a distribuição dos operadores.
- **Relatório geral:** abrir o consolidado da operação.
- **Histórico de contagens:** consultar participações e correções.

O menu separa **Operação**, **Equipe** e **Segurança**. A seção de segurança reúne tentativas de login, bloqueios e histórico de acessos do Django Axes.

O resumo, os atalhos e os cadastros respeitam as permissões de quem entrou. O histórico de contagens é somente para consulta no admin.

![Painel administrativo Unfold com resumo do dia, menu lateral e atalhos de gestão](docs/images/administracao.png)

O Unfold fornece os formulários, as listagens e a navegação. A página inicial com indicadores e atalhos é uma personalização do projeto em [templates/admin/index.html](templates/admin/index.html). Marca, cores, menu e resumo são configurados em [config/admin_theme.py](config/admin_theme.py).

## Minha conta e senha

Clique em **Minha conta**, no cabeçalho, para alterar sua senha.

1. Informe a senha atual.
2. Escolha uma nova senha seguindo os requisitos exibidos.
3. Repita a nova senha e salve.

Após a atualização, o sistema mostra uma confirmação e mantém sua sessão aberta. Se não lembrar a senha atual, solicite a redefinição ao superusuário pelo cadastro de usuários do admin.

![Tela Minha conta com identificação do operador, campos de senha e orientações](docs/images/minha-conta.png)

Após cinco falhas de login para a mesma combinação de usuário e IP, há bloqueio por 15 minutos. O superusuário também pode usar o comando abaixo para limpar os bloqueios:

```powershell
.\.venv\Scripts\python.exe manage.py axes_reset
```

## Acessar pelo celular na mesma rede

Para um teste local:

1. Descubra o IP do computador na rede.
2. Adicione esse IP a `DJANGO_ALLOWED_HOSTS` no `.env`, mantendo os hosts locais que utiliza.
3. Inicie o servidor com:

```powershell
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

No celular, abra `http://IP-DO-COMPUTADOR:8000`. O computador e o celular precisam estar na mesma rede, e a conexão pode depender das regras do firewall.

O `runserver` e o `iniciar.bat` são destinados ao desenvolvimento local. Para operação real, utilize o endereço HTTPS do servidor.

## Estrutura e manutenção

A aplicação usa **Django 5.2**, templates HTML, **Bootstrap 5**, **Django Unfold**, **Django Axes**, **openpyxl**, **ReportLab**, **WhiteNoise** e **Waitress**.

Não há SPA ou etapa de compilação de frontend. CSS, fontes Inter, ícones e scripts são servidos localmente. A identidade visual usa verde petróleo (`#165E58`), verde escuro (`#123E3B`) e cinza claro (`#F4F7F8`).

```text
config/                        configurações, autenticação e personalização do admin
activities/                    atividades, responsáveis e comandos de preparação
counter/                       totais diários, eventos e serviço de contagem
reports/                       filtros, agregações e exportações
templates/                     telas da aplicação e página inicial do admin
static/css/app.css             estilos da interface
static/css/admin.css           estilos da página inicial administrativa
static/js/counter.js           envio e sincronização da contagem
static/js/activities.js        popup de confirmação de exclusão
static/vendor/                 Bootstrap e licença
docs/images/                   capturas usadas neste README
scripts/capture_screenshots.py  geração de capturas com banco temporário
```

A regra de contagem está em `counter/services.py`; os cálculos dos relatórios ficam em `reports/services.py`, e a exportação em `reports/exports.py`. Não altere totais ou eventos diretamente no banco de operação.

### Atualizar uma instalação

Depois de atualizar os arquivos do projeto:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

Reinicie o servidor. Se o navegador mantiver estilos antigos, use **Ctrl+F5**.

`requirements-lock.txt` e `requirements.txt` mantêm as versões verificadas para reproduzir a instalação localmente e na Vercel (sem diretivas `-c` ou `-r` em `requirements.txt`, que não são aceitas pelo parser de build da plataforma). Ao atualizar dependências, execute as verificações e atualize ambos os arquivos.

### Verificações

```powershell
.\.venv\Scripts\python.exe manage.py test activities counter reports config --settings=config.test_settings
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

A suíte cobre contagem compartilhada, correção com auditoria, atribuições, permissões, duplicação de requisições, virada do dia, login, admin, relatórios e exportações. Os testes usam banco temporário.

### Atualizar as capturas deste README

É necessário ter **Google Chrome** e **Selenium** no Python usado para executar o script. Para preparar a ferramenta opcional na `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install selenium
.\.venv\Scripts\python.exe scripts\capture_screenshots.py
```

O script abre um servidor temporário, cria dados fictícios, captura as oito telas em `docs/images/` e descarta o banco de testes ao terminar. Ele não insere os usuários de demonstração no banco local. O Selenium pode precisar de internet na primeira execução para preparar o driver do Chrome.

## Produção e proteção dos dados

Para **Vercel + Supabase**, siga o [guia de publicação](docs/DEPLOY_VERCEL_SUPABASE.md). Ele explica o pooler, as variáveis, a preparação do banco e a publicação pelo GitHub. O arquivo `.env.production.example` serve de modelo; use `DJANGO_ENV_FILE` para selecionar um arquivo local de produção sem substituir o `.env` de desenvolvimento.

A configuração de produção exige **PostgreSQL**, `DJANGO_DEBUG=False`, chave exclusiva, hosts explícitos e HTTPS. SQLite é usado no desenvolvimento local.

1. Configure o `.env` com `DB_ENGINE=postgresql`, credenciais `POSTGRES_*`, domínio em `DJANGO_ALLOWED_HOSTS` e origem HTTPS em `DJANGO_CSRF_TRUSTED_ORIGINS`.
2. Defina uma chave aleatória exclusiva com pelo menos 50 caracteres e `DJANGO_DEBUG=False`.
3. Execute `migrate`, `collectstatic --noinput` e `check --deploy`.
4. Em um servidor próprio, sirva a aplicação com `waitress-serve --listen=127.0.0.1:8000 config.wsgi:application`, atrás de um proxy com certificado HTTPS. O WhiteNoise serve os arquivos estáticos. Na Vercel, use o preset Django e a preparação automática de estáticos da plataforma.
5. Ative `DJANGO_TRUST_PROXY=True` somente quando o proxy confiável remover e definir `X-Forwarded-Proto` e o acesso direto ao servidor estiver bloqueado.
6. Configure backups do PostgreSQL e retenção dos logs de acesso.

O projeto utiliza autenticação e permissões no servidor, CSRF, logout por POST, ORM, escape de templates, bloqueio de login, transações e identificadores únicos para evitar o registro duplicado da mesma requisição. Textos exportados para Excel são gravados como texto para evitar interpretação como fórmulas.

O bloqueio de login usa `REMOTE_ADDR`, sem confiar em IPs fornecidos pelo cliente. As contagens da mesma atividade são serializadas para evitar perda de atualizações concorrentes. Ainda é necessário validar carga e concorrência no PostgreSQL do ambiente de destino.

Os arquivos `.env`, `db.sqlite3`, `.venv` e `staticfiles/` ficam fora do controle de versão. Preserve o banco e a configuração do ambiente ao atualizar o projeto.

Documentação das ferramentas: [Django](https://docs.djangoproject.com/en/5.2/), [Django Unfold](https://unfoldadmin.com/docs/), [Django Axes](https://django-axes.readthedocs.io/en/stable/2_installation.html) e [implantação do Django](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

---

Desenvolvido com dedicação por Jackson Ricardo.
