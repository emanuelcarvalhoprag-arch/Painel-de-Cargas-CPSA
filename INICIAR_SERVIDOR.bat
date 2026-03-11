@echo off
chcp 65001 >nul
title Painel de Cargas CPSA
color 0A

echo.
echo ============================================================
echo          PAINEL DE CARGAS CPSA - SERVIDOR WEB
echo ============================================================
echo.
echo Verificando Python...
echo.

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [X] Python nao encontrado!
    echo.
    echo O Python geralmente ja vem instalado no Windows 10/11.
    echo.
    echo Se nao estiver instalado:
    echo   1. Aceda a: https://www.python.org/downloads/
    echo   2. Baixe a versao mais recente
    echo   3. Durante a instalacao, MARQUE "Add Python to PATH"
    echo   4. Execute este script novamente
    echo.
    echo ============================================================
    pause
    exit /b 1
)

python --version
echo [OK] Python encontrado!
echo.
echo ============================================================
echo.
echo Iniciando servidor...
echo.
echo O servidor estara disponivel em:
echo   - Local:    http://localhost:3000
echo   - Rede:     http://[SEU_IP]:3000
echo.
echo Para descobrir o seu IP, execute: ipconfig
echo.
echo Passwords:
echo   - Upload ficheiros: pragosa_upload
echo.
echo Pressione Ctrl+C para parar o servidor
echo.
echo ============================================================
echo.

python server.py

pause


