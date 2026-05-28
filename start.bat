@echo off
echo.
echo  ================================================
echo   Thread Family - 로컬 서버 시작
echo  ================================================
echo.

cd /d "%~dp0"

:: 백엔드 서버 시작 (새 창)
echo [1/2] 백엔드 API 서버 시작 (포트 8000)...
start "Thread Family - Backend" cmd /k "cd /d "%~dp0" && python -m uvicorn api.app:app --reload --port 8000 --host 0.0.0.0"

:: 잠시 대기
timeout /t 2 /nobreak > nul

:: 프론트엔드 서버 시작 (새 창)
echo [2/2] 프론트엔드 개발 서버 시작 (포트 5173)...
start "Thread Family - Frontend" cmd /k "cd /d "%~dp0\frontend" && npm run dev"

:: 잠시 대기 후 브라우저 열기
echo.
echo  잠시 후 브라우저가 자동으로 열립니다...
timeout /t 4 /nobreak > nul
start http://localhost:5173

echo.
echo  ✅ 서버가 실행 중입니다:
echo     프론트엔드: http://localhost:5173
echo     백엔드 API: http://localhost:8000
echo     API 문서:   http://localhost:8000/docs
echo.
echo  서버를 중지하려면 각 창을 닫거나 Ctrl+C를 누르세요.
