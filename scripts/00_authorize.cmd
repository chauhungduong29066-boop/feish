@echo off
REM 飞书 lark-cli 授权助手
REM 用途:当 token 过期或需要新 scope 时,跑这个脚本扫码补授权
REM 增量授权,不会丢失现有 scope

set LARK="C:\Users\Administrator\AppData\Roaming\npm\lark-cli.cmd"

if "%~1"=="" (
    echo.
    echo === 提醒中心默认授权 ===
    echo 申请 scope: im:message.send_as_user ^(发私聊给自己^)
    echo.
    %LARK% auth login --scope "im:message.send_as_user"
) else (
    echo.
    echo === 自定义授权 ===
    echo scope: %*
    echo.
    %LARK% auth login --scope "%*"
)

echo.
echo === 授权后状态 ===
%LARK% auth status
