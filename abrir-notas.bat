@echo off
cd /d "%~dp0"
if not exist node_modules (
  call npm install
  if errorlevel 1 (
    echo ERROR: No se pudieron instalar las dependencias. Comprueba Node.js y la conexion.
    pause
    exit /b 1
  )
)
if exist dist (
  call npm run preview -- --port 4173 --open
) else (
  call npm run dev -- --open
)
if errorlevel 1 (
  echo ERROR: Vite no pudo iniciarse o termino con un error. Revisa el mensaje anterior.
  pause
  exit /b 1
)
