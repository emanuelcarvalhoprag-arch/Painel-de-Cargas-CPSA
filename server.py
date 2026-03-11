#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servidor HTTP simples para Painel de Cargas CPSA
Não requer instalação de pacotes adicionais - usa apenas bibliotecas padrão do Python
"""

import http.server
import socketserver
import json
import base64
import os
import time
import db

# Porta: em produção (Render, Railway, etc.) usar a variável PORT do ambiente
PORT = int(os.environ.get('PORT', 3000))
UPLOAD_PASSWORD = 'pragosa_upload'
DATA_FILE = 'dados_cargas.json'  # Ficheiro para guardar os dados
EXCEL_FILE = 'excel_uploaded.xlsx'  # Ficheiro Excel guardado no servidor
EXCEL_LAST_MODIFIED = 'excel_last_modified.json'  # Timestamp da última modificação do Excel
ALTERACOES_SITE_FILE = 'alteracoes_site.json'  # Ficheiro com alterações feitas no site
TRATADAS_FILE = 'tratadas.json'  # Ficheiro com registos a mover para folha Tratadas
HISTORICO_ALTERACOES_FILE = 'historico_alteracoes.json'  # Log de alterações feitas no painel
MATRICULAS_FILE = 'matriculas.json'  # Ficheiro com matrículas configuradas (partilhado)
CONFIG_VIATURAS_FILE = 'config_viaturas.json'  # Ficheiro com configuração da frota de viaturas
TIPOS_VIATURAS_FILE = 'tipos_viaturas.json'  # Ficheiro com tipos/tipologias de viaturas
TIPOS_TRANSPORTE_FILE = 'tipos_transporte.json'  # Ficheiro com tipos de transporte configuráveis
CANCELAMENTOS_FILE = 'cancelamentos.json'  # Ficheiro com registos de cancelamentos
MATRICULAS_PASSWORD = 'pragosa'  # Password para configurar matrículas
BACKUPS_DIR = 'backups'  # Diretório para backups automáticos
MAX_BACKUPS = 100  # Número máximo de backups a manter

class MyHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory='public', **kwargs)
    
    def do_GET(self):
        """Serve ficheiros estáticos ou API"""
        try:
            if self.path == '/api/data':
                self.handle_get_data()
            elif self.path == '/api/events':
                self.handle_sse_events()
            elif self.path == '/api/excel-info':
                self.handle_get_excel_info()
            elif self.path == '/api/excel-file':
                self.handle_get_excel_file()
            elif self.path == '/api/historico-tratadas':
                self.handle_get_historico_tratadas()
            elif self.path == '/api/matriculas':
                self.handle_get_matriculas()
            elif self.path == '/api/config-viaturas':
                self.handle_get_config_viaturas()
            elif self.path == '/api/tipos-viaturas':
                self.handle_get_tipos_viaturas()
            elif self.path == '/api/tipos-transporte':
                self.handle_get_tipos_transporte()
            elif self.path == '/api/backups':
                self.handle_get_backups()
            elif self.path.startswith('/api/restore-backup'):
                self.handle_restore_backup()
            elif self.path == '/api/verify-integrity':
                self.handle_verify_integrity()
            elif self.path.startswith('/api/pdf/'):
                self.handle_get_pdf()
            elif self.path == '/' or self.path == '/index.html':
                self.path = '/index.html'
                return super().do_GET()
            else:
                return super().do_GET()
        except (ConnectionAbortedError, BrokenPipeError, OSError) as e:
            # Erros comuns quando o cliente fecha a ligação - ignorar silenciosamente
            # Estes erros são normais quando o utilizador cancela o carregamento ou navega para outra página
            pass
        except Exception as e:
            # Outros erros - logar mas não quebrar o servidor
            print(f"[AVISO] Erro no do_GET: {type(e).__name__}: {e}")
            try:
                self.send_error_response(500, f'Erro interno do servidor: {str(e)}')
            except:
                pass  # Se já enviou resposta ou ligação fechada, ignora
    
    def do_POST(self):
        """Processa upload de ficheiros ou guardar dados"""
        try:
            if self.path == '/api/upload':
                self.handle_upload()
            elif self.path == '/api/save':
                self.handle_save_data()
            elif self.path == '/api/update-excel':
                self.handle_update_excel()
            elif self.path == '/api/mover-tratadas':
                self.handle_mover_tratadas()
            elif self.path == '/api/remover-planeados-tratadas':
                self.handle_remover_planeados_tratadas()
            elif self.path == '/api/remover-registo-tratadas':
                self.handle_remover_registo_tratadas()
            elif self.path == '/api/atualizar-registo-tratadas':
                self.handle_atualizar_registo_tratadas()
            elif self.path == '/api/guardar-cancelamento':
                self.handle_guardar_cancelamento()
            elif self.path == '/api/cancelamentos':
                self.handle_get_cancelamentos()
            elif self.path == '/api/adicionar-carga-excel':
                self.handle_adicionar_carga_excel()
            elif self.path == '/api/matriculas':
                self.handle_save_matriculas()
            elif self.path == '/api/config-viaturas':
                self.handle_save_config_viaturas()
            elif self.path == '/api/tipos-viaturas':
                self.handle_save_tipos_viaturas()
            elif self.path == '/api/tipos-transporte':
                self.handle_save_tipos_transporte()
            elif self.path.startswith('/api/restore-backup'):
                self.handle_restore_backup()
            elif self.path == '/api/upload-pdf':
                self.handle_upload_pdf()
            elif self.path == '/api/limpar-pendentes':
                self.handle_limpar_pendentes()
            else:
                self.send_error_response(404, "Not Found")
        except Exception as e:
            import traceback
            print(f"[ERRO CRÍTICO] Erro no do_POST: {traceback.format_exc()}")
            try:
                self.send_error_response(500, f'Erro interno do servidor: {str(e)}')
            except:
                pass  # Se já enviou resposta, ignora
    
    def handle_upload(self):
        """Processa upload protegido por password"""
        try:
            print(f"[DEBUG] Recebido POST em /api/upload")
            # Ler o conteúdo do POST
            content_length = int(self.headers.get('Content-Length', 0))
            print(f"[DEBUG] Content-Length: {content_length}")
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
                
            post_data = self.rfile.read(content_length)
            
            # Parse do multipart/form-data
            content_type = self.headers.get('Content-Type', '')
            print(f"[DEBUG] Content-Type: {content_type}")
            if not content_type.startswith('multipart/form-data'):
                self.send_error_response(400, f"Content-Type must be multipart/form-data, recebido: {content_type}")
                return
            
            # Extrair boundary
            if 'boundary=' not in content_type:
                self.send_error_response(400, "Boundary não encontrado no Content-Type")
                return
                
            boundary_str = content_type.split('boundary=')[1].strip()
            # O boundary pode vir com ou sem aspas
            if boundary_str.startswith('"') and boundary_str.endswith('"'):
                boundary_str = boundary_str[1:-1]
            
            boundary = ('--' + boundary_str).encode()
            
            # Dividir em partes
            parts = post_data.split(boundary)
            
            password = None
            file_data = None
            filename = None
            
            for part in parts:
                part = part.strip()
                if not part or part == b'--' or part == b'':
                    continue
                
                # Remover \r\n do início se existir
                if part.startswith(b'\r\n'):
                    part = part[2:]
                elif part.startswith(b'\n'):
                    part = part[1:]
                    
                # Encontrar headers da parte
                header_end = part.find(b'\r\n\r\n')
                if header_end == -1:
                    header_end = part.find(b'\n\n')
                    if header_end == -1:
                        continue
                    header_sep_len = 2
                else:
                    header_sep_len = 4
                    
                headers_part = part[:header_end]
                body_part = part[header_end + header_sep_len:]
                
                # Remover \r\n do final do body
                body_part = body_part.rstrip(b'\r\n').rstrip(b'\n')
                
                # Verificar se é password
                if b'name="password"' in headers_part or b"name='password'" in headers_part:
                    password = body_part.decode('utf-8', errors='ignore').strip()
                
                # Verificar se é ficheiro
                elif b'name="file"' in headers_part or b"name='file'" in headers_part:
                    # Extrair filename
                    headers_lines = headers_part.split(b'\r\n')
                    if len(headers_lines) == 1:
                        headers_lines = headers_part.split(b'\n')
                    
                    for header_line in headers_lines:
                        if b'filename=' in header_line:
                            if b'filename="' in header_line:
                                filename = header_line.split(b'filename="')[1].split(b'"')[0].decode('utf-8', errors='ignore')
                            elif b"filename='" in header_line:
                                filename = header_line.split(b"filename='")[1].split(b"'")[0].decode('utf-8', errors='ignore')
                            elif b'filename=' in header_line:
                                # Sem aspas
                                filename_part = header_line.split(b'filename=')[1].strip()
                                filename = filename_part.decode('utf-8', errors='ignore')
                            break
                    file_data = body_part
            
            # Validar password
            print(f"[DEBUG] Password recebida: {password[:3] if password else 'None'}...")
            print(f"[DEBUG] File data size: {len(file_data) if file_data else 0} bytes")
            if password != UPLOAD_PASSWORD:
                self.send_error_response(401, 'Password incorreta para upload!')
                return
            
            if not file_data:
                self.send_error_response(400, 'Nenhum ficheiro enviado!')
                return
            
            # Converter para base64
            file_base64 = base64.b64encode(file_data).decode('utf-8')
            print(f"[DEBUG] Upload bem-sucedido! Filename: {filename}")
            
            # Guardar ficheiro Excel no servidor para atualização automática
            try:
                with open(EXCEL_FILE, 'wb') as f:
                    f.write(file_data)
                
                # Guardar timestamp da última modificação
                from datetime import datetime
                excel_info = {
                    'filename': filename or 'arquivo.xlsx',
                    'lastModified': datetime.now().isoformat(),
                    'size': len(file_data)
                }
                db.set('excel_last_modified', excel_info)
                
                print(f"[INFO] Excel guardado no servidor: {EXCEL_FILE} ({len(file_data)} bytes)")
            except Exception as e:
                print(f"[AVISO] Não foi possível guardar Excel no servidor: {e}")
            
            # Guardar dados no servidor (processar Excel e guardar)
            try:
                import io
                # Criar um objeto file-like a partir dos bytes
                excel_file = io.BytesIO(file_data)
                
                # Tentar processar com openpyxl ou xlrd (bibliotecas padrão não têm)
                # Por enquanto, vamos guardar o base64 e processar no cliente
                # Mas vamos guardar os dados processados quando o cliente enviar
                print(f"[INFO] Ficheiro recebido, aguardando processamento do cliente")
            except Exception as e:
                print(f"[AVISO] Não foi possível processar Excel no servidor: {e}")
            
            # Resposta de sucesso
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {
                'success': True,
                'filename': filename or 'arquivo.xlsx',
                'data': file_base64
            }
            response_json = json.dumps(response).encode()
            self.wfile.write(response_json)
            print(f"[INFO] Resposta enviada: {len(response_json)} bytes JSON")
            
        except Exception as e:
            import traceback
            error_msg = f'Erro ao processar: {str(e)}'
            print(f"[ERRO] Erro no upload: {traceback.format_exc()}")
            try:
                self.send_error_response(500, error_msg)
            except Exception as send_error:
                print(f"[ERRO CRÍTICO] Não foi possível enviar resposta de erro: {send_error}")
    
    def handle_get_data(self):
        """Retorna os dados guardados (da base de dados)."""
        try:
            data = db.get('dados')
            if data is None:
                data = {'dados': [], 'lastUpdated': None, 'lastFile': None}
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao carregar dados: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao carregar dados: {str(e)}')

    def handle_sse_events(self):
        """Server-Sent Events: envia 'update' quando os dados mudam (tempo real)."""
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('Connection', 'keep-alive')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            while True:
                try:
                    if db.wait_for_change(timeout_sec=45):
                        self.wfile.write(b'data: update\n\n')
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionAbortedError, OSError):
                    break
        except Exception as e:
            print(f"[SSE] Erro: {e}")
    
    def criar_chave_registo(self, row):
        """Cria chave única para um registo baseada em múltiplos campos"""
        obra = str(row.get('Nº Obra', '')).strip()
        material = str(row.get('Material', '')).strip()
        data_entrega = str(row.get('Data de Entrega', '')).strip()
        local_carga = str(row.get('Local de Carga', '')).strip()
        local_descarga = str(row.get('Local de Descarga', '')).strip()
        nro = str(row.get('Nº RO', '')).strip()
        return f"{obra}|{material}|{data_entrega}|{local_carga}|{local_descarga}|{nro}".lower()
    
    def _normalizar_status(self, valor):
        """
        Normaliza qualquer valor de status vindo do Excel/site para um dos 4 estados oficiais:
        pendente, planeado, parcial, completo
        """
        s = str(valor or '').strip().lower()
        if s in ('sim', 'true', 'completo', 'concluído', 'concluido'):
            return 'completo'
        if s == 'planeado':
            return 'planeado'
        if s.startswith('planead'):
            return 'planeado'
        if s.startswith('parcial'):
            return 'parcial'
        if s in ('não', 'nao', 'pendente', 'false', 'falso', ''):
            return 'pendente'
        # Qualquer outro valor cai em pendente para manter o sistema consistente
        print(f"[AVISO] Status inválido '{s}', normalizado para 'pendente'")
        return 'pendente'

    def aplicar_alteracoes_site(self, dados_novos):
        """Aplica alterações do site sobre dados novos do Excel"""
        alteracoes_data = db.get('alteracoes_site')
        if not alteracoes_data:
            print(f"[INFO] Nenhuma alteração do site encontrada, dados novos serão guardados como estão")
            return dados_novos
        try:
            
            alteracoes_registos = alteracoes_data.get('registos', {})
            if not alteracoes_registos:
                print(f"[INFO] Nenhuma alteração do site para aplicar")
                return dados_novos
            
            print(f"[INFO] Aplicando {len(alteracoes_registos)} alterações do site sobre {len(dados_novos)} registos novos")
            
            # Criar mapa de alterações por chave
            alteracoes_map = {}
            for chave, campos in alteracoes_registos.items():
                alteracoes_map[chave] = campos
            
            # Aplicar alterações sobre dados novos
            dados_com_alteracoes = []
            alteracoes_aplicadas = 0
            
            for row in dados_novos:
                chave = self.criar_chave_registo(row)
                
                if chave in alteracoes_map:
                    # Aplicar alterações do site sobre este registo
                    alteracoes = alteracoes_map[chave]
                    row_atualizado = row.copy()
                    
                    # Preservar campos editáveis do site (têm prioridade)
                    campos_preservar = [
                        'Realizado?',
                        'Data Planeado',
                        'Planeado Matricula',
                        'Planeado Data',
                        'Justificacao Excesso Horas',
                        'Justificacao Desatribuicao',
                        '_HistoricoJustificacoes',
                        'Data Realizado',
                        'Quantidade a Entregar',
                        'Observações',
                        'Horas Planeadas'
                    ]
                    
                    for campo in campos_preservar:
                        if campo in alteracoes and alteracoes[campo]:
                            valor = alteracoes[campo]
                            if campo == 'Realizado?':
                                # Normalizar sempre o status
                                row_atualizado[campo] = self._normalizar_status(valor)
                            elif valor and str(valor).strip():
                                row_atualizado[campo] = valor
                    
                    dados_com_alteracoes.append(row_atualizado)
                    alteracoes_aplicadas += 1
                else:
                    # Registo novo ou sem alterações - adicionar como está
                    dados_com_alteracoes.append(row)
            
            print(f"[INFO] Aplicadas {alteracoes_aplicadas} alterações do site sobre dados novos")
            return dados_com_alteracoes
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao aplicar alterações do site: {traceback.format_exc()}")
            # Em caso de erro, retornar dados novos sem alterações
            return dados_novos
    
    def _registo_identificacao_basica(self, row):
        """Extrai campos principais de identificação para o log de alterações."""
        return {
            'Nº Obra': str(row.get('Nº Obra', '')).strip(),
            'Material': str(row.get('Material', '')).strip(),
            'Data de Entrega': str(row.get('Data de Entrega', '')).strip(),
            'Local de Carga': str(row.get('Local de Carga', '')).strip(),
            'Local de Descarga': str(row.get('Local de Descarga', '')).strip(),
            'Nº RO': str(row.get('Nº RO', '')).strip(),
        }
    
    def calcular_logs_alteracoes(self, antigos, novos):
        """Compara listas de registos e devolve uma lista de entradas de log de alterações."""
        from datetime import datetime
        logs = []

        # Garantir que temos listas
        antigos = antigos or []
        novos = novos or []

        mapa_antigos = {}
        for row in antigos:
            try:
                chave = self.criar_chave_registo(row)
                mapa_antigos[chave] = row
            except Exception:
                continue

        mapa_novos = {}
        for row in novos:
            try:
                chave = self.criar_chave_registo(row)
                mapa_novos[chave] = row
            except Exception:
                continue

        chaves_todas = set(mapa_antigos.keys()) | set(mapa_novos.keys())
        campos_monitorizados = [
            'Realizado?',
            'Data Planeado',
            'Data Realizado',
            'Quantidade a Entregar',
            'Observações',
            'Urgente',
        ]

        agora = datetime.now().isoformat()

        for chave in chaves_todas:
            antigo = mapa_antigos.get(chave)
            novo = mapa_novos.get(chave)

            if antigo is None and novo is not None:
                # Novo registo criado
                logs.append({
                    'timestamp': agora,
                    'tipo': 'create',
                    'chave': chave,
                    'identificacao': self._registo_identificacao_basica(novo),
                    'campos_alterados': {},
                })
            elif antigo is not None and novo is None:
                # Registo removido do painel (pode ter ido para Tratadas ou ter sido apagado)
                logs.append({
                    'timestamp': agora,
                    'tipo': 'delete',
                    'chave': chave,
                    'identificacao': self._registo_identificacao_basica(antigo),
                    'campos_alterados': {},
                })
            elif antigo is not None and novo is not None:
                # Actualização de registo existente
                campos_alterados = {}
                for campo in campos_monitorizados:
                    valor_antigo = antigo.get(campo)
                    valor_novo = novo.get(campo)
                    if str(valor_antigo) != str(valor_novo):
                        campos_alterados[campo] = {
                            'antes': valor_antigo,
                            'depois': valor_novo,
                        }

                if campos_alterados:
                    logs.append({
                        'timestamp': agora,
                        'tipo': 'update',
                        'chave': chave,
                        'identificacao': self._registo_identificacao_basica(novo),
                        'campos_alterados': campos_alterados,
                    })

        return logs

    def append_logs_alteracoes(self, logs):
        """Acrescenta uma lista de logs ao ficheiro de histórico."""
        if not logs:
            return

        logs_existentes = []
        logs_existentes = db.get('historico_alteracoes') or []
        if not isinstance(logs_existentes, list):
            logs_existentes = []
        logs_existentes.extend(logs)
        try:
            db.set('historico_alteracoes', logs_existentes)
        except Exception as e:
            print(f"[AVISO] Não foi possível escrever histórico de alterações: {e}")
    
    def criar_backup_automatico(self, dados_anteriores):
        """Cria backup automático antes de qualquer operação de escrita"""
        try:
            # Criar diretório de backups se não existir
            os.makedirs(BACKUPS_DIR, exist_ok=True)
            
            from datetime import datetime
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            # Backup do ficheiro principal
            backup_file = os.path.join(BACKUPS_DIR, f'dados_cargas_backup_{timestamp}.json')
            with open(backup_file, 'w', encoding='utf-8') as f:
                json.dump(dados_anteriores, f, ensure_ascii=False, indent=2)
            
            tratadas_data = db.get('tratadas')
            if tratadas_data is not None:
                backup_tratadas = os.path.join(BACKUPS_DIR, f'tratadas_backup_{timestamp}.json')
                try:
                    with open(backup_tratadas, 'w', encoding='utf-8') as dst:
                        json.dump(tratadas_data, dst, ensure_ascii=False, indent=2)
                except Exception as e:
                    print(f"[AVISO] Não foi possível fazer backup de tratadas: {e}")
            
            # Limpar backups antigos (manter apenas os últimos MAX_BACKUPS)
            try:
                backups = [f for f in os.listdir(BACKUPS_DIR) if f.startswith('dados_cargas_backup_') and f.endswith('.json')]
                backups.sort(reverse=True)
                if len(backups) > MAX_BACKUPS:
                    for old_backup in backups[MAX_BACKUPS:]:
                        try:
                            os.remove(os.path.join(BACKUPS_DIR, old_backup))
                            # Remover também o backup correspondente de tratadas
                            tratadas_backup = old_backup.replace('dados_cargas_backup_', 'tratadas_backup_')
                            tratadas_path = os.path.join(BACKUPS_DIR, tratadas_backup)
                            if os.path.exists(tratadas_path):
                                os.remove(tratadas_path)
                        except Exception as e:
                            print(f"[AVISO] Não foi possível remover backup antigo {old_backup}: {e}")
            except Exception as e:
                print(f"[AVISO] Erro ao limpar backups antigos: {e}")
            
            print(f"[BACKUP] Backup automático criado: {backup_file}")
            return backup_file
        except Exception as e:
            import traceback
            print(f"[ERRO CRÍTICO] Falha ao criar backup automático: {traceback.format_exc()}")
            # NÃO bloquear a operação se o backup falhar, mas avisar
            return None
    
    def handle_save_data(self):
        """Guarda os dados recebidos e aplica alterações do site"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            antigos_dados = []
            dados_anteriores_completos = db.get('dados') or {}
            if isinstance(dados_anteriores_completos, dict):
                antigos_dados = dados_anteriores_completos.get('dados', []) or []
            elif isinstance(dados_anteriores_completos, list):
                antigos_dados = dados_anteriores_completos
                dados_anteriores_completos = {'dados': antigos_dados}
            else:
                dados_anteriores_completos = {}
            
            # CRIAR BACKUP ANTES DE QUALQUER ESCRITA
            self.criar_backup_automatico(dados_anteriores_completos)
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            # Validar estrutura
            if 'dados' not in data:
                self.send_error_response(400, "Estrutura de dados inválida")
                return
            
            # Limpar colunas vazias (__EMPTY, __EMPTY_1, etc.)
            cleaned_dados = []
            for row in data['dados']:
                if isinstance(row, dict):
                    # Remover APENAS chaves que começam com __EMPTY
                    # MANTER todos os outros campos, mesmo que vazios
                    cleaned_row = {k: v for k, v in row.items() if not k.startswith('__EMPTY')}
                    # Apenas adicionar se tem pelo menos uma coluna (depois de limpar)
                    if cleaned_row:
                        cleaned_dados.append(cleaned_row)
            
            # Anteriormente aplicávamos aqui as ALTERAÇÕES DO SITE sobre os dados novos
            # (self.aplicar_alteracoes_site). No fluxo actual, os dados recebidos do
            # frontend JÁ incluem todas as alterações feitas no painel (incluindo
            # mudar de Planeado para Não, etc.).
            #
            # Se voltarmos a aplicar aqui o ficheiro de alterações antigo,
            # corremos o risco de desfazer a última alteração acabada de fazer.
            # Por isso, a partir de agora, consideramos o payload recebido como
            # fonte de verdade e guardamos directamente.
            data['dados'] = cleaned_dados

            # Registar histórico de alterações (diferenças entre antigos_dados e cleaned_dados)
            try:
                logs = self.calcular_logs_alteracoes(antigos_dados, cleaned_dados)
                if logs:
                    self.append_logs_alteracoes(logs)
            except Exception as e:
                print(f"[AVISO] Não foi possível registar histórico de alterações: {e}")
            
            from datetime import datetime
            data['lastUpdated'] = datetime.now().isoformat()
            db.set('dados', data)
            db.notify_data_changed()
            print(f"[INFO] Dados guardados: {len(data.get('dados', []))} registos (após aplicar alterações do site)")
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'message': 'Dados guardados com sucesso'}).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao guardar dados: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao guardar dados: {str(e)}')
    
    def handle_limpar_pendentes(self):
        """Esvazia a lista de pendentes. Opcionalmente move todos para Tratadas antes."""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            mover_para_tratadas = True
            if content_length > 0:
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                mover_para_tratadas = data.get('mover_para_tratadas', True)
            dados_atuais = db.get('dados') or {}
            lista = dados_atuais.get('dados', []) if isinstance(dados_atuais, dict) else (dados_atuais if isinstance(dados_atuais, list) else [])
            if mover_para_tratadas and lista:
                from datetime import datetime
                tratadas = db.get('tratadas') or []
                for reg in lista:
                    if isinstance(reg, dict):
                        reg_copy = dict(reg)
                        reg_copy['_DataMovidoParaTratadas'] = datetime.now().isoformat()
                        tratadas.append(reg_copy)
                tratadas = self.remover_duplicados_tratadas(tratadas)
                db.set('tratadas', tratadas)
            from datetime import datetime
            db.set('dados', {'dados': [], 'lastUpdated': datetime.now().isoformat(), 'lastFile': None})
            db.notify_data_changed()
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'success': True,
                'message': f'Pendentes limpos. {len(lista)} serviço(s) movidos para Tratadas.' if mover_para_tratadas and lista else 'Pendentes limpos.'
            }).encode())
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao limpar pendentes: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao limpar pendentes: {str(e)}')
    
    def handle_get_excel_info(self):
        """Retorna informação sobre o ficheiro Excel guardado"""
        try:
            info = db.get('excel_last_modified')
            if info is None and os.path.exists(EXCEL_LAST_MODIFIED):
                with open(EXCEL_LAST_MODIFIED, 'r', encoding='utf-8') as f:
                    info = json.load(f)
            if info is None:
                info = {'filename': None, 'lastModified': None, 'size': 0}
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(info).encode())
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao obter info Excel: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao obter info Excel: {str(e)}')
    
    def handle_get_excel_file(self):
        """Serve o ficheiro Excel guardado"""
        try:
            if os.path.exists(EXCEL_FILE):
                with open(EXCEL_FILE, 'rb') as f:
                    file_data = f.read()
                
                self.send_response(200)
                self.send_header('Content-type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                self.send_header('Content-Disposition', f'attachment; filename="{EXCEL_FILE}"')
                self.send_header('Content-Length', str(len(file_data)))
                self.end_headers()
                self.wfile.write(file_data)
            else:
                self.send_error_response(404, 'Ficheiro Excel não encontrado')
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao servir Excel: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao servir Excel: {str(e)}')
    
    def handle_get_historico_tratadas(self):
        """Retorna o histórico de registos tratados (sem duplicados)"""
        try:
            tratadas = db.get('tratadas') or []
            n_antes = len(tratadas)
            tratadas = self.remover_duplicados_tratadas(tratadas)
            if n_antes != len(tratadas) and tratadas is not None:
                db.set('tratadas', tratadas)
                db.notify_data_changed()
                print(f"[INFO] Histórico limpo de duplicados e guardado")
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'success': True,
                'tratadas': tratadas,
                'count': len(tratadas)
            }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao obter histórico: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao obter histórico: {str(e)}')
    
    def normalizar_material_para_chave(self, material):
        """Normaliza Material para criar chave única consistente"""
        import re
        material_str = str(material).strip()
        # Remover todos os parênteses e seu conteúdo
        material_normalizado = re.sub(r'\s*\([^)]+\)', '', material_str)
        # Substituir quebras de linha por |
        material_normalizado = material_normalizado.replace('\n', '|').replace('\r', '|')
        # Converter para minúsculas e remover espaços extras
        material_normalizado = ' '.join(material_normalizado.lower().split())
        return material_normalizado
    
    def criar_chave_tratadas(self, registo):
        """Cria chave única para registo em Tratadas"""
        obra = str(registo.get('Nº Obra', '')).strip()
        material = self.normalizar_material_para_chave(registo.get('Material', ''))
        dataEntrega = str(registo.get('Data de Entrega', '')).strip()
        localCarga = str(registo.get('Local de Carga', '')).strip()
        localDescarga = str(registo.get('Local de Descarga', '')).strip()
        nro = str(registo.get('Nº RO', '')).strip()
        # Normalizar campos vazios para string vazia consistente
        obra = obra if obra else ''
        material = material if material else ''
        dataEntrega = dataEntrega if dataEntrega else ''
        localCarga = localCarga if localCarga else ''
        localDescarga = localDescarga if localDescarga else ''
        nro = nro if nro else ''
        return f"{obra}|{material}|{dataEntrega}|{localCarga}|{localDescarga}|{nro}".lower()
    
    def remover_duplicados_tratadas(self, tratadas):
        """Remove duplicados do histórico de Tratadas"""
        if not tratadas:
            return []
        
        chaves_vistas = {}
        tratadas_unicas = []
        duplicados_removidos = 0
        
        for idx, reg in enumerate(tratadas):
            chave = self.criar_chave_tratadas(reg)
            
            if chave in chaves_vistas:
                # Duplicado encontrado - manter o mais completo (com mais campos preenchidos)
                idx_existente = chaves_vistas[chave]
                reg_existente = tratadas_unicas[idx_existente]
                
                # Obter número da obra para debug
                obra_debug = reg.get('Nº Obra', 'N/A')
                
                # Contar campos preenchidos para decidir qual manter
                campos_existente = sum(1 for k, v in reg_existente.items() 
                                      if k not in ['_DataMovidoParaTratadas'] and v and str(v).strip() and str(v).strip() != '-')
                campos_novo = sum(1 for k, v in reg.items() 
                                 if k not in ['_DataMovidoParaTratadas'] and v and str(v).strip() and str(v).strip() != '-')
                
                # Comparar datas de conclusão também
                data_existente = reg_existente.get('Data Tratado', '') or reg_existente.get('_DataMovidoParaTratadas', '')
                data_novo = reg.get('Data Tratado', '') or reg.get('_DataMovidoParaTratadas', '')
                
                # Decidir qual manter:
                # 1. Se o novo tem mais campos preenchidos OU
                # 2. Se tem a mesma quantidade mas data mais recente OU
                # 3. Se o existente não tem Data Planeado mas o novo tem
                manter_novo = False
                if campos_novo > campos_existente:
                    manter_novo = True
                elif campos_novo == campos_existente:
                    # Se tem mesma quantidade de campos, verificar Data Planeado
                    tem_planeado_existente = reg_existente.get('Data Planeado', '').strip() and reg_existente.get('Data Planeado', '').strip() != '-'
                    tem_planeado_novo = reg.get('Data Planeado', '').strip() and reg.get('Data Planeado', '').strip() != '-'
                    if tem_planeado_novo and not tem_planeado_existente:
                        manter_novo = True
                    elif data_novo and data_existente and data_novo > data_existente:
                        manter_novo = True
                
                if manter_novo:
                    tratadas_unicas[idx_existente] = reg
                    duplicados_removidos += 1
                    print(f"[INFO] Duplicado removido (mantido mais completo): Obra {obra_debug}, campos: {campos_existente} -> {campos_novo}")
                else:
                    duplicados_removidos += 1
                    print(f"[INFO] Duplicado removido (mantido existente): Obra {obra_debug}, campos: {campos_existente} >= {campos_novo}")
            else:
                chaves_vistas[chave] = len(tratadas_unicas)
                tratadas_unicas.append(reg)
        
        if duplicados_removidos > 0:
            print(f"[INFO] Removidos {duplicados_removidos} duplicados do histórico")
        
        return tratadas_unicas
    
    def handle_mover_tratadas(self):
        """Guarda registos completos para mover para folha Tratadas"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            if 'registo' not in data:
                self.send_error_response(400, "Estrutura de dados inválida")
                return
            
            tratadas_existentes = db.get('tratadas')
            if tratadas_existentes is not None:
                try:
                    os.makedirs(BACKUPS_DIR, exist_ok=True)
                    from datetime import datetime
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    backup_file = os.path.join(BACKUPS_DIR, f'tratadas_backup_{timestamp}.json')
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        json.dump(tratadas_existentes, f, ensure_ascii=False, indent=2)
                except Exception as e:
                    print(f"[AVISO] Não foi possível fazer backup de tratadas: {e}")
            tratadas = tratadas_existentes if isinstance(tratadas_existentes, list) else []
            # Remover duplicados existentes antes de adicionar novo
            tratadas = self.remover_duplicados_tratadas(tratadas)
            
            # Adicionar novo registo tratado
            registo = data['registo']
            
            # Verificar se já existe (evitar duplicados)
            chaveRegisto = self.criar_chave_tratadas(registo)
            
            # Verificar se já existe
            jaExiste = False
            for idx, regExistente in enumerate(tratadas):
                chaveExistente = self.criar_chave_tratadas(regExistente)
                
                if chaveRegisto == chaveExistente:
                    # Já existe - atualizar em vez de duplicar
                    print(f"[INFO] Registo já existe no histórico, atualizando: {registo.get('Nº Obra', '')}")
                    # Adicionar timestamp
                    from datetime import datetime
                    registo['_DataMovidoParaTratadas'] = datetime.now().isoformat()
                    tratadas[idx] = registo  # Substituir existente
                    jaExiste = True
                    break
            
            if not jaExiste:
                # Adicionar timestamp
                from datetime import datetime
                registo['_DataMovidoParaTratadas'] = datetime.now().isoformat()
                tratadas.append(registo)
                print(f"[INFO] Novo registo adicionado ao histórico: {registo.get('Nº Obra', '')}")
            
            # Remover duplicados novamente após adicionar (por segurança)
            tratadas = self.remover_duplicados_tratadas(tratadas)
            
            db.set('tratadas', tratadas)
            db.notify_data_changed()
            print(f"[INFO] Registo movido para Tratadas: {registo.get('Nº Obra', 'N/A')}")
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'success': True, 
                'message': 'Registo marcado para mover para Tratadas',
                'count': len(tratadas)
            }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao mover para Tratadas: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao mover para Tratadas: {str(e)}')
    
    def handle_remover_planeados_tratadas(self):
        """Remove registos que foram incorretamente marcados como planeados e movidos para Tratadas"""
        try:
            tratadas = db.get('tratadas') or []
            totalAntes = len(tratadas)
            # Filtrar e remover registos que são apenas planeados (não realizados)
            tratadasFiltradas = []
            removidos = []
            
            for reg in tratadas:
                realizado = str(reg.get('Realizado?', '')).strip().lower()
                dataPlaneado = str(reg.get('Data Planeado', '')).strip()
                dataRealizado = str(reg.get('Data Realizado', '')).strip()
                dataTratado = str(reg.get('Data Tratado', '')).strip()
                
                # Verificar se é apenas planeado (não realizado)
                # Remover se:
                # 1. "Realizado?" = "planeado" OU
                # 2. Tem "Data Planeado" mas não tem "Data Realizado" nem "Data Tratado" OU
                # 3. "Realizado?" está vazio mas tem "Data Planeado" e não tem "Data Realizado"
                isPlaneado = realizado == 'planeado' or (
                    dataPlaneado and 
                    dataPlaneado != '' and 
                    not dataRealizado and 
                    not dataTratado and
                    (realizado == '' or realizado == 'não' or realizado == 'nao')
                )
                
                if isPlaneado:
                    removidos.append(reg.get('Nº Obra', 'N/A'))
                    print(f"[INFO] Removendo registo planeado incorretamente movido: Obra {reg.get('Nº Obra', 'N/A')}")
                else:
                    tratadasFiltradas.append(reg)
            
            db.set('tratadas', tratadasFiltradas)
            db.notify_data_changed()
            totalDepois = len(tratadasFiltradas)
            removidosCount = totalAntes - totalDepois
            print(f"[INFO] Removidos {removidosCount} registos planeados incorretamente movidos para Tratadas")
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'success': True,
                'message': f'Removidos {removidosCount} registos planeados incorretamente movidos',
                'removidos': removidosCount,
                'total_antes': totalAntes,
                'total_depois': totalDepois,
                'obras_removidas': removidos
            }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao remover planeados de Tratadas: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao remover planeados de Tratadas: {str(e)}')
    
    def handle_remover_registo_tratadas(self):
        """Remove um registo específico de Tratadas usando a chave"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            chave = data.get('chave', '')
            obra = data.get('obra', 'N/A')
            
            if not chave:
                self.send_error_response(400, "Chave não fornecida")
                return
            
            tratadas = db.get('tratadas') or []
            tratadas = self.remover_duplicados_tratadas(tratadas)
            # Procurar e remover o registo pela chave
            tratadasFiltradas = []
            removido = False
            
            for reg in tratadas:
                chaveReg = self.criar_chave_tratadas(reg)
                if chaveReg.lower() == chave.lower():
                    removido = True
                    print(f"[INFO] Removendo registo específico de Tratadas: Obra {obra}")
                else:
                    tratadasFiltradas.append(reg)
            
            if not removido:
                # Tentar remover por obra se a chave não funcionar
                tratadasFiltradas = []
                for reg in tratadas:
                    if str(reg.get('Nº Obra', '')).strip() == str(obra).strip():
                        removido = True
                        print(f"[INFO] Removendo registo por obra: Obra {obra}")
                        # Não adicionar este registo à lista filtrada
                    else:
                        tratadasFiltradas.append(reg)
            
            if removido:
                db.set('tratadas', tratadasFiltradas)
                db.notify_data_changed()
                print(f"[INFO] Registo removido de Tratadas: Obra {obra}")
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': True,
                    'message': f'Registo removido com sucesso',
                    'obra': obra
                }).encode())
            else:
                print(f"[AVISO] Registo não encontrado para remover: Obra {obra}, Chave: {chave}")
                self.send_response(200)  # Retornar 200 mesmo se não encontrou, mas com success=false
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': False,
                    'error': f'Registo não encontrado: Obra {obra}',
                    'obra': obra
                }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao remover registo de Tratadas: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao remover registo de Tratadas: {str(e)}')
    
    def handle_atualizar_registo_tratadas(self):
        """Atualiza um registo específico de Tratadas usando a chave"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            chave = data.get('chave', '')
            registo = data.get('registo', {})
            
            if not chave:
                self.send_error_response(400, "Chave não fornecida")
                return
            
            # Descodificar chave se necessário
            import urllib.parse
            try:
                chave = urllib.parse.unquote(chave)
            except:
                pass
            
            if not registo:
                self.send_error_response(400, "Registo não fornecido")
                return
            
            tratadas = db.get('tratadas') or []
            tratadas = self.remover_duplicados_tratadas(tratadas)
            # Procurar e atualizar o registo pela chave
            atualizado = False
            for i, reg in enumerate(tratadas):
                chaveReg = self.criar_chave_tratadas(reg)
                if chaveReg.lower() == chave.lower():
                    tratadas[i] = registo
                    atualizado = True
                    print(f"[INFO] Registo atualizado em Tratadas: Obra {registo.get('Nº Obra', 'N/A')}")
                    break
            
            if atualizado:
                db.set('tratadas', tratadas)
                db.notify_data_changed()
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': True,
                    'message': f'Registo atualizado com sucesso',
                    'obra': registo.get('Nº Obra', 'N/A')
                }).encode())
            else:
                print(f"[AVISO] Registo não encontrado para atualizar: Chave: {chave}")
                self.send_response(200)  # Retornar 200 mesmo se não encontrou, mas com success=false
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': False,
                    'error': f'Registo não encontrado para atualizar',
                    'chave': chave
                }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao atualizar registo de Tratadas: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao atualizar registo de Tratadas: {str(e)}')
    
    def handle_guardar_cancelamento(self):
        """Guarda um registo de cancelamento"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            cancelamento = data.get('cancelamento', {})
            if not cancelamento:
                self.send_error_response(400, "Cancelamento não fornecido")
                return
            
            cancelamentos = db.get('cancelamentos') or []
            cancelamentos.append(cancelamento)
            db.set('cancelamentos', cancelamentos)
            db.notify_data_changed()
            
            print(f"[INFO] Cancelamento guardado: Obra {cancelamento.get('Nº Obra', 'N/A')}")
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'success': True,
                'message': 'Cancelamento guardado com sucesso'
            }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao guardar cancelamento: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao guardar cancelamento: {str(e)}')
    
    def handle_get_cancelamentos(self):
        """Retorna todos os cancelamentos"""
        try:
            cancelamentos = db.get('cancelamentos') or []
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'success': True,
                'cancelamentos': cancelamentos
            }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao obter cancelamentos: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao obter cancelamentos: {str(e)}')
    
    def handle_update_excel(self):
        """Guarda as alterações do site para sincronização bidirecional"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            if 'dados' not in data:
                self.send_error_response(400, "Estrutura de dados inválida")
                return
            
            # Guardar alterações do site em ficheiro separado
            # Estas alterações serão preservadas quando houver novo upload de Excel
            alteracoes_file = ALTERACOES_SITE_FILE
            
            # Extrair apenas os campos que foram alterados no site
            alteracoes = {
                'lastUpdated': data.get('lastUpdated'),
                'registos': {}
            }
            
            # Criar mapa de alterações por chave única
            for row in data['dados']:
                # Criar chave única para o registo
                obra = str(row.get('Nº Obra', '')).strip()
                material = str(row.get('Material', '')).strip()
                data_entrega = str(row.get('Data de Entrega', '')).strip()
                local_carga = str(row.get('Local de Carga', '')).strip()
                local_descarga = str(row.get('Local de Descarga', '')).strip()
                nro = str(row.get('Nº RO', '')).strip()
                
                chave = f"{obra}|{material}|{data_entrega}|{local_carga}|{local_descarga}|{nro}".lower()
                
                # Guardar apenas campos editáveis do site
                campos_editaveis = {
                    'Realizado?': row.get('Realizado?'),
                    'Data Planeado': row.get('Data Planeado'),
                    'Planeado Matricula': row.get('Planeado Matricula'),
                    'Planeado Data': row.get('Planeado Data'),
                    'Justificacao Excesso Horas': row.get('Justificacao Excesso Horas'),
                    'Justificacao Desatribuicao': row.get('Justificacao Desatribuicao'),
                    '_HistoricoJustificacoes': row.get('_HistoricoJustificacoes'),
                    'Data Realizado': row.get('Data Realizado'),
                    'Quantidade a Entregar': row.get('Quantidade a Entregar'),
                    'Observações': row.get('Observações')
                }
                
                # Só guardar se houver pelo menos um campo preenchido
                if any(v and str(v).strip() for v in campos_editaveis.values()):
                    alteracoes['registos'][chave] = campos_editaveis
            
            db.set('alteracoes_site', alteracoes)
            db.notify_data_changed()
            print(f"[INFO] Alterações do site guardadas: {len(alteracoes['registos'])} registos modificados")
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'success': True, 
                'message': f'Alterações guardadas ({len(alteracoes["registos"])} registos)',
                'count': len(alteracoes['registos'])
            }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao atualizar Excel: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao atualizar Excel: {str(e)}')
    
    def handle_adicionar_carga_excel(self):
        """Adiciona uma nova carga ao Excel (se disponível) ou apenas confirma que foi guardada no JSON"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            carga = data.get('carga', {})
            if not carga:
                self.send_error_response(400, "Carga não fornecida")
                return
            
            # Tentar adicionar ao Excel usando openpyxl se disponível
            excel_atualizado = False
            try:
                import openpyxl
                if os.path.exists(EXCEL_FILE):
                    wb = openpyxl.load_workbook(EXCEL_FILE)
                    if 'Pendentes' in wb.sheetnames:
                        ws = wb['Pendentes']
                    elif 'pendentes' in wb.sheetnames:
                        ws = wb['pendentes']
                    else:
                        # Criar folha Pendentes se não existir
                        ws = wb.create_sheet('Pendentes')
                    
                    # Encontrar a última linha
                    max_row = ws.max_row
                    
                    # Mapear campos da carga para colunas do Excel
                    # Assumindo que a primeira linha tem os cabeçalhos
                    headers = {}
                    if max_row > 0:
                        for col in range(1, ws.max_column + 1):
                            header = ws.cell(row=1, column=col).value
                            if header:
                                headers[str(header).strip()] = col
                    
                    # Adicionar nova linha
                    new_row = max_row + 1
                    
                    # Mapear campos
                    campo_mapping = {
                        'Nº Obra': 'Nº Obra',
                        'Nº RO': 'Nº RO',
                        'Data do Pedido': 'Data do Pedido',
                        'Data de Entrega': 'Data de Entrega',
                        'Local de Carga': 'Local de Carga',
                        'Local de Descarga': 'Local de Descarga',
                        'Material': 'Material',
                        'Quantidade a entregar': 'Quantidade a entregar',
                        'Unidade': 'Unidade',
                        'OBS': 'OBS',
                        'Apoio CPSA': 'Apoio CPSA'
                    }
                    
                    # Se não há cabeçalhos, criar na primeira linha
                    if max_row == 0:
                        col = 1
                        for campo_excel in campo_mapping.values():
                            ws.cell(row=1, column=col, value=campo_excel)
                            headers[campo_excel] = col
                            col += 1
                        new_row = 2
                    
                    # Preencher valores
                    for campo_json, campo_excel in campo_mapping.items():
                        if campo_excel in headers:
                            col = headers[campo_excel]
                            valor = carga.get(campo_json, '')
                            ws.cell(row=new_row, column=col, value=valor)
                    
                    # Guardar Excel
                    wb.save(EXCEL_FILE)
                    excel_atualizado = True
                    print(f"[INFO] Nova carga adicionada ao Excel: Obra {carga.get('Nº Obra', 'N/A')}")
            except ImportError:
                print("[INFO] openpyxl não disponível - carga será guardada apenas no JSON")
            except Exception as e:
                print(f"[AVISO] Não foi possível adicionar ao Excel: {e}")
                # Continuar mesmo se falhar - a carga já está no JSON
            
            # Resposta de sucesso
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                'success': True,
                'message': 'Carga adicionada com sucesso',
                'excel_atualizado': excel_atualizado
            }).encode())
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao adicionar carga ao Excel: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao adicionar carga: {str(e)}')
    
    def handle_get_matriculas(self):
        """Retorna lista de matrículas configuradas (com migração automática strings -> objetos)"""
        try:
            data = db.get('matriculas')
            matriculas_raw = (data.get('matriculas', []) if isinstance(data, dict) else []) if data else []
            matriculas_migradas = []
            precisaMigrar = False
            for m in matriculas_raw:
                if isinstance(m, str):
                    matriculas_migradas.append({
                        'matricula': m, 'motorista': '', 'tipo_viatura': '', 'sede': '', 'local_partida': '', 'tipologia_servico': ''
                    })
                    precisaMigrar = True
                elif isinstance(m, dict):
                    matriculas_migradas.append({
                        'matricula': m.get('matricula', ''),
                        'motorista': m.get('motorista', ''),
                        'tipo_viatura': m.get('tipo_viatura', ''),
                        'sede': m.get('sede', ''),
                        'local_partida': m.get('local_partida', ''),
                        'tipologia_servico': m.get('tipologia_servico', '')
                    })
                else:
                    matriculas_migradas.append({
                        'matricula': str(m) if m else '',
                        'motorista': '', 'tipo_viatura': '', 'sede': '', 'local_partida': '', 'tipologia_servico': ''
                    })
                    precisaMigrar = True
            if precisaMigrar and matriculas_migradas:
                try:
                    db.set('matriculas', {'matriculas': matriculas_migradas})
                    print(f"[INFO] Matrículas migradas automaticamente de strings para objetos")
                except Exception as e:
                    print(f"[AVISO] Não foi possível regravar migrado: {e}")
            self.send_json_response({'matriculas': matriculas_migradas})
        except Exception as e:
            print(f"[ERRO] Erro ao ler matrículas: {e}")
            self.send_json_response({'matriculas': []})
    
    def handle_save_matriculas(self):
        """Guarda lista de matrículas (protegido por password, com validação)"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            # Verificar password
            password = data.get('password', '')
            if password != MATRICULAS_PASSWORD:
                self.send_json_response({'success': False, 'error': 'Password incorreta'})
                return
            
            tipos_data = db.get('tipos_transporte')
            tipos_transporte_validos = (tipos_data.get('tipos', []) if isinstance(tipos_data, dict) else []) or ['Caixote', 'Grua', 'Estrado', 'Estrado/Porta-Maquinas', 'Porta-Maquinas']
            tipos_v_data = db.get('tipos_viaturas')
            tipos_viaturas_validos = [t.get('id', '') for t in (tipos_v_data.get('tipos', []) if isinstance(tipos_v_data, dict) else [])]
            
            # Validar matrículas
            matriculas = data.get('matriculas', [])
            matriculas_validas = []
            matriculas_vistas = set()
            erros = []
            
            for i, m in enumerate(matriculas):
                if not isinstance(m, dict):
                    erros.append(f"Matrícula {i+1}: formato inválido (deve ser objeto)")
                    continue
                
                # Campo obrigatório: matricula
                matricula = str(m.get('matricula', '')).strip()
                if not matricula:
                    erros.append(f"Matrícula {i+1}: campo 'matricula' obrigatório")
                    continue
                
                # Verificar unicidade
                if matricula.lower() in matriculas_vistas:
                    erros.append(f"Matrícula '{matricula}': duplicada")
                    continue
                matriculas_vistas.add(matricula.lower())
                
                # Campo obrigatório: motorista
                motorista = str(m.get('motorista', '')).strip()
                if not motorista:
                    erros.append(f"Matrícula '{matricula}': 'motorista' obrigatório")
                    continue
                
                # Campo obrigatório: tipo_viatura
                tipo_viatura = str(m.get('tipo_viatura', '')).strip()
                if not tipo_viatura:
                    erros.append(f"Matrícula '{matricula}': 'tipo_viatura' obrigatório")
                    continue
                if tipo_viatura not in tipos_viaturas_validos:
                    erros.append(f"Matrícula '{matricula}': tipo_viatura '{tipo_viatura}' não existe na lista de Tipos de Viatura")
                    continue
                
                # Campo obrigatório: sede
                sede = str(m.get('sede', '')).strip()
                if not sede:
                    erros.append(f"Matrícula '{matricula}': 'sede' obrigatória")
                    continue
                
                # Objeto válido (apenas campos obrigatórios)
                matriculas_validas.append({
                    'matricula': matricula,
                    'motorista': motorista,
                    'tipo_viatura': tipo_viatura,
                    'sede': sede
                })
            
            if erros:
                self.send_json_response({'success': False, 'error': 'Erros de validação', 'erros': erros})
                return
            
            mat_antigas = db.get('matriculas')
            if mat_antigas:
                try:
                    os.makedirs(BACKUPS_DIR, exist_ok=True)
                    from datetime import datetime
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    backup_file = os.path.join(BACKUPS_DIR, f'matriculas_backup_{timestamp}.json')
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        json.dump(mat_antigas, f, ensure_ascii=False, indent=2)
                except Exception as e:
                    print(f"[AVISO] Não foi possível fazer backup de matrículas: {e}")
            db.set('matriculas', {'matriculas': matriculas_validas})
            db.notify_data_changed()
            print(f"[INFO] {len(matriculas_validas)} matrículas guardadas com validação")
            self.send_json_response({'success': True})
        except Exception as e:
            print(f"[ERRO] Erro ao guardar matrículas: {e}")
            self.send_json_response({'success': False, 'error': str(e)})
    
    def handle_get_tipos_transporte(self):
        """Retorna lista de tipos de transporte configurados"""
        try:
            data = db.get('tipos_transporte')
            tipos = (data.get('tipos', []) if isinstance(data, dict) else []) if data else []
            if not tipos:
                tipos = ['Caixote', 'Grua', 'Estrado', 'Estrado/Porta-Maquinas', 'Porta-Maquinas']
            self.send_json_response({'tipos': tipos})
        except Exception as e:
            print(f"[ERRO] Erro ao ler tipos de transporte: {e}")
            self.send_json_response({'tipos': ['Caixote', 'Grua', 'Estrado', 'Estrado/Porta-Maquinas', 'Porta-Maquinas']})
    
    def handle_save_tipos_transporte(self):
        """Guarda lista de tipos de transporte (protegido por password)"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            # Verificar password
            password = data.get('password', '')
            if password != MATRICULAS_PASSWORD:
                self.send_json_response({'success': False, 'error': 'Password incorreta'})
                return
            
            ant = db.get('tipos_transporte')
            if ant:
                try:
                    os.makedirs(BACKUPS_DIR, exist_ok=True)
                    from datetime import datetime
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    backup_file = os.path.join(BACKUPS_DIR, f'tipos_transporte_backup_{timestamp}.json')
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        json.dump(ant, f, ensure_ascii=False, indent=2)
                except Exception as e:
                    print(f"[AVISO] Não foi possível fazer backup de tipos de transporte: {e}")
            tipos = data.get('tipos', [])
            db.set('tipos_transporte', {'tipos': tipos})
            db.notify_data_changed()
            tipoRemovido = data.get('tipo_removido', None)
            if tipoRemovido:
                try:
                    dados_obj = db.get('dados')
                    if dados_obj and isinstance(dados_obj, dict):
                        dados_list = dados_obj.get('dados', [])
                        alterado = False
                        for card in dados_list:
                            if isinstance(card, dict) and card.get('Tipo de Transporte') == tipoRemovido:
                                del card['Tipo de Transporte']
                                alterado = True
                        if alterado:
                            dados_obj['dados'] = dados_list
                            db.set('dados', dados_obj)
                            db.notify_data_changed()
                            print(f"[INFO] Tipo de transporte '{tipoRemovido}' removido dos cards")
                except Exception as e:
                    print(f"[AVISO] Erro ao remover tipo de transporte dos cards: {e}")
            
            self.send_json_response({'success': True})
        except Exception as e:
            print(f"[ERRO] Erro ao guardar tipos de transporte: {e}")
            self.send_json_response({'success': False, 'error': str(e)})
    
    def handle_get_config_viaturas(self):
        """Retorna configuração da frota de viaturas"""
        try:
            data = db.get('config_viaturas')
            viaturas = (data.get('viaturas', {}) if isinstance(data, dict) else {}) if data else {}
            self.send_json_response({'viaturas': viaturas})
        except Exception as e:
            print(f"[ERRO] Erro ao ler configuração de viaturas: {e}")
            self.send_json_response({'viaturas': {}})
    
    def handle_save_config_viaturas(self):
        """Guarda configuração da frota de viaturas (protegido por password)"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            # Verificar password
            password = data.get('password', '')
            if password != MATRICULAS_PASSWORD:
                self.send_json_response({'success': False, 'error': 'Password incorreta'})
                return
            
            ant = db.get('config_viaturas')
            if ant:
                try:
                    os.makedirs(BACKUPS_DIR, exist_ok=True)
                    from datetime import datetime
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    backup_file = os.path.join(BACKUPS_DIR, f'config_viaturas_backup_{timestamp}.json')
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        json.dump(ant, f, ensure_ascii=False, indent=2)
                except Exception as e:
                    print(f"[AVISO] Não foi possível fazer backup de config viaturas: {e}")
            viaturas = data.get('viaturas', {})
            db.set('config_viaturas', {'viaturas': viaturas})
            db.notify_data_changed()
            print(f"[INFO] Configuração de viaturas guardada: {len(viaturas)} tipos")
            self.send_json_response({'success': True})
        except Exception as e:
            print(f"[ERRO] Erro ao guardar configuração de viaturas: {e}")
            self.send_json_response({'success': False, 'error': str(e)})
    
    def handle_get_tipos_viaturas(self):
        """Retorna lista de tipos/tipologias de viaturas"""
        try:
            data = db.get('tipos_viaturas')
            tipos = (data.get('tipos', []) if isinstance(data, dict) else []) if data else []
            if not tipos:
                tipos = [
                    {'id': 'carro-grua', 'nome': 'Carro Grua', 'icone': 'fa-truck-pickup'},
                    {'id': 'semi-reboque', 'nome': 'Semi-Reboque Caixote', 'icone': 'fa-trailer'},
                    {'id': 'cisterna', 'nome': 'Cisterna', 'icone': 'fa-gas-pump'},
                    {'id': 'porta-maquinas', 'nome': 'Porta-Máquinas', 'icone': 'fa-truck-monster'},
                    {'id': 'estrado', 'nome': 'Estrado', 'icone': 'fa-truck-flatbed'},
                    {'id': 'carro-agua', 'nome': 'Carro de Água', 'icone': 'fa-tint'},
                    {'id': 'carro-cola', 'nome': 'Carro Cola', 'icone': 'fa-fill-drip'},
                    {'id': 'quatro-eixos', 'nome': '4º Eixos', 'icone': 'fa-truck-moving'},
                    {'id': 'tres-eixos', 'nome': '3º Eixos', 'icone': 'fa-truck'}
                ]
            self.send_json_response({'tipos': tipos})
        except Exception as e:
            print(f"[ERRO] Erro ao ler tipos de viaturas: {e}")
            self.send_json_response({'tipos': []})
    
    def handle_save_tipos_viaturas(self):
        """Guarda tipos/tipologias de viaturas (protegido por password)"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            # Verificar password
            password = data.get('password', '')
            if password != MATRICULAS_PASSWORD:
                self.send_json_response({'success': False, 'error': 'Password incorreta'})
                return
            
            ant = db.get('tipos_viaturas')
            if ant:
                try:
                    os.makedirs(BACKUPS_DIR, exist_ok=True)
                    from datetime import datetime
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    backup_file = os.path.join(BACKUPS_DIR, f'tipos_viaturas_backup_{timestamp}.json')
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        json.dump(ant, f, ensure_ascii=False, indent=2)
                except Exception as e:
                    print(f"[AVISO] Não foi possível fazer backup de tipos viaturas: {e}")
            tipos = data.get('tipos', [])
            db.set('tipos_viaturas', {'tipos': tipos})
            db.notify_data_changed()
            print(f"[INFO] Tipos de viaturas guardados: {len(tipos)} tipos")
            self.send_json_response({'success': True})
        except Exception as e:
            print(f"[ERRO] Erro ao guardar tipos de viaturas: {e}")
            self.send_json_response({'success': False, 'error': str(e)})
    
    def handle_get_backups(self):
        """Retorna lista de backups disponíveis"""
        try:
            backups = []
            backups_dir_abs = os.path.abspath(BACKUPS_DIR)
            if os.path.exists(backups_dir_abs):
                for filename in os.listdir(backups_dir_abs):
                    if filename.startswith('dados_cargas_backup_') and filename.endswith('.json'):
                        filepath = os.path.join(backups_dir_abs, filename)
                        try:
                            stat = os.stat(filepath)
                            timestamp_str = filename.replace('dados_cargas_backup_', '').replace('.json', '')
                            from datetime import datetime
                            try:
                                dt = datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
                                backups.append({
                                    'filename': filename,
                                    'timestamp': dt.isoformat(),
                                    'size': stat.st_size,
                                    'formatted': dt.strftime('%d/%m/%Y %H:%M:%S')
                                })
                            except:
                                backups.append({
                                    'filename': filename,
                                    'timestamp': timestamp_str,
                                    'size': stat.st_size,
                                    'formatted': timestamp_str
                                })
                        except Exception as e:
                            print(f"[AVISO] Erro ao ler info do backup {filename}: {e}")
            
            backups.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
            self.send_json_response({'success': True, 'backups': backups})
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao listar backups: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao listar backups: {str(e)}')
    
    def handle_restore_backup(self):
        """Restaura um backup específico"""
        try:
            # Verificar se é GET (tem query string) ou POST (tem body)
            import urllib.parse
            
            # Obter método HTTP
            method = self.command
            
            if method == 'GET':
                # GET: obter conteúdo do backup
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                filename = params.get('filename', [None])[0]
                
                if not filename:
                    print(f"[DEBUG] GET restore-backup: filename não fornecido. Path: {self.path}")
                    self.send_error_response(400, "Filename não fornecido")
                    return
                
                # Decodificar filename se necessário
                filename = urllib.parse.unquote(filename)
                print(f"[DEBUG] GET restore-backup: filename={filename}")
                
                # Criar diretório de backups se não existir (usar caminho absoluto)
                backups_dir_abs = os.path.abspath(BACKUPS_DIR)
                os.makedirs(backups_dir_abs, exist_ok=True)
                
                backup_path = os.path.join(backups_dir_abs, filename)
                print(f"[DEBUG] GET restore-backup: backup_path={backup_path}, exists={os.path.exists(backup_path)}")
                
                if not os.path.exists(backup_path):
                    # Listar ficheiros disponíveis para debug
                    if os.path.exists(backups_dir_abs):
                        available = [f for f in os.listdir(backups_dir_abs) if f.endswith('.json')]
                        print(f"[DEBUG] Backups disponíveis ({len(available)}): {available[:10]}")  # Mostrar até 10
                        print(f"[DEBUG] Procurando: {filename}")
                        # Verificar se há algum ficheiro similar
                        similares = [f for f in available if filename.lower() in f.lower() or f.lower() in filename.lower()]
                        if similares:
                            print(f"[DEBUG] Ficheiros similares encontrados: {similares}")
                    self.send_error_response(404, f"Backup não encontrado: {filename}")
                    return
                
                try:
                    with open(backup_path, 'r', encoding='utf-8') as f:
                        backup_data = json.load(f)
                    
                    self.send_json_response({'success': True, 'data': backup_data})
                except json.JSONDecodeError as e:
                    print(f"[ERRO] Erro ao ler JSON do backup: {e}")
                    self.send_error_response(500, f"Erro ao ler backup: formato inválido")
                except Exception as e:
                    print(f"[ERRO] Erro ao ler backup: {e}")
                    self.send_error_response(500, f"Erro ao ler backup: {str(e)}")
                return
            elif method == 'POST':
                # POST: restaurar backup (substituir dados atuais)
                content_length = int(self.headers.get('Content-Length', 0))
                if content_length == 0:
                    self.send_error_response(400, "Body vazio")
                    return
                
                body = self.rfile.read(content_length).decode('utf-8')
                data = json.loads(body)
                filename = data.get('filename')
                
                if not filename:
                    self.send_error_response(400, "Filename não fornecido no body")
                    return
                
                # Decodificar filename se necessário
                filename = urllib.parse.unquote(filename)
                print(f"[DEBUG] POST restore-backup: filename={filename}")
                
                # Criar diretório de backups se não existir (usar caminho absoluto)
                backups_dir_abs = os.path.abspath(BACKUPS_DIR)
                os.makedirs(backups_dir_abs, exist_ok=True)
                
                backup_path = os.path.join(backups_dir_abs, filename)
                print(f"[DEBUG] POST restore-backup: backup_path={backup_path}, exists={os.path.exists(backup_path)}")
                
                if not os.path.exists(backup_path):
                    # Listar ficheiros disponíveis para debug
                    if os.path.exists(backups_dir_abs):
                        available = [f for f in os.listdir(backups_dir_abs) if f.endswith('.json')]
                        print(f"[DEBUG] Backups disponíveis ({len(available)}): {available[:10]}")
                    self.send_error_response(404, f"Backup não encontrado: {filename}")
                    return
                
                # Ler backup
                with open(backup_path, 'r', encoding='utf-8') as f:
                    backup_data = json.load(f)
                
                if 'dados' in backup_data or isinstance(backup_data, list):
                    dados_restaurados = backup_data.get('dados', backup_data) if isinstance(backup_data, dict) else backup_data
                    dados_completos = {'dados': dados_restaurados} if isinstance(dados_restaurados, list) else dados_restaurados
                    atual = db.get('dados')
                    if atual:
                        self.criar_backup_automatico(atual)
                    db.set('dados', dados_completos)
                    db.notify_data_changed()
                    print(f"[RESTORE] Dados principais restaurados de {filename}")
                    self.send_json_response({'success': True, 'message': f'Backup {filename} restaurado com sucesso'})
                else:
                    self.send_error_response(400, "Formato de backup inválido")
            else:
                self.send_error_response(405, f"Método {method} não permitido")
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao restaurar backup: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao restaurar backup: {str(e)}')
    
    def handle_verify_integrity(self):
        """Verifica integridade dos dados e detecta possíveis perdas"""
        try:
            problemas = []
            avisos = []
            
            dados = db.get('dados')
            if not dados:
                problemas.append({
                    'tipo': 'critico',
                    'mensagem': 'Dados principais não existem na base de dados',
                    'acao': 'Restaurar de backup'
                })
            else:
                try:
                    
                    if isinstance(dados, dict):
                        registos = dados.get('dados', [])
                    elif isinstance(dados, list):
                        registos = dados
                    else:
                        problemas.append({
                            'tipo': 'critico',
                            'mensagem': 'Estrutura de dados inválida',
                            'acao': 'Verificar formato do ficheiro'
                        })
                        registos = []
                    
                    # Verificar se há registos
                    if not registos:
                        avisos.append({
                            'tipo': 'aviso',
                            'mensagem': 'Nenhum registo encontrado no ficheiro principal',
                            'acao': 'Verificar se dados foram carregados'
                        })
                    
                    # Comparar com último backup para detectar perdas
                    if os.path.exists(BACKUPS_DIR):
                        backups = [f for f in os.listdir(BACKUPS_DIR) if f.startswith('dados_cargas_backup_') and f.endswith('.json')]
                        if backups:
                            backups.sort(reverse=True)
                            ultimo_backup = os.path.join(BACKUPS_DIR, backups[0])
                            try:
                                with open(ultimo_backup, 'r', encoding='utf-8') as f:
                                    backup_data = json.load(f)
                                
                                if isinstance(backup_data, dict):
                                    backup_registos = backup_data.get('dados', [])
                                else:
                                    backup_registos = backup_data if isinstance(backup_data, list) else []
                                
                                if len(backup_registos) > len(registos):
                                    diferenca = len(backup_registos) - len(registos)
                                    problemas.append({
                                        'tipo': 'perda_dados',
                                        'mensagem': f'Possível perda de dados: {diferenca} registos a menos que no último backup',
                                        'acao': 'Restaurar backup ou verificar histórico'
                                    })
                            except Exception as e:
                                avisos.append({
                                    'tipo': 'aviso',
                                    'mensagem': f'Não foi possível comparar com backup: {e}',
                                    'acao': 'Verificar backups manualmente'
                                })
                    
                except json.JSONDecodeError:
                    problemas.append({
                        'tipo': 'critico',
                        'mensagem': 'Ficheiro de dados corrompido (JSON inválido)',
                        'acao': 'Restaurar de backup'
                    })
                except Exception as e:
                    problemas.append({
                        'tipo': 'critico',
                        'mensagem': f'Erro ao ler ficheiro de dados: {e}',
                        'acao': 'Restaurar de backup'
                    })
            
            historico = db.get('historico_alteracoes')
            if historico is not None and not isinstance(historico, list):
                avisos.append({
                    'tipo': 'aviso',
                    'mensagem': 'Formato do histórico de alterações inválido',
                    'acao': 'Verificar dados'
                })
            
            self.send_json_response({
                'success': True,
                'problemas': problemas,
                'avisos': avisos,
                'status': 'ok' if not problemas else 'problemas'
            })
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao verificar integridade: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao verificar integridade: {str(e)}')
    
    def send_json_response(self, data):
        """Envia resposta JSON"""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    
    def send_error_response(self, status_code, error_message):
        """Envia resposta de erro JSON"""
        self.send_response(status_code)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps({'error': error_message}).encode())
    
    def handle_upload_pdf(self):
        """Processa upload de PDF e guarda na pasta pdfs"""
        try:
            print(f"[DEBUG] Recebido POST em /api/upload-pdf")
            
            # Criar pasta pdfs se não existir
            pdfs_dir = os.path.join('public', 'pdfs')
            if not os.path.exists(pdfs_dir):
                os.makedirs(pdfs_dir)
            
            # Ler dados do multipart/form-data (usar mesma lógica do handle_upload)
            content_length = int(self.headers.get('Content-Length', 0))
            print(f"[DEBUG] Content-Length: {content_length}")
            if content_length == 0:
                self.send_error_response(400, "No content")
                return
            
            post_data = self.rfile.read(content_length)
            
            # Parse do multipart/form-data
            content_type = self.headers.get('Content-Type', '')
            print(f"[DEBUG] Content-Type: {content_type}")
            if not content_type.startswith('multipart/form-data'):
                self.send_error_response(400, f"Content-Type must be multipart/form-data, recebido: {content_type}")
                return
            
            # Extrair boundary
            if 'boundary=' not in content_type:
                self.send_error_response(400, "Boundary não encontrado no Content-Type")
                return
                
            boundary_str = content_type.split('boundary=')[1].strip()
            # O boundary pode vir com ou sem aspas
            if boundary_str.startswith('"') and boundary_str.endswith('"'):
                boundary_str = boundary_str[1:-1]
            
            boundary = ('--' + boundary_str).encode()
            
            # Dividir em partes (usar mesma lógica do handle_upload)
            parts = post_data.split(boundary)
            
            pdf_file = None
            numero_ro = ''
            
            for part in parts:
                part = part.strip()
                if not part or part == b'--' or part == b'':
                    continue
                
                # Remover \r\n do início se existir
                if part.startswith(b'\r\n'):
                    part = part[2:]
                elif part.startswith(b'\n'):
                    part = part[1:]
                    
                # Encontrar headers da parte
                header_end = part.find(b'\r\n\r\n')
                if header_end == -1:
                    header_end = part.find(b'\n\n')
                    if header_end == -1:
                        continue
                    header_sep_len = 2
                else:
                    header_sep_len = 4
                    
                headers_part = part[:header_end]
                body_part = part[header_end + header_sep_len:]
                
                # Remover \r\n do final do body
                body_part = body_part.rstrip(b'\r\n').rstrip(b'\n')
                
                # Verificar se é PDF
                if b'name="pdf"' in headers_part or b"name='pdf'" in headers_part:
                    # Extrair filename
                    headers_lines = headers_part.split(b'\r\n')
                    if len(headers_lines) == 1:
                        headers_lines = headers_part.split(b'\n')
                    
                    filename = None
                    for header_line in headers_lines:
                        if b'filename=' in header_line:
                            if b'filename="' in header_line:
                                filename = header_line.split(b'filename="')[1].split(b'"')[0].decode('utf-8', errors='ignore')
                            elif b"filename='" in header_line:
                                filename = header_line.split(b"filename='")[1].split(b"'")[0].decode('utf-8', errors='ignore')
                            elif b'filename=' in header_line:
                                filename_part = header_line.split(b'filename=')[1].strip()
                                filename = filename_part.decode('utf-8', errors='ignore')
                            break
                    
                    if body_part:
                        pdf_file = {'data': body_part, 'filename': filename or 'RO.pdf'}
                        print(f"[DEBUG] PDF encontrado: {len(body_part)} bytes, filename: {filename}")
                
                # Verificar se é número RO
                elif b'name="numero_ro"' in headers_part or b"name='numero_ro'" in headers_part:
                    numero_ro = body_part.decode('utf-8', errors='ignore').strip()
                    print(f"[DEBUG] Número RO extraído: {numero_ro}")
            
            if not pdf_file:
                print("[DEBUG] PDF file not found in multipart data")
                self.send_error_response(400, "PDF file not found")
                return
            
            # Gerar nome do ficheiro (usar número RO se disponível)
            if numero_ro and numero_ro.strip():
                safe_filename = f"RO_{numero_ro.strip()}.pdf"
            else:
                # Usar nome original ou gerar único
                original_name = pdf_file['filename']
                if not original_name or not original_name.endswith('.pdf'):
                    original_name = f"RO_{int(time.time())}.pdf"
                safe_filename = original_name
            
            # Limpar nome do ficheiro (remover caracteres inválidos)
            import re
            safe_filename = re.sub(r'[<>:"/\\|?*]', '_', safe_filename)
            
            # Garantir que o nome é único
            caminho_completo = os.path.join(pdfs_dir, safe_filename)
            contador = 1
            while os.path.exists(caminho_completo):
                nome_base = safe_filename[:-4] if safe_filename.endswith('.pdf') else safe_filename
                safe_filename = f"{nome_base}_{contador}.pdf"
                caminho_completo = os.path.join(pdfs_dir, safe_filename)
                contador += 1
            
            # Guardar ficheiro
            with open(caminho_completo, 'wb') as f:
                f.write(pdf_file['data'])
            
            print(f"[DEBUG] PDF guardado: {caminho_completo}")
            
            # Retornar caminho relativo (sem public/)
            caminho_relativo = f"pdfs/{safe_filename}"
            
            self.send_json_response({
                'success': True,
                'caminho_pdf': caminho_relativo,
                'filename': safe_filename
            })
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao fazer upload de PDF: {traceback.format_exc()}")
            try:
                self.send_error_response(500, f'Erro ao fazer upload de PDF: {str(e)}')
            except:
                pass  # Se já enviou resposta, ignora
    
    def handle_get_pdf(self):
        """Serve um PDF guardado"""
        try:
            # Extrair caminho do PDF (ex: /api/pdf/pdfs/RO_687.pdf)
            caminho_pdf = self.path.replace('/api/pdf/', '')
            caminho_completo = os.path.join('public', caminho_pdf)
            
            # Verificar se o ficheiro existe e está dentro da pasta pdfs
            if not os.path.exists(caminho_completo) or not caminho_pdf.startswith('pdfs/'):
                self.send_error_response(404, "PDF not found")
                return
            
            # Ler e servir o PDF
            with open(caminho_completo, 'rb') as f:
                pdf_data = f.read()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/pdf')
            self.send_header('Content-Length', str(len(pdf_data)))
            self.end_headers()
            self.wfile.write(pdf_data)
            
        except Exception as e:
            import traceback
            print(f"[ERRO] Erro ao servir PDF: {traceback.format_exc()}")
            self.send_error_response(500, f'Erro ao servir PDF: {str(e)}')
    
    def log_message(self, format, *args):
        """Override para adicionar logs de debug"""
        print(f"[{self.address_string()}] {format % args}")
    
    def handle_one_request(self):
        """Override para capturar erros de ligação interrompida"""
        try:
            super().handle_one_request()
        except (ConnectionAbortedError, BrokenPipeError, OSError) as e:
            # Erros comuns quando o cliente fecha a ligação - ignorar silenciosamente
            # Estes erros são normais quando o utilizador cancela o carregamento ou navega para outra página
            pass
        except Exception as e:
            # Outros erros - deixar propagar para tratamento normal
            raise
    
    def end_headers(self):
        """Adiciona headers CORS"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()
    
    def do_OPTIONS(self):
        """Handle CORS preflight"""
        self.send_response(200)
        self.end_headers()

def main():
    """Inicia o servidor"""
    # Criar diretório public se não existir
    os.makedirs('public', exist_ok=True)
    
    if not os.path.exists('public/index.html'):
        print("ERRO: Ficheiro public/index.html não encontrado!")
        print("Certifique-se de que o ficheiro HTML está na pasta 'public'")
        return
    
    db.init_db()
    db.migrate_from_files([
        ('dados', DATA_FILE),
        ('tratadas', TRATADAS_FILE),
        ('matriculas', MATRICULAS_FILE),
        ('config_viaturas', CONFIG_VIATURAS_FILE),
        ('tipos_viaturas', TIPOS_VIATURAS_FILE),
        ('tipos_transporte', TIPOS_TRANSPORTE_FILE),
        ('cancelamentos', CANCELAMENTOS_FILE),
        ('alteracoes_site', ALTERACOES_SITE_FILE),
        ('historico_alteracoes', HISTORICO_ALTERACOES_FILE),
        ('excel_last_modified', EXCEL_LAST_MODIFIED),
    ])
    
    class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
        pass
    
    Handler = MyHTTPRequestHandler
    with ThreadedTCPServer(("0.0.0.0", PORT), Handler) as httpd:
        print("=" * 60)
        print("  Painel de Cargas CPSA - Servidor HTTP")
        print("=" * 60)
        print(f"\nServidor a correr em:")
        print(f"  - Local: http://localhost:{PORT}")
        print(f"  - Rede: http://[SEU_IP]:{PORT}")
        print(f"\nPara descobrir o seu IP, execute: ipconfig")
        print(f"\nPressione Ctrl+C para parar o servidor")
        print("=" * 60)
        print()
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n\nServidor encerrado.")

if __name__ == "__main__":
    main()

