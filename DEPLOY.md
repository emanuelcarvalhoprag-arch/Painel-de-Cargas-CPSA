# Colocar o Painel de Cargas online com GitHub

O painel tem um **servidor Python** (API para guardar dados, Excel, etc.), por isso **GitHub Pages não chega** — é só para sites estáticos. A solução é: **subir o código para o GitHub** e usar um serviço que **execute o servidor Python** na nuvem.

## Opção recomendada: GitHub + Render.com (grátis)

1. **Repositório já criado**
   - URL: **https://github.com/emanuelcarvalhoprag-arch/Painel-de-Cargas-CPSA**

2. **Enviar o projeto para o GitHub** (abra o terminal na pasta do projeto, ex. PowerShell ou Git Bash):
   ```bash
   git init
   git add .
   git commit -m "Painel de Cargas CPSA - versão inicial"
   git branch -M main
   git remote add origin https://github.com/emanuelcarvalhoprag-arch/Painel-de-Cargas-CPSA.git
   git push -u origin main
   ```
   - Se quiser **não** subir os ficheiros de dados (ex.: `dados_cargas.json`), edite o `.gitignore` e descomente as linhas dos JSON antes de fazer `git add .`

3. **Ligar o repositório ao Render**
   - Aceda a [render.com](https://render.com) e crie conta (pode usar GitHub para login).
   - **New** → **Web Service**.
   - Conecte o seu **GitHub** e escolha o repositório `Painel-de-Cargas`.
   - O Render deve detetar o `render.yaml` e preencher:
     - **Build Command:** `pip install -r requirements.txt`
     - **Start Command:** `python server.py`
   - Clique em **Create Web Service**.

4. **Aguardar o deploy**
   - O Render vai construir e arrancar o servidor. No fim terá um URL do tipo `https://painel-cargas-xxxx.onrender.com`.

5. **Importante – plano grátis**
   - O serviço **adormece** após ~15 min sem uso; o primeiro acesso pode demorar 30–60 s a acordar.
   - Os ficheiros JSON são guardados no servidor; em **reinícios** do serviço (ou novo deploy) os dados **podem ser repostos** pelo que está no repositório. Para persistência garantida, o Render tem “Disks” (plano pago).

---

## Alternativas

- **Railway** ([railway.app](https://railway.app)): ligar o mesmo repositório GitHub e definir o comando de start `python server.py`.
- **PythonAnywhere** ([pythonanywhere.com](https://www.pythonanywhere.com)): plano grátis para apps Python; fazer upload do projeto ou clonar do GitHub e configurar um “Web app” com o `server.py`.

---

## Resumo

| Onde            | O que faz |
|-----------------|-----------|
| **GitHub**      | Guarda o código e permite deploy automático ao fazer push. |
| **Render**      | Corre o `server.py` na nuvem e dá um URL público ao painel. |

Depois de configurado, cada `git push` ao repositório pode ser usado para fazer um novo deploy no Render (se tiver deploy automático ativado).
