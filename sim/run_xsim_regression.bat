@echo off
setlocal enabledelayedexpansion
set "ROOT=%~dp0.."
set "OUT=%ROOT%\sim_out"
if not exist "%OUT%" mkdir "%OUT%"

echo === [1/2] Predictor-level directed runtime-mode test (XSim) ===
call xvlog --work work "%ROOT%\rtl\compactNovelBP_hybrid_clean.v" "%ROOT%\sim\tb_runtime_mode_directed.v"
if errorlevel 1 exit /b 1
call xelab tb_runtime_mode_directed -s sim_rt_mode
if errorlevel 1 exit /b 1
call xsim sim_rt_mode -runall > "%OUT%\tb_runtime_mode_directed.log" 2>&1
if errorlevel 1 exit /b 1
findstr /C:"PASS: tb_runtime_mode_directed (0 errors)" "%OUT%\tb_runtime_mode_directed.log" >nul
if errorlevel 1 (
    echo FAIL: tb_runtime_mode_directed did not pass
    type "%OUT%\tb_runtime_mode_directed.log"
    exit /b 1
)
echo PASS: tb_runtime_mode_directed

echo === [2/2] Core-level 7-stage pipeline runtime-mode test (XSim) ===
call xvlog --work work "%ROOT%\rtl\compactNovelBP_hybrid_clean.v" "%ROOT%\rtl\riscv_7stage_clean.v" "%ROOT%\sim\tb_core_runtime_mode.v"
if errorlevel 1 exit /b 1
call xelab tb_core_runtime_mode -s sim_core_rt_mode
if errorlevel 1 exit /b 1
call xsim sim_core_rt_mode -runall > "%OUT%\tb_core_runtime_mode.log" 2>&1
if errorlevel 1 exit /b 1
findstr /C:"PASS: tb_core_runtime_mode (0 errors" "%OUT%\tb_core_runtime_mode.log" >nul
if errorlevel 1 (
    echo FAIL: tb_core_runtime_mode did not pass
    type "%OUT%\tb_core_runtime_mode.log"
    exit /b 1
)
echo PASS: tb_core_runtime_mode
exit /b 0
