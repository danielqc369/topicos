@echo off
chcp 65001 >nul
title Aloja-Te Bolivia - Clasificador de Reseñas NLP
echo =================================================================
echo Iniciando Clasificador de Reseñas de Aloja-Te Bolivia (NLP & ML)
echo =================================================================

cd /d "%~dp0"

REM Detectar Python
set PYTHON_EXE=python
where py.exe >nul 2>&1 && set PYTHON_EXE=py

REM Si no existen los artefactos, ejecutar el pipeline primero
if not exist "artifacts\model.joblib" (
    echo [1/2] Entrenando modelos con pipeline reproducible...
    %PYTHON_EXE% -m src.pipeline
)

echo [2/2] Iniciando API y Frontend en http://localhost:8000 ...
start "" "http://localhost:8000"
%PYTHON_EXE% -m uvicorn api.main:app --port 8000 --reload
pause
