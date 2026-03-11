# Integração Traccar com o Painel de Cargas

Este documento descreve como ligar o Traccar (GPS) ao painel para obter **tempo de carga**, **tempo de viagem** e **tempo de descarga** de forma automatizada.

---

## 1. O que é necessário no Traccar

- **Servidor Traccar** acessível (ex.: `https://traccar.empresa.com` ou instalação própria).
- **Dispositivos** criados no Traccar (um por viatura), com nome que permita associar à **matrícula** (ex.: nome = matrícula "25-ZO-43").
- **Geofences** (áreas geográficas) para cada **Local de Carga** e **Local de Descarga** usados no painel (coordenadas ou raio em metros).

---

## 2. API Traccar (resumo)

- **Autenticação:** Basic Auth ou sessão (`/api/session`).
- **Posições:** `GET /api/positions` – última posição de cada dispositivo.
- **Histórico de posições:** `GET /api/positions?deviceId=X&from=...&to=...` – posições num intervalo de tempo.
- **Geofences:** `GET /api/geofences` – lista de geofences; cada uma tem um polígono ou círculo (lat/lon + raio).
- **Documentação:** https://www.traccar.org/api-reference/

---

## 3. Lógica de negócio (tempos automáticos)

| Estado do carro | Condição | O que contar |
|-----------------|----------|--------------|
| **Em carga** | Posição dentro da geofence do **Local de Carga** do serviço planeado | Tempo de carga (entrada → saída da geofence) |
| **Em viagem** | Saiu da geofence de carga e ainda não entrou na geofence de **Local de Descarga** | Tempo de viagem |
| **Em descarga** | Posição dentro da geofence do **Local de Descarga** | Tempo de descarga (entrada → saída) |

Fluxo por serviço (ex.: Vedamisto → Xévora):

1. Carro entra na geofence "Vedamisto" → **início tempo carga**.
2. Carro sai da geofence "Vedamisto" → **fim tempo carga**, **início tempo viagem**.
3. Carro entra na geofence "Xévora" → **fim tempo viagem**, **início tempo descarga**.
4. Carro sai da geofence "Xévora" → **fim tempo descarga**.

---

## 4. Como ligar ao painel (passos)

### 4.1 Configuração no Traccar

1. Criar um **dispositivo** por viatura; o **nome** deve ser a **matrícula** (ex.: `25-ZO-43`) para o painel conseguir fazer a ligação matrícula ↔ deviceId.
2. Para cada **Local de Carga** e **Local de Descarga** usados nas cargas (ex.: Vedamisto, Tojal, Xévora, Óbidos):
   - Criar uma **geofence** no Traccar com o **mesmo nome** (ou um nome que o painel consiga mapear).
   - Definir a área (círculo com lat/lon + raio em metros, ou polígono).

### 4.2 Configuração no painel (futuro)

No painel será necessário guardar:

- **URL do Traccar** (ex.: `https://traccar.empresa.com`)
- **Utilizador e palavra-passe** (ou token) para a API
- **Mapa matrícula → deviceId** (ou usar o nome do dispositivo = matrícula e obter deviceId via API)
- **Mapa "Local de Carga" / "Local de Descarga" (texto) → id da geofence** no Traccar (ou nome da geofence igual ao local)

Isto pode ficar em **Configurar Viaturas** (nova secção “Traccar”) ou num ficheiro de config no servidor.

### 4.3 Backend (servidor)

O **server.py** (ou um script separado a correr de X em X segundos) deve:

1. **Obter posições** – `GET /api/positions` (ou histórico por device e intervalo).
2. **Para cada dispositivo (viatura):**
   - Saber qual o serviço planeado desse dia para essa matrícula (dados do painel).
   - Obter o **Local de Carga** e **Local de Descarga** desse serviço.
   - Resolver **geofence de carga** e **geofence de descarga** (por nome ou por id guardado).
3. **Calcular estado actual:**  
   - Se posição dentro da geofence de carga → estado = "em_carga"; guardar hora de entrada se for a primeira vez.  
   - Se estava em carga e saiu → registar **fim tempo carga**, estado = "em_viagem"; guardar hora de saída.  
   - Se posição dentro da geofence de descarga → registar **fim tempo viagem**, estado = "em_descarga"; guardar hora de entrada.  
   - Se estava em descarga e saiu → registar **fim tempo descarga".
4. **Guardar tempos** no registo do serviço no painel (ex.: campos `_TraccarTempoCarga`, `_TraccarTempoViagem`, `_TraccarTempoDescarga` e timestamps de início/fim para cálculos).

### 4.4 Frontend (painel)

- Mostrar nos cards (ou no modal de detalhe) os tempos vindos do Traccar quando existirem (tempo de carga, viagem, descarga).
- Opcional: indicador em tempo quase real “Em carga”, “Em viagem”, “Em descarga” quando o backend expuser o estado actual.

---

## 5. Próximos passos concretos

1. **Definir URL e credenciais Traccar** (e onde guardá-las no projeto).
2. **Criar no servidor** um endpoint (ex.: `GET /api/traccar-config`) que devolva apenas se Traccar está configurado (e talvez URL sem mostrar password).
3. **Criar endpoint** `GET /api/traccar-status` ou `POST /api/traccar-sync` que:
   - Chame a API Traccar (positions, geofences),
   - Calcule tempos e estado por viatura/serviço,
   - Atualize os dados do painel (dados_cargas.json ou estrutura em memória).
4. **Criar geofences** no Traccar para todos os locais de carga e descarga e **mapear** no painel (por nome ou por id).
5. **Ligar matrículas** a dispositivos (por nome do dispositivo = matrícula ou tabela matrícula → deviceId).
6. **Agendar** a sincronização (ex.: a cada 1–2 minutos) ou usar WebSocket do Traccar (`/api/socket`) para atualizar em tempo real.

Quando estes pontos estiverem implementados no backend, o painel passará a obter e mostrar os tempos de carga, viagem e descarga de forma automatizada a partir do Traccar.
