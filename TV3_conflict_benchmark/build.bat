@echo off
REM Build + test tren Windows (MSVC Build Tools 2022). Tren Linux/macOS: xem README.
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set ROOT=%~dp0.
cmake -S "%ROOT%" -B "%ROOT%\build" -G Ninja -DCMAKE_BUILD_TYPE=Release || exit /b 1
cmake --build "%ROOT%\build" || exit /b 1
ctest --test-dir "%ROOT%\build" --output-on-failure
