@echo off
chcp 65001
echo ==========================================
echo   番茄钟 PyInstaller 打包脚本
echo ==========================================
echo.

echo [1/4] 检查依赖...
pip install pyinstaller pyqt6 pyqtgraph plyer -q
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查网络连接
    pause
    exit /b 1
)
echo [OK] 依赖已安装
echo.

echo [2/4] 清理旧文件...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "pomodoro.spec" del /q "pomodoro.spec"
echo [OK] 旧文件已清理
echo.

echo [3/4] 开始打包...
pyinstaller ^
    --name="番茄钟" ^
    --onefile ^
    --windowed ^
    --icon=NONE ^
    --add-data="assets;assets" ^
    --hidden-import=PyQt6 ^
    --hidden-import=PyQt6.QtCore ^
    --hidden-import=PyQt6.QtGui ^
    --hidden-import=PyQt6.QtWidgets ^
    --hidden-import=pyqtgraph ^
    --hidden-import=plyer ^
    --runtime-hook=NONE ^
    main.py

if errorlevel 1 (
    echo [错误] 打包失败
    pause
    exit /b 1
)
echo [OK] 打包完成
echo.

echo [4/4] 检查输出...
if exist "dist\番茄钟.exe" (
    echo [OK] 可执行文件已生成: dist\番茄钟.exe
    echo.
    echo ==========================================
    echo   打包成功！
    echo ==========================================
    echo.
    echo 使用说明:
    echo   1. 将 "assets" 文件夹与 "番茄钟.exe" 放在同一目录
    echo   2. 双击 "番茄钟.exe" 即可运行
    echo   3. 音效文件需自行添加到 assets 文件夹:
    echo      - rain.wav (雨声)
    echo      - cafe.wav (咖啡厅)
    echo      - forest.wav (森林)
    echo      - wave.wav (海浪)
    echo.
) else (
    echo [错误] 未找到可执行文件
    pause
    exit /b 1
)

pause
