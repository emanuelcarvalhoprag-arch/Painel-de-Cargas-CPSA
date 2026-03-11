# Enviar o projeto para o GitHub (para o Render fazer deploy)

O Render não fez deploy porque o repositório está vazio. Siga estes passos **na pasta do projeto** (Painel-de-Cargas).

## 0. Instalar o Git (se ainda não tiver)

Se o PowerShell disser *"git is not recognized"*:

1. Descarregue **Git for Windows**: https://git-scm.com/download/win  
2. Execute o instalador e avance com as opções predefinidas (Next).  
3. **Feche e volte a abrir** o PowerShell (ou reinicie o PC) para o comando `git` passar a funcionar.  
4. Volte a abrir a pasta do projeto e execute os comandos da secção 2.

## 1. Abrir terminal na pasta do projeto

- No **Cursor/VS Code**: menu **Terminal** → **New Terminal** (ou `Ctrl+``).
- Ou abra **PowerShell** ou **Git Bash** e navegue até à pasta:
  ```
  cd "OneDrive - Construções Pragosa, S A\Ambiente de Trabalho\Painel-de-Cargas"
  ```
  (ajuste o caminho se a pasta estiver noutro sítio)

## 2. Comandos a executar (um de cada vez)

Se ainda **não** inicializou o Git nesta pasta:

```bash
git init
git add .
git status
git commit -m "Painel de Cargas CPSA - versão inicial"
git branch -M main
git remote add origin https://github.com/emanuelcarvalhoprag-arch/Painel-de-Cargas-CPSA.git
git push -u origin main
```

Se já fez `git init` antes e só falta enviar:

```bash
git add .
git commit -m "Painel de Cargas CPSA - versão inicial"
git branch -M main
git remote add origin https://github.com/emanuelcarvalhoprag-arch/Painel-de-Cargas-CPSA.git
git push -u origin main
```

Se já tiver o `origin` configurado e só quiser fazer push:

```bash
git add .
git commit -m "Painel de Cargas CPSA - versão inicial"
git push -u origin main
```

## 3. Autenticação no GitHub

- Ao fazer `git push`, o GitHub pode pedir **utilizador e password**.
- **Password**: não use a password da conta. Use um **Personal Access Token**:
  1. GitHub → **Settings** → **Developer settings** → **Personal access tokens** → **Tokens (classic)**.
  2. **Generate new token**, marque pelo menos `repo`.
  3. Copie o token e use-o como password quando o Git pedir.

## 4. Depois do push

- Vá ao repositório no browser: https://github.com/emanuelcarvalhoprag-arch/Painel-de-Cargas-CPSA  
  Deve ver os ficheiros (server.py, public/, etc.).
- No **Render**: no seu Web Service, clique em **Manual Deploy** → **Deploy latest commit** (ou o deploy pode disparar sozinho). O serviço deve construir e ficar disponível em https://painel-de-cargas-cpsa.onrender.com
